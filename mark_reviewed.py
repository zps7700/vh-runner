# -*- coding: utf-8 -*-
"""按站上实际评论过的账号打 reviewed 标记（一号一条，评过不再评）。"""
import json

p = "data/accounts.jsonl"
rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
COMMENTED = {"奶家军老李", "阿伟不加班", "偷懒的猫", "雨巷玩家", "夜宵吃什么"}
for r in rows:
    r["reviewed"] = r.get("name") in COMMENTED
with open(p, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
for r in rows:
    print(r["name"], "reviewed=", r["reviewed"], "avatar=", bool(r.get("avatar")), "cookie=", len(r.get("cookies") or {}))
