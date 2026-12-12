# -*- coding: utf-8 -*-
"""拉取站上评论，记录「发过评论的 userId / userName」到 data/commented.json。

规则：只有发过评论的账号才需要养等级（grow），其余账号只做访问 / 游玩 / 点赞。
"""
import json
import os

from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]
h = Http(cfg, tag="commented")

uids, names = set(), set()
page = 1
while page <= 30:
    j = json_of(h.get(f"/api/works/{wid}/comments?page={page}&pageSize=50"))
    items = j.get("comments", []) if isinstance(j, dict) else (j or [])
    if not items:
        break
    for c in items:
        u = (c.get("userId") or "").strip()
        n = (c.get("userName") or "").strip()
        if u:
            uids.add(u)
        if n:
            names.add(n)
    if not j.get("hasMore") and len(items) < 50:
        break
    page += 1

path = os.path.join("data", "commented.json")
old = {"uids": [], "names": []}
if os.path.exists(path):
    try:
        old = json.load(open(path, encoding="utf-8"))
    except Exception:
        old = {"uids": [], "names": []}

out = {
    "uids": sorted(set(old.get("uids", [])) | uids),
    "names": sorted(set(old.get("names", [])) | names),
}
json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log(f"站上评论作者 {len(names)} 个，累计 {len(out['names'])} 个")
