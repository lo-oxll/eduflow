#!/bin/bash

# SSL Certificate Generation Script for EduFlow
# This script generates self-signed certificates for development/testing purposes

SSL_DIR="./ssl"
CERT_FILE="$SSL_DIR/cert.pem"
KEY_FILE="$SSL_DIR/key.pem"
DAYS_VALID=365

echo "🔐 EduFlow SSL Certificate Generator"
echo "===================================="

# Create SSL directory if it doesn't exist
if [ ! -d "$SSL_DIR" ]; then
    echo "Creating SSL directory..."
    mkdir -p "$SSL_DIR"
fi

# Check if certificates already exist
if [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
    echo "⚠️  SSL certificates already exist!"
    read -p "Do you want to overwrite them? (y/n): " OVERWRITE
    if [ "$OVERWRITE" != "y" ]; then
        echo "Certificate generation cancelled."
        exit 0
    fi
fi

echo "Generating self-signed SSL certificate..."
echo ""

# Generate self-signed certificate
openssl req -x509 -nodes -days $DAYS_VALID -newkey rsa:2048 \
    -keyout "$KEY_FILE" \
    -out "$CERT_FILE" \
    -subj "/C=US/ST=State/L=City/O=EduFlow/OU=IT/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1,IP:::1"

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ SSL certificates generated successfully!"
    echo ""
    echo "Certificate files:"
    echo "  - Certificate: $CERT_FILE"
    echo "  - Private Key: $KEY_FILE"
    echo ""
    echo "⚠️  IMPORTANT: These are self-signed certificates for development only."
    echo "   For production, use certificates from a trusted CA (e.g., Let's Encrypt)."
    echo ""
    echo "To use these certificates:"
    echo "  1. Run: docker-compose up -d"
    echo "  2. Access EduFlow at: https://localhost"
    echo ""
    echo "📝 Note: Your browser may show a security warning. This is normal for"
    echo "   self-signed certificates. You can safely proceed to the site."
else
    echo ""
    echo "❌ Failed to generate SSL certificates!"
    echo "   Make sure OpenSSL is installed and you have write permissions."
    exit 1
fi
