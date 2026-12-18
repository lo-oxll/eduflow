# 🚀 EduFlow - How to Start & Access the Application

## ⚡ Quick Start (Choose One Method)

### Method 1: Using Startup Script (Easiest)

**Windows:**
```batch
Double-click: start_eduflo.bat
```

This will automatically:
- Check Python installation
- Verify dependencies
- Create necessary directories
- Start the server
- Show you the access URL

---

### Method 2: Manual Start

**Step 1: Open Terminal/Command Prompt**
```bash
cd "c:\Users\Milano\Desktop\EduFlow oficc"
```

**Step 2: Start the Server**
```bash
python server.py
```

**Step 3: Access in Browser**
```
http://localhost:8000
```

---

## 🌐 Access URLs

### Local Access (On Same Computer)
```
✅ http://localhost:8000
✅ http://127.0.0.1:8000
```

### Network Access (From Other Devices)

1. **Find your IP address:**
   ```bash
   ipconfig
   ```
   Look for "IPv4 Address" (e.g., `192.168.1.196`)

2. **Access from other device:**
   ```
   http://YOUR_IP_ADDRESS:8000
   
   Example: http://192.168.1.196:8000
   ```

---

## 📱 Available Pages

Once the server is running, access these pages:

| Page | URL |
|------|-----|
| **Home/Test** | `http://localhost:8000/test.html` |
| Main App | `http://localhost:8000/` |
| Admin Dashboard | `http://localhost:8000/admin-dashboard.html` |
| School Dashboard | `http://localhost:8000/school-dashboard.html` |
| Teacher Portal | `http://localhost:8000/teacher-portal.html` |
| Student Portal | `http://localhost:8000/student-portal.html` |

---

## ❌ Common Mistakes (DON'T DO THIS!)

### Wrong Way #1: Opening File Directly
```
❌ file:///C:/Users/Milano/Desktop/EduFlow%20oficc/public/index.html
```
**Why it's wrong:** This bypasses the server and causes CORS errors.

### Wrong Way #2: Dragging HTML to Browser
```
❌ Drag index.html into Chrome
```
**Why it's wrong:** Same as above - no server connection.

### Wrong Way #3: Double-clicking HTML File
```
❌ Double-click index.html in File Explorer
```
**Why it's wrong:** Opens as local file, not through server.

---

## ✅ Correct Way

### Right Way:
1. **Start the server first** (run `start_eduflo.bat` or `python server.py`)
2. **Open browser** (Chrome, Firefox, Edge, etc.)
3. **Type in address bar:** `http://localhost:8000`
4. **Press Enter**

You should see the EduFlow application!

---

## 🔍 Testing if Server is Running

### Test 1: Check Terminal
Look for this message:
```
* Running on http://0.0.0.0:8000
* Running on http://127.0.0.1:8000
```

### Test 2: Visit Test Page
```
http://localhost:8000/test.html
```
This page will automatically test the connection and show if everything is working.

### Test 3: API Health Check
```
http://localhost:8000/api/health
```
Should return JSON with server status.

---

## 🛠️ Troubleshooting

### Problem: "This site can't be reached"

**Solution:**
1. Make sure server is running (check terminal)
2. Verify port 8000 is not blocked by firewall
3. Try `http://127.0.0.1:8000` instead of localhost

### Problem: CORS Error

If you see:
```
Unsafe attempt to load URL...
Domains, protocols and ports must match.
```

**Solution:**
- You're accessing the app incorrectly!
- Make sure you're using `http://localhost:8000` NOT `file:///...`
- See the "Correct Way" section above

### Problem: Port 8000 already in use

**Solution:**
```bash
# Windows - Find what's using port 8000
netstat -ano | findstr :8000

# Kill the process (replace PID with actual number)
taskkill /PID <PID> /F

# Or change port in .env file
PORT=8001
```

### Problem: Python not found

**Solution:**
1. Install Python from https://www.python.org/
2. During installation, check "Add Python to PATH"
3. Restart terminal and try again

---

## 📋 Pre-Flight Checklist

Before starting, make sure:

- [ ] Python 3.7+ is installed
- [ ] You're in the correct directory
- [ ] `.env` file exists (or will be created automatically)
- [ ] No other service is using port 8000
- [ ] Firewall allows port 8000 (if accessing from network)

---

## 🎯 Step-by-Step Guide

### Complete First-Time Setup:

1. **Install Python** (if not installed)
   - Download from python.org
   - Install and add to PATH

2. **Navigate to EduFlow folder**
   ```bash
   cd "c:\Users\Milano\Desktop\EduFlow oficc"
   ```

3. **Run startup script**
   ```bash
   start_eduflo.bat
   ```
   
   OR manually:
   ```bash
   pip install -r requirements.txt
   python server.py
   ```

4. **Wait for server to start**
   - Look for "Running on http://..." message
   - Should take 5-10 seconds

5. **Open browser**
   - Chrome, Firefox, or Edge recommended
   - Don't use Internet Explorer

6. **Go to URL**
   ```
   http://localhost:8000
   ```

7. **Test the application**
   - Try logging in with default admin credentials
   - Username: `admin`
   - Password: `admin123`

---

## 🌍 Network Access Configuration

To access from other devices (phone, tablet, other computers):

### Windows Firewall Setup:

1. **Open Windows Defender Firewall**
2. **Advanced Settings**
3. **Inbound Rules → New Rule**
4. **Port → TCP → Specific local ports: 8000**
5. **Allow the connection**
6. **Name it: EduFlow Server**

### Then access from other device:
```
http://YOUR_COMPUTER_IP:8000
```

Find your IP with:
```bash
ipconfig
```

---

## 📖 Additional Resources

- **Access Guide:** `ACCESS_GUIDE.md` - Detailed connection troubleshooting
- **HTTPS Setup:** `docker/QUICKSTART_HTTPS.md` - For secure HTTPS deployment
- **Main README:** `README.md` - Complete application documentation

---

## 🆘 Still Having Issues?

1. **Check the logs** in the terminal where server is running
2. **Open browser console** (F12) and check for errors
3. **Verify server is responding:**
   ```bash
   curl http://localhost:8000/api/health
   ```
4. **Make sure you're not using file:// protocol**

---

## 💡 Pro Tips

- Keep the terminal window open while using the app
- Use `Ctrl+C` to stop the server when done
- Check `test.html` for a quick connection test
- Bookmark your preferred dashboard page
- Use incognito/private mode if experiencing login issues

---

**Remember: Always start the server BEFORE opening the browser!**

Happy coding! 🎓✨
