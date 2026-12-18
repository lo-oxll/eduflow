@echo off
REM EduFlow SSL Certificate Status Checker (Windows)
REM This script checks the status of SSL certificates

SET SSL_DIR=ssl
SET CERT_FILE=%SSL_DIR%\cert.pem
SET KEY_FILE=%SSL_DIR%\key.pem

echo.
echo ====================================
echo EduFlow SSL Certificate Status Check
echo ====================================
echo.

REM Check if SSL directory exists
if not exist "%SSL_DIR%" (
    echo SSL directory not found!
    echo Run the certificate generation script first.
    goto :EOF
)

REM Check certificate files
echo Checking certificate files...
if not exist "%CERT_FILE%" (
    echo Certificate file not found: %CERT_FILE%
    echo Run the certificate generation script first.
    goto :EOF
) else (
    echo [OK] Certificate file found
)

if not exist "%KEY_FILE%" (
    echo Private key file not found: %KEY_FILE%
    echo Run the certificate generation script first.
    goto :EOF
) else (
    echo [OK] Private key file found
)

echo.
echo Certificate Details:
echo --------------------

REM Check if OpenSSL is available
where openssl >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo WARNING: OpenSSL not found in PATH
    echo Install OpenSSL to view detailed certificate information
    echo Download from: https://slproweb.com/products/Win32OpenSSL.html
    goto :END
)

REM Get certificate expiration
for /f "tokens=*" %%a in ('openssl x509 -in "%CERT_FILE%" -noout -enddate 2^>nul') do set EXPIRY=%%a
echo %EXPIRY%

REM Get certificate subject
for /f "tokens=*" %%a in ('openssl x509 -in "%CERT_FILE%" -noout -subject 2^>nul') do set SUBJECT=%%a
echo Certificate Subject: %SUBJECT%

REM Get certificate issuer
for /f "tokens=*" %%a in ('openssl x509 -in "%CERT_FILE%" -noout -issuer 2^>nul') do set ISSUER=%%a
echo Certificate Issuer: %ISSUER%

echo.
echo Security Recommendations:
echo -------------------------
echo - For production, use certificates from trusted CAs ^(e.g., Let's Encrypt^)
echo - Renew certificates before expiration ^(recommended: 30 days before^)
echo - Keep private keys secure and never commit them to version control
echo - Use strong passphrases for private keys in production
echo.
echo For more information, see: docker\HTTPS_SETUP_GUIDE.md
echo.

:END
