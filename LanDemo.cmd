@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call onecontrol\deployment\setup.cmd
.venv\Scripts\python.exe -m onecontrol.deployment.lan_demo
if errorlevel 1 pause
