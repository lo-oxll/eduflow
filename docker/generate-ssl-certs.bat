@echo off
REM SSL Certificate Generation Script for EduFlow (Windows)
REM This script generates self-signed certificates for development/testing purposes

SET SSL_DIR=ssl
SET CERT_FILE=%SSL_DIR%\cert.pem
SET KEY_FILE=%SSL_DIR%\key.pem
SET DAYS_VALID=365

echo.
echo ====================================
echo EduFlow SSL Certificate Generator
echo ====================================
echo.

REM Create SSL directory if it doesn't exist
if not exist "%SSL_DIR%" (
    echo Creating SSL directory...
    mkdir "%SSL_DIR%"
)

REM Check if certificates already exist
if exist "%CERT_FILE%" if exist "%KEY_FILE%" (
    echo SSL certificates already exist!
    set /p OVERWRITE="Do you want to overwrite them? (y/n): "
    if /i not "%OVERWRITE%"=="y" (
        echo Certificate generation cancelled.
        goto :EOF
    )
)

echo Generating self-signed SSL certificate...
echo.

REM Generate self-signed certificate using OpenSSL
openssl req -x509 -nodes -days %DAYS_VALID% -newkey rsa:2048 ^
    -keyout "%KEY_FILE%" ^
    -out "%CERT_FILE%" ^
    -subj "/C=US/ST=State/L=City/O=EduFlow/OU=IT/CN=localhost" ^
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1,IP:::1"

if %ERRORLEVEL% EQU 0 (
    echo.
    echo SUCCESS: SSL certificates generated successfully!
    echo.
    echo Certificate files:
    echo   - Certificate: %CERT_FILE%
    echo   - Private Key: %KEY_FILE%
    echo.
    echo IMPORTANT: These are self-signed certificates for development only.
    echo For production, use certificates from a trusted CA ^(e.g., Let's Encrypt^).
    echo.
    echo To use these certificates:
    echo   1. Run: docker-compose up -d
    echo   2. Access EduFlow at: https://localhost
    echo.
    echo Note: Your browser may show a security warning. This is normal for
    echo self-signed certificates. You can safely proceed to the site.
) else (
    echo.
    echo FAILED: Failed to generate SSL certificates!
    echo Make sure OpenSSL is installed and in your PATH.
    echo Download OpenSSL from: https://slproweb.com/products/Win32OpenSSL.html
    exit /b 1
)
