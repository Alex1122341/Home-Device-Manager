@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m onecontrol.deployment.home
if errorlevel 1 pause
