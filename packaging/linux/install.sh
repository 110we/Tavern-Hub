#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${TAVERN_INSTALL_DIR:-$HOME/.local/share/tavern-hub}"
BIN_DIR="$HOME/.local/bin"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] 未检测到 python3，请先安装 Python 3.10+。"
  exit 1
fi

echo "[1/3] 正在安装 Tavern-Hub 到: $APP_DIR"
mkdir -p "$APP_DIR" "$BIN_DIR"
cp -r "$SRC_DIR/backend" "$SRC_DIR/frontend" "$SRC_DIR/server.py" "$SRC_DIR/start.sh" "$SRC_DIR/README.md" "$APP_DIR/"
chmod +x "$APP_DIR/start.sh" "$APP_DIR/server.py"

echo "[2/3] 创建命令行入口: $BIN_DIR/tavern-hub"
cat > "$BIN_DIR/tavern-hub" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/server.py" --host "\${TAVERN_HOST:-127.0.0.1}" --port "\${TAVERN_PORT:-8000}" "\$@"
EOF
chmod +x "$BIN_DIR/tavern-hub"

if [ -d "$HOME/.local/share/applications" ]; then
  echo "[3/3] 创建桌面快捷方式..."
  cat > "$HOME/.local/share/applications/tavern-hub.desktop" <<EOF
[Desktop Entry]
Name=Tavern-Hub
Comment=AI 酒馆与调用式 3D 记忆库
Exec=$BIN_DIR/tavern-hub
Terminal=true
Type=Application
Categories=Utility;Network;
EOF
fi

echo "✅ Linux 安装完成！"
echo "启动命令: $BIN_DIR/tavern-hub (或直接运行 bash \"$APP_DIR/start.sh\")"
echo "浏览器访问: http://127.0.0.1:8000/"
