import json
from collections import defaultdict

from vh_lib import Http, load_config

cfg = load_config()
h = Http(cfg, tag="dup2")
j = json.loads(h.get(f"/api/works/{cfg['work_id']}/comments?page=1&limit=50").text)
rows = j.get("comments", [])
print("总评论", len(rows))
by_user = defaultdict(list)
by_text = defaultdict(list)
for r in rows:
    by_user[r.get("userName", "?")].append((r.get("content"), r.get("createdAt")))
    by_text[r.get("content", "")].append(r.get("userName"))
print("\n同作者多条：")
for n, ts in by_user.items():
    if len(ts) > 1:
        print("  ", n, len(ts), ts)
print("\n同内容多条：")
for t, ns in by_text.items():
    if len(ns) > 1:
        print("  ", t, ns)
print("\n按时间：")
for r in rows:
    print("  ", r.get("createdAt"), r.get("userName"), "|", r.get("content"))
