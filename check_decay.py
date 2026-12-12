"""打印未来 12 天的额度表，确认递减曲线。"""
import json
from datetime import date

import work_slice as w

c = json.load(open("config.json", encoding="utf-8"))
seq = c["daily_plan"]["plan"]
print("日期        访问  游玩  评论  点赞")
for d in range(12):
    idx = min(d, len(seq) - 1)
    v, p, r, l = seq[idx]
    print(f"12/{12 + d:02d}  {v:5d} {p:5d} {r:5d} {l:5d}")
