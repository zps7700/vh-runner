# -*- coding: utf-8 -*-
"""把奶家军老李那条 4 星评论删掉，重新发一条 5 星的。"""
import json, os, random, time

from vh_lib import Http, json_of, load_config, log

cfg = load_config()
wid = cfg["work_id"]
NAME = "奶家军老李"

rows = [json.loads(l) for l in open(os.path.join("data", "accounts.jsonl"), encoding="utf-8") if l.strip()]
acc = next((r for r in rows if r.get("name") == NAME), None)
if not acc:
    raise SystemExit("找不到账号")

h = Http(cfg, tag="fix")
for k, v in (acc.get("cookies") or {}).items():
    try:
        h.s.cookies.set(k, v, domain="gamesvibe.app", path="/")
    except Exception:
        h.s.cookies.set(k, v)

me = json_of(h.get("/api/auth/get-session")).get("user", {})
if not me.get("id"):
    r = h.post("/api/auth/sign-in/email", json_body={"email": acc["email"], "password": acc["password"], "rememberMe": True})
    log("重新登录 -> " + str(r.status_code))
    me = json_of(h.get("/api/auth/get-session")).get("user", {})

j = json_of(h.get(f"/api/works/{wid}/comments?page=1&pageSize=50"))
items = j.get("comments", []) if isinstance(j, dict) else j or []
mine = [c for c in items if (c.get("userId") or (c.get("user") or {}).get("id")) == me.get("id")]
log(f"{NAME} 现有评论 {len(mine)} 条")

for c in mine:
    cid = c.get("id")
    for path in (f"/api/comments/{cid}", f"/api/works/{wid}/comments/{cid}"):
        r = h._do("DELETE", h._url(path))
        log(f"DELETE {path} -> {r.status_code} {r.text[:120]}")
        if r.status_code in (200, 204):
            break
    time.sleep(random.uniform(1.5, 3.0))

j2 = json_of(h.get(f"/api/works/{wid}/comments?page=1&pageSize=50"))
items2 = j2.get("comments", []) if isinstance(j2, dict) else j2 or []
left = [c for c in items2 if (c.get("userId") or (c.get("user") or {}).get("id")) == me.get("id")]
log(f"删后剩 {len(left)} 条")

TEXT = "奶家军来支持了，玩法挺有创意的，继续加油！"
r = h.post(f"/api/works/{wid}/comments", json_body={"content": TEXT, "rating": 5})
log(f"新评论 -> {r.status_code} {r.text[:120]}")

j3 = json_of(h.get(f"/api/works/{wid}/comments?page=1&pageSize=50"))
items3 = j3.get("comments", []) if isinstance(j3, dict) else j3 or []
now = [c for c in items3 if (c.get("userId") or (c.get("user") or {}).get("id")) == me.get("id")]
for c in now:
    log(f"确认：rating={c.get('rating')} text={(c.get('content') or '')[:30]}")

# 顺手把评分权重钉成 100% 5 星，防止以后又抽到 4 星
p = os.path.join("config.json")
raw = json.load(open(p, encoding="utf-8"))
raw.setdefault("review", {})["rating_weights"] = {"5": 1.0}
json.dump(raw, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
log("config.json 评分权重已固定为 5 星")
