# EduFlow HTTPS Configuration Guide

This guide explains how to configure EduFlow to use HTTPS for secure communication.

## Table of Contents

1. [Quick Start (Development)](#quick-start-development)
2. [Production Setup](#production-setup)
3. [Using Let's Encrypt](#using-lets-encrypt)
4. [Troubleshooting](#troubleshooting)

---

## Quick Start (Development) <a name="quick-start-development"></a>

For development and testing purposes, you can use self-signed certificates:

### Windows:
```bash
cd docker
.\generate-ssl-certs.bat
```

### Linux/Mac:
```bash
cd docker
chmod +x generate-ssl-certs.sh
./generate-ssl-certs.sh
```

This will create:
- `docker/ssl/cert.pem` - SSL certificate
- `docker/ssl/key.pem` - Private key

Then start EduFlow with Docker Compose:
```bash
docker-compose up -d
```

Access EduFlow at: **https://localhost**

> **Note:** Your browser will show a security warning for self-signed certificates. This is normal and expected. You can safely proceed to the site.

---

## Production Setup <a name="production-setup"></a>

For production environments, you should use certificates from a trusted Certificate Authority (CA).

### Option 1: Using Your Own Certificates

1. Obtain SSL certificates from your CA (e.g., DigiCert, Comodo, GlobalSign)
2. You should receive:
   - Certificate file (e.g., `your_domain.crt`)
   - Private key file (e.g., `your_domain.key`)
   - CA bundle/intermediate certificates (if provided)

3. Convert to PEM format if necessary:
   ```bash
   # If you have .crt and .key files, they're usually already in PEM format
   # If you have .pfx or .p12 files:
   openssl pkcs12 -in certificate.pfx -out cert.pem -clcerts
   openssl pkcs12 -in certificate.pfx -out key.pem -nocerts -nodes
   ```

4. Place your certificates in the `docker/ssl/` directory:
   ```
   docker/ssl/
   ├── cert.pem    # Your certificate
   └── key.pem     # Your private key
   ```

5. Update `docker-compose.yml` if you need different certificate paths

6. Start EduFlow:
   ```bash
   docker-compose up -d
   ```

---

## Using Let's Encrypt <a name="using-lets-encrypt"></a>

Let's Encrypt provides free SSL/TLS certificates. Here's how to use them with EduFlow:

### Using Certbot (Recommended):

1. Install Certbot on your server:
   ```bash
   # Ubuntu/Debian
   sudo apt-get install certbot

   # CentOS/RHEL
   sudo yum install certbot
   ```

2. Obtain certificates:
   ```bash
   sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com
   ```

3. Certificates will be stored in `/etc/letsencrypt/live/yourdomain.com/`

4. Update `docker-compose.yml` to mount Let's Encrypt certificates:
   ```yaml
   nginx:
     volumes:
       - ./nginx.conf:/etc/nginx/nginx.conf:ro
       - /etc/letsencrypt/live/yourdomain.com/fullchain.pem:/etc/nginx/ssl/cert.pem:ro
       - /etc/letsencrypt/live/yourdomain.com/privkey.pem:/etc/nginx/ssl/key.pem:ro
   ```

5. Set up automatic renewal:
   ```bash
   # Add to crontab
   0 0 1 * * certbot renew --quiet && docker-compose restart nginx
   ```

### Using Docker with Certbot:

```bash
# Initial certificate
docker run --rm -it -v "$(pwd)/docker/letsencrypt:/etc/letsencrypt" \
  -v "$(pwd)/docker/letsencrypt-backup:/var/lib/letsencrypt" \
  certbot/certbot certonly --standalone -d yourdomain.com

# The certificates will be in docker/letsencrypt/live/yourdomain.com/
```

---

## Configuration Details <a name="configuration-details"></a>

### Nginx SSL Configuration

The EduFlow Nginx configuration includes:

- **TLS 1.2 and 1.3** support only (secure protocols)
- **Modern cipher suites** for optimal security
- **HTTP to HTTPS redirect** (port 80 → 443)
- **HSTS header** for enforced HTTPS
- **Security headers** (X-Frame-Options, X-Content-Type-Options, etc.)
- **WebSocket support** for WhatsApp Bot
- **Rate limiting** for API endpoints

### Ports Exposed

- **Port 80**: HTTP (automatically redirects to HTTPS)
- **Port 443**: HTTPS (secure connection)

### Internal Service Communication

All internal services continue to communicate over HTTP within the Docker network:
- EduFlow API: `http://eduflo-api:8000`
- AI Service: `http://ai-service:8001`
- WhatsApp Bot: `http://whatsapp-bot:3000`
- Analytics Service: `http://analytics-service:8002`

SSL termination happens at the Nginx level, so services don't need individual SSL configuration.

---

## Troubleshooting <a name="troubleshooting"></a>

### Certificate Issues

**Problem:** Nginx fails to start with SSL errors
```
Solution: Check that certificate files exist and are readable
docker-compose logs nginx
```

**Problem:** Browser shows "certificate not trusted"
```
Solution: This is normal for self-signed certificates in development.
For production, use certificates from a trusted CA like Let's Encrypt.
```

### Connection Issues

**Problem:** Can't access EduFlow via HTTPS
```
Solution:
1. Check if Docker containers are running: docker-compose ps
2. Check Nginx logs: docker-compose logs nginx
3. Verify ports are not blocked by firewall
4. Ensure SSL certificates are valid and not expired
```

**Problem:** Mixed content warnings
```
Solution: Ensure all resources (images, scripts, styles) are loaded via HTTPS
or relative URLs. The EduFlow configuration handles this automatically.
```

### Certificate Renewal

**Problem:** Let's Encrypt certificate expired
```
Solution:
1. Renew: sudo certbot renew
2. Restart Nginx: docker-compose restart nginx
```

### Testing SSL Configuration

You can test your SSL configuration using:

```bash
# Test SSL connection
openssl s_client -connect localhost:443 -servername localhost

# Check certificate details
openssl x509 -in docker/ssl/cert.pem -text -noout

# Online tools (for production):
# - https://www.ssllabs.com/ssltest/
# - https://www.digicert.com/help/
```

---

## Security Best Practices

1. **Use strong certificates**: Minimum 2048-bit RSA keys
2. **Enable HSTS**: Already configured in nginx.conf
3. **Keep certificates updated**: Set up renewal reminders
4. **Monitor certificate expiration**: Use monitoring tools
5. **Use HTTPS everywhere**: Don't serve any content over HTTP
6. **Regular security audits**: Use tools like SSL Labs to test configuration

---

## Additional Resources

- [Nginx SSL Documentation](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Let's Encrypt Documentation](https://letsencrypt.org/docs/)
- [SSL Labs Testing Tool](https://www.ssllabs.com/ssltest/)
- [Mozilla SSL Configuration Generator](https://ssl-config.mozilla.org/)

---

For more help, refer to the main EduFlow documentation or open an issue.
