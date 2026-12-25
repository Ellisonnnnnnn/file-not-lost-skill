#!/usr/bin/env python3
"""Suggest a project-relative deliverable path. Never create or rename files."""
import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True

DEFAULTS = dict(enabled=True, pattern="{project}-{name}-{type}-{date}-{version}",
                separator="-", dateFormat="YYYYMMDD", versionFormat="v1.0",
                autoIncrement="onArchive", renameExisting=False, preserveExternalFiles=True)
FORMATS = {"YYYYMMDD": "%Y%m%d", "YYYY-MM-DD": "%Y-%m-%d",
           "YYYY_MM_DD": "%Y_%m_%d", "YYYY.MM.DD": "%Y.%m.%d"}
VERSION = r"v?(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){0,2}"
EXTENSIONS = {"产品需求":"md", "PRD":"md", "设计说明":"md", "设计规范":"pdf",
              "业务说明":"md", "界面清单":"xlsx"}


def clean(text):
    text = unicodedata.normalize("NFC", text.strip())
    if not text or text in (".", "..") or re.search(r'[\\/:*?"<>|\x00-\x1f]', text):
        raise ValueError("名称含路径或无效字符")
    return text


def rank(version):
    if not re.fullmatch(VERSION, version, re.I):
        raise ValueError("版本应为 v1、v1.0 或 v1.0.1 等格式")
    parts = list(map(int, version.lower().lstrip("v").split(".")))
    return tuple(parts + [0] * (3-len(parts)))


def bump(previous, level):
    a,b,c = rank(previous)
    return {"major": f"v{a+1}.0", "minor": f"v{a}.{b+1}",
            "patch": f"v{a}.{b}.{c+1}"}[level]


def layout(opts):
    sep = opts["separator"]
    fields = re.findall(r"\{(\w+)\}", opts["pattern"])
    tokens = ["{"+k+"}" for k in fields]
    if (sep not in ("-", "_", ".", " ") or sorted(fields) != sorted(
            ["project", "name", "type", "date", "version"]) or
            opts["pattern"] not in ("-".join(tokens), sep.join(tokens))):
        raise ValueError("pattern 需用分隔符连接 project/name/type/date/version 各一次")
    fmt = FORMATS.get(opts["dateFormat"])
    if not fmt:
        raise ValueError("不支持的日期格式")
    return fields, sep, fmt


def parse_name(path, cfg):
    """Recognize only this project's convention. Preserve legacy names otherwise."""
    opts = {**DEFAULTS, **cfg.get("naming", {})}
    if not opts.get("project") or not opts.get("enabled"):
        return None
    fields, sep, fmt = layout(opts)
    parts = {"project":re.escape(unicodedata.normalize("NFC", opts["project"].strip())), "name":".+?",
             "type":"[^"+re.escape(sep)+"]+", "version":VERSION,
             "date":re.escape(fmt).replace("%Y",r"\d{4}").replace("%m",r"\d{2}").replace("%d",r"\d{2}")}
    stem = unicodedata.normalize("NFC", Path(path).stem)
    for include_name in (True, False):
        pattern = re.escape(sep).join("(?P<"+k+">"+parts[k]+")" for k in fields
                                      if k != "name" or include_name)
        match = re.fullmatch(pattern, stem, re.I)
        if match:
            data = match.groupdict()
            try:
                datetime.strptime(data["date"], fmt)
            except ValueError:
                return None
            base = sep.join(data[k] for k in ("project","name","type") if data.get(k))
            return base, data["version"].lower(), data["type"]
    return None


def candidates(root):
    from map_index import IGNORE, is_snapshot
    def fail(err):
        raise err
    for parent, dirs, files in os.walk(root, onerror=fail):
        dirs[:] = [d for d in dirs if not d.startswith((".", "~")) and
                   d.lower() not in IGNORE and not is_snapshot(d)]
        for name in files:
            yield (Path(parent) / name).relative_to(root)


def suggest(root, cfg, args, now):
    from map_index import DOC, HTML, IGNORE, eligible, family, inside, is_snapshot
    opts = {**DEFAULTS, **cfg.get("naming", {})}
    if not opts["enabled"]:
        raise ValueError("项目已关闭统一命名，请沿用项目约定")
    if opts["autoIncrement"] not in ("onArchive", "manual"):
        raise ValueError("autoIncrement 仅支持 onArchive 或 manual")
    fields, sep, fmt = layout(opts)
    project = clean(opts["project"])
    kind = clean(args.type)
    if sep in kind:
        raise ValueError("类型不能包含分隔符，请将具体内容放入 --name")
    name = clean(args.name) if args.name else ""
    if name in (project, kind):
        name = ""
    if args.variant:
        variant = clean(args.variant)
        if re.fullmatch("[a-zA-Z]", variant):
            variant = variant.upper()
        kind = "方案" + variant.removeprefix("方案")
        if sep in kind or kind == "方案":
            raise ValueError("方案编号无效")
    ext = "." + (args.ext or EXTENSIONS.get(kind, "html")).lstrip(".").lower()
    if ext not in DOC | HTML | {".svg", ".png", ".jpg", ".webp", ".txt", ".csv"}:
        raise ValueError("仅为交付文件命名，不处理源码或固定入口")
    directory = Path(args.directory or ".")
    if directory.is_absolute() or any(d.startswith((".", "~")) or d.lower() in IGNORE or
                                     is_snapshot(d) or "\\" in d for d in directory.parts):
        raise ValueError("请指定项目内的交付目录")
    if directory.parts:
        inside(root, str(directory))
    base = sep.join(x for x in (project, name, kind) if x)
    history = {}
    legacy = {}
    for rel in candidates(root):
        if rel.suffix.lower() != ext or rel.as_posix() == cfg["page"]:
            continue
        parsed = parse_name(rel, cfg)
        if parsed and parsed[0].casefold() == base.casefold():
            history.setdefault(rank(parsed[1]), []).append(rel)
        elif not parsed:
            old_base, old_version = family(rel)
            if old_base.casefold() == base.casefold() and re.fullmatch(VERSION, old_version):
                legacy[rank(old_version)] = rel
    if legacy and not args.version and (not history or max(legacy) >= max(history)):
        raise ValueError("检测到旧命名 " + str(legacy[max(legacy)]) + "，请核对原稿，新版本用 --version")
    current = history.get(max(history), []) if history else []
    if args.current:
        if len(current) != 1:
            raise ValueError("没有唯一当前文件，请核对项目")
        if (root / current[0]).is_symlink():
            raise ValueError("当前版本是符号链接，请核对原件")
        return current[0]
    if current and not args.directory:
        if len(current) > 1:
            raise ValueError("最新版本有多个路径，请指定 --dir")
        directory = current[0].parent
    version = args.version or opts["versionFormat"]
    if args.archive:
        if opts["autoIncrement"] == "manual":
            raise ValueError("项目要求用 --version 指定版本")
        if not current:
            raise ValueError("没有历史版本，首次创建请省略 --archive")
        version = bump(parse_name(current[0], cfg)[1], args.archive)
    elif current and not args.version and not args.snapshot:
        raise ValueError("已有 " + str(current[0]) + "，编辑用 --current，存档用 --archive patch|minor|major")
    elif args.snapshot and current:
        version = parse_name(current[0], cfg)[1]
    if rank(version) in legacy:
        raise ValueError("旧文件已使用该版本 " + str(legacy[rank(version)]))
    if rank(version) in history and not args.snapshot:
        raise ValueError("版本已存在 " + str(history[rank(version)][0]))
    version = "v" + version.lower().lstrip("v")
    parts = dict(project=project, name=name, type=kind, version=version, date=now.strftime(fmt))
    stem = sep.join(parts[k] for k in fields if parts[k])
    if args.snapshot:
        directory = directory / "迭代快照"
        stem += sep + now.strftime("%H%M%S")
    rel = directory / (stem + ext)
    target = inside(root, str(rel))
    if len(target.name.encode()) > 255 or target.name.startswith((".", "~")):
        raise ValueError("文件名过长或不可见，请缩短名称或调整项目名")
    if (target.exists() or target.is_symlink() or rel.as_posix() in (cfg["map"],cfg["page"])):
        raise ValueError("路径已占用 " + str(rel))
    if not args.snapshot and not eligible(rel.as_posix(), cfg):
        raise ValueError("路径命中收录排除规则，请检查类型、名称或 include")
    return rel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--type", required=True)
    parser.add_argument("--name")
    parser.add_argument("--variant", help="独立设计方向，例如 B，类型将变为方案B")
    parser.add_argument("--dir", dest="directory")
    parser.add_argument("--ext")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--version")
    modes.add_argument("--archive", choices=["patch", "minor", "major"])
    modes.add_argument("--current", action="store_true")
    modes.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    root = next((p for p in (root,*root.parents) if (p/".file-map/config.json").is_file()), None)
    if not root:
        parser.error("请先初始化文件地图")
    cfg = json.loads((root/".file-map/config.json").read_text(encoding="utf-8"))
    if not cfg.get("naming", {}).get("project"):
        parser.error("请用新版 Skill 重新 init 升级命名配置")
    print(suggest(root, cfg, args, datetime.now()).as_posix())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc)[:240])
