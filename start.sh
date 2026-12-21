#!/bin/bash
# 启动 Daily News（AIHOT 引擎）—— 这个容器没有 systemd，全靠 tmux + pg_ctl
set -e
cd /root/code/ainews

if ! su postgres -c "/usr/lib/postgresql/17/bin/pg_ctl -D /var/lib/postgresql/17/main status" >/dev/null 2>&1; then
  su postgres -c "/usr/lib/postgresql/17/bin/pg_ctl -D /var/lib/postgresql/17/main -l /var/log/postgresql/pg.log -o '-c listen_addresses=127.0.0.1 -c port=5432' start"
fi

tmux has-session -t aihot-api 2>/dev/null || tmux new-session -d -s aihot-api \
  "cd /root/code/ainews && NODE_ENV=production API_PORT=3100 node --env-file=.env apps/api/src/main.ts >> logs/api.log 2>&1"
tmux has-session -t aihot-worker 2>/dev/null || tmux new-session -d -s aihot-worker \
  "cd /root/code/ainews && NODE_ENV=production node --env-file=.env apps/worker/src/main.ts >> logs/worker.log 2>&1"

echo "Daily News: postgres 5432 | api 127.0.0.1:3100 | worker tmux:aihot-worker"
