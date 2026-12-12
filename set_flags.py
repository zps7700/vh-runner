# -*- coding: utf-8 -*-
"""本地校正账号状态标志：已经发过评论/收藏/点赞的号，避免重复点把开关点回去。"""
import json
import os

p = os.path.join("data", "accounts.jsonl")
rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

KNOWN = {
    "奶家军老李": {"reviewed": True, "favorited": True, "liked": True},
    "阿伟不加班": {"reviewed": True, "favorited": True},
    "雨巷玩家": {"reviewed": True, "favorited": True},
    "小霸王": {"reviewed": True, "liked": True},
}

for r in rows:
    for k, v in KNOWN.get(r.get("name"), {}).items():
        r[k] = v

with open(p, "w", encoding="utf-8") as w:
    for r in rows:
        w.write(json.dumps(r, ensure_ascii=False) + "\n")

for r in rows:
    print(r.get("name"), "liked=", r.get("liked"), "fav=", r.get("favorited"), "rev=", r.get("reviewed"))
