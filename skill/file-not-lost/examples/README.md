# examples

## golden-map.json

真实项目（智能数据预测 · 设计师视角）的完整数据块，可当作写 `map.json` 时的参照。仓库只保留索引关系与文件元信息，不包含这些业务文件或缩略图。

- 六区顺序：01 设计主稿（lead）· 02 模块方案优化（grid）· 03 产品原型（grid）· 04 设计规范参考（grid）· 05 其他文件（subgroups）· 06 版本迭代轨迹（timeline）
- 03 收需求方提供的原型；原型 HTML 直接链接，截图流程可先生成上下页翻阅的 HTML 图集
- 04 设计规范参考、05 其他文件、06 版本迭代轨迹默认收起
- 14 张卡 · 17 个文件版本 · 38 份快照
- 覆盖边界情况：单版本卡、多版本卡、外链和本地链接、无缩略图时用扩展名占位

**本地文件的 `href` / `thumb` 是相对原项目目录的**，业务文件未打包，拿去别处直接构建会链接全红；在线参考保留 URL。当格式参考看，不要当可运行样例。

截图型原型可以先生成翻页图集，再把图集作为原型卡的一个版本：

```bash
python3 <skill>/scripts/build_gallery.py ./原型/数据核对流程-v2.html \
  ./原型/截图/入口.png ./原型/截图/选字段.png ./原型/截图/确认结果.png \
  --title "数据核对流程 · V2"
```

图片按命令行参数的顺序显示；图集使用相对路径，归档时保留 HTML 与图片的目录关系。

想验证构建链路，用一个临时目录造两个小文件即可：

```bash
mkdir -p /tmp/fl-demo && cd /tmp/fl-demo
echo '<h1>v1</h1>' > demo-v1-20261101.html
echo '<h1>v2</h1>' > demo-v2-20261102.html
python3 <skill>/scripts/scan_files.py . -o cand.json
# 按 references/map-schema.md 手写 map.json（1 个区 1 张卡 2 个版本）
python3 <skill>/scripts/build_map.py map.json 文件地图.html
python3 <skill>/scripts/check_page.py 文件地图.html
```
