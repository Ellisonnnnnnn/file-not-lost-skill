# 已启用项目的维护

项目根目录与地图所在目录相同。Python 3.9+。首次使用 Skill 目录里的 scripts/sync_map.py init <项目目录>，自动生成六区。PM 加 --role pm。已有索引可传 --page 交付索引.html --map 项目数据.json，两者都用根目录下的文件名。已有标准 var MAP 页面可单独接管。纯手写 HTML 无法自动提取卡片时保留原件，先整理数据并用独立文件名建图。重复 init 更新项目内的运行脚本和规则，自动修正 v1.6.1 和 v1.7.0 未定制标准模板的子页面与空态，保留定制页面。移交项目请保留 AGENTS.md、.file-map/、地图、数据、原件与 thumbs/ 的相对位置。

## 每轮交付

在根目录执行，路径参数均为未进行 URL 编码的项目相对路径。

```bash
python3 .file-map/scripts/sync_map.py sync .
python3 .file-map/scripts/sync_map.py sync . --file '方案对比.html' --route '#B' --status 已采纳 --scope '头部布局'
python3 .file-map/scripts/sync_map.py sync . --file '方案对比.html' --route '#B' --status 已合并
python3 .file-map/scripts/sync_map.py sync . --file '方案对比.html' --status 待确认
python3 .file-map/scripts/sync_map.py sync . --move '旧页.html' '设计/新页.html'
```

- 状态可选当前版本、方案探索、待确认、已采纳、已合并、已归档。采纳、合并、归档须有用户决定或明确执行结果。只认可一部分就传 --scope，部分决定独立保存在 partial 中。不要把推荐当采纳。跨文件移动同时改内容、无法唯一匹配时，同轮传 --move。
- 默认比对目录成员和文件签名。已知完整变更集时，可重复传 --changed 新路径，省去目录遍历。漏报新路径会等下次普通 sync 再发现。原文件已知且从磁盘消失才移除入口。初始化时缺失的链接报错并保留，检查是否只复制了部分项目。不可用的服务或丢失的文件需要修复，不能凭空补文件。
- 可选运行 python3 .file-map/scripts/sync_map.py watch .，前台每五秒同步，Ctrl+C 停止。支持任务结束命令的宿主也可直接调用上述 sync 命令，工作目录设到项目根。Skill 不会在系统中常驻或全局安装钩子。状态决策仍由理解对话的 AI 传入。
- 退出码 0 表示完成（无变化无需提醒），1 表示同步错误或失效链接，2 表示已写索引但有预览或路由未核验。失败或降级都要说明具体原因。可用 python3 .file-map/scripts/check_page.py 文件地图.html 单独检查页面。
- map.json 是人工编辑入口。修正卡片分类、排序、备注、名称、主稿说明和子组后再 sync。用户移除但仍在磁盘的条目不会每轮自动加回，需要再次收录时放进 include。不要手改 state.json。仅在已确认属于本项目的目录初始化。

## .file-map/config.json

保留原配置的 version、map、page 字段，按需调整下列字段。exclude 为项目相对路径的通配符，include 是精确文件名，适用于主动要求的资料。规则针对新增候选，已有手工卡不因调整排除规则被清空。要永久移除一个原件仍在的入口，从 map.json 移除并加入 exclude。

```json
{
  "version": 1,
  "map": "map.json",
  "page": "文件地图.html",
  "include": ["交付/流程说明.txt"],
  "exclude": ["草稿/*", "*-临时.html"],
  "previews": true,
  "files": {
    "方案对比.html": {
      "section": "s2",
      "ready": "main",
      "routes": {
        "?header=A&body=B": {"label": "头部 A · 正文 B", "recommended": true, "ready": "[data-current='AB']"},
        "@advanced": {"label": "高级设置", "steps": ["#settings", "#advanced"], "ready": ".advanced-panel"}
      }
    },
    "新命名-v2.html": {"card": "已有卡片ID"}
  }
}
```

section 和 card 用于新文件，已有的手工分组优先。自动分类依据目录、文件名和后缀，AI 结合业务语义核对。默认排除源码、依赖、测试、缓存、地图、缩略图、快照等；保留已有时间轴和明确提供的资料。

## 路由、预览和服务

- HTML 可写 `<a href="#B">方案 B</a>` 和 `<section id="B">`，或在现有控件声明 `data-map-route="?plan=B" data-map-label="方案 B"`。页面本身要实现打开 URL 后选中对应状态。脚本不推测任意 JavaScript 的内部状态。删除声明会移除自动发现的路由。配置注册的路由随配置删除，仍有 HTML 声明时保留。仅需点击才能进入的状态用 @ 注册，点击缩略图看截图。
- 自动截图需要 Node.js、Playwright 和 Chromium 或本机 Chrome。可在项目安装 npm install -D playwright，按需 npx playwright install chromium。也会查找 Codex 自带的 Playwright。浏览器在独立上下文渲染项目内本地页面，拦截外部资源。steps 按顺序点击 CSS 选择器，仅配置无副作用的预览操作。ready 是应可见的目标，动态 Hash 或 Query 没有选中态时应明确指定。页面空白、加载失败、目标不匹配不写新图，下一次重试。首次只想维护静态入口可用 --no-previews，之后修改 previews。单文件关闭用 preview 为 false。关闭时不会实测动态状态。
- 直接引用的样式、图片和页面正文会参与缓存。脚本逻辑或其他资源导致的变化，可调整 files 对应的 ready 或 steps，或用实际截图补充 map.json 的 thumb（thumbs/ 下 JPG 不带后缀）。脚本不会清理磁盘上的历史图。
- 本地服务入口在 map.json 的版本或快捷项填 href 和 fallback，例如 `{"href":"http://localhost:5173/demo","fallback":"./demo.html"}`。每轮检查服务响应和离线文件，页面显示最近同步时的服务状态。备用入口由项目提供，不能把不可离线的应用伪装成静态页。普通公网链接不主动联网。

## 轻量维护

- 默认交付命令加 `--quiet`。无变化不输出，更新仅打印增改删和移动计数。详细问题保存在 .file-map/issues.json。仅有决策或备注变化时文件计数可能全为零。
- `python3 .file-map/scripts/query_map.py '关键词' --limit 1` 只读查询。支持 --route '#B'、--offset 及 --root。默认最多三条，每条列前五个路由，指定 --route 查单个状态。
- `watch . --quiet` 每五秒检查。完整成功后使用文件和目录签名缓存。地图、配置、模板、依赖、缩略图变化重新校验。决策、显式变更集、服务和失败重试走完整流程。
- 支持 Codex Stop 的受信任项目可从 Skill 目录执行 `python3 scripts/sync_map.py init 项目目录 --hook`。只在该项目 .codex/hooks.json 追加 Stop 命令，保留已有钩子。按宿主提示审阅并在新会话确认启用。正常结束只返回空 JSON，失败最多请求一次续处理。不发送对话内容。没有 Hook 仍保留项目规则，手动决策仍由 AI 登记。
- Hook 使用安装时的绝对路径。搬迁前移除对应 .file-map/scripts/hook.py 的 Stop 项，在新位置重新注册。关闭时同样只移除此项。已有项目用新版 Skill 的 init 更新本地脚本和维护规则。不要把 .file-map/、.codex/ 或项目资料回传 Skill 仓库。
