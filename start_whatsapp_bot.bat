@echo off
echo ========================================
echo   EduFlow WhatsApp Bot Service
echo ========================================
echo.
echo Starting WhatsApp Bot on port 3000...
echo.
echo IMPORTANT: A QR code will appear below.
echo Scan it with your WhatsApp mobile app:
echo   Settings ^> Linked Devices ^> Link a Device
echo.
echo Press Ctrl+C to stop the service
echo.

cd /d "%~dp0services\whatsapp-bot"
npm run dev
