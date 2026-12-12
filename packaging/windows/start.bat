@echo off
chcp 65001 >nul
setlocal
set "APP_DIR=%LOCALAPPDATA%\Tavern-Hub"
if exist "%~dp0server.py" set "APP_DIR=%~dp0"
if "%TAVERN_PORT%"=="" set "TAVERN_PORT=8000"

cd /d "%APP_DIR%"
start "" "http://127.0.0.1:%TAVERN_PORT%/"

where python >nul 2>&1
if %errorlevel%==0 (
  python server.py --host 127.0.0.1 --port %TAVERN_PORT% %*
) else (
  py -3 server.py --host 127.0.0.1 --port %TAVERN_PORT% %*
)
pause
