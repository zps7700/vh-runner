# -*- coding: utf-8 -*-
"""养号：让账号真的打几局（涨经验/等级，也让游玩量更自然）。

用法: python grow_accounts.py --per 3        # 每个号打 3 局
      python grow_accounts.py --per 2 --only 夜宵吃什么
"""
import argparse, json, os, random, time
from vh_lib import Http, json_of, load_config, log, lognormal_seconds

cfg = load_config()
WID = cfg["work_id"]


def play(h: Http, seconds: int) -> bool:
    j = json_of(h.play_start())
    tok = j.get("sessionToken")
    if not tok:
        return False
    t0 = time.time()
    while time.time() - t0 < seconds - random.uniform(2, 8):
        time.sleep(2)
        if int(time.time() - t0) % random.randint(55, 85) == 0:
            try:
                h.post(f"/api/works/{WID}/heartbeat", json_body={"sessionToken": tok})
            except Exception:
                pass
    r = h.play_session(tok, int(time.time() - t0))
    return r.status_code == 200


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=2)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()

    path = os.path.join("data", "accounts.jsonl")
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    for acc in rows:
        if a.only and acc["name"] != a.only:
            continue
        h = Http(cfg, tag="grow", proxy=acc.get("proxy"))
        for k, v in (acc.get("cookies") or {}).items():
            try:
                h.s.cookies.set(k, v, domain="gamesvibe.app", path="/")
            except Exception:
                h.s.cookies.set(k, v)
        if not json_of(h.get("/api/auth/get-session")).get("session"):
            log(f"{acc['name']} 会话失效，跳过")
            continue
        for i in range(a.per):
            secs = max(120, min(420, lognormal_seconds(cfg["play"]["session_seconds"])))
            if play(h, secs):
                log(f"{acc['name']} 第{i+1}局 打了 {secs}s")
            else:
                log(f"{acc['name']} 第{i+1}局 失败")
            time.sleep(random.uniform(20, 90))
    log("养号结束")


if __name__ == "__main__":
    main()
