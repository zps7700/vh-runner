"""按 data/rename_targets.json 改云端账号的名字/头像（读 maker 缓存里的账号）。"""
import json
import os
from pathlib import Path

from post_reviews import ensure_login
from vh_lib import Http, json_of, load_config, log

cfg = load_config()


def load_all() -> list[dict]:
    seen, rows = set(), []
    for p in ("data/accounts.jsonl", "acct/accounts.jsonl"):
        if not os.path.exists(p):
            continue
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except Exception:
                continue
            k = e.get("email") or e.get("name")
            if k and k not in seen:
                seen.add(k)
                rows.append(e)
    return rows


targets = json.load(open("data/rename_targets.json", encoding="utf-8")) if Path("data/rename_targets.json").exists() else []
rows = load_all()
print("账号总数", len(rows), "目标", len(targets))

for t in targets:
    match = t.get("match")
    row = next((r for r in rows if r.get("name") == match), None)
    if not row:
        print(f"跳过 {match}: 没这个账号")
        continue
    h = Http(cfg, tag="ren3", proxy=row.get("proxy"))
    if not ensure_login(h, row):
        print(f"{match}: 登录失败")
        continue
    body = {"name": t["name"], "image": t["image"]}
    resp = h.post("/api/auth/update-user", json_body=body)
    me = json_of(h.get("/api/auth/get-session")).get("user") or {}
    print(f"{match} -> {resp.status_code} 现名={me.get('name')} 头像={me.get('image')}")
    row["name"] = me.get("name") or t["name"]
    row["avatar"] = me.get("image") or t["image"]

# 只换头像（不动名字）：data/avatar_targets.json = {"名字": "图片url"}
apath = Path("data/avatar_targets.json")
if apath.exists():
    av = json.load(open(apath, encoding="utf-8"))
    for match, image in av.items():
        row = next((r for r in rows if r.get("name") == match), None)
        if not row:
            print(f"跳过头像 {match}: 没这个账号")
            continue
        h = Http(cfg, tag="ava3", proxy=row.get("proxy"))
        if not ensure_login(h, row):
            print(f"{match}: 登录失败")
            continue
        resp = h.post("/api/auth/update-user", json_body={"image": image})
        me = json_of(h.get("/api/auth/get-session")).get("user") or {}
        print(f"{match} 头像 -> {resp.status_code} {me.get('image')}")
        row["avatar"] = me.get("image") or image

Path("data/accounts.jsonl").write_text(
    "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
)
print("done")
