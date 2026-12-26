@echo off
setlocal
cd /d "%~dp0"
title STRATUM AI - Local Server
echo.
echo Starting STRATUM AI...
echo.
if not exist "backend\app\main.py" (
    echo ERROR: Extract the entire ZIP before opening this file.
    goto failed
)
if exist ".venv\Scripts\python.exe" goto check_deps
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
    goto check_deps
)
python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
    python -m venv .venv
    if errorlevel 1 goto failed
    goto check_deps
)
py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
    goto check_deps
)
echo ERROR: Python 3.11 or newer was not found.
echo Install Python 3.12, enable Add Python to PATH and try again.
echo https://www.python.org/downloads/
goto failed

:check_deps
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, openpyxl, httpx, sklearn, redis, win32crypt" >nul 2>&1
if not errorlevel 1 goto server
echo Installing required packages. Internet is required on the first run.
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto failed

:server
if /I "%~1"=="setup-login" goto configure_login
".venv\Scripts\python.exe" scripts\launch_local.py
if errorlevel 1 goto failed
echo STRATUM AI has stopped.
pause
exit /b 0

:configure_login
".venv\Scripts\python.exe" scripts\setup_delivery.py
if errorlevel 1 goto failed
pause
exit /b 0

:failed
echo.
echo Setup or startup failed. Check the message above. Keep passwords and keys private.
pause
exit /b 1
