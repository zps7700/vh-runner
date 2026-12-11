# -*- coding: utf-8 -*-
"""小幅提量：访问 60->85，游玩 14->22，评论 2->3（仍靠作息曲线摊到白天）。"""
import json

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)
c["daily"] = {"views": 85, "plays": 22, "reviews": 3}
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print(c["daily"])
