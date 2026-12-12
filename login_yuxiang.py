# -*- coding: utf-8 -*-
"""单独处理「雨巷玩家」：密码登录 → 保存会话 → 收藏。"""
import json
import time

from post_reviews import load_accounts, save_accounts
from vh_lib import Http, load_config, log

cfg = load_config()
rows = load_accounts()
acc = next(r for r in rows if r["name"] == "雨巷玩家")

h = Http(cfg, tag="login")
h.warm_page("/login")
time.sleep(1.5)
r = h.post("/api/auth/sign-in/email", json_body={
    "email": acc["email"],
    "password": acc["password"],
    "rememberMe": True,
})
log(f"sign-in -> {r.status_code} {r.text[:120]}")
if r.status_code == 200:
    j = r.json()
    acc["session_token"] = j.get("token")
    try:
        ck = h.s.cookies
        acc["cookies"] = dict(ck) if isinstance(ck, dict) else {c.name: c.value for c in ck}
    except Exception as e:
        log(f"cookie 保存失败：{e}")
        acc["cookies"] = None
    hdr = {"name": (j.get("user") or {}).get("name")}
    log(f"登录成功：{hdr}")
    rr = h.post(f"/api/works/{cfg['work_id']}/favorite", json_body={})
    log(f"收藏 -> {rr.status_code} {rr.text[:60]}")
    if rr.status_code == 200 and "true" in rr.text:
        acc["favorited"] = True
    save_accounts(rows)

for x in load_accounts():
    print(x["name"], "| fav=", x.get("favorited"), "| rev=", x.get("reviewed"), "| token=", bool(x.get("session_token")))
