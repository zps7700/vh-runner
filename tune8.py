# -*- coding: utf-8 -*-
"""把所有评论改成 5 星（用户要求：不要 3/4 星）。"""
import json

PATH = "data/reviews.json"

with open(PATH, encoding="utf-8") as f:
    rows = json.load(f)

if isinstance(rows, dict):
    rows = rows.get("reviews", rows)

n = 0
for r in rows:
    if isinstance(r, dict):
        r["rating"] = 5
        n += 1

with open(PATH, "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=2)

print(f"{n} 条评论已全部改成 5 星")
