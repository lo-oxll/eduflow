# SSL/TLS Certificates Directory

This directory contains SSL/TLS certificates for HTTPS configuration.

## Files Structure

```
ssl/
├── cert.pem          # SSL certificate (public)
└── key.pem           # Private key (KEEP SECURE!)
```

## Quick Start

### Generate Self-Signed Certificates (Development Only)

**Windows:**
```cmd
cd docker
.\generate-ssl-certs.bat
```

**Linux/Mac:**
```bash
cd docker
chmod +x generate-ssl-certs.sh
./generate-ssl-certs.sh
```

## For Production Use

1. **Obtain certificates from a trusted CA** (e.g., Let's Encrypt, DigiCert, Comodo)
2. **Place your certificates in this directory:**
   - Rename your certificate to `cert.pem`
   - Rename your private key to `key.pem`

3. **Start EduFlow:**
   ```bash
   docker-compose up -d
   ```

## Certificate Requirements

- **Format**: PEM format
- **Key Size**: Minimum 2048-bit RSA
- **Validity**: Check expiration date
- **Domain**: Should match your domain name

## Security Notes

⚠️ **IMPORTANT:**
- Never commit private keys to version control
- Keep `key.pem` secure and set proper permissions
- For production, use certificates from trusted Certificate Authorities
- Regularly renew certificates before expiration

## File Permissions (Linux/Mac)

```bash
# Set secure permissions
chmod 644 cert.pem
chmod 600 key.pem
```

## Verification

To verify your certificates are working:

```bash
# Check certificate details
openssl x509 -in cert.pem -text -noout

# Test SSL connection
openssl s_client -connect localhost:443
```

## Let's Encrypt Users

If using Let's Encrypt, you can symlink certificates instead of copying:

```bash
ln -s /etc/letsencrypt/live/yourdomain.com/fullchain.pem ssl/cert.pem
ln -s /etc/letsencrypt/live/yourdomain.com/privkey.pem ssl/key.pem
```

Make sure Docker Compose is configured to follow symlinks if needed.
