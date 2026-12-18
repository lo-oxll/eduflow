@echo off
REM EduFlow HTTPS Configuration Test Script (Windows)
REM This script tests various aspects of the HTTPS setup

SETLOCAL EnableDelayedExpansion

echo.
echo ====================================
echo EduFlow HTTPS Configuration Test
echo ====================================
echo.

SET SSL_DIR=ssl
SET CERT_FILE=%SSL_DIR%\cert.pem
SET KEY_FILE=%SSL_DIR%\key.pem
SET NGINX_CONF=nginx.conf
SET COMPOSE_FILE=docker-compose.yml

REM Test counters
SET TESTS_PASSED=0
SET TESTS_FAILED=0

REM Function to print test result
:print_result
if "%1"=="pass" (
    echo [OK] %2
    set /a TESTS_PASSED+=1
) else (
    echo [FAIL] %2
    set /a TESTS_FAILED+=1
)
goto :EOF

echo Test 1: SSL Directory Structure
echo --------------------------------
if exist "%SSL_DIR%" (
    call :print_result "pass" "SSL directory exists"
) else (
    call :print_result "fail" "SSL directory not found"
)

if exist "%CERT_FILE%" (
    call :print_result "pass" "Certificate file exists"
) else (
    call :print_result "fail" "Certificate file not found"
)

if exist "%KEY_FILE%" (
    call :print_result "pass" "Private key file exists"
) else (
    call :print_result "fail" "Private key file not found"
)

echo.
echo Test 2: Certificate Validation
echo -------------------------------

where openssl >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo WARNING: OpenSSL not found in PATH
    echo Install OpenSSL from: https://slproweb.com/products/Win32OpenSSL.html
    echo Skipping certificate validation...
    goto :TestNginx
)

REM Check certificate format
openssl x509 -in "%CERT_FILE%" -noout 2>nul
if %ERRORLEVEL% EQU 0 (
    call :print_result "pass" "Certificate is valid PEM format"
) else (
    call :print_result "fail" "Certificate is invalid or corrupted"
)

REM Check private key format
openssl rsa -in "%KEY_FILE%" -check -noout 2>nul
if %ERRORLEVEL% EQU 0 (
    call :print_result "pass" "Private key is valid"
) else (
    call :print_result "fail" "Private key is invalid or corrupted"
)

REM Check if certificate and key match
for /f "tokens=*" %%a in ('openssl x509 -noout -modulus -in "%CERT_FILE%" 2^>nul ^| findstr /v "^"') do set CERT_MOD=%%a
for /f "tokens=*" %%a in ('openssl rsa -noout -modulus -in "%KEY_FILE%" 2^>nul ^| findstr /v "^"') do set KEY_MOD=%%a

if "!CERT_MOD!"=="!KEY_MOD!" (
    call :print_result "pass" "Certificate and key match"
) else (
    call :print_result "fail" "Certificate and key do not match"
)

REM Check expiration
for /f "tokens=*" %%a in ('openssl x509 -in "%CERT_FILE%" -noout -enddate 2^>nul') do set EXPIRY=%%a
echo !EXPIRY!

echo.
echo Test 3: Nginx Configuration
echo ----------------------------

:TestNginx
if exist "%NGINX_CONF%" (
    call :print_result "pass" "Nginx configuration file exists"
    
    findstr /C:"listen 443 ssl" "%NGINX_CONF%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTPS listener configured"
    ) else (
        call :print_result "fail" "HTTPS listener not found"
    )
    
    findstr /C:"return 301 https://" "%NGINX_CONF%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTP to HTTPS redirect configured"
    ) else (
        call :print_result "fail" "HTTP to HTTPS redirect missing"
    )
    
    findstr /C:"ssl_certificate /etc/nginx/ssl/cert.pem" "%NGINX_CONF%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "SSL certificate path configured"
    ) else (
        call :print_result "fail" "SSL certificate path missing"
    )
    
    findstr /C:"ssl_certificate_key /etc/nginx/ssl/key.pem" "%NGINX_CONF%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "SSL key path configured"
    ) else (
        call :print_result "fail" "SSL key path missing"
    )
    
    findstr /C:"Strict-Transport-Security" "%NGINX_CONF%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HSTS header configured"
    ) else (
        echo [WARN] HSTS header missing
    )
) else (
    call :print_result "fail" "Nginx configuration file not found"
)

echo.
echo Test 4: Docker Compose Configuration
echo -------------------------------------

if exist "%COMPOSE_FILE%" (
    call :print_result "pass" "Docker Compose file exists"
    
    findstr /C:"nginx:" "%COMPOSE_FILE%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "Nginx service defined"
    ) else (
        call :print_result "fail" "Nginx service not found"
    )
    
    findstr /C:"\"443:443\"" "%COMPOSE_FILE%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTPS port 443 mapped"
    ) else (
        call :print_result "fail" "HTTPS port 443 not mapped"
    )
    
    findstr /C:"\"80:80\"" "%COMPOSE_FILE%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTP port 80 mapped"
    ) else (
        call :print_result "fail" "HTTP port 80 not mapped"
    )
    
    findstr /C:"./ssl:/etc/nginx/ssl" "%COMPOSE_FILE%" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "SSL directory mounted"
    ) else (
        call :print_result "fail" "SSL directory not mounted"
    )
) else (
    call :print_result "fail" "Docker Compose file not found"
)

echo.
echo Test 5: Docker Services ^(If Running^)
echo ---------------------------------------

docker-compose ps nginx 2>nul | findstr "Up" >nul
if %ERRORLEVEL% EQU 0 (
    call :print_result "pass" "Nginx container is running"
    
    REM Try to test HTTPS endpoint
    curl -k --max-time 5 https://localhost/health >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTPS health check successful"
    ) else (
        echo [WARN] Could not reach HTTPS endpoint ^(may need to start services^)
    )
    
    REM Test HTTP redirect
    curl -I --max-time 5 http://localhost 2>nul | findstr "301" >nul
    if !ERRORLEVEL! EQU 0 (
        call :print_result "pass" "HTTP to HTTPS redirect working"
    ) else (
        echo [WARN] HTTP redirect not detected ^(service may not be running^)
    )
) else (
    echo [WARN] Nginx container not running ^(start with: docker-compose up -d^)
)

echo.
echo ====================================
echo Test Summary
echo ====================================
echo Tests Passed: %TESTS_PASSED%
echo Tests Failed: %TESTS_FAILED%
echo.

if %TESTS_FAILED% EQU 0 (
    echo [OK] All tests passed!
    echo.
    echo Next steps:
    echo 1. Start services: docker-compose up -d
    echo 2. Access EduFlow: https://localhost
    echo 3. Run functional tests
    exit /b 0
) else (
    echo [FAIL] Some tests failed. Please review the results above.
    echo.
    echo Common fixes:
    echo - Missing certificates: Run generate-ssl-certs.bat
    echo - Configuration errors: Check nginx.conf and docker-compose.yml
    echo - Service issues: Check Docker logs with 'docker-compose logs'
    exit /b 1
)
