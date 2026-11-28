#!/bin/bash
set -e
cd "$(dirname "$0")"
PYTHON="../.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "Project 4 needs a Python virtual environment at ../.venv."
  exit 1
fi
if /usr/sbin/lsof -nP -iTCP:8010 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port 8010 is already in use. Stop the earlier Project 4 server first."
  exit 1
fi
"$PYTHON" -u manage.py run_publish_queue &
worker_pid=$!
trap 'kill "$worker_pid" 2>/dev/null || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
echo "Dashboard: http://127.0.0.1:8010/schedule/"
"$PYTHON" manage.py runserver 127.0.0.1:8010 --noreload
