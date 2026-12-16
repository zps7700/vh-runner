# -*- coding: utf-8 -*-
"""给账号设置头像（安全版：只用国内可访问的风景/猫狗图，绝不再用 randomuser/pravatar/dicebear 人脸库）。

规则:
- data/avatar_targets.json 里有映射的号 -> 强制用映射值（空串=清空）
- 没有映射但当前头像已经在安全池里 -> 不动它（幂等，避免每次跑都换脸）
- 其余 -> 从安全池里按序分配一个没被占用的

用法: python set_avatars_online.py
"""
import json
import os
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

TARGETS_FILE = os.path.join("data", "avatar_targets.json")

SAFE_POOL = [
    "https://picsum.photos/id/1015/240/240",
    "https://picsum.photos/id/1018/240/240",
    "https://picsum.photos/id/1011/240/240",
    "https://picsum.photos/id/1003/240/240",
    "https://picsum.photos/id/237/240/240",
    "https://picsum.photos/id/40/240/240",
    "https://picsum.photos/id/1039/240/240",
    "https://picsum.photos/id/1024/240/240",
    "https://picsum.photos/id/1043/240/240",
    "https://picsum.photos/id/1062/240/240",
    "https://picsum.photos/id/1074/240/240",
    "https://picsum.photos/id/1025/240/240",
    "https://picsum.photos/id/1016/240/240",
    "https://picsum.photos/id/1019/240/240",
]

cfg = load_config()
targets = {}
if os.path.exists(TARGETS_FILE):
    targets = json.load(open(TARGETS_FILE, encoding="utf-8"))

rows = load_accounts()
taken = {r.get("avatar") for r in rows if r.get("avatar")}
pool_idx = 0


def next_free() -> str:
    global pool_idx
    for _ in range(len(SAFE_POOL)):
        cand = SAFE_POOL[pool_idx % len(SAFE_POOL)]
        pool_idx += 1
        if cand not in taken:
            taken.add(cand)
            return cand
    cand = SAFE_POOL[pool_idx % len(SAFE_POOL)]
    pool_idx += 1
    return cand


for r in rows:
    name = r["name"]
    if name in targets:
        url = targets[name] or ""
    elif r.get("avatar") in SAFE_POOL:
        continue  # 已经是安全头像，不动
    else:
        url = next_free()
    h = Http(cfg, tag="avatar", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{name}: 登录失败")
            continue
        resp = h.post("/api/auth/update-user", json_body={"image": url})
        me = json_of(h.get("/api/auth/get-session")).get("user") or {}
        r["avatar"] = me.get("image")
        log(f"{name} -> {resp.status_code} {str(r['avatar'])[:80]}")
    except Exception as e:
        log(f"{name}: EXC {e}")
    time.sleep(1)
