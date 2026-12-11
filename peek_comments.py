# -*- coding: utf-8 -*-
"""看作品评论区现状（名字 / 头像 / 文案）。"""
import json
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
h = Http(cfg, tag="peek")
r = h.get(f"/api/works/{cfg['work_id']}/comments?page=1&pageSize=20")
j = json_of(r)
for c in j.get("comments", []):
    log(f"{c.get('createdAt','')[:16]} | {c.get('userName')} | av={c.get('userAvatar')} | {c.get('rating')}★ | {c.get('content')}")
log(f"total={j.get('total')} avg={j.get('averageRating')} counts={j.get('ratingCounts')}")
