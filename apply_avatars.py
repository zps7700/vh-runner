"""按 data/avatars_online.json 重新设置头像；值为空串表示清空头像（回到默认无头像）。"""
from __future__ import annotations

import json
import os
import sys

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def main() -> None:
    cfg = load_config()
    plan = json.load(open(os.path.join(DATA, "avatars_online.json"), encoding="utf-8"))
    seen = []
    for acc in load_accounts():
        name = acc["name"]
        if name not in plan:
            continue
        want = (plan[name] or "").strip()
        h = Http(cfg, tag="av", proxy=acc.get("proxy"))
        if not ensure_login(h, acc):
            log(f"{name} 登录失败，跳过")
            continue
        r = h.post("/api/auth/update-user", json_body={"image": want})
        me = json_of(h.get("/api/auth/get-session")).get("user") or {}
        now = (me.get("image") or "").strip()
        ok = now == want
        seen.append((name, "空头像" if not want else "外链", ok, now[:60]))
        log(f"{name}: {'清空' if not want else want[:48]} -> {r.status_code} {'OK' if ok else '未生效'}")

    print()
    for row in seen:
        print(" | ".join(str(x) for x in row))
    print("完成", len(seen))


if __name__ == "__main__":
    sys.exit(main())
