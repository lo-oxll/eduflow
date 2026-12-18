@echo off
REM EduFlow Server Startup Script for Windows
cd /d "%~dp0"

set "PY=python"
set "PIP=python -m pip"
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    set "PIP=.venv\Scripts\python.exe -m pip"
)

echo.
echo ====================================
echo EduFlow Server Startup
echo ====================================
echo.

%PY% --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or .venv is broken
    pause
    exit /b 1
)

echo [OK] Python found
%PY% --version
echo.

if exist ".env" (
    echo [OK] .env file found
) else (
    echo [WARN] .env file not found, using defaults
)
echo.

echo Checking dependencies...
%PIP% show flask >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARN] Dependencies not installed. Installing now...
    %PIP% install -r requirements.txt
) else (
    echo [OK] Dependencies installed
)
echo.

if not exist "uploads" mkdir uploads
echo.

echo Starting EduFlow Server on http://localhost:8000
echo Press Ctrl+C to stop
echo ====================================
%PY% server.py

pause
