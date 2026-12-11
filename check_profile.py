# -*- coding: utf-8 -*-
"""看一下作息曲线的实际分布：一天 60 个动作落在各小时多少。"""
import json
from collections import Counter
from datetime import datetime

from vh_lib import plan_times

with open("config.json", encoding="utf-8") as f:
    cfg = json.load(f)

pts = plan_times(60, cfg["hours_weight"], 24.0)
c = Counter(datetime.fromtimestamp(t).hour for t in pts)
for h in range(24):
    print(f"{h:02d}:00 {'#' * c.get(h, 0)} {c.get(h, 0)}")
