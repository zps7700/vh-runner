"""按 data/rename_plan.json 改账号昵称：{旧名: 新名}。"""
from __future__ import annotations

import json
import os

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def main() -> None:
    cfg = load_config()
    plan_path = os.path.join(DATA, "rename_plan.json")
    if os.path.exists(plan_path):
        plan = json.load(open(plan_path, encoding="utf-8"))
    else:
        plan = {"奶家军老六": "巷口摸鱼的"}
        log("用内置改名计划")
    rows = load_accounts()
    changed = 0
    for r in rows:
        new = plan.get(r["name"])
        if not new:
            continue
        h = Http(cfg, tag="rename", proxy=r.get("proxy"))
        if not ensure_login(h, r):
            log(f"{r['name']}: 登录失败")
            continue
        resp = h.post("/api/auth/update-user", json_body={"name": new})
        me = json_of(h.get("/api/auth/get-session")).get("user") or {}
        now = me.get("name")
        ok = now == new
        log(f"{r['name']} -> {new}: {resp.status_code} 现名={now} {'OK' if ok else 'NG'}")
        if ok:
            r["name"] = new
            changed += 1

    path = os.path.join(DATA, "accounts.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    log(f"改名完成 {changed} 个，accounts.jsonl 已更新")


if __name__ == "__main__":
    main()
