# 明确决策
用项目相对路径。确定整份文件时省略 --route，确定整个方案时省略 --scope。
```bash
python3 .file-map/scripts/sync_map.py sync . --quiet --file '方案.html' --route '#B' --status 已采纳 --scope '头部'
```
状态支持当前版本、方案探索、待确认、已采纳、已合并、已归档。局部仅支持采纳或合并。推荐和修改时间均不代表采纳。多项分别登记，目标不明先用 query_map.py 查询。只有文件系统变化可由监看或 Hook 自动判断。
