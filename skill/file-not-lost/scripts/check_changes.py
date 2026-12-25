"""Cheap negative check. Only skip a pass after a complete, healthy inventory."""
from pathlib import Path
from urllib.parse import urlsplit

from map_health import targets
from map_index import discover, local
from map_update import entries


def signature(path):
    try:
        s = path.stat()
    except FileNotFoundError:
        return None
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def baseline(root, m, files, controls):
    tracked = {local(v["href"]) for _, v in entries(m)} - {None}
    extra = set()
    for item in targets(m):
        url = urlsplit(item["href"])
        if url.hostname in ("localhost", "127.0.0.1", "::1"):
            return None  # Service health changes independently of files.
        for key in ("href", "fallback"):
            path = local(item.get(key, ""))
            if path and path not in tracked:
                extra.add(path)
        if item.get("thumb"):
            extra.add("thumbs/" + item["thumb"] + ".jpg")
    for name, info in files.items():
        for ref in info.get("refs", []):
            path = local(ref)
            if path:
                extra.add(str(Path(name).parent / path))
    if any(root not in (root / p).resolve().parents for p in extra):
        return None
    return dict(tracked=sorted(tracked), controls=[signature(p) for p in controls],
                extra={p: signature(root / p) for p in sorted(extra)})


def unchanged(root, cfg, state, controls):
    cache = state.get("baseline")
    if not cache or cache["controls"] != [signature(p) for p in controls]:
        return False
    if any(signature(root / p) != sig for p, sig in cache["extra"].items()):
        return False
    files, dirs = discover(root, cfg, state, cache["tracked"], [])
    return files == state["files"] and dirs == state["dirs"]
