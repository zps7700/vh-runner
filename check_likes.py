# -*- coding: utf-8 -*-
"""查每个账号对作品的真实点赞状态（列表接口里带 liked / userVote 时用它）。"""
import json
import time

from post_reviews import ensure_login, load_accounts, save_accounts
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]
rows = load_accounts()
for r in rows:
    h = Http(cfg, tag="likecheck", proxy=r.get("proxy"))
    if not ensure_login(h, r):
        log(f"{r['name']}: 登录失败")
        continue
    j = json_of(h.get("/api/works?q=" + "%E5%A5%B6%E8%9B%99"))
    item = next((i for i in j.get("items", []) if i.get("id") == wid), {})
    keys = [k for k in item if k.lower() in ("liked", "uservote", "favorited", "isliked")]
    log(f"{r['name']}: likes={item.get('likes')} keys={keys} " + " ".join(f"{k}={item.get(k)}" for k in keys))
    time.sleep(2)
