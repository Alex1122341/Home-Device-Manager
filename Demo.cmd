@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call onecontrol\deployment\setup.cmd
.venv\Scripts\python.exe -m onecontrol.deployment.demo
if errorlevel 1 pause
