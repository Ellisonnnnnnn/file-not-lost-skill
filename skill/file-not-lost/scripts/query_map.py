"""Return a bounded slice of local map metadata without loading the HTML."""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from map_index import inside, local
from map_update import entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("term", help="文件名、相对路径或卡片 ID")
    parser.add_argument("--root", default=".")
    parser.add_argument("--route")
    parser.add_argument("--limit", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    root = next((p for p in (root, *root.parents) if (p / ".file-map/config.json").is_file()), root)
    cfg = json.loads(inside(root, ".file-map/config.json").read_text(encoding="utf-8"))
    m = json.loads(inside(root, cfg["map"]).read_text(encoding="utf-8"))
    exact, matches = [], []
    for card, v in entries(m):
        c = card or {}
        path = local(v["href"]) or v["href"]
        keys = (path, c.get("id", ""), c.get("name", ""), v.get("title", ""))
        if not any(args.term.casefold() in key.casefold() for key in keys):
            continue
        routes = v.get("routes", [])
        record = v
        if args.route:
            record = next((r for r in routes if r["key"] == args.route), None)
            if not record:
                continue
        row = dict(id=c.get("id"), path=path, version=v.get("v"), status=record.get("status"))
        if args.route:
            row["route"] = args.route
        else:
            if card and v is c["versions"][0]:
                row["status"] = v.get("status") or c.get("status")
            row.update(routes=[r["key"][:60] for r in routes[:5]], routeCount=len(routes))
        if record.get("partial"):
            row["partial"] = dict(list(record["partial"].items())[:5])
        target = exact if args.term in keys else matches
        target.append(row)
    rows = exact or matches
    offset = max(0, args.offset)
    print(json.dumps(dict(total=len(rows), items=rows[offset:offset+args.limit]), ensure_ascii=False))

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc)[:180])
