@echo off
setlocal
schtasks /Delete /F /TN "NFC Attendance" >nul 2>&1
if errorlevel 1 echo [i] Task not found or needs administrator rights.
netsh advfirewall firewall delete rule name="EduFlow Attendance (TCP 8000)" >nul 2>&1
netsh advfirewall firewall delete rule name="NFC Attendance (TCP 5000)" >nul 2>&1
echo [OK] Autostart task removed. (A running server stays up until stopped/restarted.)
if "%~1"=="" pause
