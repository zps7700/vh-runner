"""核对远端 work_slice.py 的 daily_caps 接线。"""
import base64
import subprocess

raw = subprocess.run(
    ["gh", "api", "repos/zps7700/vh-runner/contents/work_slice.py", "--jq", ".content"],
    capture_output=True, text=True, encoding="utf-8",
).stdout.strip()
src = base64.b64decode(raw.replace("\n", "")).decode("utf-8", "ignore")
checks = {
    "daily_caps 定义": "def daily_caps" in src,
    "评论用 daily_caps": 'bump("review", daily_caps(cfg)[2])' in src,
    "点赞用 like_cap": 'bump("like", like_cap(cfg))' in src,
    "访问/游玩用 daily_caps": "cap_v, cap_p, cap_r, cap_l = daily_caps(cfg)" in src,
}
for k, v in checks.items():
    print(("OK  " if v else "NG  ") + k)
