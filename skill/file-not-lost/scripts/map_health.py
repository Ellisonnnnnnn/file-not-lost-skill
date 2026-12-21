"""Shared link checks and incremental local screenshot queue."""
import base64
import http.client
import json
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

from map_index import HTML, digest, inside, local
from map_update import entries, suffix


def targets(m):
    for c, v in entries(m):
        yield v
        yield from v.get("routes", [])
    yield from m["meta"].get("quick", [])


def check_links(root, m, update=False):
    errors, warnings = [], []
    seen = set()
    services = {}
    for c, v in entries(m):
        if not c:
            continue
        for item in [v] + v.get("routes", []):
            url = item["href"]
            key = (local(url) or url, unquote(suffix(url)), item.get("key", "") if item.get("steps") else "")
            if key in seen:
                errors.append("重复入口 " + url)
            seen.add(key)
    for item in targets(m):
        href = item["href"]
        u = urlsplit(href)
        if u.scheme in ("http", "https"):
            if u.hostname in ("localhost", "127.0.0.1", "::1"):
                if href not in services:
                    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
                    conn = cls(u.hostname, u.port, timeout=1.5)
                    try:
                        conn.request("GET", (u.path or "/") + ("?" + u.query if u.query else ""))
                        services[href] = 200 <= conn.getresponse().status < 400
                    except (OSError, http.client.HTTPException, UnicodeError):
                        services[href] = False
                    finally:
                        conn.close()
                if update:
                    item["online"] = services[href]
                if not services[href]:
                    (warnings if item.get("fallback") else errors).append("本地服务不可用 " + href)
        elif not local(href) or not (root / local(href)).is_file():
            errors.append("文件不存在或链接无效 " + href)
        if item.get("fallback") and not (local(item["fallback"]) and (root / local(item["fallback"])).is_file()):
            errors.append("离线文件不存在 " + item["fallback"])
        if item.get("thumb") and not (root / "thumbs" / (item["thumb"] + ".jpg")).is_file():
            errors.append("缩略图缺失 " + item["thumb"])
    return errors, warnings


def preview(root, m, files, cfg, state, write):
    cache = state.get("previews", {})
    fresh, jobs, records, warnings = {}, [], [], []
    for c, v in entries(m):
        path = local(v["href"])
        if not c or path not in files or Path(path).suffix.lower() not in HTML:
            continue
        opt = cfg["files"].get(path, {})
        info = files[path]
        deps = {}
        for ref in info.get("refs", []):
            rel = local(ref)
            if rel:
                asset = (root / path).parent / rel
                if root in asset.resolve().parents and asset.is_file():
                    deps[ref] = asset.stat().st_mtime_ns
        for item in [v] + v.get("routes", []):
            key = item.get("key", "")
            recipe = item if key else opt
            url = (root / path).as_uri() + suffix(item["href"])
            job = dict(url=url, key=key or suffix(item["href"]), steps=recipe.get("steps", []),
                       ready=recipe.get("ready", ""))
            if not isinstance(job["steps"], list) or not all(isinstance(x, str) for x in job["steps"]):
                raise ValueError("steps 必须是选择器数组")
            if not cfg["previews"] or opt.get("preview") is False:
                if job["key"] and not (job["key"].startswith("#") and
                                        unquote(job["key"][1:]) in info.get("ids", [])):
                    warnings.append("未实测动态路由 " + item["href"])
                continue
            uid = digest(json.dumps([c["id"], v.get("v"), key]).encode())[:24]
            token = digest(json.dumps([path, info["sha"], deps, key, job["steps"], job["ready"]],
                                      sort_keys=True).encode())
            thumb = item.get("thumb")
            if thumb and not job["key"] and not thumb.startswith("fm-") and uid not in cache:
                if (root / "thumbs" / (thumb + ".jpg")).is_file() and path not in state.get("files", {}):
                    fresh[uid] = token
                    continue
            if thumb and cache.get(uid) == token and (root / "thumbs" / (thumb + ".jpg")).is_file():
                fresh[uid] = token
                continue
            jobs.append(job)
            records.append((uid, token, item))
    if jobs:
        try:
            proc = subprocess.run(["node", str(Path(__file__).with_name("map_preview.cjs"))],
                                  input=json.dumps(dict(root=str(root), jobs=jobs)), text=True,
                                  capture_output=True, timeout=20 + 32 * len(jobs))
            if proc.returncode:
                raise RuntimeError(next((s for s in proc.stderr.splitlines() if "Error" in s or "launch" in s),
                                        proc.stderr[:250] or "浏览器启动失败"))
            results = json.loads(proc.stdout)
            if len(results) != len(jobs):
                raise ValueError("截图数量异常")
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as e:
            results = [{"error": str(e)}] * len(jobs)
        for (uid, token, item), result in zip(records, results):
            if "error" in result:
                warnings.append("预览未完成 %s %s" % (item["href"], result["error"]))
                if item.get("thumb", "").startswith("fm-"):
                    item.pop("thumb", None)
                continue
            data = base64.b64decode(result["data"])
            name = "fm-" + uid
            write(inside(root, "thumbs/" + name + ".jpg"), data)
            item["thumb"] = name
            fresh[uid] = token
    state["previews"] = fresh
    return warnings
