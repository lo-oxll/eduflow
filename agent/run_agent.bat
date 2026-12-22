@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (py -3 reader_agent.py) || (python reader_agent.py)
pause
