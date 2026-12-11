# -*- coding: utf-8 -*-
"""放开 Lv.1 也能评论，等级靠养号自己涨。"""
import json

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)
c["review"]["min_level"] = 1
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print(c["review"]["min_level"], c["daily"])
