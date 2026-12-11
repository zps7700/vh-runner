# -*- coding: utf-8 -*-
"""奶蛙突击 数据养护：访问量 + 游玩量 + 平均时长。

用法：
  python farm_traffic.py                     # 按 config.json 额度跑一整天（后台挂）
  python farm_traffic.py --views 40 --plays 8
  python farm_traffic.py --views 0 --plays 6 --hours 2
  python farm_traffic.py --dry-run           # 只打印排程，不发请求
  python farm_traffic.py --loop              # 跑满一天自动续，长期挂机用这个

机制（站点自己的埋点逻辑）：
  POST /api/works/{id}/view        -> 访问量 +1
  POST /api/works/{id}/play        -> 游玩量 +1，返回 sessionToken
  POST /api/works/{id}/heartbeat   -> 在线状态（每 60~110 秒一次）
  POST /api/works/{id}/session     -> 上报本局秒数；服务端取 min(上报值, 开局至今+30)
所以平均时长只能靠真实等待换，脚本老老实实开着会话，长尾自然。

拟真：总量按天浮动（周末更高、偶尔低活跃日）、小时作息曲线、微爆发、
      随机空窗期、每局停留时长对数正态、UA/参照页随机。
"""
from __future__ import annotations

import argparse
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

from vh_lib import (CsvLog, Http, HERE, json_of, load_config, log, lognormal_seconds,
                    noisy_count, plan_times, sleep_until)

STOP = os.path.join(HERE, "STOP")


def do_view(cfg: dict, logbook: CsvLog, dry: bool, tag: str = "view") -> bool:
    h = Http(cfg, tag=tag)
    try:
        if not dry and random.random() < float(cfg["view"].get("warmup_page_ratio", 0.6)):
            h.warm_page(f"/works/{cfg['work_id']}")
            time.sleep(random.uniform(1.2, 6.5))
        if dry:
            log("[dry] view")
            return True
        r = h.view()
        j = json_of(r)
        log(f"访问 -> {r.status_code} counted={j.get('counted')} 累计={j.get('viewCount')}")
        logbook.write(kind="view", status=r.status_code, counted=j.get("counted"),
                      total=j.get("viewCount"), note="")
        return r.status_code == 200
    except Exception as e:
        log(f"访问失败: {e}")
        logbook.write(kind="view", status="err", counted="", total="", note=str(e)[:160])
        return False


def do_play(cfg: dict, logbook: CsvLog, dry: bool, from_view: bool = True) -> bool:
    h = Http(cfg, tag="play")
    try:
        if dry:
            log("[dry] play + 停留会话")
            return True
        # 大多数人是"先看到作品页，再点开始玩"
        if from_view and random.random() < 0.8:
            try:
                h.warm_page(f"/works/{cfg['work_id']}")
                time.sleep(random.uniform(1.5, 7.0))
                h.view()
            except Exception:
                pass

        r = h.play_start()
        j = json_of(r)
        token = j.get("sessionToken") or ""
        if r.status_code != 200 or not token:
            log(f"开局失败 -> {r.status_code} {str(j)[:120]}")
            logbook.write(kind="play", status=r.status_code, counted=j.get("counted"),
                          total=j.get("playCount"), note="no-token")
            return False

        hold = lognormal_seconds(cfg["play"]["session_seconds"])
        # 偶尔一局很长（挂机/中途去倒水），让时长分布有长尾
        if random.random() < 0.07:
            hold = int(min(900, hold * random.uniform(1.4, 1.9)))
        log(f"开局：计划停留 {hold}s（当前游玩量 {j.get('playCount')}）")

        t0 = time.time()
        hb_min, hb_max = cfg["play"].get("heartbeat_seconds", [60, 110])
        next_hb = t0 + random.uniform(float(hb_min), float(hb_max))
        rep_lo, rep_hi = cfg["play"].get("report_before_end_seconds", [3, 18])
        report_at = hold - random.uniform(float(rep_lo), float(rep_hi))

        while True:
            now = time.time()
            if os.path.exists(STOP):
                break
            elapsed = now - t0
            if elapsed >= report_at:
                break
            if now >= next_hb:
                try:
                    h.play_heartbeat(token)
                except Exception:
                    pass
                next_hb = now + random.uniform(float(hb_min), float(hb_max))
            time.sleep(min(2.0, max(0.2, report_at - elapsed)))

        seconds = int(max(20, round(time.time() - t0)))
        r = h.play_session(token, seconds)
        j2 = json_of(r)
        log(f"结算 -> {r.status_code} 计 {j2.get('seconds')}s（上报 {seconds}s）")
        logbook.write(kind="play", status=r.status_code, counted=j2.get("counted"),
                      total=j2.get("seconds"), note=f"reported={seconds}")
        return r.status_code == 200
    except Exception as e:
        log(f"游玩失败: {e}")
        logbook.write(kind="play", status="err", counted="", total="", note=str(e)[:160])
        return False


def run(cfg: dict, views: int, plays: int, hours: float, dry: bool) -> None:
    logbook = CsvLog("traffic.csv", ["ts", "kind", "status", "counted", "total", "note"])
    v_target = noisy_count(views, sigma=0.26)
    p_target = noisy_count(plays, sigma=0.20, lo=0.5, hi=1.6)
    vpts = plan_times(v_target, cfg["hours_weight"], hours, burst_p=0.20, gap_p=0.12)
    ppts = plan_times(p_target, cfg["hours_weight"], hours, burst_p=0.10, gap_p=0.08)
    log(f"排程：访问 {len(vpts)} 次 / 游玩 {len(ppts)} 局（目标 {views}/{plays}），跨度 {hours:.1f}h"
        + ("（dry-run）" if dry else ""))

    vpool = ThreadPoolExecutor(max_workers=int(cfg["view"]["concurrency"]), thread_name_prefix="v")
    ppool = ThreadPoolExecutor(max_workers=int(cfg["play"]["concurrency"]), thread_name_prefix="p")
    futs = []
    try:
        merged = [(t, "v") for t in vpts] + [(t, "p") for t in ppts]
        merged.sort()
        for ts, kind in merged:
            if not sleep_until(ts, STOP):
                log("收到 STOP，收工")
                break
            if kind == "v":
                futs.append(vpool.submit(do_view, cfg, logbook, dry))
            else:
                futs.append(ppool.submit(do_play, cfg, logbook, dry))
    finally:
        for f in futs:
            try:
                f.result()
            except Exception:
                pass
        vpool.shutdown(wait=True)
        ppool.shutdown(wait=True)
        logbook.close()
    log("本轮结束")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--views", type=int, default=None)
    ap.add_argument("--plays", type=int, default=None)
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--loop", action="store_true", help="跑完一轮自动续跑（长期挂机）")
    a = ap.parse_args()

    cfg = load_config()
    while True:
        t_start = time.time()
        v = a.views if a.views is not None else int(cfg["daily"]["views"])
        p = a.plays if a.plays is not None else int(cfg["daily"]["plays"])
        run(cfg, v, p, a.hours, a.dry_run)
        if not a.loop:
            break
        # 一轮 = 一天的量。跑完后等到"当天"结束（带 ±90 分钟抖动）再开下一天，
        # 否则第二天会立刻开始，等于一天跑两天的量。
        cycle = random.uniform(23.0, 25.0) * 3600
        left = cycle - (time.time() - t_start)
        if left < 60:
            left = random.uniform(60, 1800)
        log(f"本轮结束，{left/3600:.1f} 小时后开下一轮")
        time.sleep(left)


if __name__ == "__main__":
    main()
