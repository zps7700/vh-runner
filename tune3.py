# -*- coding: utf-8 -*-
"""作息曲线细化：白天/晚间主力，凌晨几乎停。"""
import json

PROFILE = {
    0: 0.22, 1: 0.14, 2: 0.08, 3: 0.05, 4: 0.05, 5: 0.08, 6: 0.18, 7: 0.40,
    8: 0.80, 9: 1.00, 10: 1.05, 11: 1.10, 12: 1.30, 13: 1.05, 14: 0.95, 15: 0.95,
    16: 1.00, 17: 1.12, 18: 1.28, 19: 1.60, 20: 1.80, 21: 1.85, 22: 1.50, 23: 0.70,
}

with open("config.json", encoding="utf-8") as f:
    c = json.load(f)
c["hours_weight"] = {str(k): v for k, v in PROFILE.items()}
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
print("ok", round(sum(PROFILE.values()), 2))
