@echo off
setlocal
set "TASK=NFC Attendance"
set "APP=%~dp0run_hidden.bat"
schtasks /Create /F /TN "%TASK%" /TR "%APP%" /SC ONLOGON
if errorlevel 1 (
  echo [X] Could not create the task. Right-click this file and "Run as administrator".
  if "%~1"=="" pause
  exit /b 1
)
echo [OK] Task "%TASK%" will start the server at logon.
netsh advfirewall firewall add rule name="EduFlow Attendance (TCP 8000)" dir=in action=allow protocol=TCP localport=8000 remoteip=LocalSubnet >nul 2>&1
if errorlevel 1 echo [i] Firewall rule not added. Run as administrator if the LAN cannot reach port 8000.
netsh advfirewall firewall add rule name="EduFlow Attendance block Internet (TCP 8000)" dir=in action=block protocol=TCP localport=8000 remoteip=Internet >nul 2>&1
schtasks /Run /TN "%TASK%" >nul 2>&1
echo [OK] Server started. Open http://localhost:8000/
if "%~1"=="" pause
