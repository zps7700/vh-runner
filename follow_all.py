"""让全部账号关注作者（奶蛙）。"""
from __future__ import annotations

import time

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, load_config, log

CREATOR = "PIMuAxOGa9OqjkLVN-gI3"


def main() -> None:
    cfg = load_config()
    ok = fail = 0
    for acc in load_accounts():
        h = Http(cfg, tag="follow", proxy=acc.get("proxy"))
        try:
            if not ensure_login(h, acc):
                log(f"{acc['name']}: 登录失败")
                fail += 1
                continue
            r = h.post(f"/api/creators/{CREATOR}/follow")
            good = r.status_code == 200 and '"following":true' in r.text.replace(" ", "")
            log(f"{acc['name']}: {r.status_code} {r.text[:60]} {'OK' if good else 'NG'}")
            ok += 1 if good else 0
            fail += 0 if good else 1
        except Exception as e:
            log(f"{acc['name']}: EXC {e}")
            fail += 1
        time.sleep(1.5)
    log(f"关注完成 ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
