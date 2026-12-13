@echo off
setlocal
cd /d "%~dp0"
set "FARMS_TUNNEL_PROTOCOL=http2"
call START_REMOTE.bat %*
