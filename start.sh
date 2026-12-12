#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
HOST="${TAVERN_HOST:-127.0.0.1}"
PORT="${TAVERN_PORT:-8000}"
exec python3 server.py --host "$HOST" --port "$PORT" "$@"
