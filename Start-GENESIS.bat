@echo off
rem GENESIS launcher: checks tools, ports and configuration, then starts backend + frontend.
rem Options are forwarded to scripts\start-genesis.ps1, for example:
rem   Start-GENESIS.bat -Production
rem   Start-GENESIS.bat -CheckOnly
setlocal
title GENESIS launcher
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-genesis.ps1" %*
if errorlevel 1 (
    echo.
    echo GENESIS did not start. Read the messages above.
    pause
)
endlocal
