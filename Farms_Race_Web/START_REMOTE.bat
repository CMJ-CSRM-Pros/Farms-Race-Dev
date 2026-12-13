@echo off
setlocal
cd /d "%~dp0"
title Farms Race - Remote HTTPS Host
set "PORT=%~1"
if not defined PORT set "PORT=8080"
where py >nul 2>&1
if not errorlevel 1 (
    py -3 server.py --mode tunnel --port "%PORT%"
) else (
    python server.py --mode tunnel --port "%PORT%"
)
echo.
echo Remote hosting has stopped. See REMOTE_HOSTING.md if an error occurred.
pause
