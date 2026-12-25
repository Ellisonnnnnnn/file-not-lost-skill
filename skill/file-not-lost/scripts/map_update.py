"""Reconcile a project inventory with the user's existing map, in place."""
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, unquote

from map_index import classify, digest, family, link, local, moves
from scan_files import human

STATES = ["当前版本", "方案探索", "待确认", "已采纳", "已合并", "已归档"]


def empty_map(name, role):
    titles = (["需求与范围", "流程与状态", "方案对比与取舍", "验收与口径"] if role == "pm"
              else ["设计主稿", "模块方案优化", "产品原型", "设计规范参考", "其他文件", "版本迭代轨迹"])
    sections = []
    for i, title in enumerate(titles, 1):
        sec = dict(id="s%d" % i, no="%02d" % i, title=title)
        if i == 1:
            sec.update(type="lead", side={"title": "需求范围" if role == "pm" else "设计主稿信息"})
        elif i == 6:
            sec.update(type="timeline", days=[])
        elif i == len(titles) - (role != "pm"):
            sec.update(type="subgroups", groups=[])
        else:
            sec.update(type="grid", items=[])
        if i >= 4:
            sec["collapsible"] = True
        sections.append(sec)
    return dict(meta=dict(product="文件不迷路", project=name, role=role,
                          breadcrumb=["文件不迷路", name], sub="项目文件与版本索引", quick=[]),
                sections=sections)


def cards(sec):
    if sec.get("item"):
        yield sec["item"]
    yield from sec.get("items", [])
    for g in sec.get("groups", []):
        yield from g.get("items", [])


def entries(m):
    for sec in m["sections"]:
        for c in cards(sec):
            for v in c["versions"]:
                yield c, v
        for day in sec.get("days", []):
            for snap in day.get("snaps", []):
                yield None, snap


def suffix(href):
    u = urlsplit(href)
    return ("?" + u.query if u.query else "") + ("#" + u.fragment if u.fragment else "")


def routes(v, info, config):
    declared = dict(info.get("routes", {}))
    registered = config.get("routes", {})
    prior = {r["key"]: r for r in v.get("routes", [])}
    for key, record in list(prior.items()):
        if record.get("source") == "html" and key not in declared and key not in registered:
            del prior[key]
        elif record.get("source") == "config" and key not in registered and key not in declared:
            del prior[key]
    for key in dict.fromkeys([*prior, *declared, *registered]):
        opts = registered.get(key, {})
        r = prior.setdefault(key, {"key": key})
        if key in registered or key in declared:
            r["source"] = "config" if key in registered else "html"
        if key.startswith(("#", "?")):
            r["href"] = v["href"].split("#")[0].split("?")[0] + key
        elif key.startswith("@") and opts.get("steps"):
            r["href"] = v["href"]
        else:
            raise ValueError("子路由需使用 #、? 或带 steps 的 @状态 " + key)
        r["label"] = opts.get("label") or declared.get(key) or r.get("label") or key[1:]
        if key in registered:
            for prop in ("steps", "ready", "recommended"):
                if prop in opts:
                    r[prop] = opts[prop]
                else:
                    r.pop(prop, None)
    if prior:
        v["routes"] = list(prior.values())
    else:
        v.pop("routes", None)


def insert(m, path, cfg, ids):
    pm = m["meta"].get("role") == "pm"
    sections = {s["id"]: s for s in m["sections"]}
    opts = cfg["files"].get(path, {})
    sid = opts.get("section", classify(path, pm, cfg))
    sec = sections.get(sid)
    if not sec or sec["type"] == "timeline":
        raise ValueError("请在 config.json 的 files 中指定有效卡片分区 " + path)
    base, ver = family(path, cfg)
    card = None
    if opts.get("card"):
        card = next((c for s in sections.values() for c in cards(s) if c["id"] == opts["card"]), None)
        if not card:
            raise ValueError("找不到指定卡片 " + opts["card"])
    else:
        matches = [c for s in sections.values() for c in cards(s)
                   if any(local(v["href"]) and family(local(v["href"]), cfg)[0].lower() == base.lower()
                          and Path(local(v["href"])).suffix.lower() == Path(path).suffix.lower()
                          and (ver or family(local(v["href"]), cfg)[1])
                          for v in c["versions"]) and (not opts.get("section") or sec is s)]
        if len(matches) == 1:
            card = matches[0]
        elif len(matches) > 1:
            raise ValueError("版本归属不唯一，请用 files.card 指定 " + path)
    if not card:
        if sec["type"] == "lead" and sec.get("item"):
            if opts.get("section"):
                raise ValueError("主稿已存在，请指定 files.card 或调整分区 " + path)
            sec = sections["s3" if pm else "s2"]
        cid = "file-" + digest(path.encode())[:12]
        while cid in ids:
            cid += "x"
        ids.add(cid)
        card = dict(id=cid, name=base, versions=[])
        if sec["type"] == "lead":
            sec["item"] = card
            card.update(status="当前版本", tone="blue")
        elif sec["type"] == "grid":
            sec["items"].append(card)
            if sec["id"] == ("s3" if pm else "s2"):
                card.update(status="方案探索", tone="gray")
        elif sec["type"] == "subgroups":
            group = next((g for g in sec["groups"] if g["id"] == "documents"), None)
            if not group:
                group = dict(id="documents", title="项目资料", items=[])
                sec["groups"].append(group)
            group["items"].append(card)
    used = {v.get("v") for v in card["versions"]}
    label = ver or "v1"
    n = 1
    while label in used:
        n += 1
        label = "v%d" % n
    v = dict(v=label, href=link(path), title=Path(path).stem, ext=Path(path).suffix[1:].upper())
    index = 0
    if ver:
        rank = tuple(map(int, ver[1:].split(".")))
        for i, other in enumerate(card["versions"]):
            tag = family(local(other["href"]) or "", cfg)[1]
            if tag and tuple(map(int, tag[1:].split("."))) > rank:
                index = i + 1
    card["versions"].insert(index, v)
    return card, v


def recount(sec):
    count = sum(len(c["versions"]) for c in cards(sec))
    if sec["type"] == "timeline":
        count = sum(len(d.get("snaps", [])) for d in sec["days"])
    if count:
        sec["count"] = "%d %s" % (count, "份快照" if sec["type"] == "timeline" else "个文件")
    else:
        sec.pop("count", None)


def reconcile(m, cfg, state, files, args):
    old = state.get("files", {})
    moved = moves(old, files)
    for src, dest in args.move:
        if src not in old or dest not in files or src in files:
            raise ValueError("改名映射与磁盘不符 " + src + " → " + dest)
        moved[src] = dest
    for src, dest in moved.items():
        if src in cfg["files"]:
            cfg["files"].setdefault(dest, cfg["files"].pop(src))
        if src in cfg["include"]:
            cfg["include"][cfg["include"].index(src)] = dest
    seen, redirects = set(), {}
    before = {s["id"]: [c["versions"][0]["href"] for c in cards(s)] for s in m["sections"]}
    totals = {s["id"]: sum(len(c["versions"]) for c in cards(s)) for s in m["sections"]}
    removed = set()
    top = [(c, c["versions"][0]["href"]) for s in m["sections"] for c in cards(s)]
    for c, v in list(entries(m)):
        original = v["href"]
        path = local(original)
        if not path:
            continue
        target = moved.get(path, path)
        if target not in files:
            if path in old:
                removed.add(original)
            continue  # Unseen missing links are reported, never silently discarded on adoption.
        if target != path:
            v["href"] = link(target) + suffix(original)
            if v["title"] in {Path(path).stem, Path(path).name}:
                v["title"] = Path(target).name if v["title"] == Path(path).name else Path(target).stem
            if c and c["name"] in {family(path, cfg)[0], Path(path).stem, Path(path).name}:
                c["name"] = family(target, cfg)[0]
            redirects[original] = v["href"]
        seen.add(target)
    for s in m["sections"]:
        for c in cards(s):
            c["versions"][:] = [v for v in c["versions"] if v["href"] not in removed]
        if s.get("item") and not s["item"]["versions"]:
            del s["item"]
        for g in [s] + s.get("groups", []):
            if "items" in g:
                n = len(g["items"])
                g["items"][:] = [c for c in g["items"] if c["versions"]]
                if n != len(g["items"]) and g is not s:
                    g["count"] = "%d 个文件" % len(g["items"])
        for day in s.get("days", []):
            if "snaps" in day:
                day["snaps"][:] = [v for v in day["snaps"] if v["href"] not in removed]
    ids = {c["id"] for s in m["sections"] for c in cards(s)}
    new = set(files) - seen - (set(old) - set(cfg["include"]))
    for path in sorted(new):
        insert(m, path, cfg, ids)
    for c, v in entries(m):
        path = local(v["href"])
        if path not in files:
            continue
        info = files[path]
        if path not in old or old[path]["sig"] != info["sig"]:
            stamp = datetime.fromtimestamp(info["sig"][0] / 1e9)
            if path in old or path in new or path in moved.values():
                v.update(date=stamp.strftime("%m-%d"), size=human(info["sig"][1]),
                         modified=stamp.isoformat(timespec="microseconds"))
        if c and not suffix(v["href"]):
            routes(v, info, cfg["files"].get(path, {}))
    for c, prev in top:
        if c["versions"] and c["versions"][0]["href"] != prev:
            latest = c["versions"][0]
            redirects[prev] = latest["href"]
            # A decision follows the version it belongs to, even when a newer file arrives.
            if c.get("decisionVersion") and c["decisionVersion"] != latest.get("v"):
                c["status"] = latest.get("status", c.get("defaultStatus", "方案探索"))
                c["tone"] = latest.get("tone", c.get("defaultTone", "gray"))
                c["decisionVersion"] = latest.get("v")

    for s in m["sections"]:
        if sum(len(c["versions"]) for c in cards(s)) != totals[s["id"]]:
            recount(s)
            for group in s.get("groups", []):
                if group["id"] == "documents":
                    group["count"] = "%d 个文件" % sum(len(c["versions"]) for c in group["items"])
            if "groups" in s:
                s["groups"][:] = [g for g in s["groups"] if g["id"] != "documents" or g.get("items")]
        if s["type"] == "lead":
            current = s["item"]["versions"][0]["href"] if s.get("item") else ""
            if before[s["id"]] != ([current] if current else []):
                s["side"]["path"] = local(current) or current
    quick = m["meta"].get("quick", [])
    for target in [v for _, v in entries(m)] + quick:
        fallback = target.get("fallback")
        if fallback and local(fallback) in moved:
            target["fallback"] = link(moved[local(fallback)]) + suffix(fallback)
    for q in quick:
        if q["href"] in redirects:
            q["href"] = redirects[q["href"]]
        elif local(q["href"]) in moved:
            q["href"] = link(moved[local(q["href"])]) + suffix(q["href"])
    quick[:] = [q for q in quick if q["href"] not in removed and not (
        local(q["href"]) in old and local(q["href"]) not in files)]
    if state.get("autoQuick") and not quick:
        lead = next((s["item"] for s in m["sections"] if s.get("item")), None)
        if lead:
            quick.append(dict(label="打开主文件", href=lead["versions"][0]["href"]))
            m["meta"]["quick"] = quick
    if args.status:
        candidates = [(c, v) for c, v in entries(m) if c and local(v["href"]) == args.file]
        if len(candidates) != 1:
            raise ValueError("状态目标不存在或不唯一 " + str(args.file))
        c, v = candidates[0]
        record = v
        if args.route:
            record = next((r for r in v.get("routes", []) if r["key"] == args.route), None)
            if not record:
                raise ValueError("找不到子路由 " + args.route)
        if args.scope is not None:
            if args.status not in ("已采纳", "已合并") or not args.scope.strip():
                raise ValueError("局部范围仅适用于采纳或合并，且不能为空")
            record.setdefault("partial", {})[args.scope.strip()] = args.status
        else:
            record["status"] = args.status
            record["tone"] = "green" if args.status in ("已采纳", "已合并") else "gray"
            if record is v and c["versions"][0] is v:
                c.setdefault("defaultStatus", c.get("status", "方案探索"))
                c.setdefault("defaultTone", c.get("tone", "gray"))
                c.update(status=args.status, tone=record["tone"], decisionVersion=v.get("v"))
    return dict(added=sorted(new), moved=moved, removed=sorted(removed))
