"""Codex Stop command. Never forward project data or the transcript to the model."""
import json
import subprocess
import sys
from pathlib import Path


def main():
    event = json.load(sys.stdin)
    root = Path(__file__).resolve().parents[2]
    cwd = Path(event.get("cwd") or ".").resolve()
    if root not in (cwd, *cwd.parents) or not (root / ".file-map/config.json").is_file():
        return {}
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("sync_map.py")),
                             "sync", str(root), "--quiet"], capture_output=True)
    if not result.returncode:
        return {}
    message = "文件地图预览未完成" if result.returncode == 2 else "文件地图同步失败"
    if event.get("stop_hook_active"):
        return {"systemMessage": message + "，请检查 .file-map/issues.json"}
    return {"decision": "block", "reason": message + "。在项目根目录执行 python3 .file-map/scripts/sync_map.py sync . --quiet，核对首条错误并报告。"}

if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False))
