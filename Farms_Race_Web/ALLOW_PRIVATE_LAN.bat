@echo off
setlocal
cd /d "%~dp0"
set "PORT=%~1"
if not defined PORT set "PORT=8080"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0private_lan.ps1" -Port %PORT%
pause
