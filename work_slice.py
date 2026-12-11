# -*- coding: utf-8 -*-
"""云端切片执行器：在 GitHub Actions 里跑 15~20 分钟就收工。

一次切片内随机穿插：
  - 匿名访问作品页（view）
  - 匿名开一局并停留 4~9 分钟（play，心跳保活）
  - 用账号打一局养等级（grow）
  - 用账号点赞 / 发评论（engage）
到点（留足结算余量）就退出，下一段由下一个 cron 接着跑。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time

from post_reviews import ACTIONS, ensure_login, load_accounts
from vh_lib import CsvLog, Http, json_of, load_config, log

ROOT = os.path.dirname(os.path.abspath(__file__))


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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=18.0)
    a = ap.parse_args()
    cfg = load_config()
    deadline = time.time() + a.minutes * 60
    logbook = CsvLog("slice.csv", ["ts", "kind", "status", "counted", "total", "note"])
    log(f"切片开始，{a.minutes} 分钟")

    acts = 0
    while time.time() < deadline - 60:
        left = deadline - time.time()
        roll = random.random()
        try:
            if roll < 0.45:
                h = Http(cfg, tag="view")
                try:
                    h.warm_page(f"/works/{cfg['work_id']}")
                except Exception:
                    pass
                time.sleep(random.uniform(6, 22))
                h.view()
                logbook.write(kind="view", status=200, counted=1, total="", note="slice")
                acts += 1
                time.sleep(random.uniform(20, 150))
            elif roll < 0.75 and left > 620:
                h = Http(cfg, tag="play")
                ok = anonymous_play(h, cfg, 240, int(min(560, left - 120)))
                logbook.write(kind="play", status=200 if ok else "fail", counted="", total="", note="slice")
                acts += 1
                time.sleep(random.uniform(30, 180))
            elif roll < 0.93 and left > 420:
                rows = load_accounts()
                if rows:
                    acc = random.choice(rows)
                    h = Http(cfg, tag="grow")
                    if ensure_login(h, acc):
                        anonymous_play(h, cfg, 300, int(min(540, left - 120)))
                        logbook.write(kind="grow", status="ok", counted="", total="", note=acc["name"])
                        acts += 1
                time.sleep(random.uniform(30, 120))
            else:
                rows = load_accounts()
                if rows:
                    acc = random.choice(rows)
                    action = random.choices(["like", "review", "browse"], weights=[0.55, 0.25, 0.20])[0]
                    ACTIONS[action](cfg, acc, False, logbook)
                    acts += 1
                time.sleep(random.uniform(20, 90))
        except Exception as e:
            log(f"动作失败：{e}")
            time.sleep(20)
    logbook.close()
    log(f"切片结束，完成 {acts} 个动作")


if __name__ == "__main__":
    main()
