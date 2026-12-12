# -*- coding: utf-8 -*-
"""补点赞（不依赖 /api/works/{id} 详情接口，改用列表接口读点赞数）。

对每个号：登录 → 点一次赞 → 读总数，若总数变小（说明本来是已赞、被取消了）→ 再点一次补回。
"""
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]
Q = "?q=" + "%E5%A5%B6%E8%9B%99"


def likes_total() -> int:
    h = Http(cfg, tag="read")
    items = json_of(h.get("/api/works" + Q)).get("items") or []
    w = next((i for i in items if i.get("id") == wid), items[0] if items else {})
    return int(w.get("likes") or 0)


begin = likes_total()
log(f"开始时点赞数: {begin}")

for r in load_accounts():
    h = Http(cfg, tag="like", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            continue
        n0 = likes_total()
        resp = h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
        time.sleep(2.0)
        n1 = likes_total()
        if n1 < n0:
            h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
            time.sleep(2.0)
            n1 = likes_total()
        log(f"{r['name']}: {n0} -> {n1} ({resp.status_code})")
    except Exception as e:
        log(f"{r['name']}: EXC {e}")
    time.sleep(1.5)

log(f"结束时点赞数: {likes_total()}")
