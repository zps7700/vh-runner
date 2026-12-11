# -*- coding: utf-8 -*-
"""调时长与动作比例：每 5 次歇一次，点赞/评论都更稀。"""
import json

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)

c["play"]["session_seconds"] = {"min": 150, "median": 420, "max": 900}
c["play"]["heartbeat_seconds"] = [60, 120]

r = c["review"]
r["like_ratio"] = 0.35
r["action_mix"] = {"review": 0.22, "like": 0.33, "browse": 0.45}
r["rest_every"] = 5

with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print(json.dumps({"play": c["play"]["session_seconds"], "review": r}, ensure_ascii=False))
