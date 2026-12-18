@echo off
setlocal
net session >nul 2>&1
if errorlevel 1 (
  echo [X] Right-click this file and "Run as administrator".
  if "%~1"=="" pause
  exit /b 1
)
echo [1/3] Preventing sleep, monitor-off and hibernate on AC power...
powercfg /change monitor-timeout-ac 0
powercfg /change standby-timeout-ac 0
powercfg /change disk-timeout-ac 0
powercfg /hibernate off >nul 2>&1
echo [2/3] Syncing the clock with the network time source...
w32tm /resync >nul 2>&1
if errorlevel 1 echo [i] Time sync failed now (offline?). Windows retries automatically.
echo [3/3] Opening the kiosk screen at every logon...
schtasks /Create /F /TN "NFC Kiosk" /TR "%~dp0kiosk_browser.bat" /SC ONLOGON >nul
if errorlevel 1 echo [X] Could not create the kiosk task.
if not errorlevel 1 echo [OK] Task "NFC Kiosk" created.
start "" "%~dp0kiosk_browser.bat"
echo.
echo [OK] Kiosk mode is ready. Connect a UPS so scans keep working during power cuts.
if "%~1"=="" pause
