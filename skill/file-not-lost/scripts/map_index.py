"""File discovery, stable identities and explicit HTML route declarations."""
import fnmatch
import hashlib
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from file_naming import parse_name
from scan_files import SKIP_DIRS, is_snapshot

HTML = {".htm", ".html"}
DOC = {".pdf", ".docx", ".doc", ".md", ".pptx", ".xlsx", ".drawio", ".xmind"}
IGNORE = SKIP_DIRS | {"coverage", "test-results", "playwright-report", "target",
                      "tests", "test", "e2e", "fixtures", "tmp", "temp", "cache",
                      "screenshots", "vendor", "验收截图", "测试截图", "临时", "快照"}
NOISE = re.compile(r"(^|[-_. /])(test|tests|spec\.test|debug|tmp|temp|smoke|fixture|sandbox|preview-test)([-_. /0-9]|$)|调试|临时|自动化验收|测试截图|改动前|修改前|历史快照|文件地图|产出索引", re.I)
VER = re.compile(r"(?:^|[-_. ]|(?<=[^\x00-\x7f]))v(\d+(?:\.\d+)*)$", re.I)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local(href):
    u = urlsplit(href)
    if u.scheme or u.netloc or not u.path or u.path.startswith("/"):
        return None
    return os.path.normpath(unquote(u.path)).replace(os.sep, "/")


def link(path):
    return "./" + quote(path, safe="/-_.~")


def inside(root, path):
    p = root / path
    if os.path.isabs(path) or root not in p.resolve().parents:
        raise ValueError("路径必须位于项目内 " + str(path))
    return p


def family(path, cfg=None):
    parsed = parse_name(path, cfg) if cfg else None
    if parsed:
        return parsed[:2]
    stem = re.sub(r"[-_ ]?20\d{6}(?:-\d{4})?$", "", Path(path).stem)
    match = VER.search(stem)
    base = stem[:match.start()] if match else stem
    base = re.sub(r"[-_ ]?20\d{6}$", "", base).rstrip("-_ ")
    return base or stem, ("v" + match[1] if match else "")


def classify(path, pm, cfg=None):
    parsed = parse_name(path, cfg) if cfg else None
    s = parsed[2].lower() if parsed else path.lower()
    if pm:
        if re.search(r"prd|需求|范围", s):
            return "s1"
        return "s3" if re.search(r"方案|对比|比较", s) else ("s2" if re.search(r"流程|原型|状态", s) else "s4")
    if re.search(r"规范|参考|指南|design.system|guideline|style.guide", s):
        return "s4"
    if re.search(r"原型|prototype|wireframe|交互演示", s):
        return "s3"
    if re.search(r"prd|需求文档|设计说明|流程图|清单|文档", s):
        return "s5"
    if re.search(r"方案|探索|对比|优化|concept|variant", s):
        return "s2"
    if re.search(r"主稿|设计稿|正式稿|高保真|main.design|^main\.html", s):
        return "s1"
    if re.search(r"需求|说明|流程", s):
        return "s5"
    return "s2" if Path(path).suffix.lower() in HTML else "s5"


def eligible(path, cfg):
    p = Path(path)
    if any(fnmatch.fnmatchcase(path, rule) for rule in cfg["exclude"]):
        return False
    if path in cfg["include"]:
        return True
    if NOISE.search(path) or is_snapshot(path) or p.name.lower() in {
        "agents.md", "agents.override.md", "readme.md", "claude.md", "changelog.md",
        "contributing.md", "skill.md", "merge-report.md", "license.md"
    }:
        return False
    return (p.suffix.lower() in HTML | DOC or
            (p.suffix.lower() in {".svg", ".png", ".jpg", ".webp", ".txt", ".csv"}
             and re.search(r"流程|架构|规范|清单|说明|需求|参考|prd|flowchart", path, re.I)))


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.routes = {}
        self.refs = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        if tag in {"img", "source", "video", "iframe", "link", "image", "script"}:
            ref = a.get("src") or a.get("href")
            if ref and not ref.startswith("data:"):
                self.refs.add(ref)
        route = a.get("data-map-route") or a.get("data-route")
        href = a.get("href", "")
        if not route and tag == "a" and re.fullmatch(
                r"#[A-Z]\d*|#(?:方案|plan|variant|scheme|option)[-_/]?\w+|\?(?:plan|scheme|variant|option|header|body|tab)=.+", href, re.I):
            route = href
        if route and route.startswith(("#", "?")) and len(route) > 1:
            self.routes[route] = a.get("data-map-label") or a.get("aria-label") or unquote(route[1:])
        if re.fullmatch(r"[A-Z]|(?:方案|plan|variant|scheme)[-_]?[A-Za-z0-9]+", a.get("id", "")):
            key = "#" + a["id"]
            self.routes.setdefault(key, a["id"])


def file_info(root, path, old):
    p = root / path
    st = p.stat()
    sig = [st.st_mtime_ns, st.st_size, st.st_dev, st.st_ino, st.st_ctime_ns]
    if old and old["sig"] == sig:
        return old
    data = p.read_bytes()
    info = dict(sig=sig, sha=digest(data), birth=getattr(st, "st_birthtime", None))
    if p.suffix.lower() in HTML:
        source = data.decode("utf-8", errors="replace")
        if re.search(r"^var MAP = \{", source, re.M) and "MAPSHELL" in source:
            info["map"] = True
            return info
        doc = Markup()
        doc.feed(source)
        # Inline script changes may alter the rendered UI. Compare pixels before replacing a JPEG.
        info.update(routes=doc.routes, ids=sorted(doc.ids), refs=sorted(doc.refs))
    return info


def discover(root, cfg, state, tracked, changed):
    """Cache directory membership separately from file signatures. Never infer deletes from partial scans."""
    old = state.get("files", {})
    dirs = {}
    found = {}
    reserved = {cfg["map"], cfg["page"], "AGENTS.md", "AGENTS.override.md"}
    def visit(rel):
        folder = root / rel
        stamp = folder.stat().st_mtime_ns if rel else None
        cached = state.get("dirs", {}).get(rel)
        if rel and cached and cached["mtime"] == stamp:
            children, names = cached["children"], cached["names"]
        else:
            children, names = [], []
            for p in sorted(folder.iterdir()):
                if p.name.startswith((".", "~")) or p.is_symlink():
                    continue
                if p.is_dir():
                    if p.name.lower() not in IGNORE and not is_snapshot(p.name):
                        children.append(p.name)
                elif p.suffix.lower() in HTML | DOC | {".svg", ".png", ".jpg", ".webp", ".txt", ".csv"}:
                    names.append(p.name)
        if rel:
            dirs[rel] = dict(mtime=stamp, children=children, names=names)
        for name in names:
            path = (Path(rel) / name).as_posix()
            if eligible(path, cfg):
                paths.add(path)
        for name in children:
            child = (Path(rel) / name).as_posix()
            if not any(fnmatch.fnmatchcase(child + "/", rule) for rule in cfg["exclude"]):
                visit(child)

    paths = set(tracked) | set(cfg["include"])
    if changed and old:
        paths.update(old)
        paths.update(p for p in changed if eligible(p, cfg))
        dirs = state.get("dirs", {})
    else:
        visit("")
    for path in sorted(paths - reserved):
        if path.startswith(".file-map/") or path.startswith("thumbs/"):
            continue
        p = inside(root, path)
        if p.is_file() and not p.is_symlink():
            info = file_info(root, path, old.get(path))
            if not info.get("map") or path in tracked:
                found[path] = info
    return found, dirs


def moves(old, new):
    """Match unique content first. A same-inode match also handles edited renames."""
    lost, added = set(old) - set(new), set(new) - set(old)
    result = {}
    for key in (lambda f: f["sha"], lambda f: (tuple(f["sig"][2:4]), f.get("birth"))):
        left, right = {}, {}
        for p in lost:
            left.setdefault(key(old[p]), []).append(p)
        for p in added:
            right.setdefault(key(new[p]), []).append(p)
        for k in left.keys() & right.keys():
            if len(left[k]) == len(right[k]) == 1:
                a, b = left[k][0], right[k][0]
                result[a] = b
                lost.remove(a)
                added.remove(b)
    return result
