"""检查远端 rename_names.py 是否为新版，并触发 vh-fix。"""
import base64
import subprocess

raw = subprocess.run(
    ["gh", "api", "repos/zps7700/vh-runner/contents/rename_names.py", "--jq", ".content"],
    capture_output=True, text=True, encoding="utf-8",
).stdout.strip()
src = base64.b64decode(raw.replace("\n", "")).decode("utf-8", "ignore")
print("新版内置计划:", "巷口摸鱼的" in src, "| 仍有旧分支:", "没有改名计划" in src, "| 长度", len(src))
