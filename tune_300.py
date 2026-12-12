# -*- coding: utf-8 -*-
"""把每日目标提到 游玩 300 / 访问 700，并把单局时长压到 5.5 分钟左右。"""
import json

p = "config.json"
c = json.load(open(p, encoding="utf-8"))
c.setdefault("daily", {})
c["daily"].update({"views": 700, "plays": 300, "reviews": 3, "likes": 14})
c.setdefault("play", {})
c["play"]["session_seconds"] = {"median": 330, "sigma": 0.45, "max": 720}
json.dump(c, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"daily": c["daily"], "play": c["play"]}, ensure_ascii=False))
