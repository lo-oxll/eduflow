#!/bin/bash

# EduFlow SSL Certificate Status Checker
# This script checks the status of SSL certificates

SSL_DIR="./ssl"
CERT_FILE="$SSL_DIR/cert.pem"
KEY_FILE="$SSL_DIR/key.pem"

echo "🔐 EduFlow SSL Certificate Status Check"
echo "========================================"
echo ""

# Check if SSL directory exists
if [ ! -d "$SSL_DIR" ]; then
    echo "❌ SSL directory not found!"
    echo "   Run the certificate generation script first."
    exit 1
fi

# Check certificate files
echo "📁 Checking certificate files..."
if [ ! -f "$CERT_FILE" ]; then
    echo "❌ Certificate file not found: $CERT_FILE"
    echo "   Run the certificate generation script first."
    exit 1
else
    echo "✅ Certificate file found"
fi

if [ ! -f "$KEY_FILE" ]; then
    echo "❌ Private key file not found: $KEY_FILE"
    echo "   Run the certificate generation script first."
    exit 1
else
    echo "✅ Private key file found"
fi

echo ""
echo "📋 Certificate Details:"
echo "----------------------"

# Check certificate expiration
EXPIRY_DATE=$(openssl x509 -in "$CERT_FILE" -noout -enddate 2>/dev/null | cut -d= -f2)
if [ $? -eq 0 ]; then
    echo "Expiration Date: $EXPIRY_DATE"
    
    # Convert to timestamp for comparison
    EXPIRY_TIMESTAMP=$(date -d "$EXPIRY_DATE" +%s 2>/dev/null)
    CURRENT_TIMESTAMP=$(date +%s)
    
    if [ -n "$EXPIRY_TIMESTAMP" ]; then
        DAYS_LEFT=$(( (EXPIRY_TIMESTAMP - CURRENT_TIMESTAMP) / 86400 ))
        
        if [ $DAYS_LEFT -lt 0 ]; then
            echo "⚠️  Status: EXPIRED"
        elif [ $DAYS_LEFT -lt 30 ]; then
            echo "⚠️  Status: EXPIRING SOON ($DAYS_LEFT days left)"
        else
            echo "✅ Status: Valid ($DAYS_LEFT days left)"
        fi
    fi
else
    echo "⚠️  Could not read certificate details"
fi

# Check certificate subject
SUBJECT=$(openssl x509 -in "$CERT_FILE" -noout -subject 2>/dev/null | sed 's/subject=//')
echo "Certificate Subject: $SUBJECT"

# Check certificate issuer
ISSUER=$(openssl x509 -in "$CERT_FILE" -noout -issuer 2>/dev/null | sed 's/issuer=//')
echo "Certificate Issuer: $ISSUER"

# Check if it's self-signed
if [ "$SUBJECT" = "$ISSUER" ]; then
    echo "⚠️  Type: Self-signed certificate (for development only)"
else
    echo "✅ Type: CA-signed certificate (production-ready)"
fi

# Check key size
KEY_SIZE=$(openssl x509 -in "$CERT_FILE" -noout -text | grep "Public-Key:" | grep -oP '\d+')
if [ -n "$KEY_SIZE" ]; then
    if [ "$KEY_SIZE" -ge 2048 ]; then
        echo "✅ Key Size: ${KEY_SIZE}-bit (secure)"
    else
        echo "⚠️  Key Size: ${KEY_SIZE}-bit (weak - consider using 2048-bit or higher)"
    fi
fi

echo ""
echo "🔒 Security Recommendations:"
echo "----------------------------"
echo "• For production, use certificates from trusted CAs (e.g., Let's Encrypt)"
echo "• Renew certificates before expiration (recommended: 30 days before)"
echo "• Keep private keys secure and never commit them to version control"
echo "• Use strong passphrases for private keys in production"

echo ""
echo "📖 For more information, see: docker/HTTPS_SETUP_GUIDE.md"
echo ""
