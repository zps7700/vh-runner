# -*- coding: utf-8 -*-
"""注册"看起来像真人"的 VibeHub 账号（用于发评价/点赞）。

流程：mail.tm 建邮箱 → /api/auth/sign-up/email（必须带协议版本号）→ 收验证信
     → /api/auth/verify-email → /api/auth/sign-in/email 拿会话 → 落盘 data/accounts.jsonl

用法：
  python make_accounts.py --count 3
  python make_accounts.py --count 1 --name 夜航船
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import string
import time

import requests

from vh_lib import HERE, DATA, Http, json_of, load_config, log, pick_proxy

ACCOUNTS = os.path.join(DATA, "accounts.jsonl")
MAIL_API = "https://api.mail.tm"
LEGAL = {"terms": "2026-08-01", "privacy": "2026-08-01"}


# ------------------------------------------------------------------ 工具
def rand_pw() -> str:
    base = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(12))
    return base + random.choice("#!@$%") + str(random.randint(10, 99))


def load_used_names() -> set[str]:
    used = set()
    if os.path.exists(ACCOUNTS):
        for line in open(ACCOUNTS, encoding="utf-8"):
            try:
                used.add(json.loads(line)["name"])
            except Exception:
                pass
    return used


def append_account(rec: dict) -> None:
    with open(ACCOUNTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def cookie_dict(sess) -> dict:
    try:
        return dict(sess.cookies.get_dict())
    except Exception:
        out = {}
        try:
            for c in sess.cookies.jar:
                out[c.name] = c.value
        except Exception:
            pass
        return out


# ------------------------------------------------------------------ mail.tm
def new_mailbox() -> dict:
    s = requests.Session()
    dom = s.get(f"{MAIL_API}/domains", timeout=25).json()
    domains = [d["domain"] for d in dom.get("hydra:member", [])]
    domain = domains[0] if domains else "euploading.com"
    addr = "u" + "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(9)) + "@" + domain
    pw = "Mp" + "".join(random.choice(string.ascii_letters + string.digits) for _ in range(10))
    r = s.post(f"{MAIL_API}/accounts", json={"address": addr, "password": pw}, timeout=25)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"mail.tm 建箱失败 {r.status_code} {r.text[:120]}")
    tok = s.post(f"{MAIL_API}/token", json={"address": addr, "password": pw}, timeout=25).json()["token"]
    return {"addr": addr, "pw": pw, "token": tok}


def wait_verify_token(box: dict, timeout: int = 420) -> str | None:
    h = {"Authorization": "Bearer " + box["token"]}
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            msgs = requests.get(f"{MAIL_API}/messages", headers=h, timeout=25).json().get("hydra:member", [])
        except Exception:
            msgs = []
        for m in msgs:
            try:
                d = requests.get(f"{MAIL_API}/messages/{m['id']}", headers=h, timeout=25).json()
            except Exception:
                continue
            raw = (d.get("text") or "") + json.dumps(d.get("html") or [], ensure_ascii=False)
            raw = raw.replace("&amp;", "&")
            mm = re.search(r"https://gamesvibe\.app/api/auth/verify-email\?token=([A-Za-z0-9_\-\.]+)", raw)
            if mm:
                return mm.group(1)
        time.sleep(6)
    return None


# ------------------------------------------------------------------ vibehub
def signup(http: Http, email: str, pw: str, name: str):
    body = {
        "email": email, "password": pw, "name": name,
        "callbackURL": "https://gamesvibe.app/login?verified=1",
        "registrationTermsVersion": LEGAL["terms"],
        "registrationPrivacyVersion": LEGAL["privacy"],
    }
    r = http.post("/api/auth/sign-up/email", json_body=body)
    return r


def verify(http: Http, token: str):
    url = f"{http.base}/api/auth/verify-email?token={token}&callbackURL=/login?verified=1"
    return http._do("GET", url, headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})


def signin(http: Http, email: str, pw: str):
    return http.post("/api/auth/sign-in/email", json_body={"email": email, "password": pw, "rememberMe": True})


# 头像池：直接用本作品截图当头像（粉丝用游戏截图当头像很常见，也不像图库假脸）
_POOL: list[str] = []


def polish_profile(http: Http, cfg: dict) -> None:
    """每个新号都配一张头像，避免评论区出现一刀切的默认头像。"""
    global _POOL
    if not _POOL:
        try:
            from set_avatars import build_pool

            _POOL = build_pool(cfg)
        except Exception:
            _POOL = []
    if not _POOL:
        return
    try:
        r = http.post("/api/auth/update-user", json_body={"image": random.choice(_POOL)})
        log(f"  头像 -> {r.status_code}")
    except Exception:
        pass
    try:  # 顺手关注作者，粉丝数跟着涨
        r = http.post("/api/creators/PIMuAxOGa9OqjkLVN-gI3/follow")
        log(f"  关注作者 -> {r.status_code} {r.text[:40]}")
    except Exception:
        pass


# ------------------------------------------------------------------ main
def make_one(cfg: dict, name: str) -> dict | None:
    box = new_mailbox()
    px = pick_proxy(cfg)
    http = Http(cfg, tag="acct", proxy=px)
    pw = rand_pw()
    r = signup(http, box["addr"], pw, name)

    for attempt in range(4):
        if r.status_code == 200:
            break
        txt = r.text[:200]
        if r.status_code == 429:
            wait = random.uniform(480, 1500)
            log(f"注册被限流，等 {wait/60:.1f} 分钟后重试（{name}）")
            time.sleep(wait)
        elif "用户协议" in txt or "协议" in txt:
            log(f"协议版本号过期，需要更新 LEGAL：{txt}")
            return None
        else:
            log(f"注册失败 {r.status_code} {txt}")
            return None
        r = signup(http, box["addr"], pw, name)
    if r.status_code != 200:
        log(f"注册最终失败：{name}")
        return None

    log(f"账号已建：{name} <{box['addr']}>，等验证邮件…")
    vt = wait_verify_token(box)
    if not vt:
        log("没等到验证邮件，跳过")
        return None
    vr = verify(http, vt)
    log(f"邮箱验证 -> {vr.status_code}")

    sr = signin(http, box["addr"], pw)
    j = json_of(sr)
    if sr.status_code != 200:
        log(f"登录失败 {sr.status_code} {sr.text[:120]}")
        return None
    cookies = cookie_dict(http.s)
    polish_profile(http, cfg)
    rec = {
        "name": name, "email": box["addr"], "password": pw,
        "session_token": j.get("token"), "cookies": cookies,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "proxy": px, "reviewed": False, "review_at": None,
    }
    append_account(rec)
    log(f"账号就绪：{name}，会话 cookie {list(cookies.keys())}")
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()

    cfg = load_config()
    names = [n.strip() for n in open(os.path.join(DATA, "names.txt"), encoding="utf-8") if n.strip()]
    used = load_used_names()
    pool = [n for n in names if n not in used]
    random.shuffle(pool)

    gap = cfg["accounts"]
    got = 0
    for i in range(a.count):
        if a.name and i == 0:
            name = a.name
        elif pool:
            name = pool.pop()
        else:
            log("昵称池用完了，去 data/names.txt 补")
            break
        try:
            if make_one(cfg, name):
                got += 1
        except Exception as e:
            log(f"出错：{e}")
        if i < a.count - 1:
            wait = random.uniform(float(gap["min_gap_minutes"]) * 60, float(gap["max_gap_minutes"]) * 60)
            log(f"下个账号等 {wait/60:.1f} 分钟")
            time.sleep(wait)
    log(f"完成，本轮新增 {got} 个账号")


if __name__ == "__main__":
    main()
