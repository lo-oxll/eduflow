# EduFlow HTTPS Quick Start Guide

Get EduFlow running with HTTPS in 5 minutes!

---

## 🚀 Quick Setup (Development)

### For Windows Users

1. **Open PowerShell or Command Prompt**
   ```cmd
   cd "c:\Users\Milano\Desktop\EduFlow oficc\docker"
   ```

2. **Generate SSL Certificates**
   ```cmd
   .\generate-ssl-certs.bat
   ```

3. **Start All Services**
   ```cmd
   docker-compose up -d
   ```

4. **Access EduFlow**
   - Open browser: `https://localhost`
   - Accept the security warning (normal for self-signed certs)
   - Done! 🎉

### For Linux/Mac Users

1. **Open Terminal**
   ```bash
   cd /path/to/EduFlow/docker
   ```

2. **Generate SSL Certificates**
   ```bash
   chmod +x generate-ssl-certs.sh
   ./generate-ssl-certs.sh
   ```

3. **Start All Services**
   ```bash
   docker-compose up -d
   ```

4. **Access EduFlow**
   - Open browser: `https://localhost`
   - Accept the security warning (normal for self-signed certs)
   - Done! 🎉

---

## ✅ Verify Installation

### Quick Test

```bash
# Check if services are running
docker-compose ps

# Test HTTPS connection
curl -k https://localhost/health

# Should return: OK
```

### Run Full Test Suite

**Windows:**
```cmd
.\test-https-config.bat
```

**Linux/Mac:**
```bash
chmod +x test-https-config.sh
./test-https-config.sh
```

---

## 🔍 What's Running?

| Service | URL | Port |
|---------|-----|------|
| **EduFlow (Main App)** | `https://localhost` | 443 |
| EduFlow API | `https://localhost/api/*` | 443 |
| AI Service | `https://localhost/ai/*` | 443 |
| WhatsApp Bot | `https://localhost/whatsapp/*` | 443 |
| Analytics | `https://localhost/analytics/*` | 443 |

**Internal Ports** (not exposed):
- MySQL: 3306 (internal)
- Redis: 6379 (internal)
- EduFlow API: 8000 (internal)
- AI Service: 8001 (internal)
- WhatsApp Bot: 3000 (internal)
- Analytics: 8002 (internal)

---

## 🛑 Stop Services

```bash
docker-compose down
```

---

## 📋 Common Issues

### Issue: "Address already in use"

**Solution:** Something is using port 80 or 443
```bash
# Windows - Check what's using the ports
netstat -ano | findstr :80
netstat -ano | findstr :443

# Linux/Mac - Check what's using the ports
sudo lsof -i :80
sudo lsof -i :443

# Stop conflicting services or change ports
```

### Issue: "Certificate not trusted"

**Solution:** This is normal for self-signed certificates!
- Click "Advanced" → "Proceed to localhost (unsafe)"
- This is expected in development
- For production, use Let's Encrypt (see HTTPS_SETUP_GUIDE.md)

### Issue: "Docker not found"

**Solution:** Install Docker Desktop
- Download from: https://www.docker.com/products/docker-desktop
- Install and restart your computer
- Try again

### Issue: "OpenSSL not found" (Windows only)

**Solution:** Install OpenSSL
- Download from: https://slproweb.com/products/Win32OpenSSL.html
- Install the appropriate version
- Add to PATH or use the provided batch files

---

## 📖 Next Steps

### Development
- ✅ You're ready to develop with HTTPS!
- ✅ All API calls should use `https://localhost`
- ✅ WebSocket connections work automatically

### Production Deployment

When you're ready for production:

1. **Get a domain name** (e.g., yourschool.com)
2. **Get Let's Encrypt certificates** (FREE!)
   ```bash
   sudo certbot certonly --standalone -d yourdomain.com
   ```
3. **Update docker-compose.yml** with certificate paths
4. **Deploy!**

See [`HTTPS_SETUP_GUIDE.md`](HTTPS_SETUP_GUIDE.md) for detailed production instructions.

---

## 🔧 Useful Commands

```bash
# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f nginx
docker-compose logs -f eduflo-api

# Restart services
docker-compose restart

# Rebuild after changes
docker-compose up -d --build

# Check status
docker-compose ps

# Run tests
./test-https-config.sh          # Linux/Mac
.\test-https-config.bat         # Windows
```

---

## 📚 Documentation

- **Full Setup Guide**: [`HTTPS_SETUP_GUIDE.md`](HTTPS_SETUP_GUIDE.md)
- **Configuration Summary**: [`HTTPS_CONFIGURATION_SUMMARY.md`](HTTPS_CONFIGURATION_SUMMARY.md)
- **Deployment Checklist**: [`DEPLOYMENT_CHECKLIST.md`](DEPLOYMENT_CHECKLIST.md)
- **SSL Directory Info**: [`ssl/README.md`](ssl/README.md)

---

## 🆘 Need Help?

1. Check the troubleshooting section in this guide
2. Run the test script: `./test-https-config.sh`
3. View logs: `docker-compose logs`
4. Read the full documentation

---

**Happy coding with secure HTTPS! 🔐✨**
