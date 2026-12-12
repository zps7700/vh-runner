# -*- coding: utf-8 -*-
"""VibeHub 数据养护公共库：会话/指纹/代理/节奏/日志。

只调用站点自己的公开埋点接口（/view、/play、/session、/comments），
不涉及任何越权或后台接口。
"""
from __future__ import annotations

import csv
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
LOGS = os.path.join(HERE, "logs")
os.makedirs(DATA, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

try:  # TLS 指纹更像真实浏览器；没装就退回 requests
    from curl_cffi import requests as creq
    _HAS_CFFI = True
except Exception:  # pragma: no cover
    creq = None
    _HAS_CFFI = False
import requests as rq


# ---------------------------------------------------------------- UA / Referer
CHROME_WIN = [
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
     "Chrome/{v}.0.0.0 Safari/537.36", "Windows"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
     "Chrome/{v}.0.0.0 Safari/537.36", "macOS"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
     "Chrome/{v}.0.0.0 Safari/537.36 Edg/{v}.0.0.0", "Windows"),
    ("Mozilla/5.0 (Linux; Android 14; SM-S9210) AppleWebKit/537.36 (KHTML, like Gecko) "
     "Chrome/{v}.0.0.0 Mobile Safari/537.36", "Android"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
     "Version/18.2 Mobile/15E148 Safari/604.1", "iOS"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{v}.0) Gecko/20100101 Firefox/{v}.0", "Windows"),
]
CHROME_VERSIONS = [128, 129, 130, 131, 132, 133, 134]


def random_ua() -> str:
    tpl, _ = random.choice(CHROME_WIN)
    return tpl.format(v=random.choice(CHROME_VERSIONS))


def referer_candidates(base: str, wid: str) -> list[str]:
    return [
        base + "/",
        base + "/square",
        base + "/rankings",
        base + "/square?category=cat-game",
        base + f"/works/{wid}",
        base + "/search?q=%E6%B8%B8%E6%88%8F",
        "https://www.google.com/",
        "https://www.bing.com/search?q=vibehub+%E6%B8%B8%E6%88%8F",
    ]


# ---------------------------------------------------------------- 工具
def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    print(f"[{now_iso()}] {msg}", flush=True)


def load_config(path: str | None = None) -> dict:
    path = path or os.path.join(HERE, "config.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def jitter(a: float, b: float) -> float:
    return random.uniform(a, b)


def pick_proxy(cfg: dict) -> str | None:
    """从 proxies.txt 里随机挑一条（没有就直连）。"""
    name = cfg.get("net", {}).get("proxy_file", "proxies.txt")
    path = name if os.path.isabs(name) else os.path.join(HERE, name)
    if not os.path.exists(path):
        return None
    lines = [l.strip() for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")]
    return random.choice(lines) if lines else None


XP_LV_RE = __import__("re").compile(r"社区等级[^0-9]{0,24}(\d+)")
XP_NUM_RE = __import__("re").compile(r"累计[^0-9]{0,12}(\d{1,6})")


def read_xp(http) -> tuple[int, int] | None:
    """读当前账号的 (等级, 经验)；页面读不到就 None。Lv.n 需要 50×n 经验。"""
    try:
        r = http.get("/dashboard/experience")
        lv = XP_LV_RE.search(r.text)
        xp = XP_NUM_RE.search(r.text)
        if not lv or not xp:
            return None
        return int(lv.group(1)), int(xp.group(1))
    except Exception:
        return None


def level_of(xp: int) -> int:
    """站内公式：level = min(50, floor((1+sqrt(1+xp/6.25))/2))。"""
    return max(1, min(50, int((1 + math.sqrt(1 + max(0, xp) / 6.25)) / 2)))


def lognormal_seconds(cfg: dict) -> int:
    """按配置抽一个"这一局玩了多久"的秒数（对数正态，长尾自然）。"""
    lo = int(cfg.get("min", 120))
    hi = int(cfg.get("max", 780))
    med = int(cfg.get("median", 260))
    mu = math.log(max(med, lo + 1))
    sigma = 0.55
    v = random.lognormvariate(mu, sigma)
    return int(max(lo, min(hi, v)))


def schedule_points(count: int, hours_weight: dict, window_hours: float = 24.0) -> list[float]:
    """把 count 个动作分散到 [现在, 现在+window_hours]，按作息曲线加权。"""
    if count <= 0:
        return []
    now = time.time()
    end = now + max(0.2, window_hours) * 3600
    wmax = max([float(hours_weight.get(str(h), 1.0)) for h in range(24)] + [1.0])
    out: list[float] = []
    guard = 0
    while len(out) < count and guard < count * 400:
        guard += 1
        ts = random.uniform(now + 1, end)
        w = float(hours_weight.get(str(datetime.fromtimestamp(ts).hour), 1.0))
        if random.random() <= w / wmax:
            out.append(ts)
    while len(out) < count:  # 极端窗口兜底
        out.append(random.uniform(now + 1, end))
    out.sort()
    return out


# ---------------------------------------------------------------- 拟真排程
WEEKEND_FACTOR = {5: 1.35, 6: 1.40, 4: 1.10}  # 周五略高、周末更高


def noisy_count(n: int, sigma: float = 0.28, lo: float = 0.4, hi: float = 1.75) -> int:
    """每日总量本身也别是常数：围绕目标上下浮动。小额度时收敛，避免 3 变 9。"""
    if n <= 0:
        return 0
    if n <= 6:
        lo, hi, sigma = 0.67, 1.34, 0.14
    f = max(lo, min(hi, random.gauss(1.0, sigma)))
    if random.random() < 0.06:  # 偶尔来一个"低活跃日"
        f *= random.uniform(0.45, 0.7)
    return max(0, int(round(n * f)))


def day_factor(ts: float) -> float:
    wd = datetime.fromtimestamp(ts).weekday()
    f = WEEKEND_FACTOR.get(wd, 1.0)
    return f * random.uniform(0.86, 1.14)


def plan_times(count: int, weights: dict, window_hours: float,
               burst_p: float = 0.16, gap_p: float = 0.10) -> list[float]:
    """泊松式排程 + 微爆发 + 空窗期：曲线有毛刺，不是一条直线。

    - 细粒度随机：每个时间点独立抽样（指数间隔，等价泊松过程）
    - 微爆发：偶尔两次操作挤在几十秒内（真人一次点两下）
    - 空窗：偶尔几十分钟没人（吃饭/上班）
    """
    if count <= 0:
        return []
    now = time.time()
    span = max(0.2, window_hours) * 3600
    end = now + span

    # 1) 按小时权重做拒绝采样，得到基础点
    wmax = max([float(weights.get(str(h), 1.0)) for h in range(24)] + [1.0])
    pts: list[float] = []
    guard = 0
    while len(pts) < count and guard < count * 600:
        guard += 1
        ts = random.uniform(now + 2, end)
        w = float(weights.get(str(datetime.fromtimestamp(ts).hour), 1.0)) * day_factor(ts)
        if random.random() <= min(1.0, w / wmax):
            pts.append(ts)
    while len(pts) < count:
        pts.append(random.uniform(now + 2, end))

    # 2) 微爆发：把一部分点拆成"连点两三次"
    extra: list[float] = []
    for ts in pts:
        if random.random() < burst_p:
            for _ in range(random.randint(1, 2)):
                t2 = ts + random.uniform(4, 55)
                if t2 < end:
                    extra.append(t2)
    pts.extend(extra)

    # 3) 空窗：少量点整体后移，制造断档
    shifted = []
    for ts in pts:
        if random.random() < gap_p:
            t2 = ts + random.uniform(9 * 60, 47 * 60)
            shifted.append(t2 if t2 < end else ts)
        else:
            shifted.append(ts)

    shifted.sort()
    # 4) 去掉挤得过密的点（同 IP 每秒一枪太假），保留微爆发级间隔
    out: list[float] = []
    for ts in shifted:
        if out and ts - out[-1] < 2.0:
            continue
        out.append(ts)
    return out


def human_gap_seconds(median_min: float = 22.0, sigma: float = 0.95,
                      lo_min: float = 2.0, hi_min: float = 165.0) -> float:
    """两个动作之间隔多久：重尾分布，不是整齐的“每 20 分钟一次”。

    - 中位 ≈ 22 分钟，长尾会拖到 2~3 小时（干别的事去了）
    - 12% 概率几十秒内连着来（连点）
    - 6% 概率超长空窗 90~165 分钟（吃饭/出门）
    """
    if random.random() < 0.12:
        return random.uniform(15, 95)
    if random.random() < 0.06:
        return random.uniform(90, hi_min) * 60
    v = random.lognormvariate(math.log(max(1.0, median_min)), sigma)
    return max(lo_min, min(hi_min, v)) * 60


def sleep_until(ts: float, stop_file: str | None = None) -> bool:
    """睡到指定时间；期间每 2 秒检查停止标记。返回 False 表示被叫停。"""
    while True:
        if stop_file and os.path.exists(stop_file):
            return False
        left = ts - time.time()
        if left <= 0:
            return True
        time.sleep(min(2.0, left))


# ---------------------------------------------------------------- CSV 记录
class CsvLog:
    def __init__(self, name: str, fields: list[str]):
        self.path = os.path.join(LOGS, name)
        self.fields = fields
        new = not os.path.exists(self.path)
        self.fh = open(self.path, "a", newline="", encoding="utf-8-sig")
        self.w = csv.DictWriter(self.fh, fieldnames=fields, extrasaction="ignore")
        if new:
            self.w.writeheader()
            self.fh.flush()

    def write(self, **kw):
        kw.setdefault("ts", now_iso())
        self.w.writerow(kw)
        self.fh.flush()

    def close(self):
        try:
            self.fh.close()
        except Exception:
            pass


# ---------------------------------------------------------------- HTTP
class Http:
    """带指纹、代理、退避的最小客户端。"""

    def __init__(self, cfg: dict, tag: str = "worker", proxy: str | None = None):
        self.cfg = cfg
        self.base = cfg["base"]
        self.wid = cfg["work_id"]
        self.tag = tag
        self.refs = referer_candidates(self.base, self.wid)
        self.timeout = int(cfg.get("net", {}).get("timeout", 25))
        self.retries = int(cfg.get("net", {}).get("retries", 3))
        self.proxies = self._load_proxies(cfg.get("net", {}).get("proxy_file", "proxies.txt"))
        self.fixed_proxy = {"http": proxy, "https": proxy} if proxy else None
        self.uas: list[str] = []
        self.broken_proxies: set[str] = set()
        if _HAS_CFFI:
            self.s = creq.Session(impersonate="chrome")
        else:
            self.s = rq.Session()

    # ---- proxies
    def _load_proxies(self, name: str) -> list[dict]:
        path = name if os.path.isabs(name) else os.path.join(HERE, name)
        if not os.path.exists(path):
            return []
        out = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                out.append({"http": line, "https": line})
        return out

    def _proxy(self) -> dict | None:
        if self.fixed_proxy and self.fixed_proxy["http"] not in self.broken_proxies:
            return self.fixed_proxy
        pool = [p for p in self.proxies if p["http"] not in self.broken_proxies]
        if not pool:
            return None
        return random.choice(pool)

    def _headers(self, extra: dict | None = None) -> dict:
        h = {
            "User-Agent": self.uas[0] if self.uas else random_ua(),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": random.choice(["zh-CN,zh;q=0.9", "zh-CN,zh;q=0.9,en;q=0.8"]),
            "Origin": self.base,
            "Referer": random.choice(self.refs),
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
        }
        if extra:
            h.update(extra)
        return h

    def _do(self, method: str, url: str, *, json_body=None, headers=None,
            allow_redirects=True, stream_timeout=None):
        last = None
        for attempt in range(1, self.retries + 1):
            self.uas = [self.uas[0]] if self.uas else [random_ua()]
            proxy = self._proxy()
            kw = dict(headers=self._headers(headers), timeout=stream_timeout or self.timeout,
                      allow_redirects=allow_redirects)
            if proxy:
                kw["proxies"] = proxy
            if json_body is not None:
                kw["json"] = json_body
            try:
                r = self.s.request(method, url, **kw)
                if r.status_code in (429, 403, 503, 502, 520, 521, 522):
                    wait = min(300, 4 ** attempt + random.uniform(0, 3))
                    log(f"{self.tag} {method} {url} -> {r.status_code}，退避 {wait:.0f}s")
                    time.sleep(wait)
                    continue
                return r
            except Exception as e:  # 网络层
                last = e
                if proxy:
                    self.broken_proxies.add(proxy["http"])
                time.sleep(min(60, 2 ** attempt + random.uniform(0, 2)))
        raise RuntimeError(f"{method} {url} 多次失败: {last}")

    # ---- public API
    def get(self, path_or_url: str, **kw):
        return self._do("GET", self._url(path_or_url), **kw)

    def post(self, path_or_url: str, json_body=None, **kw):
        return self._do("POST", self._url(path_or_url), json_body=json_body, **kw)

    def _url(self, p: str) -> str:
        return p if p.startswith("http") else self.base + p

    # ---- 业务别名
    def warm_page(self, path: str) -> int:
        r = self._do("GET", self._url(path), headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                                                      "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"})
        return r.status_code

    def view(self):
        return self.post(f"/api/works/{self.wid}/view")

    def play_start(self):
        return self.post(f"/api/works/{self.wid}/play")

    def play_heartbeat(self, token: str):
        return self.post(f"/api/works/{self.wid}/heartbeat", json_body={"sessionToken": token})

    def play_session(self, token: str, seconds: int):
        return self.post(f"/api/works/{self.wid}/session", json_body={"seconds": int(seconds), "sessionToken": token})


def json_of(resp):
    try:
        return resp.json()
    except Exception:
        try:
            return json.loads(resp.text)
        except Exception:
            return {}
