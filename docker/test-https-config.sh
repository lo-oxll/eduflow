#!/bin/bash

# EduFlow HTTPS Configuration Test Script
# This script tests various aspects of the HTTPS setup

set -e

echo "🔐 EduFlow HTTPS Configuration Test"
echo "===================================="
echo ""

SSL_DIR="./ssl"
CERT_FILE="$SSL_DIR/cert.pem"
KEY_FILE="$SSL_DIR/key.pem"

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test counter
TESTS_PASSED=0
TESTS_FAILED=0

# Function to print test result
print_result() {
    if [ "$1" = "pass" ]; then
        echo -e "${GREEN}✅ PASS${NC}: $2"
        ((TESTS_PASSED++))
    else
        echo -e "${RED}❌ FAIL${NC}: $2"
        ((TESTS_FAILED++))
    fi
}

echo "Test 1: SSL Directory Structure"
echo "--------------------------------"
if [ -d "$SSL_DIR" ]; then
    print_result "pass" "SSL directory exists"
else
    print_result "fail" "SSL directory not found"
fi

if [ -f "$CERT_FILE" ]; then
    print_result "pass" "Certificate file exists"
else
    print_result "fail" "Certificate file not found"
fi

if [ -f "$KEY_FILE" ]; then
    print_result "pass" "Private key file exists"
else
    print_result "fail" "Private key file not found"
fi

echo ""
echo "Test 2: Certificate Validation"
echo "-------------------------------"

if command -v openssl &> /dev/null; then
    # Check certificate format
    if openssl x509 -in "$CERT_FILE" -noout 2>/dev/null; then
        print_result "pass" "Certificate is valid PEM format"
    else
        print_result "fail" "Certificate is invalid or corrupted"
    fi
    
    # Check private key format
    if openssl rsa -in "$KEY_FILE" -check -noout 2>/dev/null; then
        print_result "pass" "Private key is valid"
    else
        print_result "fail" "Private key is invalid or corrupted"
    fi
    
    # Check if certificate and key match
    CERT_MODULUS=$(openssl x509 -noout -modulus -in "$CERT_FILE" 2>/dev/null | md5sum)
    KEY_MODULUS=$(openssl rsa -noout -modulus -in "$KEY_FILE" 2>/dev/null | md5sum)
    
    if [ "$CERT_MODULUS" = "$KEY_MODULUS" ]; then
        print_result "pass" "Certificate and key match"
    else
        print_result "fail" "Certificate and key do not match"
    fi
    
    # Check expiration
    EXPIRY_DATE=$(openssl x509 -in "$CERT_FILE" -noout -enddate 2>/dev/null | cut -d= -f2)
    echo "Certificate expires: $EXPIRY_DATE"
    
    EXPIRY_TIMESTAMP=$(date -d "$EXPIRY_DATE" +%s 2>/dev/null)
    CURRENT_TIMESTAMP=$(date +%s)
    DAYS_LEFT=$(( (EXPIRY_TIMESTAMP - CURRENT_TIMESTAMP) / 86400 ))
    
    if [ $DAYS_LEFT -gt 30 ]; then
        print_result "pass" "Certificate valid for $DAYS_LEFT days"
    elif [ $DAYS_LEFT -gt 0 ]; then
        print_result "warn" "Certificate expiring soon ($DAYS_LEFT days left)"
    else
        print_result "fail" "Certificate has expired"
    fi
    
    # Check key size
    KEY_SIZE=$(openssl x509 -in "$CERT_FILE" -noout -text 2>/dev/null | grep "Public-Key:" | grep -oP '\d+')
    if [ -n "$KEY_SIZE" ] && [ "$KEY_SIZE" -ge 2048 ]; then
        print_result "pass" "Key size is ${KEY_SIZE}-bit (secure)"
    else
        print_result "warn" "Key size is weak (should be at least 2048-bit)"
    fi
else
    echo -e "${YELLOW}⚠️  OpenSSL not installed. Skipping certificate validation.${NC}"
fi

echo ""
echo "Test 3: Nginx Configuration"
echo "----------------------------"

NGINX_CONF="./nginx.conf"
if [ -f "$NGINX_CONF" ]; then
    print_result "pass" "Nginx configuration file exists"
    
    # Check for SSL configuration
    if grep -q "listen 443 ssl" "$NGINX_CONF"; then
        print_result "pass" "HTTPS listener configured"
    else
        print_result "fail" "HTTPS listener not found"
    fi
    
    # Check for HTTP redirect
    if grep -q "return 301 https://" "$NGINX_CONF"; then
        print_result "pass" "HTTP to HTTPS redirect configured"
    else
        print_result "fail" "HTTP to HTTPS redirect missing"
    fi
    
    # Check for SSL certificate paths
    if grep -q "ssl_certificate /etc/nginx/ssl/cert.pem" "$NGINX_CONF"; then
        print_result "pass" "SSL certificate path configured"
    else
        print_result "fail" "SSL certificate path missing"
    fi
    
    if grep -q "ssl_certificate_key /etc/nginx/ssl/key.pem" "$NGINX_CONF"; then
        print_result "pass" "SSL key path configured"
    else
        print_result "fail" "SSL key path missing"
    fi
    
    # Check for security headers
    if grep -q "Strict-Transport-Security" "$NGINX_CONF"; then
        print_result "pass" "HSTS header configured"
    else
        print_result "warn" "HSTS header missing"
    fi
else
    print_result "fail" "Nginx configuration file not found"
fi

echo ""
echo "Test 4: Docker Compose Configuration"
echo "-------------------------------------"

COMPOSE_FILE="./docker-compose.yml"
if [ -f "$COMPOSE_FILE" ]; then
    print_result "pass" "Docker Compose file exists"
    
    # Check for Nginx service
    if grep -q "nginx:" "$COMPOSE_FILE"; then
        print_result "pass" "Nginx service defined"
    else
        print_result "fail" "Nginx service not found"
    fi
    
    # Check for port mappings
    if grep -q '"443:443"' "$COMPOSE_FILE"; then
        print_result "pass" "HTTPS port 443 mapped"
    else
        print_result "fail" "HTTPS port 443 not mapped"
    fi
    
    if grep -q '"80:80"' "$COMPOSE_FILE"; then
        print_result "pass" "HTTP port 80 mapped"
    else
        print_result "fail" "HTTP port 80 not mapped"
    fi
    
    # Check for SSL volume mount
    if grep -q "./ssl:/etc/nginx/ssl" "$COMPOSE_FILE"; then
        print_result "pass" "SSL directory mounted"
    else
        print_result "fail" "SSL directory not mounted"
    fi
else
    print_result "fail" "Docker Compose file not found"
fi

echo ""
echo "Test 5: Docker Services (If Running)"
echo "-------------------------------------"

if command -v docker-compose &> /dev/null; then
    if docker-compose ps nginx 2>/dev/null | grep -q "Up"; then
        print_result "pass" "Nginx container is running"
        
        # Try to test HTTPS endpoint
        if curl -k --max-time 5 https://localhost/health 2>/dev/null; then
            print_result "pass" "HTTPS health check successful"
        else
            print_result "warn" "Could not reach HTTPS endpoint (may need to start services)"
        fi
        
        # Test HTTP redirect
        HTTP_RESPONSE=$(curl -I --max-time 5 http://localhost 2>/dev/null || true)
        if echo "$HTTP_RESPONSE" | grep -q "301 Moved Permanently"; then
            print_result "pass" "HTTP to HTTPS redirect working"
        else
            print_result "warn" "HTTP redirect not detected (service may not be running)"
        fi
    else
        print_result "warn" "Nginx container not running (start with: docker-compose up -d)"
    fi
else
    echo -e "${YELLOW}⚠️  Docker Compose not available. Skipping service tests.${NC}"
fi

echo ""
echo "===================================="
echo "Test Summary"
echo "===================================="
echo -e "Tests Passed: ${GREEN}$TESTS_PASSED${NC}"
echo -e "Tests Failed: ${RED}$TESTS_FAILED${NC}"
echo ""

if [ $TESTS_FAILED -eq 0 ]; then
    echo -e "${GREEN}✅ All tests passed!${NC}"
    echo ""
    echo "Next steps:"
    echo "1. Start services: docker-compose up -d"
    echo "2. Access EduFlow: https://localhost"
    echo "3. Run functional tests"
    exit 0
else
    echo -e "${RED}❌ Some tests failed. Please review the results above.${NC}"
    echo ""
    echo "Common fixes:"
    echo "- Missing certificates: Run generate-ssl-certs.sh or generate-ssl-certs.bat"
    echo "- Configuration errors: Check nginx.conf and docker-compose.yml"
    echo "- Service issues: Check Docker logs with 'docker-compose logs'"
    exit 1
fi
