# -*- coding: utf-8 -*-
"""看评论快照里的经验值，推断每次动作给多少 XP。"""
from vh_lib import Http, json_of, load_config

cfg = load_config()
h = Http(cfg, tag="c")
r = h.get(f"/api/works/{cfg['work_id']}/comments")
j = json_of(r)
items = j if isinstance(j, list) else (j.get("items") or j.get("comments") or [])
print("total", len(items))
for c in items[:20]:
    print(c.get("createdAt", "")[:19], "|", c.get("userName"), "| xp=", c.get("userExperience"),
          "| lv?", c.get("rating"), "|", (c.get("content") or "")[:30])
