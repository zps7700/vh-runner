# -*- coding: utf-8 -*-
"""云端切片执行器 v3：多线程并行，按「每天总量」而不是占比来发动作。

角色线程（互不干扰，各自循环到本段结束）：
  - view  ×3：匿名访问作品页，每 40~150 秒一次
  - play  ×3：匿名对局，每局 4~9 分钟，心跳保活
  - engage×1：用账号点赞 / 发评论（点赞每个号一天一次）
  - grow  ×1：只给「发过评论」的账号养等级

每天上限写在 config.json 的 daily 里，跨切片用 data/counter.json 计数（按 UTC 日期）。
  views 500 / plays 150 / likes 不限（受账号数限制）/ reviews 3
"""
from __future__ import annotations

import argparse
import json
import os
import random
import threading
import time

from post_reviews import ACTIONS, ensure_login, load_accounts, save_accounts
from vh_lib import CsvLog, Http, json_of, load_config, log

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
COMMENTED = os.path.join(DATA, "commented.json")
COUNTER = os.path.join(DATA, "counter.json")
LOCK = threading.Lock()
CURRENT_DAY = time.strftime("%Y-%m-%d", time.gmtime())


def commented_names() -> set:
    try:
        return set(json.load(open(COMMENTED, encoding="utf-8")).get("names", []))
    except Exception:
        return set()


def _read_counter() -> dict:
    try:
        j = json.load(open(COUNTER, encoding="utf-8"))
    except Exception:
        j = {}
    if j.get("day") != CURRENT_DAY:
        j = {"day": CURRENT_DAY, "view": 0, "play": 0, "like": 0, "review": 0}
    return j


def bump(kind: str, cap: int | None) -> bool:
    """占一个名额；到上限返回 False。"""
    with LOCK:
        j = _read_counter()
        if cap is not None and j.get(kind, 0) >= cap:
            return False
        j[kind] = j.get(kind, 0) + 1
        json.dump(j, open(COUNTER, "w", encoding="utf-8"), ensure_ascii=False)
        return True


def left(kind: str, cap: int) -> int:
    with LOCK:
        return max(0, cap - _read_counter().get(kind, 0))


def daily_caps(cfg: dict) -> tuple[int, int, int, int]:
    """当天的 (访问, 游玩, 评论, 点赞) 上限；daily_plan 按天递减，末尾值长期稳态。"""
    daily = cfg.get("daily", {})
    fallback = (
        int(daily.get("views", 500)),
        int(daily.get("plays", 150)),
        int(daily.get("reviews", 1)),
        int(daily.get("likes", 1)),
    )
    plan = cfg.get("daily_plan") or {}
    seq = plan.get("plan") or []
    if not seq:
        return fallback
    from datetime import date

    try:
        y, m, d = [int(x) for x in str(plan.get("from", "2026-12-12")).split("-")]
        idx = (date.today() - date(y, m, d)).days
    except Exception:
        idx = 0
    idx = max(0, min(idx, len(seq) - 1))
    row = seq[idx]
    return int(row[0]), int(row[1]), int(row[2]), int(row[3])


def like_cap(cfg: dict) -> int:
    return daily_caps(cfg)[3]


def anonymous_play(h: Http, cfg: dict, lo: int = 240, hi: int = 560) -> bool:
    j = json_of(h.play_start())
    tok = j.get("sessionToken")
    if not tok:
        return False
    hold = random.randint(lo, hi)
    hb = cfg["play"].get("heartbeat_seconds", [60, 120])
    t0 = time.time()
    next_hb = t0 + random.uniform(float(hb[0]), float(hb[1]))
    while time.time() - t0 < hold:
        now = time.time()
        if now >= next_hb:
            try:
                h.play_heartbeat(tok)
            except Exception:
                pass
            next_hb = now + random.uniform(float(hb[0]), float(hb[1]))
        time.sleep(min(3.0, max(0.3, hold - (time.time() - t0))))
    r = h.play_session(tok, int(max(30, time.time() - t0)))
    return r.status_code == 200


def worker_view(cfg, logbook, deadline, cap):
    while time.time() < deadline - 45 and left("view", cap) > 0:
        try:
            if not bump("view", cap):
                break
            h = Http(cfg, tag="view")
            try:
                h.warm_page(f"/works/{cfg['work_id']}")
            except Exception:
                pass
            time.sleep(random.uniform(6, 22))
            h.view()
            logbook.write(kind="view", status=200, counted=1, total="", note="slice")
        except Exception as e:
            log(f"view 失败：{e}")
        time.sleep(random.uniform(40, 150))


def worker_play(cfg, logbook, deadline, cap):
    while time.time() < deadline - 120 and left("play", cap) > 0:
        try:
            h = Http(cfg, tag="play")
            room = int(max(240, min(900, deadline - time.time() - 90)))
            if anonymous_play(h, cfg, 240, room):
                if not bump("play", cap):
                    break
                logbook.write(kind="play", status=200, counted="", total="", note="slice")
            else:
                logbook.write(kind="play", status="fail", counted="", total="", note="slice")
        except Exception as e:
            log(f"play 失败：{e}")
        time.sleep(random.uniform(30, 150))


def run_action(action: str, cfg: dict, acc: dict, logbook: CsvLog) -> bool:
    """执行动作并把 reviewed/liked/favorited 等状态写回账号文件，避免重复点把赞点没了。"""
    ok = ACTIONS[action](cfg, acc, False, logbook)
    rows = load_accounts()
    for r in rows:
        if r.get("email") == acc.get("email"):
            for k in ("reviewed", "review_at", "liked", "favorited", "last_grow"):
                if k in acc:
                    r[k] = acc[k]
    save_accounts(rows)
    return ok


def worker_engage(cfg, logbook, deadline):
    while time.time() < deadline - 60:
        try:
            rows = load_accounts()
            if not rows:
                break
            acc = random.choice(rows)
            action = random.choices(["like", "review", "browse"], weights=[0.55, 0.25, 0.20])[0]
            if action == "review" and daily_caps(cfg)[2] <= 0:
                action = "like"
            if action == "review":
                # 只让「站上还没评论过」的号去评，双保险：本地标记 + 线上名单
                mine = commented_names()
                fresh = [r for r in rows if r.get("name") not in mine and not r.get("reviewed")]
                if not fresh:
                    action = "like"
                else:
                    acc = random.choice(fresh)
            if action == "like":
                # 只挑「还没点过赞」的号，避免老号重复点被当成取消
                fresh_like = [r for r in rows if not r.get("liked")]
                if not fresh_like:
                    time.sleep(120)
                    continue
                acc = random.choice(fresh_like)
                if not bump("like", like_cap(cfg)):
                    break
            elif action == "review":
                if not bump("review", daily_caps(cfg)[2]):
                    time.sleep(60)
                    continue
            run_action(action, cfg, acc, logbook)
        except Exception as e:
            log(f"engage 失败：{e}")
        time.sleep(random.uniform(45, 180))


TODAY = time.strftime("%Y-%m-%d")


def worker_active(cfg, logbook, deadline):
    """每个号每天一次「真人活动」：登录 → 看作品页 → 真打 3~4 分钟。

    这样账号主页不会全是 0：当天首访 +5、游玩满 3 分钟 +10，一天约 +15 经验。
    """
    while time.time() < deadline - 260:
        try:
            rows = load_accounts()
            rows.sort(key=lambda r: str(r.get("last_active") or ""))
            acc = next((r for r in rows if str(r.get("last_active") or "") != TODAY), None)
            if not acc:
                return
            h = Http(cfg, tag="active", proxy=acc.get("proxy"))
            if not ensure_login(h, acc):
                acc["last_active"] = TODAY
                save_accounts(rows)
                continue
            try:
                h.warm_page(f"/works/{cfg['work_id']}")
            except Exception:
                pass
            time.sleep(random.uniform(8, 25))
            anonymous_play(h, cfg, 200, 280)
            acc["last_active"] = TODAY
            save_accounts(rows)
            logbook.write(kind="active", status="ok", counted="", total="", note=acc["name"])
            log(f"{acc['name']} 今日活动完成（+15 经验左右）")
            time.sleep(random.uniform(30, 90))
        except Exception as e:
            log(f"活动失败：{e}")
            time.sleep(30)


def worker_grow(cfg, logbook, deadline):
    mine = commented_names()
    while time.time() < deadline - 180:
        try:
            rows = [r for r in load_accounts() if r.get("name") in mine]
            if not rows:
                return
            acc = random.choice(rows)
            h = Http(cfg, tag="grow")
            if ensure_login(h, acc):
                anonymous_play(h, cfg, 300, 540)
                logbook.write(kind="grow", status="ok", counted="", total="", note=acc["name"])
        except Exception as e:
            log(f"grow 失败：{e}")
        time.sleep(random.uniform(120, 300))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=26.0)
    a = ap.parse_args()
    cfg = load_config()
    cap_v, cap_p, cap_r, cap_l = daily_caps(cfg)
    deadline = time.time() + a.minutes * 60
    logbook = CsvLog("slice.csv", ["ts", "kind", "status", "counted", "total", "note"])
    log(
        f"切片开始 {a.minutes} 分钟；今日上限 访问 {cap_v} 游玩 {cap_p} 评论 {cap_r} 点赞 {cap_l}；"
        f"剩余 访问 {left('view', cap_v)} 游玩 {left('play', cap_p)}"
    )

    mine = commented_names()
    for acc in load_accounts():
        if acc.get("name") in mine and not acc.get("favorited"):
            try:
                run_action("favorite", cfg, acc, logbook)
            except Exception as e:
                log(f"补收藏失败：{e}")
            time.sleep(random.uniform(8, 25))

    threads = [
        threading.Thread(target=worker_view, args=(cfg, logbook, deadline, cap_v), daemon=True),
        threading.Thread(target=worker_view, args=(cfg, logbook, deadline, cap_v), daemon=True),
        threading.Thread(target=worker_view, args=(cfg, logbook, deadline, cap_v), daemon=True),
    ] + [
        threading.Thread(target=worker_play, args=(cfg, logbook, deadline, cap_p), daemon=True)
        for _ in range(6)
    ] + [
        threading.Thread(target=worker_engage, args=(cfg, logbook, deadline), daemon=True),
        threading.Thread(target=worker_grow, args=(cfg, logbook, deadline), daemon=True),
        threading.Thread(target=worker_active, args=(cfg, logbook, deadline), daemon=True),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=max(5, deadline + 180 - time.time()))
    logbook.close()
    j = _read_counter()
    log(f"切片结束，今日累计 {j}")
    open(os.path.join(DATA, ".slice_done"), "w").write(str(int(time.time())))


if __name__ == "__main__":
    main()
