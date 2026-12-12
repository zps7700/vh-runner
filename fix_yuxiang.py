# -*- coding: utf-8 -*-
"""雨巷玩家：重新登录 + 存 cookie + 补头像。"""
import json

from vh_lib import Http, json_of, load_config, log

cfg = load_config()
p = "data/accounts.jsonl"
rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
acc = next(r for r in rows if r["name"] == "雨巷玩家")

h = Http(cfg, tag="yx")
r = h.post("/api/auth/sign-in/email", json_body={"email": acc["email"], "password": acc["password"], "rememberMe": True})
log(f"sign-in -> {r.status_code}")
sess = json_of(h.get("/api/auth/get-session")) or {}
log(f"session user: {(sess.get('user') or {}).get('name')}")
acc["cookies"] = dict(h.s.cookies)

url = "https://assets.gamesvibe.app/media/screenshots/KhJ0zlJhoWdsSl-giVNFc/1797024240588_9f2l.png"
r2 = h.post("/api/auth/update-user", json_body={"image": url})
log(f"avatar -> {r2.status_code} {r2.text[:80]}")
acc["avatar"] = url if r2.status_code == 200 else None

with open(p, "w", encoding="utf-8") as f:
    for x in rows:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
log(f"雨巷 cookies={len(acc['cookies'])} avatar={acc['avatar']}")
