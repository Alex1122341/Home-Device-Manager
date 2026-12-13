@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m onecontrol.deployment.lamp
if errorlevel 1 pause
