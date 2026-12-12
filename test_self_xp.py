# -*- coding: utf-8 -*-
"""验证：登录状态下玩「奶蛙突击」本身算不算经验（+10）。"""
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log, read_xp

cfg = load_config()
acc = {r["name"]: r for r in load_accounts()}["阿伟不加班"]
h = Http(cfg, tag="xpt")
log(f"登录: {ensure_login(h, acc)}")
log(f"播放前: {read_xp(h)}")

h.warm_page(f"/works/{cfg['work_id']}")
j = json_of(h.play_start()) or {}
tok = j.get("sessionToken") or j.get("token")
log(f"开局 token={str(tok)[:20]}")
time.sleep(90)
h.play_heartbeat(tok)
time.sleep(100)
h.play_session(tok, 205)
time.sleep(2)
log(f"播放后: {read_xp(h)}")
