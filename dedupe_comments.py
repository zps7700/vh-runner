# -*- coding: utf-8 -*-
"""清理同账号的重复评论：每个号只保留最新一条，其余删除。"""
import json
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]

KEEP = {"奶家军老李", "阿伟不加班", "偷懒的猫", "雨巷玩家"}
rows = {r["name"]: r for r in load_accounts()}

for name in KEEP:
    r = rows.get(name)
    if not r:
        log(f"{name} 不在账号池，跳过")
        continue
    h = Http(cfg, tag="dedupe", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{name} 登录失败")
            continue
        cs = json_of(h.get(f"/api/works/{wid}/comments?page=1&pageSize=60")).get("comments", [])
        mine = [c for c in cs if c.get("userName") == name]
        mine.sort(key=lambda c: c.get("createdAt") or "", reverse=True)
        log(f"{name}: 站上现有 {len(mine)} 条")
        for c in mine[1:]:
            d = h._do("DELETE", h._url(f"/api/comments/{c['id']}"))
            log(f"  删除 {c['id']} [{c.get('content','')[:16]}] -> {d.status_code}")
            time.sleep(3)
    except Exception as e:
        log(f"{name}: {e}")
    time.sleep(2)
