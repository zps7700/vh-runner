# -*- coding: utf-8 -*-
"""用账号池给作品做"真人行为"：发短评 / 点赞 / 只逛不打。

三种动作按比例混着来（默认 评论 55% / 点赞 35% / 只逛 10%），
点赞比评论多、评论比点赞少，才像真站。

用法：
  python post_reviews.py --count 3                 # 自动混合动作
  python post_reviews.py --count 1 --action review
  python post_reviews.py --count 2 --dry-run       # 只演练不发请求

注意：站上没有删评论接口，发出去就永久留着——文本已按"短、口语、不重复"准备，
      --dry-run 可以先看一遍会发什么。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time

from vh_lib import (CsvLog, DATA, Http, human_gap_seconds, json_of, load_config, log,
                    lognormal_seconds, read_xp)

ACCOUNTS = os.path.join(DATA, "accounts.jsonl")
REVIEWS = os.path.join(DATA, "reviews.json")
USED = os.path.join(DATA, "used_reviews.json")


def load_accounts() -> list[dict]:
    if not os.path.exists(ACCOUNTS):
        return []
    out = []
    for line in open(ACCOUNTS, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def save_accounts(rows: list[dict]) -> None:
    with open(ACCOUNTS, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def rest_now(period: int) -> bool:
    """计数：每 period 次动作歇一次（只逛不点赞不评论）。"""
    path = os.path.join(DATA, "act_rest.json")
    try:
        with open(path, encoding="utf-8") as f:
            n = int(json.load(f).get("n", 0))
    except Exception:
        n = 0
    n += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"n": n}, f)
    return period > 0 and n % period == 0


def used_texts() -> set[str]:
    if os.path.exists(USED):
        try:
            return set(json.load(open(USED, encoding="utf-8")))
        except Exception:
            pass
    return set()


def mark_text(t: str) -> None:
    s = used_texts()
    s.add(t)
    json.dump(sorted(s), open(USED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def restore_cookies(http: Http, cookies: dict) -> None:
    for k, v in (cookies or {}).items():
        try:
            http.s.cookies.set(k, v, domain="gamesvibe.app", path="/")
        except Exception:
            try:
                http.s.cookies.set(k, v)
            except Exception:
                pass


def ensure_login(http: Http, acc: dict) -> bool:
    restore_cookies(http, acc.get("cookies") or {})
    if json_of(http.get("/api/auth/get-session")).get("session"):
        return True
    r = http.post("/api/auth/sign-in/email",
                  json_body={"email": acc["email"], "password": acc["password"], "rememberMe": True})
    if r.status_code != 200:
        log(f"登录失败 {acc['name']}：{r.status_code} {r.text[:120]}")
        return False
    try:
        acc["cookies"] = dict(http.s.cookies.get_dict())
    except Exception:
        pass
    return True


def build_play(http: Http, cfg: dict, seconds: int) -> None:
    """先随便玩一局：账号有游玩记录，后面的评价/点赞才像真的。"""
    j = json_of(http.play_start())
    tok = j.get("sessionToken")
    if not tok:
        return
    t0 = time.time()
    while time.time() - t0 < seconds - random.uniform(3, 10):
        time.sleep(2)
    http.play_session(tok, int(time.time() - t0))


def pick_review(cfg: dict) -> dict:
    bank = json.load(open(REVIEWS, encoding="utf-8"))
    done = used_texts()
    left = [b for b in bank if b["content"] not in done] or bank
    weights = cfg["review"].get("rating_weights", {"5": 0.72, "4": 0.24, "3": 0.04})
    want = random.choices(list(weights.keys()), weights=[float(v) for v in weights.values()])[0]
    pool = [b for b in left if str(b["rating"]) == str(want)] or left
    return random.choice(pool)


def name_commented(http: Http, wid: str, name: str, pages: int = 4):
    """翻评论区，确认这个昵称是否已经评过（以服务端为准）。
    返回 True=已评过，False=确认没评过，None=查不到（保守起见调用方应当跳过发表）。"""
    ok_any = False
    for page in range(1, pages + 1):
        try:
            j = json_of(http.get(f"/api/works/{wid}/comments?page={page}&pageSize=50")) or {}
        except Exception:
            continue
        ok_any = True
        cs = j.get("comments") or []
        if any((c.get("userName") or "") == name for c in cs):
            return True
        if len(cs) < 50:
            return False
    return False if ok_any else None


def act_review(cfg: dict, acc: dict, dry: bool, logbook: CsvLog) -> bool:
    # 一个号只评一条，评过就不再评
    if acc.get("reviewed"):
        log(f"{acc['name']} 已经评过，跳过（同号只评一条）")
        return True
    http = Http(cfg, tag="review", proxy=acc.get("proxy"))
    if not ensure_login(http, acc):
        logbook.write(kind="review", status="login-fail", note=acc["name"])
        return False

    # 以服务端评论区为准：这个号只要已经有评论，就绝不再发（防止缓存丢状态导致重复）
    checked = name_commented(http, cfg["work_id"], acc["name"])
    if checked is None:
        log(f"{acc['name']} 评论区查不到状态，保险起见这条不发")
        logbook.write(kind="review", status="skip-unknown", note=acc["name"])
        return False
    if checked:
        log(f"{acc['name']} 线上已有评论，跳过（同号只评一条）")
        acc["reviewed"] = True
        logbook.write(kind="review", status="skip-exists", note=acc["name"])
        return True

    # 评论里显示的等级是发评那一刻的快照：等级不够就先不打这条，免得评论区全是 Lv.1
    need = int(cfg["review"].get("min_level", 2))
    info = read_xp(http)
    if info:
        lv, xp = info
        if lv < need:
            log(f"{acc['name']} 只有 Lv.{lv}（{xp} 经验），不够 Lv.{need}，这条评论先不发")
            logbook.write(kind="review", status="skip-level", counted=lv, total=xp, note=acc["name"])
            return False

    wid = cfg["work_id"]
    try:
        http.warm_page(f"/works/{wid}")
    except Exception:
        pass
    time.sleep(random.uniform(2, 9))

    rcfg = cfg["review"]
    if random.random() < float(rcfg.get("play_before_review_ratio", 0.5)):
        secs = max(60, min(240, lognormal_seconds(cfg["play"]["session_seconds"])))
        log(f"{acc['name']} 先打一局（约 {secs}s）")
        if not dry:
            try:
                build_play(http, cfg, secs)
            except Exception as e:
                log(f"  试玩失败（不影响发评价）：{e}")

    time.sleep(random.uniform(25, 140))  # 等结算、翻评论的时间

    rv = pick_review(cfg)
    content, rating = rv["content"], int(rv["rating"])
    if dry:
        log(f"[dry] {acc['name']} → {rating}★ {content}")
        return True

    r = http.post(f"/api/works/{wid}/comments", json_body={"content": content, "rating": rating})
    ok = r.status_code == 200
    log(f"评价 -> {r.status_code} {r.text[:80]} | {acc['name']} {rating}★ {content}")
    logbook.write(kind="review", status=r.status_code, counted=rating, total="", note=content[:40])

    if ok:
        mark_text(content)
        acc["reviewed"] = True
        acc["review_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return ok


def act_favorite(cfg: dict, acc: dict, dry: bool, logbook: CsvLog) -> bool:
    """只收藏。收藏是开关，已经收藏过的号不再点。"""
    if acc.get("favorited"):
        return True
    http = Http(cfg, tag="fav", proxy=acc.get("proxy"))
    if not ensure_login(http, acc):
        logbook.write(kind="favorite", status="login-fail", note=acc["name"])
        return False
    try:
        http.warm_page(f"/works/{cfg['work_id']}")
        time.sleep(random.uniform(3, 12))
        if dry:
            log(f"[dry] {acc['name']} 收藏")
            return True
        r = http.post(f"/api/works/{cfg['work_id']}/favorite", json_body={})
        ok = r.status_code == 200 and "true" in r.text
        log(f"收藏 -> {r.status_code} {r.text[:60]} ({acc['name']})")
        logbook.write(kind="favorite", status=r.status_code, counted="", total="", note=acc["name"])
        if ok:
            acc["favorited"] = True
        return ok
    except Exception as e:
        log(f"收藏失败：{e}")
        return False


def ensure_liked(http: Http, wid: str, tries: int = 3) -> bool:
    """/vote 是开关：返回 value=0 说明刚把赞取消，再点一次补上。"""
    for _ in range(tries):
        r = http.post(f"/api/works/{wid}/vote", json_body={"value": 1})
        try:
            j = r.json()
        except Exception:
            j = {}
        val = j.get("value")
        log(f"  点赞 -> {r.status_code} value={val} likes={j.get('likes')}")
        if r.status_code == 200 and val == 1:
            return True
        time.sleep(2)
    return False


def act_like(cfg: dict, acc: dict, dry: bool, logbook: CsvLog) -> bool:
    """只点赞不留言——真实站点上点赞永远比评论多。"""
    if acc.get("liked"):
        log(f"{acc['name']} 已经点过赞，跳过（避免把赞取消掉）")
        return True
    http = Http(cfg, tag="like", proxy=acc.get("proxy"))
    if not ensure_login(http, acc):
        logbook.write(kind="like", status="login-fail", note=acc["name"])
        return False
    try:
        http.warm_page(f"/works/{cfg['work_id']}")
        time.sleep(random.uniform(4, 25))
        if dry:
            log(f"[dry] {acc['name']} 只点赞")
            return True
        ok = ensure_liked(http, cfg["work_id"])
        logbook.write(kind="like", status=200 if ok else 0, counted=1 if ok else 0,
                      total="", note=acc["name"])
        # 点赞成功的人同步收藏（收藏是开关，收藏过就不再点）
        if ok and not acc.get("favorited"):
            try:
                rr = http.post(f"/api/works/{cfg['work_id']}/favorite", json_body={})
                if rr.status_code == 200 and "true" in rr.text:
                    acc["favorited"] = True
                    log(f"  同步收藏 -> {rr.status_code}")
                time.sleep(random.uniform(2, 8))
            except Exception as e:
                log(f"  收藏失败：{e}")
        # 顺手给热评点个赞：真实用户点赞作品的同时也会点评论
        if random.random() < 0.6:
            try:
                cs = json_of(http.get(f"/api/works/{cfg['work_id']}/comments?page=1&pageSize=8")).get("comments", [])
                mine = [c for c in cs if c.get("userName") != acc["name"] and not c.get("isAuthor")]
                for c in random.sample(mine, min(len(mine), random.randint(1, 2))):
                    rr = http.post(f"/api/comments/{c['id']}/vote", json_body={"value": 1})
                    log(f"  评论赞 -> {rr.status_code} {c.get('userName')} likes={json_of(rr).get('likes')}")
                    time.sleep(random.uniform(3, 12))
            except Exception as e:
                log(f"  评论点赞跳过：{e}")
        acc["liked"] = ok
        return ok
    except Exception as e:
        log(f"点赞失败: {e}")
        return False


def act_browse(cfg: dict, acc: dict, dry: bool, logbook: CsvLog) -> bool:
    """路过型：看页面、偶尔打一局短的，不评价不点赞。"""
    http = Http(cfg, tag="browse", proxy=acc.get("proxy"))
    if not ensure_login(http, acc):
        return False
    try:
        http.warm_page(f"/works/{cfg['work_id']}")
        time.sleep(random.uniform(8, 40))
        if dry:
            log(f"[dry] {acc['name']} 只是路过")
            return True
        if random.random() < 0.5:
            build_play(http, cfg, random.randint(40, 150))
        log(f"路过 ({acc['name']})")
        logbook.write(kind="browse", status=200, counted="", total="", note=acc["name"])
        return True
    except Exception:
        return False


ACTIONS = {"review": act_review, "like": act_like, "browse": act_browse, "favorite": act_favorite}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--action", choices=["auto", "review", "like", "browse"], default="auto")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    cfg = load_config()
    rows = load_accounts()
    if a.action == "like":
        todo = [r for r in rows if not r.get("liked")]
    elif a.action == "review":
        todo = [r for r in rows if not r.get("reviewed")]
    else:
        todo = list(rows)
    if not todo:
        log("没有可用账号，先跑 python make_accounts.py --count 2")
        return
    random.shuffle(todo)

    gap = cfg["review"]
    mix = gap.get("action_mix", {"review": 0.55, "like": 0.35, "browse": 0.10})
    logbook = CsvLog("reviews.csv", ["ts", "kind", "status", "counted", "total", "note"])
    done = 0
    n = min(a.count, len(todo))
    for i, acc in enumerate(todo[:n]):
        log(f"[{i+1}/{n}] {acc['name']} ({acc['email']})")
        action = a.action if a.action != "auto" else random.choices(
            list(mix.keys()), weights=[float(v) for v in mix.values()])[0]
        if action != "browse" and rest_now(int(gap.get("rest_every", 5))):
            log("  本轮歇一次（不点赞不评论），只看一眼")
            action = "browse"
        log(f"  本次动作：{action}")
        try:
            if ACTIONS[action](cfg, acc, a.dry_run, logbook):
                done += 1
                save_accounts(rows)
        except Exception as e:
            log(f"出错：{e}")
        if i < n - 1:
            wait = human_gap_seconds(float(gap.get("median_gap_minutes", 22)),
                                     float(gap.get("gap_sigma", 0.95)),
                                     float(gap["min_gap_minutes"]), float(gap["max_gap_minutes"]))
            log(f"下一个动作等 {wait/60:.1f} 分钟")
            time.sleep(wait)
    logbook.close()
    log(f"完成，本轮完成 {done} 个动作")


if __name__ == "__main__":
    main()

