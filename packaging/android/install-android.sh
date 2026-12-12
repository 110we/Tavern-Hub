#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${TAVERN_INSTALL_DIR:-$HOME/tavern-hub}"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"

PY_BIN=""
if command -v python3 >/dev/null 2>&1; then
  PY_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="python"
else
  echo "[ERROR] 未找到 Python。在 Termux/AGY 中请先运行: pkg install python"
  exit 1
fi

echo "[1/2] 正在安装 Tavern-Hub 到内部存储: $APP_DIR"
mkdir -p "$APP_DIR"
cp -r "$SRC_DIR/backend" "$SRC_DIR/frontend" "$SRC_DIR/server.py" "$SRC_DIR/start-android.sh" "$SRC_DIR/README.md" "$APP_DIR/"

if [ -n "${PREFIX:-}" ] && [ -w "$PREFIX/bin" ]; then
  echo "[2/2] 正在创建快捷命令: $PREFIX/bin/tavern-hub"
  cat > "$PREFIX/bin/tavern-hub" <<EOF
#!/usr/bin/env bash
exec $PY_BIN "$APP_DIR/server.py" --host "\${TAVERN_HOST:-127.0.0.1}" --port "\${TAVERN_PORT:-8000}" "\$@"
EOF
  chmod +x "$PREFIX/bin/tavern-hub"
  echo "✅ Android 安装完成！直接输入 tavern-hub 即可启动。"
else
  echo "✅ Android 安装完成！运行: bash \"$APP_DIR/start-android.sh\""
fi
echo "手机浏览器访问: http://127.0.0.1:8000/"
