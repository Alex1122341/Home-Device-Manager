@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m onecontrol.deployment.demo --tapo
if errorlevel 1 pause
