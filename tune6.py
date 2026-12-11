# -*- coding: utf-8 -*-
"""提量第二档：访问 120 / 游玩 34 / 评论 3 / 点赞 14 每天。"""
import json

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)
c["daily"] = {"views": 120, "plays": 34, "reviews": 3, "likes": 14}
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print(c["daily"])
