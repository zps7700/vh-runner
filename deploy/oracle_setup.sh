#!/usr/bin/env bash
# 已经登录到 Oracle 实例之后的一键部署（和 cloud-init 二选一）
# 用法：sudo GH_TOKEN=ghp_xxx bash oracle_setup.sh
set -euo pipefail

TOKEN="${GH_TOKEN:?需要 GH_TOKEN}"
REPO="${REPO:-zps7700/vh-farm}"
DIR=/opt/vh/app

command -v git >/dev/null || { apt-get update -y && apt-get install -y git python3 python3-venv; }

rm -rf "$DIR"; mkdir -p /opt/vh
git clone --depth 1 "https://x-access-token:${TOKEN}@github.com/${REPO}.git" "$DIR"
cd "$DIR"
rm -f STOP
python3 -m pip install --break-system-packages -q requests || python3 -m pip install -q requests
chmod +x run_linux.sh

cat > /etc/systemd/system/vhfarm.service <<'UNIT'
[Unit]
Description=VH farm (traffic + accounts + engagement)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/vh/app
ExecStart=/bin/bash /opt/vh/app/run_linux.sh
Restart=always
RestartSec=30
Environment=PYTHONIOENCODING=utf-8
StandardOutput=append:/opt/vh/farm.log
StandardError=append:/opt/vh/farm.log

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now vhfarm.service
sleep 3
systemctl --no-pager status vhfarm.service | head -n 12
echo "日志： tail -f /opt/vh/farm.log"
