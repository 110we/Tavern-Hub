@echo off
chcp 65001 >nul
setlocal

set "INSTALL_DIR=%LOCALAPPDATA%\Tavern-Hub"
set "SRC_DIR=%~dp0"

where python >nul 2>&1
if errorlevel 1 (
  where py >nul 2>&1
  if errorlevel 1 (
    echo [ERROR] 未检测到 Python，请先安装 Python 3.10+ 并勾选 Add to PATH。
    pause
    exit /b 1
  )
)

echo [1/2] 正在安装 Tavern-Hub 到: %INSTALL_DIR%
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
xcopy /E /I /Y "%SRC_DIR%backend" "%INSTALL_DIR%\backend" >nul
xcopy /E /I /Y "%SRC_DIR%frontend" "%INSTALL_DIR%\frontend" >nul
copy /Y "%SRC_DIR%server.py" "%INSTALL_DIR%\server.py" >nul
copy /Y "%SRC_DIR%start.bat" "%INSTALL_DIR%\start.bat" >nul
copy /Y "%SRC_DIR%README.md" "%INSTALL_DIR%\README.md" >nul

echo [2/2] 正在桌面创建启动快捷脚本...
copy /Y "%INSTALL_DIR%\start.bat" "%USERPROFILE%\Desktop\Tavern-Hub.bat" >nul 2>&1

echo.
echo [OK] Windows 安装完成！
echo 双击桌面上的 Tavern-Hub.bat 或运行 "%INSTALL_DIR%\start.bat" 即可启动。
echo 访问地址: http://127.0.0.1:8000/
pause
