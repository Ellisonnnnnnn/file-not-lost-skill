#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a lightweight, local HTML gallery for an ordered screenshot set.

Usage:
    python3 build_gallery.py <output.html> <image> [<image> ...] [--title TITLE]

Image paths are stored relative to the output HTML, so keep the gallery and its
source images together when moving the project directory.
"""
import argparse
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote


IMAGE_EXTS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}


def die(message):
    print("✗ " + message, file=sys.stderr)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description="把有序截图生成可翻页预览 HTML")
    ap.add_argument("output", help="输出 HTML 路径")
    ap.add_argument("images", nargs="+", help="截图路径，按用户提供的顺序展示")
    ap.add_argument("--title", default="原型截图预览", help="页面标题")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的输出文件")
    args = ap.parse_args()

    output = Path(args.output).expanduser().resolve()
    if output.suffix.lower() not in {".html", ".htm"}:
        die("输出文件必须使用 .html 或 .htm 扩展名")
    if output.exists() and not args.force:
        die("输出文件已存在：%s（确认覆盖时加 --force）" % output)
    entries = []
    for raw in args.images:
        image = Path(raw).expanduser().resolve()
        if not image.is_file():
            die("图片不存在：%s" % raw)
        if image.suffix.lower() not in IMAGE_EXTS:
            die("不支持的图片格式：%s" % raw)
        rel = os.path.relpath(str(image), str(output.parent)).replace(os.sep, "/")
        entries.append({"src": quote(rel, safe="/"), "title": image.stem})

    if not entries:
        die("至少需要一张图片")

    data = json.dumps(entries, ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(args.title, quote=True)
    page = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root{color-scheme:light;--ink:#242a33;--muted:#6e7b8b;--line:#dfe5ed;--blue:#0878e8;--page:#f5f7fa}
  *{box-sizing:border-box}
  body{margin:0;background:var(--page);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
  .shell{min-height:100vh;display:grid;grid-template-rows:auto 1fr auto;gap:18px;padding:22px clamp(16px,4vw,48px) 18px}
  header{display:flex;align-items:center;justify-content:space-between;gap:16px}
  h1{margin:0;font-size:18px;font-weight:600}
  .count,.caption{color:var(--muted)}
  .viewer{min-height:0;display:grid;grid-template-columns:48px minmax(0,1fr) 48px;align-items:center;gap:16px}
  figure{min-height:0;height:100%;margin:0;display:grid;grid-template-rows:minmax(0,1fr) auto;gap:10px;justify-items:center}
  img{display:block;max-width:100%;max-height:calc(100vh - 150px);width:auto;height:auto;object-fit:contain;border-radius:10px;background:#fff;box-shadow:0 4px 22px rgba(28,43,61,.12)}
  figcaption{max-width:100%;overflow-wrap:anywhere;text-align:center;color:var(--muted)}
  button{display:grid;place-items:center;width:44px;height:44px;border:1px solid var(--line);border-radius:50%;background:#fff;color:var(--ink);font-size:24px;line-height:1;cursor:pointer;box-shadow:0 2px 8px rgba(28,43,61,.06)}
  button:hover:not(:disabled){border-color:var(--blue);color:var(--blue)}
  button:disabled{opacity:.35;cursor:default}
  footer{display:flex;align-items:center;justify-content:center;gap:14px}
  .meter{width:min(260px,35vw);height:4px;overflow:hidden;border-radius:4px;background:var(--line)}
  .meter span{display:block;height:100%;width:0;background:var(--blue);transition:width .18s ease}
  @media(max-width:640px){.shell{gap:12px;padding:16px 12px}.viewer{grid-template-columns:36px minmax(0,1fr) 36px;gap:6px}button{width:34px;height:34px;font-size:20px}img{max-height:calc(100vh - 130px)}}
  @media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
</style>
</head>
<body>
<main class="shell">
  <header><h1>__TITLE__</h1><span class="count" id="count"></span></header>
  <section class="viewer" aria-label="截图预览">
    <button id="prev" type="button" aria-label="上一张">‹</button>
    <figure><img id="shot" alt=""><figcaption id="caption"></figcaption></figure>
    <button id="next" type="button" aria-label="下一张">›</button>
  </section>
  <footer><span class="count" id="position"></span><div class="meter" aria-hidden="true"><span id="progress"></span></div><span class="caption">方向键或 PageUp / PageDown 翻页</span></footer>
</main>
<script>
const shots = __IMAGES__;
let index = 0;
const image = document.getElementById('shot');
const caption = document.getElementById('caption');
const position = document.getElementById('position');
const count = document.getElementById('count');
const prev = document.getElementById('prev');
const next = document.getElementById('next');
const progress = document.getElementById('progress');
count.textContent = shots.length + ' 张截图';
function show(i) {
  index = Math.max(0, Math.min(shots.length - 1, i));
  image.src = shots[index].src;
  image.alt = shots[index].title;
  caption.textContent = shots[index].title;
  position.textContent = (index + 1) + ' / ' + shots.length;
  progress.style.width = ((index + 1) / shots.length * 100) + '%';
  prev.disabled = index === 0;
  next.disabled = index === shots.length - 1;
}
prev.addEventListener('click', () => show(index - 1));
next.addEventListener('click', () => show(index + 1));
document.addEventListener('keydown', event => {
  if (['ArrowLeft', 'ArrowUp', 'PageUp'].includes(event.key)) { event.preventDefault(); show(index - 1); }
  if (['ArrowRight', 'ArrowDown', 'PageDown'].includes(event.key)) { event.preventDefault(); show(index + 1); }
});
show(0);
</script>
</body>
</html>
'''
    page = re.sub(r"__TITLE__|__IMAGES__",
                  lambda match: title if match.group(0) == "__TITLE__" else data,
                  page)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print("✓ %s（%d 张截图）" % (output, len(entries)))


if __name__ == "__main__":
    main()
