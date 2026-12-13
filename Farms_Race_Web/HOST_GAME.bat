@echo off
setlocal
cd /d "%~dp0"
title Farms Race - Choose hosting mode
 echo.
 echo   FARMS RACE 8.4
 echo   1. Local network - no internet required
 echo   2. Remote HTTPS - password-protected public invite (cloudflared required)
 echo   3. Exit
 choice /c 123 /n /m "Choose mode: "
 if errorlevel 3 exit /b
 if errorlevel 2 (
   call START_REMOTE.bat "%~1"
 ) else (
   call START_HOST.bat "%~1"
 )
