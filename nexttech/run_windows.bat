@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt
echo.
echo NEXTTECH: http://127.0.0.1:8000   (To'xtatish: Ctrl+C)
.venv\Scripts\python serve.py
pause
