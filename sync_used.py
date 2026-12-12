# -*- coding: utf-8 -*-
"""把站上已经发过的评论同步进 used_reviews.json，避免云端重启后重复发同一句。"""
import json, os

from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]
h = Http(cfg, tag="sync")

seen = set()
page = 1
while page <= 20:
    j = json_of(h.get(f"/api/works/{wid}/comments?page={page}&pageSize=50"))
    items = j.get("comments", []) if isinstance(j, dict) else j or []
    if not items:
        break
    for c in items:
        t = (c.get("content") or "").strip()
        if t:
            seen.add(t)
    if not j.get("hasMore") and len(items) < 50:
        break
    page += 1

path = os.path.join("data", "used_reviews.json")
used = []
if os.path.exists(path):
    try:
        used = [x for x in json.load(open(path, encoding="utf-8")) if isinstance(x, str)]
    except Exception:
        used = []

merged = sorted(set(used) | seen)
json.dump(merged, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log(f"站上评论 {len(seen)} 条，已用清单 {len(used)} → {len(merged)}")
