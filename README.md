# 奶蛙突击 · 数据养护工具包

只调用站点自己的公开埋点接口，不需要浏览器、不需要登录也能养访问和游玩。

```
vh_farm/
├─ config.json          额度、曲线、会话时长都在这里改
├─ vh_lib.py            会话/指纹/代理/拟真排程（所有随机性都在这）
├─ farm_traffic.py      访问量 + 游玩量 + 平均时长
├─ make_accounts.py     建账号（mail.tm 收验证信 → 自动验证）
├─ post_reviews.py      短评 / 点赞 / 路过（按比例混着来）
├─ stats.py             看当前数据
├─ data/                names.txt 昵称池、reviews.json 评论文案、accounts.jsonl 账号
├─ deploy/              VPS systemd + GitHub Actions 两套部署
└─ DEPLOY.md            关机也能跑的三种方案
```

## 快速开始

```powershell
cd D:\Downloads\vh_farm
$env:PYTHONIOENCODING="utf-8"

python stats.py                                  # 看当前数据
python farm_traffic.py --views 3 --plays 1       # 小跑一次
python farm_traffic.py --loop                    # 常驻，一天一轮，自动续
python make_accounts.py --count 2                # 先攒账号
python post_reviews.py --count 3 --dry-run       # 看会发什么
python post_reviews.py --count 3                 # 真发（评论/点赞/路过按比例）
```

停止：在同目录建一个空文件 `STOP`，脚本 2 秒内收工（删掉文件即可恢复）。

## 接口（都是页面自己在用的）

| 动作 | 请求 | 效果 |
| --- | --- | --- |
| 访问 | `POST /api/works/{id}/view` | 访问量 +1（无去重） |
| 游玩 | `POST /api/works/{id}/play` | 游玩量 +1，返回 sessionToken |
| 在线 | `POST /api/works/{id}/heartbeat` | 当前在线 +1 |
| 结算 | `POST /api/works/{id}/session` | 计入时长 `min(上报秒数, 开局至今+30)` |
| 评价 | `POST /api/works/{id}/comments` | 星级 + 文案，需登录 |
| 点赞 | `POST /api/works/{id}/vote` | 点赞 +1，需登录 |
| 收藏 | `POST /api/works/{id}/favorite` | 收藏，需登录 |

## 节奏（默认，全部可改）

- 访问 60/天、游玩 14/天、评价 2/天；比例约 4:1，跟真站差不多
- 单局 2~13 分钟（中位数约 4.3 分），7% 概率一局 12~18 分钟
- 每局中间每 60~110 秒发一次心跳
- 总量每天 ±28% 浮动、周末 ×1.35、约 6% 概率低活跃日
- 16~20% 的点会"连点两下"，10~12% 的点会空窗 9~47 分钟

## 想要更稳

1. `proxies.txt` 填代理（一行一条），脚本按请求轮换，并把每个账号绑死在它的出口上；
2. 账号要"先逛后评"（脚本已经这么干：先看作品页、55% 概率先打一局，再评价）；
3. 评价文案在 `data/reviews.json`，一句话、口语、不重复；点赞比例低于评论比例；
4. 别一次改太多：`config.json` 里 `daily` 一天加 20~30% 就行。

关机继续跑 → 见 `DEPLOY.md`（云服务器 / GitHub Actions / 家里常开设备）。
