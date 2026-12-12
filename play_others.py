# -*- coding: utf-8 -*-
"""让每个账号去玩别人的作品 ≥3 分钟，赚经验（+10/部，每天最多 3 部），并把等级拉起来。"""
import json
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

from post_reviews import ensure_login, load_accounts
from vh_lib import DATA, Http, json_of, load_config, log, read_xp, level_of

cfg = load_config()
wid = cfg["work_id"]
STATE = os.path.join(DATA, "others_played.json")
DAY = time.strftime("%Y-%m-%d")

state = {"day": DAY, "done": {}}
if os.path.exists(STATE):
    try:
        s = json.load(open(STATE, encoding="utf-8"))
        if s.get("day") == DAY:
            state = s
    except Exception:
        pass


def save_state():
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)


def other_works(n: int = 12) -> list[str]:
    h = Http(cfg, tag="list")
    items = json_of(h.get("/api/works?q=" + "%E5%A5%B6")) or {}
    items = items.get("items") or []
    ids = [i.get("id") for i in items if i.get("id") and i.get("id") != wid]
    random.shuffle(ids)
    return ids[:n]


def play_one(acc: dict, target_wid: str) -> tuple[str, str]:
    c2 = dict(cfg)
    c2["work_id"] = target_wid
    h = Http(c2, tag="xp", proxy=acc.get("proxy"))
    try:
        if not ensure_login(h, acc):
            return acc["name"], "登录失败"
        h.warm_page(f"/works/{target_wid}")
        j = json_of(h.play_start()) or {}
        tok = j.get("sessionToken") or j.get("token")
        if not tok:
            return acc["name"], f"开局失败 {j}"
        time.sleep(random.uniform(80, 130))
        h.play_heartbeat(tok)
        time.sleep(random.uniform(90, 130))
        t0 = time.time()
        h.play_session(tok, int(200 + random.uniform(0, 40)))
        time.sleep(1)
        got = read_xp(h)
        lv = f"Lv{got[0]}({got[1]})" if got else "?"
        return acc["name"], f"玩了 {target_wid[:8]} @{int(time.time()-t0)}s {lv}"
    except Exception as e:
        return acc["name"], f"EXC {e}"


rows = load_accounts()
targets = [w for w in other_works(20)]
log(f"账号 {len(rows)}，候选作品 {len(targets)}")

todo = [r for r in rows if not state["done"].get(r["name"])]
plan = [(r, targets[i % len(targets)]) for i, r in enumerate(todo)]

with ThreadPoolExecutor(max_workers=7) as ex:
    futs = [ex.submit(play_one, r, w) for r, w in plan]
    for f in futs:
        name, msg = f.result()
        log(f"{name}: {msg}")
        if "Lv" in msg or "玩了" in msg:
            state["done"][name] = True
            save_state()

log("--- 等级总览 ---")
for r in rows:
    h = Http(cfg, tag="xpr", proxy=r.get("proxy"))
    try:
        if not ensure_login(h, r):
            continue
        got = read_xp(h)
        if got:
            log(f"{r['name']}: Lv{got[0]} 经验 {got[1]}（阈值 50→Lv2 / 150→Lv3 / 300→Lv4）")
    except Exception as e:
        log(f"{r['name']}: {e}")
