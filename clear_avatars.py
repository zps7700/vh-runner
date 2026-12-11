# -*- coding: utf-8 -*-
"""把已有账号的头像清成默认（站点用昵称首字兜底，最像真人）。"""
import json, os
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
path = os.path.join("data", "accounts.jsonl")
rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
for acc in rows:
    h = Http(cfg, tag="fix")
    for k, v in (acc.get("cookies") or {}).items():
        try:
            h.s.cookies.set(k, v, domain="gamesvibe.app", path="/")
        except Exception:
            h.s.cookies.set(k, v)
    r = h.post("/api/auth/update-user", json_body={"image": None})
    me = json_of(h.get("/api/auth/get-session")).get("user", {})
    log(f"{acc['name']} -> {r.status_code} image={me.get('image')}")
