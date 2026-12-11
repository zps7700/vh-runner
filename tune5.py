# -*- coding: utf-8 -*-
"""评论门槛：至少 Lv.2 才发评；每天评论降到 1 条，先养号再说话。"""
import json

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)
c["review"]["min_level"] = 2
c["daily"]["reviews"] = 1
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print(c["review"].get("min_level"), c["daily"])
