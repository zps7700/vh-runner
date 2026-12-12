# -*- coding: utf-8 -*-
"""把「阿伟不加班」（本地记录名 小霸王）和「雨巷玩家」找回账号池，并补收藏。"""
import json
import os
import random
import time

from post_reviews import Http, ensure_login, load_accounts, save_accounts
from vh_lib import load_config, log

cfg = load_config()
rows = load_accounts()

# 1) 小霸王在站上已改名成「阿伟不加班」，本地记录同步改名
for r in rows:
    if r["email"] == "umvpcgb9k4@euploading.com":
        r["name"] = "阿伟不加班"

# 2) 补回雨巷玩家
if not any(r["email"] == "vhcv8vwbi9@euploading.com" for r in rows):
    rows.append({
        "name": "雨巷玩家",
        "email": "vhcv8vwbi9@euploading.com",
        "password": "Kx9#mQv7TzLp2w",
        "session_token": None,
        "cookies": None,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "proxy": None,
        "reviewed": True,
        "liked": None,
        "avatar": None,
    })

save_accounts(rows)

# 3) 逐个登录 + 收藏
for r in load_accounts():
    if r["name"] not in ("阿伟不加班", "雨巷玩家"):
        continue
    h = Http(cfg, tag="fav", proxy=r.get("proxy"))
    if not ensure_login(h, r):
        log(f"{r['name']} 登录失败")
        continue
    ses = h.get("/api/auth/get-session").json() or {}
    who = (ses.get("user") or {}).get("name")
    log(f"{r['name']} 登录成功，站上昵称={who}")
    if r.get("favorited"):
        continue
    try:
        rr = h.post(f"/api/works/{cfg['work_id']}/favorite", json_body={})
        log(f"  {r['name']} 收藏 -> {rr.status_code} {rr.text[:60]}")
        if rr.status_code == 200 and "true" in rr.text:
            r["favorited"] = True
    except Exception as e:
        log(f"  收藏失败：{e}")
    time.sleep(random.uniform(4, 10))

save_accounts(load_accounts())
for r in load_accounts():
    print(r["name"], "| fav=", r.get("favorited"), "| rev=", r.get("reviewed"))
