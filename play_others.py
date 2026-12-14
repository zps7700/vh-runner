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
XP_QUOTA = (cfg.get("xp_quota") or {})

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


def other_works() -> list[tuple[str, int]]:
    """返回 [(作品id, 游玩量)]，只挑已经有很多游玩量的作品，避免把冷门作品的数据顶上去。"""
    h = Http(cfg, tag="list")
    out = []
    for page in (1, 2):
        try:
            j = json_of(h.get(f"/api/works?page={page}&pageSize=48&sort=hot")) or {}
        except Exception:
            continue
        for it in j.get("items") or []:
            i = it.get("id")
            if not i or i == wid:
                continue
            out.append((i, int(it.get("playCount") or 0)))
    out.sort(key=lambda x: -x[1])
    return out[:40]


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

# 等级目标：到目标经验就停，制造 Lv1/Lv2/Lv3 的差异（默认 Lv2=50）
TARGET_FILE = os.path.join(DATA, "xp_targets.json")
targets = {}
if os.path.exists(TARGET_FILE):
    try:
        targets = {k: v for k, v in json.load(open(TARGET_FILE, encoding="utf-8")).items() if not k.startswith("_")}
    except Exception:
        targets = {}

cur_xp = {}
for r in rows:
    h = Http(cfg, tag="xpq", proxy=r.get("proxy"))
    try:
        if ensure_login(h, r):
            got = read_xp(h)
            if got:
                cur_xp[r["name"]] = got[1]
    except Exception:
        pass

log(f"账号 {len(rows)}，可选作品 {len(pool)}（只挑热门，稀释影响）")
log("等级目标: " + ", ".join(f"{n}={targets.get(n, 50)}" for n in cur_xp))

queue = [w for w, _ in pool]
random.shuffle(queue)
plan = []
qi = 0
for r in rows:
    name = r["name"]
    goal = targets.get(name, 50)
    xp_now = cur_xp.get(name, 0)
    if xp_now >= goal:
        log(f"{name}: 经验 {xp_now} 已到目标 {goal}，跳过")
        continue
    quota = XP_QUOTA.get(name, MAX_PER_DAY)
    need = quota - state["count"].get(name, 0)
    for _ in range(max(0, need)):
        if qi >= len(queue):
            break
        plan.append((r, queue[qi]))
        qi += 1

log(f"本轮安排 {len(plan)} 次游玩（作品互不重复）")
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
