# -*- coding: utf-8 -*-
"""日常互动循环：点赞 / 评论 / 只逛，按人类间隔持续一整天。

每日上限（config.daily）：likes、reviews；每 5 次动作歇一次。
评论受 Lv.2 门槛限制（post_reviews.act_review 内部判断）。
"""
from __future__ import annotations

import json
import os
import random
import time
from datetime import datetime

from post_reviews import ACTIONS, load_accounts, save_accounts
from vh_lib import CsvLog, DATA, Http, human_gap_seconds, load_config, log

STOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "STOP")
DAYFILE = os.path.join(DATA, "engage_day.json")


def load_day() -> dict:
    try:
        with open(DAYFILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    today = datetime.now().strftime("%Y-%m-%d")
    if d.get("date") != today:
        d = {"date": today, "likes": 0, "reviews": 0, "rest": 0}
    return d


def save_day(d: dict) -> None:
    with open(DAYFILE, "w", encoding="utf-8") as f:
        json.dump(d, f)


def main() -> None:
    cfg = load_config()
    daily = cfg.get("daily", {})
    rcfg = cfg.get("review", {})
    logbook = CsvLog("engage.csv", ["ts", "kind", "status", "counted", "total", "note"])
    log("互动循环启动")
    while not os.path.exists(STOP):
        day = load_day()
        cap_like = int(daily.get("likes", 14))
        cap_rev = int(daily.get("reviews", 3))
        if day["likes"] >= cap_like and day["reviews"] >= cap_rev:
            time.sleep(600)
            continue

        mix = rcfg.get("action_mix", {"review": 0.22, "like": 0.33, "browse": 0.45})
        action = random.choices(list(mix.keys()), weights=[float(v) for v in mix.values()])[0]
        if action == "like" and day["likes"] >= cap_like:
            action = "browse"
        if action == "review" and day["reviews"] >= cap_rev:
            action = "browse"

        rows = load_accounts()
        if not rows:
            time.sleep(900)
            continue
        acc = random.choice(rows)
        day["rest"] += 1
        if action != "browse" and int(rcfg.get("rest_every", 5)) > 0 and day["rest"] % int(rcfg.get("rest_every", 5)) == 0:
            action = "browse"
        log(f"互动 -> {action} @ {acc['name']}")
        try:
            ok = ACTIONS[action](cfg, acc, False, logbook)
            if ok and action == "like":
                day["likes"] += 1
            if ok and action == "review":
                day["reviews"] += 1
        except Exception as e:
            log(f"互动出错：{e}")
        save_day(day)
        save_accounts(rows)
        wait = human_gap_seconds(float(rcfg.get("median_gap_minutes", 22)),
                                 float(rcfg.get("gap_sigma", 0.95)), 5.0, 150.0)
        log(f"下一个互动等 {wait/60:.1f} 分钟")
        time.sleep(wait)
    logbook.close()


if __name__ == "__main__":
    main()
