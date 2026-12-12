# -*- coding: utf-8 -*-
"""列出当前评论区里出现过的账号名，用来标记 reviewed。"""
import json

from vh_lib import Http, json_of, load_config

cfg = load_config()
h = Http(cfg, tag="cm")
cs = json_of(h.get(f"/api/works/{cfg['work_id']}/comments?page=1&pageSize=60")).get("comments", [])
for x in cs:
    print(x.get("userName"), "|", x.get("userId"), "|", x.get("rating"), "|", (x.get("content") or "")[:24])
print("total", len(cs))
print("names", sorted({x.get("userName") for x in cs}))
