# -*- coding: utf-8 -*-
"""以站上真实评论区为准，重设 reviewed 标记（谁真评过就是 True）。"""
import json

from vh_lib import Http, json_of, load_config

cfg = load_config()
h = Http(cfg, tag="sync")
cs = json_of(h.get(f"/api/works/{cfg['work_id']}/comments?page=1&pageSize=80")).get("comments", [])
site = {c.get("userName") for c in cs}

p = "data/accounts.jsonl"
rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
for r in rows:
    r["reviewed"] = r.get("name") in site
with open(p, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
for r in rows:
    print(f"{r['name']:<10} reviewed={r['reviewed']}")
print("站上评论者：", sorted(site))
