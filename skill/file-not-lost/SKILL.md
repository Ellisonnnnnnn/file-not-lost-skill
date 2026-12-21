---
name: file-not-lost
description: "建立或持续维护交互式 HTML 文件地图。用户说文件不迷路、产出索引、文件导航、加入地图、整理项目交付物时使用。项目有 .file-map/config.json 时，设计稿、方案、原型、PRD、规范、子路由的新增、修改、移动、删除和明确采纳或合并也触发同步。支持设计师六区、产品经理四区及截图翻页图集。"
metadata:
  version: "1.6.1"
  author: Ellisonnnnnnn
  description_en: "Build and continuously maintain a portable HTML map of project deliverables, versions, previews and design decisions."
---

# 文件不迷路

## 每次接手先判断是否已启用

从工作目录向上查找最近的 `.file-map/config.json`，也检查本轮交付目录所在项目。已启用项目直接走下方交付流程，沿用已登记的地图、分类与排除规则。即使没有再次点名本 Skill，也要在产出变化和用户明确作出方案决策时执行。用户仅询问或浏览时无需写入。

## 首次建图或接管

1. 定位用户指定的项目或唯一交付目录。已有 `文件地图.html`、`*产出索引*.html` 或 map.json 时先核对所属项目。多张地图无法唯一确定、角色不明才询问。不要把 Skill 仓库中的示例当用户的真实项目。
2. 在 Skill 目录执行 `python3 scripts/sync_map.py init "<项目目录>" --role designer`。产品经理用 `--role pm`。需要指定已有文件时用 `--page "索引.html" --map "map.json"`。仅有标准 HTML 时会提取 MAP。非标准旧页或两份数据冲突时先保留原件并核对，禁止强制覆盖。再次 init 可更新项目内脚本。
3. 初始化写入项目内的 .file-map/ 配置、缓存、可移植脚本和模板，向 AGENTS.md 追加带标记的维护规则，保留其他内容。不要另写全局规则。交接时一起保留这些文件。宿主不执行项目规则时，使用 [持续维护说明](references/sync.md) 中的 watch 或任务结束命令。
4. 核对自动归类与同族，补充必要的一句话说明和主稿详情。参照 [设计师](references/taxonomy-designer.md)、[产品经理](references/taxonomy-pm.md)、[归组](references/grouping.md)、[文案](references/copy-rules.md) 和 [数据结构](references/map-schema.md)。人工更改写入项目配置指定的 JSON，继续执行同步。主稿当前版在 versions[0]，保留自定义排序、分类、ID、状态、备注及描述。手动撤下且文件仍在时同步加入 exclude。
5. 默认只收可直接访问的产物。工程源文件、依赖、缓存、测试、截图和历史快照不自动进卡片。用户要求的资料可用 include。需要保留的历史快照只写入 06 时间轴。截图型原型按真实流程顺序用 `python3 scripts/build_gallery.py "<项目目录>/原型图集.html" <图1> <图2>` 生成翻页入口，原图不再独立收录。

## 交付前执行

1. 完成当前设计、文档或文件操作及任务要求的浏览器预览与交互验收，识别变更和决策。对一个 HTML 的多个状态优先提供真实可直达的 Hash 或 Query，并声明 data-map-route。不能直达的用 steps + ready 注册预览。具体写法见 [持续维护说明](references/sync.md)。
2. 在项目根目录执行 `python3 .file-map/scripts/sync_map.py sync .`。常规同步自动发现新增、改动、移动、删除，按需更新路由与缩略图，检查重复入口、本地路径、缩略图、服务和离线链接。仅在完整变更集已知时用 --changed 加速。改名同时重写内容、匹配不明确时当轮提供 --move 旧路径 新路径。
3. 用户决定采用或合并时，同一命令加 `--file '方案.html' --route '#B' --status 已采纳 --scope '头部布局'`。整项采用才省略 --scope，整份文件才省略 --route。仅推荐用 recommended。不能根据更新时间推断用户已采纳。旧版本的决定保留在对应版本。多项决定逐次登记。
4. 检查该轮新增和变更的归属、快捷入口、截图及结果。分类或描述要调整就编辑 JSON 再同步。首次或模板升级时用 `python3 .file-map/scripts/check_page.py 文件地图.html` 并查看卡片、折叠与多版本交互。无变化时跳过重建与重复截图。输出页保留原有样式，仅更新数据及必要的子路由展示。
5. 退出码 0 且有变更时，简述「已同步至文件地图」并按需链接页面。无变化不必提示。退出码 1 为错误、2 为预览未完成，先尝试修复再重跑，仍有问题须说明具体原因、受影响的入口和已完成部分。不可把失败说成同步成功。

## 维护工具

- scripts/scan_files.py 和 scripts/merge_map.py 用于手动诊断，仅出报告。常规维护用 sync_map.py。
- scripts/build_map.py 用于从 JSON 构建新页。已有页的常规更新不覆盖页面壳。只有明确要求升级样式时才改 assets/index-template.html，随后运行 scripts/rehash_shell.py，核对 [卡片规范](references/card-spec.md)。
- 页面删除只影响展示。同步只修改索引、配置、项目规则和生成资源，不删除或搬动业务文件。不向 Skill 仓库复制项目内容。
