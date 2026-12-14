@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-git-monitor.ps1" %*
if errorlevel 1 pause
exit /b %errorlevel%
