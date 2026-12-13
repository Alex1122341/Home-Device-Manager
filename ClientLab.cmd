@echo off
cd /d "%~dp0"
if not exist data mkdir data
.venv\Scripts\python.exe -m onecontrol.deployment.codex_probe >data\codex-lab.txt 2>&1
