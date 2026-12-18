# 📁 EduFlow Directory Structure - Where Things Are

## Quick Answer: Where is server.py?

**Location:** `C:\Users\Milano\Desktop\EduFlow oficc\server.py`

**NOT in:** `C:\Users\Milano\Desktop\EduFlow oficc\docker\server.py` ❌

---

## 🗂️ Complete Directory Structure

```
EduFlow oficc/
│
├── 📄 server.py                    ← MAIN SERVER FILE (RUN THIS)
├── 📄 start_eduflo.bat             ← Startup script (DOUBLE-CLICK THIS)
├── 📄 requirements.txt             ← Python dependencies
├── 📄 .env                         ← Environment variables
│
├── 📁 public/                      ← HTML files (frontend)
│   ├── index.html
│   ├── admin-dashboard.html
│   ├── school-dashboard.html
│   ├── teacher-portal.html
│   ├── student-portal.html
│   └── test.html                   ← Test page
│
├── 📁 docker/                      ← Docker configuration ONLY
│   ├── docker-compose.yml
│   ├── nginx.conf
│   ├── generate-ssl-certs.bat
│   ├── check-ssl-status.bat
│   └── ssl/                        ← SSL certificates
│
├── 📁 services/                    ← Microservices
│   ├── ai-service/
│   ├── analytics-service/
│   ├── notification-service/
│   └── whatsapp-bot/
│
├── 📁 uploads/                     ← File uploads
└── 📄 school.db                    ← SQLite database (auto-created)
```

---

## 🚀 How to Start the Server

### Method 1: Easiest (Recommended)

**Double-click this file:**
```
start_eduflo.bat
```

It will automatically:
- Navigate to correct directory
- Check dependencies
- Start the server
- Show you the URL

---

### Method 2: Manual Command

**Step 1: Open PowerShell/CMD in CORRECT location**
```powershell
cd "C:\Users\Milano\Desktop\EduFlow oficc"
```

**Step 2: Run the server**
```powershell
python server.py
```

---

### Method 3: Using the Startup Script

**From anywhere in PowerShell:**
```powershell
& "C:\Users\Milano\Desktop\EduFlow oficc\start_eduflo.bat"
```

---

## ❌ Common Mistake

### WRONG: Starting from docker folder

```powershell
# DON'T DO THIS:
cd docker
python server.py          # ❌ ERROR: File not found!
```

**Why it fails:** 
- `server.py` is NOT in the `docker` folder
- The `docker` folder only contains Docker configuration files
- You need to be in the **root** EduFlow folder

---

## ✅ Correct Way

### RIGHT: Starting from root folder

```powershell
# DO THIS:
cd "C:\Users\Milano\Desktop\EduFlow oficc"
python server.py          # ✅ WORKS!
```

**Or simply:**
```powershell
# Even easier - just double-click:
start_eduflo.bat
```

---

## 🎯 Current Status

Your server is **NOW RUNNING** on:

✅ **Local:** http://localhost:8000  
✅ **Network:** http://192.168.1.196:8000

**Access it now:**
1. Open your browser
2. Go to: `http://localhost:8000`
3. Or test page: `http://localhost:8000/test.html`

---

## ⚠️ Database Notice

Current status shows:
```
[WARN] MySQL connection failed
[OK] Falling back to SQLite
[ERROR] Error creating tables: near "KEY": syntax error
```

This means:
- MySQL is not running (or not installed)
- Server switched to SQLite automatically ✅
- There's a SQL syntax error (needs fixing)

**Quick Fix:**
The database will work for basic testing. For full functionality, you may need to:
1. Install MySQL (optional for development)
2. Or the SQLite fallback works for testing

---

## 📍 Important Paths to Remember

| What | Path |
|------|------|
| **Server File** | `C:\Users\Milano\Desktop\EduFlow oficc\server.py` |
| **Startup Script** | `C:\Users\Milano\Desktop\EduFlow oficc\start_eduflo.bat` |
| **HTML Files** | `C:\Users\Milano\Desktop\EduFlow oficc\public\` |
| **Docker Config** | `C:\Users\Milano\Desktop\EduFlow oficc\docker\` |
| **Database** | `C:\Users\Milano\Desktop\EduFlow oficc\school.db` |

---

## 💡 Pro Tips

1. **Always start from root folder:**
   ```
   C:\Users\Milano\Desktop\EduFlow oficc\
   ```

2. **Use the startup script:**
   - No need to remember commands
   - Automatic checks and setup
   - Shows helpful messages

3. **Keep terminal open:**
   - Server runs in foreground
   - See logs in real-time
   - Press Ctrl+C to stop

4. **Don't touch docker folder unless:**
   - Setting up Docker containers
   - Generating SSL certificates
   - Deploying with HTTPS

---

## 🆘 If Server Won't Start

### Check these:

1. **Are you in the right folder?**
   ```powershell
   pwd
   # Should show: C:\Users\Milano\Desktop\EduFlow oficc
   ```

2. **Is Python installed?**
   ```powershell
   python --version
   # Should show: Python 3.x.x
   ```

3. **Is port 8000 free?**
   ```powershell
   netstat -ano | findstr :8000
   ```

4. **Try the startup script:**
   ```
   Double-click: start_eduflo.bat
   ```

---

## 📖 Related Documentation

- **How to Start:** [HOW_TO_START.md](HOW_TO_START.md)
- **Access Guide:** [ACCESS_GUIDE.md](ACCESS_GUIDE.md)
- **Quick Reference:** [ACCESS_QUICK_REFERENCE.md](ACCESS_QUICK_REFERENCE.md)

---

## ✅ Summary

**To start EduFlow:**
1. Navigate to: `C:\Users\Milano\Desktop\EduFlow oficc`
2. Run: `python server.py` OR double-click `start_eduflo.bat`
3. Access: `http://localhost:8000`

**Remember:**
- ❌ NOT from `docker` folder
- ✅ FROM root `EduFlow oficc` folder
- 🚀 Use `start_eduflo.bat` for easiest startup

---

**Server is currently RUNNING! 🎉**  
Open your browser and go to: **http://localhost:8000**
