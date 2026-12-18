# EduFlow Access Guide - Fix CORS & Connection Issues

## ⚠️ Common Error: "Unsafe attempt to load URL"

If you're seeing this error:
```
Unsafe attempt to load URL http://192.168.1.196:8000/index.html from frame with URL chrome-error://chromewebdata/. Domains, protocols and ports must match.
```

**This means you're accessing the application incorrectly!**

---

## ✅ Correct Way to Access EduFlow

### Method 1: Direct Browser Access (Recommended)

**DO NOT** drag and drop HTML files or use `file://` protocol!

Instead:

1. **Start the Flask server:**
   ```bash
   # Windows
   python server.py
   
   # Or use the batch file if available
   start_server.bat
   ```

2. **Open your browser and go to:**
   ```
   http://localhost:8000
   ```
   
   OR if accessing from another device on your network:
   ```
   http://192.168.1.196:8000
   ```

3. **Access specific pages:**
   - Main App: `http://localhost:8000/`
   - Admin Dashboard: `http://localhost:8000/admin-dashboard.html`
   - School Dashboard: `http://localhost:8000/school-dashboard.html`
   - Teacher Portal: `http://localhost:8000/teacher-portal.html`
   - Student Portal: `http://localhost:8000/student-portal.html`

---

### Method 2: Using Docker (HTTPS)

If using Docker with HTTPS configuration:

1. **Start Docker services:**
   ```bash
   cd docker
   docker-compose up -d
   ```

2. **Access via HTTPS:**
   ```
   https://localhost
   ```
   
   Or from network:
   ```
   https://192.168.1.196
   ```

---

## ❌ What NOT To Do

### DON'T:
- ❌ Drag and drop HTML files into browser
- ❌ Use `file:///C:/Users/.../index.html`
- ❌ Open HTML files directly from file explorer
- ❌ Try to run without starting the server first

These will cause:
- CORS errors
- Missing API connections
- Broken functionality
- Security warnings

---

## 🔧 Troubleshooting

### Issue: "Cannot connect to server"

**Solution:**
1. Make sure the server is running:
   ```bash
   python server.py
   ```
2. Check if port 8000 is in use:
   ```bash
   # Windows
   netstat -ano | findstr :8000
   
   # Linux/Mac
   lsof -i :8000
   ```
3. If port is busy, either:
   - Stop the other process
   - Or change the port in `.env`:
     ```
     PORT=8001
     ```

### Issue: "CORS policy blocks request"

**This should not happen with our configuration**, but if it does:

1. **Check server is running on correct interface:**
   In `server.py`, make sure it's listening on `0.0.0.0`:
   ```python
   app.run(host='0.0.0.0', port=PORT, debug=(NODE_ENV == 'development'))
   ```

2. **Verify CORS is enabled:**
   Line 21 in `server.py` should be:
   ```python
   CORS(app, supports_credentials=True)
   ```

3. **Clear browser cache:**
   - Press `Ctrl+Shift+Delete`
   - Clear cached images and files
   - Reload page

### Issue: "Page shows but APIs don't work"

**Solution:**
1. Check that API URLs are relative, not absolute
2. Verify server is running
3. Check browser console for errors
4. Make sure you're accessing via `http://` not `https://` (unless using Docker HTTPS)

---

## 📡 Network Access

### Accessing from Other Devices

To access EduFlow from other devices on your network:

1. **Find your IP address:**
   ```bash
   # Windows
   ipconfig
   
   # Linux/Mac
   ifconfig
   ```
   
   Look for IPv4 Address (e.g., `192.168.1.196`)

2. **Access from other device:**
   ```
   http://YOUR_IP_ADDRESS:8000
   ```
   
   Example:
   ```
   http://192.168.1.196:8000
   ```

3. **Firewall Configuration (if needed):**
   - Allow port 8000 through Windows Firewall
   - Or temporarily disable firewall for testing

---

## 🚀 Quick Start Checklist

- [ ] Python installed and in PATH
- [ ] Dependencies installed: `pip install -r requirements.txt`
- [ ] `.env` file configured
- [ ] Database running (MySQL or SQLite)
- [ ] Server started: `python server.py`
- [ ] Browser opened to `http://localhost:8000`
- [ ] No errors in browser console
- [ ] Login page appears

---

## 📖 For More Help

### Documentation:
- Main README: `README.md`
- HTTPS Guide: `docker/QUICKSTART_HTTPS.md`
- Deployment: `docker/HTTPS_SETUP_GUIDE.md`

### Check Logs:
- Server logs in terminal/console where server is running
- Browser console (F12 → Console tab)
- Network tab (F12 → Network tab)

### Common Commands:

```bash
# Start server
python server.py

# Check what's running on port 8000
netstat -ano | findstr :8000

# Test connection
curl http://localhost:8000/health

# View all routes (if endpoint exists)
curl http://localhost:8000/api/health
```

---

## 🎯 Summary

**CORRECT:**
```
✅ http://localhost:8000
✅ http://192.168.1.196:8000
✅ https://localhost (Docker)
✅ https://192.168.1.196 (Docker)
```

**INCORRECT:**
```
❌ file:///C:/Users/.../index.html
❌ Dragging HTML into browser
❌ Opening from file explorer
❌ chrome-error://chromewebdata/
```

---

**Remember:** Always access EduFlow through the HTTP/HTTPS protocol with the server running, never as a local file!
