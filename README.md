# 文件不迷路 Skill

文件不迷路 —— 文件不是孤立的附件，而是一份文件带着它的历史版本一起走。

> 仓库名使用 `file-not-lost-skill`：GitHub 不支持非 ASCII 字符作为仓库名，中文名仅作项目名称使用。

## 目录结构

| 路径 | 说明 |
| --- | --- |
| `skill/file-not-lost/` | **文件不迷路 Skill 本体**：样式壳 + 同步与构建脚本 + 数据契约 |
| `downloads/智能数据预测-方案索引/智能数据预测/智能数据预测-本对话产出索引-v2-20261125.html` | 主索引，采用标题色带、整区底框和四列紧凑卡片；业务文件与缩略图不随仓库保存 |

## Skill 怎么用

```bash
cp -R skill/file-not-lost ~/.workbuddy/skills/     # 装到本机 skill 目录
```

装好后对 agent 说「把这个目录扫成文件地图」即可，它不会要求你写任何代码。

| 脚本 | 作用 |
| --- | --- |
| `scripts/sync_map.py` | 初始化、增量同步、按需预览和可选监看 |
| `scripts/scan_files.py` | 扫目录，排除噪声，算日期体积，猜同族 |
| `scripts/build_gallery.py` | 有序截图 → 带上一张 / 下一张翻页的本地 HTML 图集 |
| `scripts/build_map.py` | map.json + 样式壳 → 单文件 HTML |
| `scripts/check_page.py` | 交付前七项自检（壳 / 注入 / 数据 / 锚点 / 标题 / 链接 / 体积） |
| `scripts/merge_map.py` | 增量维护，出差异报告，不自动改数据 |
| `scripts/rehash_shell.py` | 升级样式壳后重算指纹 |

详细流程见 `skill/file-not-lost/SKILL.md`，数据格式见 `references/map-schema.md`。

## 一次初始化，持续维护

对 AI 说「用文件不迷路为这个设计项目建图，后续持续同步」。首次接管会在目标项目建立 `.file-map/`、追加项目级 `AGENTS.md` 规则，并维护 `map.json` 和 `文件地图.html`。换对话或搬动项目时一并保留这些文件。也可手动运行下列命令。

```bash
python3 skill/file-not-lost/scripts/sync_map.py init /path/to/project --role designer
cd /path/to/project
python3 .file-map/scripts/sync_map.py sync . --quiet
```

遵循项目规则的 AI 会在交付前同步。无此支持的宿主可以在任务结束时调用同一命令，或在项目中运行 `python3 .file-map/scripts/sync_map.py watch .`。监看只在进程运行期间有效，用户决策由 AI 记录。自动截图需要 Node.js、Playwright 和浏览器。缺少依赖会保留索引并报告预览未完成。

[维护说明](skill/file-not-lost/references/sync.md) 包含接管旧页、收录范围、指定版本归属、局部采纳、子路由、截图与服务降级配置。

## 交付文件命名

新版 Skill 初始化后，AI 创建交付物前可用项目内脚本生成文件名。已有项目用新版 init 升级。日常编辑保持原名，脚本只建议路径，不改名、不覆盖、不自动复制文件。

```bash
python3 .file-map/scripts/file_naming.py --type 方案对比 --name 首页布局
python3 .file-map/scripts/file_naming.py --type 方案对比 --name 首页布局 --archive minor
```

文件名包含项目、内容、类型、本机日期及版本号。独立方案可用 --variant B，单页多方案保留子路由。详见[命名与存档规则](skill/file-not-lost/references/naming.md)。

## 轻量维护

普通对话无需加载完整 Skill。已启用项目仅保留一条维护规则，文件变化后由本地脚本同步。更新已有项目时，从仓库根目录执行 `python3 skill/file-not-lost/scripts/sync_map.py init "/项目路径"`，重新打开项目会话。自动升级未定制的 v1.6.1 和 v1.7.0 标准页，保留自定义页面和规则。

- 启用项目级 Codex Stop 钩子可在上述命令后加 `--hook`。需在受信任项目中确认生效。未启用时仍使用交付前命令，其他宿主也可使用 watch。迁移步骤见[同步说明](skill/file-not-lost/references/sync.md)。
- 按需查询单条记录可在项目根执行 `python3 .file-map/scripts/query_map.py '文件名或ID' --limit 1`。按需加 `--route '#B'`。用户明确选择方案仍由 AI 登记。
- 无变化时 `--quiet` 不输出，变更仅输出计数，异常给出首项提示。可用 `python3 tests/measure_context.py` 比较 v3.5.1 和当前版本的文本开销。该可选测试需要 tiktoken、o200k_base 分词表及旧标签，日常同步不依赖它们。

## 入口

| 文件 | 说明 |
| --- | --- |
| `智能数据预测-本对话产出索引-v2-20261125.html` | 当前主索引，采用四列紧凑卡片和多版本扇形展开；索引中的业务文件链接指向原项目目录，目标文件未打包 |

## 多机协作

```bash
git clone https://github.com/Ellisonnnnnnn/file-not-lost-skill.git
cd file-not-lost-skill
git config core.quotepath false   # 中文路径按原样显示，不转义成 \346\231\...
```

- 仓库只包含 Skill 本体与索引示例，不包含被索引指向的业务文件。
- 换机后先 `git pull --rebase` 再动手，提交前 `git status` 确认只含本次改动。
- 归档用带注释标签：`git tag -a v2.1.0 -m "..." && git push --tags`，版本号延续现有序列。
- 不随仓库同步：`.workbuddy/`（会话与记忆）、`*.zip`（打包产物）、`tools/shots/`（调试截图）。
  跨机器要复用的结论请写进 README 或 `docs/`，别只留在本地记忆里。

## 版本记录

| 版本 | 日期 | 内容 |
| --- | --- | --- |
| `v3.6.0` | 2026-12-25 | Skill v1.8.0 新增交付物命名、版本递增及重名检查。支持按需查询、静默增量同步与可选 Stop 钩子。子页面按版本分组查看，空分区保留折叠规则。已有项目重新执行 init 即可升级。 |
| `v3.5.1` | 2026-12-21 | Skill v1.6.1 采用方案 A 底栏切换。悬停或键盘聚焦时，底栏显示简述、类型、日期和大小，缩略图无遮挡。触屏可点 ⓘ 切换。保留四列布局和多版本扇形动效。 |
| `v3.5.0` | 2026-12-21 | Skill v1.6.0 支持项目级增量同步、子路由、采纳范围记录、按需截图和链接检查。正式页采用方案 B 四列紧凑卡片，保留多文件扇形动效，移除旧方案页。 |
| `v3.0.0` | 2026-11-25 | 文件不迷路 Skill v1.0：样式壳固化 + 数据契约 + 扫描/构建/自检/增量四脚本；用真实项目验证，重建页与原 v2 逐字一致 |
| `v2.0.0` | 2026-11-25 | 产出索引全站改为「层叠 2」卡片体系；标题更名「文件不迷路（项目名）」 |
| `v1.2.3` | 2026-11-23 | 上一版归档（`智能数据预测-方案索引-20261123-v1.2.3.zip`） |
