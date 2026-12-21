#!/usr/bin/env python3
"""Initialize a portable file map or sync it before delivery. Python 3.9+."""
import argparse
import json
import os
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.dont_write_bytecode = True
import build_map
from map_health import check_links, preview
from map_index import discover, inside, local
from map_update import STATES, empty_map, entries, reconcile

SOURCE = Path(__file__).resolve().parents[1]
RUNTIME = ("scripts/sync_map.py", "scripts/map_index.py", "scripts/map_update.py",
           "scripts/map_health.py", "scripts/map_preview.cjs", "scripts/build_map.py",
           "scripts/scan_files.py", "scripts/check_page.py", "assets/index-template.html",
           "references/sync.md")
RULE = """<!-- file-not-lost:start -->
## 文件地图（本项目已启用）

每轮交付前，完成项目要求的预览与验收后，从项目根目录运行
「python3 .file-map/scripts/sync_map.py sync .」，无需等用户提醒。
新增、修改、删除、改名、移动、图集或子路由调整都要同步。查看 .file-map/config.json
和 .file-map/references/sync.md 处理例外。按用户明确的采纳、合并或归档决策传
--file、--status，可加 --route 和 --scope 表示单个方案或局部范围。
仅推荐不算采纳。核对新增项分类和说明，保留已有排序、ID、备注与样式。
退出码 0 且有变更时简述「已同步至文件地图」，无变化不用提。遇到失败或预览未完成，
说明原因和未完成项，处理后再交付。不要为同步删除项目原件。
<!-- file-not-lost:end -->"""


def write(path, data):
    if isinstance(data, str):
        data = data.encode()
    if path.is_symlink():
        raise ValueError("拒绝写入符号链接 " + str(path))
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        if path.exists():
            tmp.chmod(path.stat().st_mode & 0o777)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def load(path, fallback=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback


def dump(path, data):
    if path.exists() and load(path) == data:
        return False
    return write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def setup(root, folder, cfg):
    for rel in RUNTIME:
        write(inside(root, ".file-map/" + rel), (SOURCE / rel).read_bytes())
    for filename in ("AGENTS.md", "AGENTS.override.md"):
        p = root / filename
        if filename != "AGENTS.md" and not p.exists():
            continue
        text = p.read_bytes().decode() if p.exists() else ""
        start, end = "<!-- file-not-lost:start -->", "<!-- file-not-lost:end -->"
        if start in text or end in text:
            if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
                raise ValueError("请修复文件地图规则标记 " + filename)
            text = text[:text.index(start)] + RULE + text[text.index(end) + len(end):]
        else:
            text += ("\n\n" if text else "") + RULE + "\n"
        write(p, text)
    dump(folder / "config.json", cfg)


@contextmanager
def lock(folder):
    # OS locks release automatically even when a watcher or an agent is interrupted.
    folder.mkdir(exist_ok=True)
    with (folder / "sync.lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def map_block(html):
    marker = re.search(r"^var MAP = ", html, re.M)
    if not marker:
        raise ValueError("已有 HTML 没有可维护的 MAP 数据块，已保留原页。请指定独立的 --page 或迁移数据")
    start = marker.end()
    data, end = json.JSONDecoder().raw_decode(html, start)
    build_map.check_map(data)
    return data, start, end


def render(m, html, block, tpl):
    if not html:
        title = m["meta"].get("title") or "%s（%s）· 文件地图" % (m["meta"]["product"], m["meta"]["project"])
        return build_map.strip_injected(build_map.inject(tpl, m, title))
    prior, a, b = block
    if prior != m:
        html = html[:a] + json.dumps(m, ensure_ascii=False, indent=2).replace("</", "<\\/") + html[b:]
    # Keep locally customized shells. Backport the additive route renderer only when needed.
    if "<!-- MAP-DETAILS -->" not in html and any(
            v.get("routes") or v.get("partial") or "online" in v or v.get("status")
            for c, v in entries(m) if c):
        details = tpl.split("<!-- MAP-DETAILS -->")[1]
        html = html.replace("</body>", "<!-- MAP-DETAILS -->" + details + "<!-- MAP-DETAILS -->\n</body>", 1)
    return html


def run(root, args):
    folder = inside(root, ".file-map")
    config = folder / "config.json"
    if args.command != "init" and not config.is_file():
        raise ValueError("项目尚未初始化 " + str(root))
    with lock(folder):
        cfg = load(config)
        if not cfg:
            pages = [p for p in root.glob("*.html") if "文件地图" in p.name or "产出索引" in p.name]
            if not args.page and len(pages) > 1:
                raise ValueError("存在多张索引，请用 --page 指定主页面")
            cfg = dict(version=1, map=args.map or "map.json",
                       page=args.page or (pages[0].name if pages else "文件地图.html"),
                       include=[], exclude=[], files={}, previews=not args.no_previews)
        if cfg["version"] != 1:
            raise ValueError("未知配置版本")
        for key, exts in (("map", (".json",)), ("page", (".html", ".htm"))):
            name = cfg[key]
            if Path(name).name != name or not name.lower().endswith(exts):
                raise ValueError("地图和数据需位于项目根目录 " + name)
        page, data = inside(root, cfg["page"]), inside(root, cfg["map"])
        html = page.read_bytes().decode("utf-8") if page.exists() else None
        block = map_block(html) if html is not None else None
        m = load(data)
        if m is None and not block and config.exists():
            raise ValueError("地图数据和页面均缺失，请恢复原项目")
        brand_new = m is None and not block
        if m is None:
            m = block[0] if block else empty_map(args.name or root.name, args.role)
            if block:
                from copy import deepcopy
                m = deepcopy(m)
        build_map.check_map(m)
        if block and not config.exists() and block[0] != m:
            raise ValueError("现有 HTML 和 JSON 数据不一致，请先核对要保留的版本")
        tpl = (SOURCE / "assets/index-template.html").read_text(encoding="utf-8")
        build_map.verify_shell(tpl)
        state_path = folder / "state.json"
        state = load(state_path, {"autoQuick": brand_new})
        tracked = {local(v["href"]) for c, v in entries(m)} - {None}
        tracked.update(dest for src, dest in args.move)
        files, dirs = discover(root, cfg, state, tracked, args.changed)
        changes = reconcile(m, cfg, state, files, args)
        build_map.check_map(m)
        warnings = preview(root, m, files, cfg, state, write)
        errors, notes = check_links(root, m, update=True)
        if args.command == "init":
            setup(root, folder, cfg)
        else:
            dump(config, cfg)
        rendered = render(m, html, block, tpl)
        updated = dump(data, m)
        updated |= write(page, rendered)
        state.update(files=files, dirs=dirs)
        dump(state_path, state)
        if updated or args.command != "watch":
            print(("已更新 " if updated else "无索引变化 ") + str(page))
            if any(changes.values()):
                print(json.dumps(changes, ensure_ascii=False))
        for note in notes + warnings + errors:
            print(note, file=sys.stderr)
        return 1 if errors else (2 if warnings else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "sync", "watch"])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--name")
    parser.add_argument("--role", choices=["designer", "pm"], default="designer")
    parser.add_argument("--page")
    parser.add_argument("--map")
    parser.add_argument("--no-previews", action="store_true", help="首次初始化时关闭自动截图")
    parser.add_argument("--changed", action="append", default=[], help="完整变更集中的新文件路径（可重复）")
    parser.add_argument("--move", nargs=2, action="append", default=[], metavar=("OLD", "NEW"))
    parser.add_argument("--file")
    parser.add_argument("--status", choices=STATES)
    parser.add_argument("--route")
    parser.add_argument("--scope")
    args = parser.parse_args()
    if bool(args.status) != bool(args.file) or ((args.scope or args.route) and not args.status):
        parser.error("状态更新需要 --file 与 --status")
    if args.command != "init" and (args.no_previews or args.page or args.map or args.name):
        parser.error("项目设置请通过 init 或 .file-map/config.json 修改")
    if args.command == "watch" and (args.changed or args.move or args.status):
        parser.error("watch 只接受项目目录")
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error("项目目录不存在")
    if args.command != "init":
        root = next((p for p in (root, *root.parents) if (p / ".file-map/config.json").is_file()), root)
    while True:
        try:
            code = run(root, args)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            print("未能完成同步 " + str(exc), file=sys.stderr)
            code = 1
        if args.command != "watch":
            return code
        time.sleep(5)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
