"""检查评论重复：同作者多次、同内容多次。"""
import json

from vh_lib import Http, load_config

cfg = load_config()
h = Http(cfg, tag="dup")
rows = []
page = 1
while page <= 5:
    data = h.get(f"/api/works/{cfg['work_id']}/comments?page={page}&limit=50")
    j = data.json() if hasattr(data, "json") else json.loads(data.text)
    items = j.get("comments") or j.get("items") or []
    if not items:
        break
    rows.extend(items)
    if len(items) < 50:
        break
    page += 1

print("总评论", len(rows))
by_name = {}
by_text = {}
for r in rows:
    u = r.get("user") or {}
    name = u.get("name", "?")
    text = (r.get("content") or "").strip()
    by_name.setdefault(name, []).append(text)
    by_text.setdefault(text, []).append(name)

print("\n同作者多条：")
for n, ts in by_name.items():
    if len(ts) > 1:
        print(f"  {n}: {len(ts)} 条 -> {ts}")

print("\n同内容多条：")
for t, ns in by_text.items():
    if len(ns) > 1:
        print(f"  {t!r}: {ns}")
