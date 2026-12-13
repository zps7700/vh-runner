# -*- coding: utf-8 -*-
"""给账号换上网上的真实头像（不用游戏截图）。

用法: python set_avatars_online.py [--reshuffle]
按 data/avatars_online.json 的映射设置；没映射到的号从公共头像源里按序分配。
设置后读 /api/auth/get-session 回显确认。
"""
import argparse
import json
import os
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

MAP_FILE = os.path.join("data", "avatars_online.json")

AP = argparse.ArgumentParser()
AP.add_argument("--reshuffle", action="store_true")
a = AP.parse_args()

cfg = load_config()


def load_map():
    if os.path.exists(MAP_FILE):
        with open(MAP_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


mapping = load_map()
rows = load_accounts()

# 兜底池：pravatar 真人头像 + dicebear 插画头像，风格杂一点更像真人
FALLBACK = [f"https://i.pravatar.cc/200?img={i}" for i in (8, 13, 21, 26, 30, 36, 45, 51, 58, 62, 66, 70)]
FALLBACK += [
    "https://api.dicebear.com/9.x/notionists/png?size=200&seed=naijiajun",
    "https://api.dicebear.com/9.x/thumbs/png?size=200&seed=labi",
]

idx = 0
taken = {r.get("avatar") for r in rows if r.get("avatar")}
for r in rows:
    if r["name"] in mapping:
        url = mapping[r["name"]] or ""  # 映射里写空串 = 清空头像，保留“没挂头像”的真实用户
    else:
        # 跳过已被别人用的头像，避免两个号长得一样
        for _ in range(len(FALLBACK)):
            cand = FALLBACK[idx % len(FALLBACK)]
            idx += 1
            if cand not in taken:
                url = cand
                break
        else:
            url = FALLBACK[idx % len(FALLBACK)]
            idx += 1
        taken.add(url)
    h = Http(cfg, tag="avatar", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            continue
        resp = h.post("/api/auth/update-user", json_body={"image": url})
        me = json_of(h.get("/api/auth/get-session")).get("user") or {}
        r["avatar"] = me.get("image")
        log(f"{r['name']} -> {resp.status_code} {str(r['avatar'])[:90]}")
    except Exception as e:
        log(f"{r['name']}: EXC {e}")
    time.sleep(1)

# 回写 accounts.jsonl
path = os.path.join("data", "accounts.jsonl")
with open(path, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
log("accounts.jsonl 已更新")
