@echo off
rem شاشة المسح بوضع كامل الشاشة على هذا الجهاز (Edge ثم Chrome).
setlocal
set "URL=http://localhost:8000/nfc/"
set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE%" set "EDGE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" (
  start "" "%EDGE%" --kiosk "%URL%" --edge-kiosk-type=fullscreen --no-first-run --disable-session-crashed-bubble
  exit /b 0
)
set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if exist "%CHROME%" (
  start "" "%CHROME%" --kiosk "%URL%" --no-first-run --disable-session-crashed-bubble
  exit /b 0
)
start "" "%URL%"
