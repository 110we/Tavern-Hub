#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
HOST="${TAVERN_HOST:-127.0.0.1}"
PORT="${TAVERN_PORT:-8000}"
PY_BIN="python3"
command -v python3 >/dev/null 2>&1 || PY_BIN="python"
echo "Starting Tavern-Hub on http://${HOST}:${PORT}/ ..."
exec "$PY_BIN" server.py --host "$HOST" --port "$PORT" "$@"
