# -*- coding: utf-8 -*-
"""让账号去玩别人的作品（每部 ≥3 分钟，每天最多 3 部，+10 经验/部），把等级推到 Lv2~Lv3。"""
import json
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

from post_reviews import ensure_login, load_accounts
from vh_lib import DATA, Http, json_of, load_config, log, read_xp

cfg = load_config()
wid = cfg["work_id"]
STATE = os.path.join(DATA, "others_played.json")
DAY = time.strftime("%Y-%m-%d")
MAX_PER_DAY = 3

state = {"day": DAY, "count": {}}
if os.path.exists(STATE):
    try:
        s = json.load(open(STATE, encoding="utf-8"))
        if s.get("day") == DAY:
            state = {"day": DAY, "count": s.get("count", {})}
    except Exception:
        pass


def save():
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)


def other_works() -> list[str]:
    h = Http(cfg, tag="list")
    ids = []
    for page in (1, 2):
        try:
            j = json_of(h.get(f"/api/works?page={page}&pageSize=48")) or {}
        except Exception:
            continue
        for it in j.get("items") or []:
            i = it.get("id")
            if i and i != wid:
                ids.append(i)
    random.shuffle(ids)
    return ids


def play_one(acc: dict, target: str) -> tuple[str, str]:
    c2 = dict(cfg)
    c2["work_id"] = target
    h = Http(c2, tag="xp", proxy=acc.get("proxy"))
    try:
        if not ensure_login(h, acc):
            return acc["name"], "登录失败"
        h.warm_page(f"/works/{target}")
        j = json_of(h.play_start()) or {}
        tok = j.get("sessionToken") or j.get("token")
        if not tok:
            return acc["name"], f"开局失败 {str(j)[:80]}"
        time.sleep(random.uniform(85, 120))
        h.play_heartbeat(tok)
        time.sleep(random.uniform(95, 125))
        h.play_session(tok, int(205 + random.uniform(0, 35)))
        got = read_xp(h)
        lv = f"Lv{got[0]}/{got[1]}" if got else "?"
        return acc["name"], f"玩了 {target[:8]} {lv}"
    except Exception as e:
        return acc["name"], f"EXC {e}"


rows = load_accounts()
pool = other_works()
log(f"账号 {len(rows)}，可用他人作品 {len(pool)}")

plan = []
for r in rows:
    need = MAX_PER_DAY - state["count"].get(r["name"], 0)
    for k in range(max(0, need)):
        if pool:
            plan.append((r, pool[(hash(r["name"]) + k) % len(pool)]))

log(f"本轮安排 {len(plan)} 次游玩")
with ThreadPoolExecutor(max_workers=7) as ex:
    for f in [ex.submit(play_one, r, w) for r, w in plan]:
        name, msg = f.result()
        log(f"{name}: {msg}")
        if "玩了" in msg:
            state["count"][name] = state["count"].get(name, 0) + 1
            save()

log("--- 等级总览（Lv2=50 / Lv3=150 / Lv4=300 经验）---")
for r in rows:
    h = Http(cfg, tag="xpr", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            continue
        got = read_xp(h)
        if got:
            log(f"{r['name']}: Lv{got[0]} 经验 {got[1]}")
    except Exception as e:
        log(f"{r['name']}: {e}")
