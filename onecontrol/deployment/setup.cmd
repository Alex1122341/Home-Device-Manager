@echo off
cd /d "%~dp0\..\.."
py -3.12 -m venv .venv || exit /b 1
call npm.cmd ci --ignore-scripts --no-audit --no-fund || exit /b 1
.venv\Scripts\python.exe -m pip install -r onecontrol\core\requirements.txt -r onecontrol\integrations\requirements.txt || exit /b 1
echo Ready. Double-click Demo.cmd in the repository root.
