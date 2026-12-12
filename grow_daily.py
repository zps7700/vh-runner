# -*- coding: utf-8 -*-
"""老账号养等级：只靠"真游玩"的时长换经验，跑到 Lv.3~4 就收手。

站内规则（从 /dashboard/experience 拿到的实况）：
  - 经验只来自游玩，点赞/评论不加经验
  - 每部作品每天最多计 30 分钟，经验在会话结束时结算
  - Lv.n 需要 50×n 经验：Lv2=50、Lv3=150、Lv4=300

所以每个号每天最多打约 30 分钟，到 230~320 经验（Lv.3 冲 Lv.4）就停。
"""
from __future__ import annotations

import argparse
import os
import random
import re
import time

from post_reviews import ensure_login, load_accounts, save_accounts
from vh_lib import CsvLog, HERE, Http, json_of, load_config, log, read_xp

STOP = os.path.join(HERE, "STOP")


def play_real(http: Http, cfg: dict, seconds: int) -> bool:
    j = json_of(http.play_start())
    tok = j.get("sessionToken")
    if not tok:
        return False
    hb = cfg["play"].get("heartbeat_seconds", [60, 120])
    t0 = time.time()
    next_hb = t0 + random.uniform(float(hb[0]), float(hb[1]))
    while time.time() - t0 < seconds:
        if os.path.exists(STOP):
            break
        now = time.time()
        if now >= next_hb:
            try:
                http.play_heartbeat(tok)
            except Exception:
                pass
            next_hb = now + random.uniform(float(hb[0]), float(hb[1]))
        time.sleep(min(3.0, max(0.3, seconds - (time.time() - t0))))
    spent = int(max(30, round(time.time() - t0)))
    r = http.play_session(tok, spent)
    return r.status_code == 200


def commented_names() -> set:
    try:
        j = json.load(open(os.path.join("data", "commented.json"), encoding="utf-8"))
        return set(j.get("names", []))
    except Exception:
        return set()


def one_pass(cfg: dict, logbook: CsvLog) -> int:
    mine = commented_names()
    rows = [r for r in load_accounts() if r.get("name") in mine]
    if not rows:
        log("还没有发过评论的账号，本轮不养号")
        return 0
    done = 0
    for acc in rows:
        if os.path.exists(STOP):
            break
        target = int(acc.get("xp_target") or random.randint(230, 320))
        acc["xp_target"] = target
        http = Http(cfg, tag="grow")
        if not ensure_login(http, acc):
            continue
        info = read_xp(http)
        if info:
            lv, xp = info
            log(f"{acc['name']} 当前 Lv.{lv} / {xp} 经验（目标 {target}，Lv.4=300）")
            if xp >= target:
                log(f"{acc['name']} 到目标了，今天不再打")
                acc["last_grow"] = int(time.time())
                save_accounts(rows)
                continue
        else:
            log(f"{acc['name']} 读不到经验，按今天没打过处理")

        # 一天最多算 30 分钟（1800 秒）游玩时长
        budget = random.randint(1350, 1720)
        played = 0
        rounds = 0
        while played < budget and rounds < 4:
            if os.path.exists(STOP):
                break
            secs = min(random.randint(300, 560), budget - played)
            if secs < 120:
                break
            if play_real(http, cfg, secs):
                played += secs
            rounds += 1
            time.sleep(random.uniform(25, 90))
        acc["last_grow"] = int(time.time())
        acc["grow_day"] = acc.get("grow_day", 0) + played
        save_accounts(rows)
        after = read_xp(http)
        log(f"{acc['name']} 打完 {played}s，现在 {after}")
        logbook.write(kind="grow", status="ok", counted=played, total=rounds,
                      note=f"{acc['name']} xp={after}")
        done += 1
        time.sleep(random.uniform(90, 300))
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    logbook = CsvLog("grow.csv", ["ts", "kind", "status", "counted", "total", "note"])
    log("老账号养等级启动（封顶 Lv.3~4）")
    while True:
        n = one_pass(cfg, logbook)
        log(f"本轮处理 {n} 个号")
        if a.once or os.path.exists(STOP):
            break
        time.sleep(random.uniform(3.0, 6.0) * 3600)
    logbook.close()


if __name__ == "__main__":
    main()
