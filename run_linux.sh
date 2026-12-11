#!/usr/bin/env bash
# Linux 常驻入口：三个进程一起拉起，挂了自动重拉。
set -u
cd "$(dirname "$0")"
export PYTHONIOENCODING=utf-8
PY="${PY:-python3}"

start_one() {
  local name="$1"; shift
  while [ ! -f STOP ]; do
    echo "[$(date '+%F %T')] start $name"
    "$PY" "$@" || true
    echo "[$(date '+%F %T')] $name exited, retry in 60s"
    sleep 60
  done
}

start_one traffic farm_traffic.py --loop &
start_one grow    grow_daily.py &
start_one engage  engage_daily.py &

trap 'kill 0' EXIT INT TERM
wait
