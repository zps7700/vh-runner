#!/usr/bin/env bash
# 一键部署到 Linux 云服务器（Ubuntu 20.04+ / Debian 11+）
# 用法：把整个 vh_farm 目录传到服务器后，在目录里执行
#   bash deploy/vps/install.sh
set -euo pipefail

APP_DIR=/opt/vhfarm
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY=${PYTHON:-python3}

echo "==> 安装依赖"
if command -v apt-get >/dev/null 2>&1; then
  apt-get update -y
  DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv python3-pip
elif command -v dnf >/dev/null 2>&1; then
  dnf install -y python3 python3-pip
fi

echo "==> 同步代码到 $APP_DIR"
mkdir -p "$APP_DIR"
cp -r "$SRC_DIR"/vh_lib.py "$SRC_DIR"/farm_traffic.py "$SRC_DIR"/make_accounts.py \
      "$SRC_DIR"/post_reviews.py "$SRC_DIR"/stats.py "$SRC_DIR"/config.json \
      "$SRC_DIR"/proxies.txt "$APP_DIR"/
mkdir -p "$APP_DIR"/data "$APP_DIR"/logs
[ -f "$SRC_DIR"/data/names.txt ] && cp "$SRC_DIR"/data/names.txt "$APP_DIR"/data/ || true
[ -f "$SRC_DIR"/data/reviews.json ] && cp "$SRC_DIR"/data/reviews.json "$APP_DIR"/data/ || true
[ -f "$SRC_DIR"/data/accounts.jsonl ] && cp "$SRC_DIR"/data/accounts.jsonl "$APP_DIR"/data/ || true

echo "==> 建虚拟环境"
"$PY" -m venv "$APP_DIR"/venv
"$APP_DIR"/venv/bin/pip install -q -U pip
"$APP_DIR"/venv/bin/pip install -q requests curl_cffi

echo "==> 安装 systemd 服务"
cp "$SRC_DIR"/deploy/vps/vhfarm.service /etc/systemd/system/
cp "$SRC_DIR"/deploy/vps/vhreview.service /etc/systemd/system/
cp "$SRC_DIR"/deploy/vps/vhreview.timer /etc/systemd/system/
cp "$SRC_DIR"/deploy/vps/vhaccount.service /etc/systemd/system/
cp "$SRC_DIR"/deploy/vps/vhaccount.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now vhfarm.service
systemctl enable --now vhreview.timer
systemctl enable --now vhaccount.timer

echo "==> 完成。查看状态："
echo "  systemctl status vhfarm --no-pager"
echo "  journalctl -u vhfarm -f"
echo "  $APP_DIR/venv/bin/python $APP_DIR/stats.py"
