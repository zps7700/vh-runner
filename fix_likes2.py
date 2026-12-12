# -*- coding: utf-8 -*-
"""给还没点赞的号补赞（只用登录态读接口，避免匿名 403）。"""
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]


def work_of(h):
    w = json_of(h.get(f"/api/works/{wid}")) or {}
    return w.get("work") or w


rows = load_accounts()
log(f"账号 {len(rows)} 个")

last = None
for r in rows:
    h = Http(cfg, tag="like", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            continue
        w = work_of(h)
        n0 = w.get("likes")
        last = n0
        if w.get("liked") is True:
            log(f"{r['name']}: 已赞（likes={n0}）")
            continue
        resp = h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
        w2 = work_of(h)
        n1 = w2.get("likes")
        if (n1 or 0) < (n0 or 0):  # 误取消就补回来
            h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
            n1 = work_of(h).get("likes")
        last = n1
        log(f"{r['name']}: liked={w.get('liked')} {n0} -> {n1} ({resp.status_code})")
    except Exception as e:
        log(f"{r['name']}: EXC {e}")
    time.sleep(1.2)

log(f"结束时点赞数: {last}")
