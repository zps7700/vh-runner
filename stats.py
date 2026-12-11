# -*- coding: utf-8 -*-
"""看当前数据：访问量 / 游玩量 / 评分 / 点赞，并与上次记录对比。

注意：访问量只能通过站点自己的 /view 接口读到（会 +1），所以每次查都会涨 1，属正常。
"""
from __future__ import annotations

import json
import os

from vh_lib import DATA, Http, json_of, load_config, log

HIST = os.path.join(DATA, "stats_history.json")


def main() -> None:
    cfg = load_config()
    h = Http(cfg, tag="stats")

    q = "?q=" + "%E5%A5%B6%E8%9B%99"  # 奶蛙
    w = {}
    try:
        items = json_of(h.get("/api/works" + q)).get("items", [])
        w = next((i for i in items if i.get("id") == cfg["work_id"]), items[0] if items else {})
    except Exception as e:
        log(f"取作品信息失败：{e}")

    view = json_of(h.view()).get("viewCount")
    cur = {
        "title": w.get("title"),
        "viewCount": view,
        "playCount": w.get("playCount"),
        "rating": w.get("rating"),
        "ratingCount": w.get("ratingCount"),
        "likes": w.get("likes"),
        "hotScore": w.get("hotScore"),
    }
    prev = {}
    if os.path.exists(HIST):
        try:
            prev = json.load(open(HIST, encoding="utf-8"))[-1]
        except Exception:
            prev = {}

    print(f"作品：{cur['title']}")
    for k in ("viewCount", "playCount", "ratingCount", "likes"):
        a, b = cur.get(k), prev.get(k)
        d = f"  (+{a-b})" if isinstance(a, int) and isinstance(b, int) else ""
        print(f"  {k:<12}{a}{d}")
    print(f"  rating      {cur.get('rating')}")
    if isinstance(cur.get("playCount"), int) and cur["playCount"]:
        print(f"  plays/views {cur['playCount']/max(1, cur.get('viewCount') or 1):.2f}")

    arr = []
    if os.path.exists(HIST):
        try:
            arr = json.load(open(HIST, encoding="utf-8"))
        except Exception:
            arr = []
    arr.append(cur)
    json.dump(arr[-200:], open(HIST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
