"""把指定账号改名 + 换一个没人用过的头像。"""
import json
import sys
from pathlib import Path

from post_reviews import ensure_login, load_accounts
from vh_lib import Http, json_of, load_config, log

TARGET = sys.argv[1] if len(sys.argv) > 1 else "奶家军老李"
NEW_NAME = sys.argv[2] if len(sys.argv) > 2 else "老李摸鱼中"
NEW_AVATAR = sys.argv[3] if len(sys.argv) > 3 else "https://randomuser.me/api/portraits/men/32.jpg"

cfg = load_config()
rows = load_accounts()
used = {r.get("avatar") for r in rows if r.get("avatar")}
if NEW_AVATAR in used:
    raise SystemExit(f"头像已被占用: {NEW_AVATAR}")

row = next((r for r in rows if r["name"] == TARGET), None)
if not row:
    raise SystemExit(f"没找到账号 {TARGET}")

h = Http(cfg, tag="rename", proxy=row.get("proxy"))
if not ensure_login(h, row):
    raise SystemExit("登录失败")

resp = h.post("/api/auth/update-user", json_body={"name": NEW_NAME, "image": NEW_AVATAR})
me = json_of(h.get("/api/auth/get-session")).get("user") or {}
log(f"{TARGET} -> {resp.status_code} 现名={me.get('name')} 头像={me.get('image')}")

row["name"] = me.get("name") or NEW_NAME
row["avatar"] = me.get("image") or NEW_AVATAR
p = Path("data/accounts.jsonl")
p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
print("已写回 accounts.jsonl")
