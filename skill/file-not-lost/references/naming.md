# 新交付文件命名

仅用于 AI 新建的独立交付物。用户指定的文件名、输入原件、参考资料、已存在的文件、已被引用的资源、源码、脚本、索引、固定入口（如 index.html）沿用原路径。命令只读，返回项目相对路径。创建时用独占写入，不覆盖已有文件。路径被占用时重新检查。完成后按项目规则同步。

在项目根执行，首次默认 v1.0。项目名来自初始化时的地图名称，日期来自本机当天。名称与类型相同则省略名称。无 --ext 时默认 HTML，产品需求、PRD、设计说明、业务说明默认 Markdown，设计规范默认 PDF，界面清单默认 XLSX。

```bash
python3 .file-map/scripts/file_naming.py --type 设计主稿
python3 .file-map/scripts/file_naming.py --type 产品需求 --ext docx
python3 .file-map/scripts/file_naming.py --type 方案对比 --name 首页布局 --dir 设计
python3 .file-map/scripts/file_naming.py --type 优化方案 --name 上传弹窗 --variant B
python3 .file-map/scripts/file_naming.py --type 设计主稿 --archive minor
```

- 日常修改直接编辑原文件，日期和版本保持不变。已知规范名称可加 --current 查找最高版本。普通对话、保存、Git 提交、决定采纳均不自动生成新稿。
- 仅明确新建版本时加 --archive patch（细节修正）、minor（新增功能或较大调整）、major（整体重构）。已有 v1.0 分别得到 v1.0.1、v1.1、v2.0。明确指定时用 --version v3.2。跨日期仍检查同版本，数值等价版本不重复创建。默认沿用最新稿的目录。
- 独立设计方向使用 --variant A/B/C 中的单个编号，类型替换为方案A、方案B、方案C，各自迭代。同页多个方向使用方案对比和真实子路由，无需拆文件。
- --snapshot 建议迭代快照目录下精确到秒的路径，不递增、不自动入卡。实际复制或存档由任务决定。脚本不写业务文件，不预留路径。
- 仅按本项目现有命名约定匹配磁盘上的版本。旧式名称、项目改名或更换格式后先确认原卡及版本，需要时用 --version 并按 sync.md 的 files.card 登记归属。不要为统一格式改名。

## 项目设置

编辑 .file-map/config.json 的 naming。首次初始化默认开启。enabled 关闭后从新版 Skill 再执行 init 刷新项目指令。命名与地图同步独立。renameExisting 固定 false，preserveExternalFiles 固定 true。

- project 为稳定的项目名前缀。pattern 默认 {project}-{name}-{type}-{date}-{version}，允许调整五个字段顺序，分隔符使用短横线或配置的 separator（短横线、下划线、点、空格）。类型不含分隔符。
- dateFormat 支持 YYYYMMDD、YYYY-MM-DD、YYYY_MM_DD、YYYY.MM.DD。versionFormat 设起始版本，例如 v0.1。autoIncrement 为 onArchive 或 manual，后者要求手动指定新版本。
