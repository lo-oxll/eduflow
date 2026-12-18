@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" server.py > server_log.txt 2>&1
) else (
    python server.py > server_log.txt 2>&1
)
echo Server started
