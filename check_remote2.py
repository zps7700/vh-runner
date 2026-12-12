"""确认远端 work_slice.py 有 like_cap、config.json 有 likes_decay。"""
import base64
import subprocess


def fetch(path: str) -> str:
    raw = subprocess.run(
        ["gh", "api", f"repos/zps7700/vh-runner/contents/{path}", "--jq", ".content"],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    return base64.b64decode(raw.replace("\n", "")).decode("utf-8", "ignore")


src = fetch("work_slice.py")
cfg = fetch("config.json")
print("work_slice 有 like_cap:", "def like_cap" in src, "| 调用处:", "bump(\"like\", like_cap(cfg))" in src)
print("config 有 likes_decay:", "likes_decay" in cfg)
print([ln.strip() for ln in cfg.splitlines() if "likes" in ln or "plan" in ln])
