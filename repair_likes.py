# -*- coding: utf-8 -*-
"""全量修一遍点赞：对每个号保证 value=1，并把标记写回 accounts.jsonl。"""
import json
import random
import time

from post_reviews import ensure_liked, ensure_login, load_accounts, save_accounts
from vh_lib import Http, load_config, log

cfg = load_config()
wid = cfg["work_id"]
rows = load_accounts()
bad = 0
for r in rows:
    h = Http(cfg, tag="fix", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            bad += 1
            continue
        h.warm_page(f"/works/{wid}")
        time.sleep(random.uniform(3, 9))
        ok = ensure_liked(h, wid)
        r["liked"] = ok
        log(f"{r['name']}: liked={ok}")
        if not ok:
            bad += 1
    except Exception as e:
        log(f"{r['name']}: {e}")
        bad += 1
    time.sleep(random.uniform(2, 6))

save_accounts(rows)
log(f"完成，失败 {bad}/{len(rows)}")
print(json.dumps([{"name": r["name"], "liked": r.get("liked")} for r in rows], ensure_ascii=False))
