# EduFlow HTTPS Deployment Checklist

## Pre-Deployment Checklist

### 1. SSL Certificates
- [ ] SSL directory exists: `docker/ssl/`
- [ ] Certificate file present: `cert.pem`
- [ ] Private key file present: `key.pem`
- [ ] Certificates are valid (not expired)
- [ ] Certificate matches your domain (production only)
- [ ] File permissions are secure (Linux: `chmod 644 cert.pem`, `chmod 600 key.pem`)

### 2. Configuration Files
- [ ] `docker/nginx.conf` updated with SSL settings
- [ ] `docker/docker-compose.yml` configured correctly
- [ ] `.env` file contains all required variables
- [ ] `.gitignore` excludes SSL certificate files

### 3. Docker Environment
- [ ] Docker installed and running
- [ ] Docker Compose installed
- [ ] Required ports available (80, 443)
- [ ] No other services using ports 80/443

### 4. Domain & DNS (Production Only)
- [ ] Domain name configured
- [ ] DNS records point to server IP
- [ ] Firewall allows ports 80 and 443
- [ ] SSL certificate matches domain

---

## Development Deployment Steps

### Step 1: Generate Self-Signed Certificates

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

**Verify:**
- [ ] `docker/ssl/cert.pem` created
- [ ] `docker/ssl/key.pem` created

---

### Step 2: Start Services

```bash
docker-compose up -d
```

**Verify:**
- [ ] All containers started: `docker-compose ps`
- [ ] No errors in logs: `docker-compose logs`
- [ ] MySQL healthy: `docker-compose ps mysql`
- [ ] Redis healthy: `docker-compose ps redis`
- [ ] Nginx running: `docker-compose ps nginx`

---

### Step 3: Test HTTPS Access

**Browser Test:**
- [ ] Open `https://localhost`
- [ ] Accept security warning (expected for self-signed certs)
- [ ] EduFlow login page appears

**Command Line Tests:**
```bash
# Test HTTPS endpoint
curl -k https://localhost/health

# Test HTTP redirect
curl -I http://localhost
# Should show: 301 Moved Permanently → https://localhost

# Test SSL connection
openssl s_client -connect localhost:443
```

**Verify:**
- [ ] Health check returns OK
- [ ] HTTP redirects to HTTPS
- [ ] SSL handshake successful

---

### Step 4: Test Services

**API Service:**
```bash
curl -k https://localhost/api/health
```
- [ ] API responds correctly

**WhatsApp Bot:**
```bash
curl -k https://localhost/whatsapp/health
```
- [ ] WhatsApp endpoint accessible

**Analytics Service:**
```bash
curl -k https://localhost/analytics/health
```
- [ ] Analytics endpoint accessible

**AI Service:**
```bash
curl -k https://localhost/ai/health
```
- [ ] AI service responds

---

## Production Deployment Steps

### Step 1: Obtain SSL Certificates

**Option A: Let's Encrypt (Recommended)**
```bash
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com
```

**Option B: Commercial CA**
- [ ] Purchase certificate from CA
- [ ] Download certificate files
- [ ] Convert to PEM format if needed

**Verify:**
- [ ] Certificate file ready
- [ ] Private key ready
- [ ] CA bundle (if applicable)

---

### Step 2: Install Certificates

**Let's Encrypt:**
Certificates automatically stored in `/etc/letsencrypt/live/yourdomain.com/`

**Manual Installation:**
```bash
# Copy certificates to docker/ssl/
cp /path/to/certificate.crt docker/ssl/cert.pem
cp /path/to/private.key docker/ssl/key.pem

# Set secure permissions
chmod 644 docker/ssl/cert.pem
chmod 600 docker/ssl/key.pem
```

**Verify:**
- [ ] Certificates in correct location
- [ ] Permissions set correctly
- [ ] Certificate matches domain

---

### Step 3: Update Docker Compose (If Needed)

For Let's Encrypt, update `docker/docker-compose.yml`:

```yaml
nginx:
  volumes:
    - ./nginx.conf:/etc/nginx/nginx.conf:ro
    - /etc/letsencrypt/live/yourdomain.com/fullchain.pem:/etc/nginx/ssl/cert.pem:ro
    - /etc/letsencrypt/live/yourdomain.com/privkey.pem:/etc/nginx/ssl/key.pem:ro
```

**Verify:**
- [ ] Volume mounts correct
- [ ] Certificate paths valid
- [ ] Read-only flags set (`:ro`)

---

### Step 4: Deploy

```bash
docker-compose up -d
```

**Verify:**
- [ ] All services start successfully
- [ ] No errors in logs
- [ ] Nginx accepts HTTPS connections

---

### Step 5: Production Verification

**SSL Testing:**
```bash
# Check certificate details
openssl x509 -in docker/ssl/cert.pem -text -noout

# Test SSL connection
openssl s_client -connect yourdomain.com:443 -servername yourdomain.com
```

**Online Tools:**
- [ ] SSL Labs Test: https://www.ssllabs.com/ssltest/
- [ ] DigiCert Checker: https://www.digicert.com/help/

**Functional Tests:**
- [ ] All endpoints accessible via HTTPS
- [ ] HTTP redirects to HTTPS
- [ ] No mixed content warnings
- [ ] WebSocket connections work (WhatsApp)
- [ ] All services respond correctly

---

## Post-Deployment

### Monitoring Setup

**Certificate Expiration:**
```bash
# Add to crontab for Let's Encrypt
0 0 1 * * certbot renew --quiet && docker-compose restart nginx

# Or use monitoring tool
docker-compose exec nginx openssl x509 -in /etc/nginx/ssl/cert.pem -noout -enddate
```

**Health Checks:**
- [ ] Nginx health check configured
- [ ] Service health checks working
- [ ] Monitoring alerts set up

### Security Verification

**Checklist:**
- [ ] HSTS header present
- [ ] Security headers configured
- [ ] TLS 1.2/1.3 only
- [ ] Strong ciphers enabled
- [ ] No deprecated protocols

**Test Headers:**
```bash
curl -kI https://localhost
# Check for:
# - Strict-Transport-Security
# - X-Frame-Options
# - X-Content-Type-Options
# - X-XSS-Protection
```

---

## Troubleshooting

### Common Issues

**Nginx won't start:**
```bash
docker-compose logs nginx
# Check for SSL certificate errors
```

**Certificate errors:**
```bash
# Verify certificate format
openssl x509 -in docker/ssl/cert.pem -text -noout

# Check private key matches
openssl rsa -in docker/ssl/key.pem -check
```

**Port conflicts:**
```bash
# Check what's using ports
netstat -tlnp | grep :80
netstat -tlnp | grep :443
```

**Service communication:**
```bash
# Test internal connectivity
docker-compose exec nginx ping eduflo-api
docker-compose exec nginx curl http://eduflo-api:8000/health
```

---

## Maintenance

### Regular Tasks

**Weekly:**
- [ ] Check certificate expiration
- [ ] Review error logs
- [ ] Verify health checks

**Monthly:**
- [ ] Update SSL/TLS configuration if needed
- [ ] Review security headers
- [ ] Check rate limiting effectiveness

**Before Expiry:**
- [ ] Renew certificates (30 days before expiry)
- [ ] Test renewal process
- [ ] Update monitoring alerts

---

## Rollback Procedure

If HTTPS configuration causes issues:

1. **Stop services:**
   ```bash
   docker-compose down
   ```

2. **Revert changes:**
   ```bash
   git checkout docker/nginx.conf
   git checkout docker/docker-compose.yml
   ```

3. **Start without HTTPS:**
   ```bash
   # Use previous HTTP-only configuration
   docker-compose up -d
   ```

---

## Support Resources

- **Documentation:** `docker/HTTPS_SETUP_GUIDE.md`
- **Configuration Summary:** `docker/HTTPS_CONFIGURATION_SUMMARY.md`
- **SSL Directory Info:** `docker/ssl/README.md`
- **Main README:** `README.md`

---

## Final Checklist

Before going live:

- [ ] All tests passing
- [ ] SSL certificate valid and trusted
- [ ] Security headers configured
- [ ] Monitoring set up
- [ ] Backup/recovery plan ready
- [ ] Documentation updated
- [ ] Team trained on procedures
- [ ] Performance acceptable under load

---

✅ **Deployment Complete!**

Your EduFlow instance is now running with HTTPS encryption.

Access your secure application at: `https://your-domain.com`
