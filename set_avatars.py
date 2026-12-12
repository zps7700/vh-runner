# -*- coding: utf-8 -*-
"""给账号配“像真人”的头像：直接用作品自己的截图/封面（同域 assets.gamesvibe.app），
粉丝拿游戏截图当头像是最常见的，也不像图库假脸。

用法: python set_avatars.py            # 给还没头像的号按顺序配一张
      python set_avatars.py --reshuffle  # 全部重配
"""
import argparse
import json
import os
import re
import random

from vh_lib import Http, json_of, load_config, log

POOL_FILE = os.path.join("data", "avatar_pool.json")


def build_pool(cfg: dict) -> list[str]:
    """从作品页里抓截图/封面当头像池。"""
    h = Http(cfg, tag="pool")
    html = h.get(f"/works/{cfg['work_id']}").text
    urls = sorted(set(re.findall(r'https://assets\.gamesvibe\.app/media/(?:screenshots|avatars|covers)/[^\s"\\\']+', html)))
    keep = [u for u in urls if "payment-codes" not in u]
    # 作者本人头像不用（用它就露馅了）
    keep = [u for u in keep if "aYi8iR1LXS6Ph0FSS4cFq20Lgn6X0WW6" not in u]
    json.dump(keep, open(POOL_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return keep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reshuffle", action="store_true")
    a = ap.parse_args()

    cfg = load_config()
    pool = build_pool(cfg)
    log(f"头像池 {len(pool)} 张：")
    for u in pool:
        print("   ", u.split("/")[-1][:24], u.split("/")[3])

    path = os.path.join("data", "accounts.jsonl")
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    random.shuffle(pool)
    for i, acc in enumerate(rows):
        if acc.get("avatar") and not a.reshuffle:
            continue
        url = pool[i % len(pool)]
        h = Http(cfg, tag="avatar")
        for k, v in (acc.get("cookies") or {}).items():
            try:
                h.s.cookies.set(k, v, domain="gamesvibe.app", path="/")
            except Exception:
                h.s.cookies.set(k, v)
        r = h.post("/api/auth/update-user", json_body={"image": url})
        try:
            me = json_of(h.get("/api/auth/get-session")).get("user", {}) or {}
        except Exception:
            me = {}
        acc["avatar"] = me.get("image") or (url if r.status_code == 200 else None)
        log(f"{acc['name']} -> {r.status_code} {str(acc['avatar'])[:80]}")

    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    log("已写回 accounts.jsonl")


if __name__ == "__main__":
    main()
