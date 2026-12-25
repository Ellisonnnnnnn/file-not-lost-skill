## 首次建图或接管

1. 定位用户指定的项目或唯一交付目录。已有 `文件地图.html`、`*产出索引*.html` 或 map.json 时先核对所属项目。多张地图无法唯一确定、角色不明才询问。不要把 Skill 仓库中的示例当用户的真实项目。
2. 在 Skill 目录执行 `python3 scripts/sync_map.py init "<项目目录>" --role designer`。产品经理用 `--role pm`。需要指定已有文件时用 `--page "索引.html" --map "map.json"`。仅有标准 HTML 时会提取 MAP。非标准旧页或两份数据冲突时先保留原件并核对，禁止强制覆盖。再次 init 可更新项目内脚本。
3. 初始化写入项目内的 .file-map/ 配置、缓存、可移植脚本和模板，向 AGENTS.md 追加带标记的维护规则，保留其他内容。不要另写全局规则。交接时一起保留这些文件。宿主不执行项目规则时，使用 [持续维护说明](sync.md) 中的 watch 或任务结束命令。
4. 核对自动归类与同族，补充必要的一句话说明和主稿详情。参照 [设计师](taxonomy-designer.md)、[产品经理](taxonomy-pm.md)、[归组](grouping.md)、[文案](copy-rules.md) 和 [数据结构](map-schema.md)。人工更改写入项目配置指定的 JSON，继续执行同步。主稿当前版在 versions[0]，保留自定义排序、分类、ID、状态、备注及描述。手动撤下且文件仍在时同步加入 exclude。
5. 默认只收可直接访问的产物。工程源文件、依赖、缓存、测试、截图和历史快照不自动进卡片。用户要求的资料可用 include。需要保留的历史快照只写入 06 时间轴。截图型原型按真实流程顺序用 `python3 scripts/build_gallery.py "<项目目录>/原型图集.html" <图1> <图2>` 生成翻页入口，原图不再独立收录。


仅用户要求项目级自动钩子时加 --hook，详见 [同步说明](sync.md)。首次建图核对分类和入口，必要时执行 python3 .file-map/scripts/check_page.py 文件地图.html。页面样式仅在明确要求升级时修改。
