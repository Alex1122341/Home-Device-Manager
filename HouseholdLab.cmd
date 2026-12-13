@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m onecontrol.deployment.household
if errorlevel 1 pause
