# -*- coding: utf-8 -*-
"""看评论区每条评论的作者与时间，确认是否还有同号多条。"""
from vh_lib import Http, json_of, load_config

cfg = load_config()
h = Http(cfg, tag="cm")
cs = json_of(h.get(f"/api/works/{cfg['work_id']}/comments?page=1&pageSize=80")).get("comments", [])
for x in sorted(cs, key=lambda c: c.get("createdAt") or ""):
    print(f"{x.get('createdAt')} | {x.get('userName'):<10} | {x.get('rating')} | {(x.get('content') or '')[:20]}")
from collections import Counter
print(Counter(c.get("userName") for c in cs).most_common())
