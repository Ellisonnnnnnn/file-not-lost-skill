---
name: file-not-lost
description: "用户要求文件不迷路、建立或修复文件地图、整理产出索引、查询地图中的历史版本或为项目交付物规范命名时使用。普通设计或文件编辑无需加载。"
metadata:
  version: "1.8.0"
  author: Ellisonnnnnnn
---

# 文件不迷路

- 首次建图、升级或接管见 [初始化](references/init.md)。未启用项目不自动建图。
- 已启用项目交付物变更后在根目录执行 `python3 .file-map/scripts/sync_map.py sync . --quiet`。用户明确采纳、合并或归档见 [决策](references/decision.md)。不改业务文件。
- 新建交付物或版本见 [命名](references/naming.md)。日常修改沿用原名。
- 查询用 `python3 .file-map/scripts/query_map.py '文件名或ID' --limit 1`。日常不读完整 HTML、JSON、目录或脚本，不重复截图。
- 无变化静默，成功有变化简报。失败或预览未完成见 [排错](references/troubleshooting.md)。仅配置路由、监看或钩子时查 [同步](references/sync.md)，改样式时查 [卡片规范](references/card-spec.md)。
