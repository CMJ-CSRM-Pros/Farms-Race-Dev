@echo off
setlocal
cd /d "%~dp0"
title Farms Race - LAN Host
set "PORT=%~1"
if not defined PORT set "PORT=8080"
where py >nul 2>&1
if not errorlevel 1 (
    py -3 server.py --port %PORT%
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Python 3 is required on the host computer.
        echo Install Python from python.org and enable Add Python to PATH.
        pause
        exit /b 1
    )
    python server.py --port %PORT%
)
echo.
echo Hosting has stopped.
pause
