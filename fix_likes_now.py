# -*- coding: utf-8 -*-
"""把还没点赞的号补上赞。

站上的 /vote 是切换语义：已赞的号再点会取消，所以这里：
1) 先读作品当前 likes 与 liked 字段；
2) 明确 not liked 才点；状态不明时点完再读一次，若点赞数下降就立刻点回去；
3) 最后打印全站点赞数。
"""
import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]


def likes_now(h):
    w = json_of(h.get(f"/api/works/{wid}")) or {}
    work = w.get("work") or w
    return work


base = likes_now(Http(cfg, tag="chk"))
log(f"开始时点赞数: {base.get('likes')}")

for r in load_accounts():
    h = Http(cfg, tag="like", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            continue
        before = likes_now(h)
        n0 = before.get("likes")
        liked = before.get("liked")
        if liked is True:
            log(f"{r['name']}: 已赞，跳过")
            time.sleep(1)
            continue
        resp = h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
        after = likes_now(h)
        n1 = after.get("likes")
        ok = (n1 or 0) >= (n0 or 0)
        if not ok:  # 误取消，补回来
            h._do("POST", h._url(f"/api/works/{wid}/vote"), json={"value": 1})
            after = likes_now(h)
            n1 = after.get("likes")
        log(f"{r['name']}: liked={liked} {n0} -> {n1} ({resp.status_code})")
    except Exception as e:
        log(f"{r['name']}: EXC {e}")
    time.sleep(1.2)

log(f"结束时点赞数: {likes_now(Http(cfg, tag='chk')).get('likes')}")
