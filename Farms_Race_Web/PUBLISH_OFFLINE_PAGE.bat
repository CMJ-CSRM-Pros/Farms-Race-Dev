@echo off
setlocal
cd /d "%~dp0"
echo This replaces the current Pages deployment with the offline-ready game interface.
echo Stop other Farms Race hosts using this Pages project before continuing.
set /p "CONFIRM=Type YES to publish: "
if /i not "%CONFIRM%"=="YES" exit /b 1
where py >nul 2>&1
if not errorlevel 1 (
    py -3 pages_proxy.py
) else (
    python pages_proxy.py
)
pause
