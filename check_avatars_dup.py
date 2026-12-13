import json
from collections import Counter

rows = [json.loads(l) for l in open("data/accounts.jsonl", encoding="utf-8") if l.strip()]
print("账号数", len(rows))
av = Counter(r.get("avatar") or "" for r in rows)
dup = {k: v for k, v in av.items() if v > 1 and k}
print("重复头像:", dup)
for r in rows:
    print(f"  {r.get('name')}  |  {r.get('avatar') or '(无)'}  |  {r.get('email')}")
