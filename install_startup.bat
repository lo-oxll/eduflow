@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_startup.ps1"
if errorlevel 1 (
  echo [X] Could not create the startup shortcut.
  if "%~1"=="" pause
  exit /b 1
)
echo [OK] The server will start automatically at logon (no administrator needed).
if "%~1"=="" pause
