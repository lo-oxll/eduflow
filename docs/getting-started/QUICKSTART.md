# 🚀 EduFlow Multi-Service Platform - Quick Start Guide

## Overview

EduFlow has been transformed into a **microservices architecture** with 5 independent services that work together to provide a comprehensive educational platform.

---

## 🏗️ Architecture Summary

### The 5 Services

1. **EduFlow API** (Flask) - Core backend at `http://localhost:8000`
2. **AI Models Service** (FastAPI) - ML capabilities at `http://localhost:8001`
3. **WhatsApp Bot** (Node.js) - Communication interface at `http://localhost:3000`
4. **Notification Service** (Celery) - Async notifications via Redis
5. **Analytics Service** (Flask) - Data insights at `http://localhost:8002`

All services communicate through an **Nginx API Gateway** at `http://localhost:80`

---

## ⚡ Quick Start (5 Minutes)

### Step 1: Prerequisites Check

Ensure you have installed:
- ✅ Docker Desktop (for Windows)
- ✅ Python 3.11+
- ✅ Node.js 18+

### Step 2: Navigate to Project

```powershell
cd "c:\Users\Milano\Desktop\EduFlow oficc"
```

### Step 3: Configure Environment

```powershell
# Copy the environment template
Copy-Item docker\.env.docker .env

# IMPORTANT: Edit .env and change these critical values:
# - MYSQL_ROOT_PASSWORD
# - MYSQL_PASSWORD
# - REDIS_PASSWORD
# - JWT_SECRET (generate new random string)
# - All SERVICE_TOKENs
```

### Step 4: Start All Services

```powershell
# Start everything with one command
docker-compose -f docker/docker-compose.yml up -d

# Wait 30 seconds for services to initialize

# Check if all services are running
docker-compose ps
```

Expected output:
```
NAME                    STATUS         PORTS
eduflo-mysql            healthy        
eduflo-redis            healthy        
eduflo-api              Up             
ai-service              Up             
whatsapp-bot            Up             
notification-worker     Up             
celery-beat             Up             
analytics-service       Up             
eduflo-gateway          Up             0.0.0.0:80->80/tcp
```

### Step 5: Verify Health Checks

```powershell
# Test each service
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:3000/health
curl http://localhost:8002/health

# Or test through gateway
curl http://localhost/health
```

All should return `{"status": "healthy", ...}`

---

## 🎯 Testing the Services

### 1. Test EduFlow API

```powershell
# Access main API through gateway
curl http://localhost/api/health

# Try existing endpoints (from original EduFlow)
curl http://localhost/api/students
```

### 2. Test AI Service

```powershell
# Get active models
curl http://localhost/ai/api/v1/models/active

# Test student performance prediction
curl -X POST http://localhost/ai/api/v1/predictions/student-performance `
  -H "Content-Type: application/json" `
  -Data '{
    "student_id": "STD-12345",
    "historical_grades": [{"subject": "math", "grade": 85}],
    "attendance_rate": 0.95
  }'
```

### 3. Test WhatsApp Bot

```powershell
# Check connection status
curl http://localhost/whatsapp/api/v1/connection-status

# In production, scan QR code shown in terminal to connect WhatsApp
```

### 4. Test Analytics Service

```powershell
# Get dashboard overview
curl http://localhost/analytics/api/v1/analytics/dashboard/overview

# Get student analytics (mock data)
curl http://localhost/analytics/api/v1/analytics/students/STD-12345
```

### 5. Test Notification Service

Notifications work asynchronously via Celery tasks. Check logs:

```powershell
# View notification service logs
docker-compose logs -f notification-worker
```

---

## 🔧 Development Workflow

### Starting Individual Services

```powershell
# Start only EduFlow API
docker-compose up -d eduflo-api

# Start only AI Service
docker-compose up -d ai-service

# Start specific service and view logs
docker-compose up -d whatsapp-bot
docker-compose logs -f whatsapp-bot
```

### Rebuilding After Code Changes

```powershell
# Rebuild specific service
docker-compose build ai-service
docker-compose up -d ai-service

# Rebuild all services
docker-compose build
docker-compose up -d
```

### Viewing Logs

```powershell
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f ai-service
docker-compose logs -f whatsapp-bot

# Last 100 lines
docker-compose logs --tail=100 ai-service
```

### Stopping Services

```powershell
# Stop all services
docker-compose down

# Stop specific service
docker-compose stop ai-service

# Stop and remove volumes (WARNING: deletes data!)
docker-compose down -v
```

---

## 📁 Project Structure

```
EduFlow/
├── docker/
│   ├── docker-compose.yml          # Main orchestration file
│   ├── nginx.conf                  # API Gateway configuration
│   ├── Dockerfile.eduflow-api      # EduFlow container
│   ├── Dockerfile.ai-service       # AI service container
│   ├── Dockerfile.whatsapp-bot     # WhatsApp container
│   ├── Dockerfile.notification-service  # Celery container
│   ├── Dockerfile.analytics-service     # Analytics container
│   └── .env.docker                 # Environment template
│
├── services/
│   ├── common/                     # Shared libraries
│   │   ├── logging_config.py
│   │   └── http_client.py
│   │
│   ├── ai-service/                 # AI/ML Service
│   │   ├── main.py
│   │   ├── requirements.txt
│   │   ├── routes/
│   │   └── models/
│   │
│   ├── whatsapp-bot/               # WhatsApp Bot
│   │   ├── src/index.js
│   │   ├── package.json
│   │   ├── handlers/
│   │   └── whatsapp/
│   │
│   ├── notification-service/       # Celery Notifications
│   │   ├── celery_app.py
│   │   ├── requirements.txt
│   │   └── tasks/
│   │
│   └── analytics-service/          # Analytics & Reporting
│       ├── main.py
│       ├── requirements.txt
│       └── analytics/
│
└── [Original EduFlow files]        # Existing Flask app
```

---

## 🔐 Critical Configuration

### Must Change Before Production

1. **Database Passwords** in `.env`:
   ```bash
   MYSQL_ROOT_PASSWORD=<generate-strong-password>
   MYSQL_PASSWORD=<generate-strong-password>
   REDIS_PASSWORD=<generate-strong-password>
   ```

2. **Service Tokens** in `.env`:
   ```bash
   EDUFLO_API_TOKEN=<random-32-char-string>
   AI_SERVICE_TOKEN=<random-32-char-string>
   WHATSAPP_SERVICE_TOKEN=<random-32-char-string>
   NOTIFICATION_SERVICE_TOKEN=<random-32-char-string>
   ANALYTICS_SERVICE_TOKEN=<random-32-char-string>
   JWT_SECRET=<random-32-char-string>
   ```

3. **Generate Secure Tokens**:
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

---

## 🐛 Troubleshooting

### Service Won't Start

```powershell
# Check logs for errors
docker-compose logs <service-name>

# Common issues:
# - Port already in use: Change port in docker-compose.yml
# - Database not ready: Wait for mysql health check
# - Missing environment variables: Check .env file
```

### Can't Connect to Database

```powershell
# Check MySQL is healthy
docker-compose ps mysql

# View MySQL logs
docker-compose logs mysql

# Connect to MySQL directly
docker-compose exec mysql mysql -u root -p
```

### WhatsApp Bot Not Connecting

1. Check terminal for QR code
2. Scan QR with WhatsApp on phone
3. Ensure session directory exists
4. Check phone has internet connection

### Ports Already in Use

Edit `docker/docker-compose.yml` and change port mappings:
```yaml
ports:
  - "8080:80"    # Change 80 to 8080
  - "8001:8001"  # Change if needed
```

---

## 📊 Service Communication Example

### Calling AI Service from EduFlow API

```python
# In your EduFlow API code
from common.http_client import ServiceHTTPClient

# Initialize client
ai_client = ServiceHTTPClient(
    base_url=os.getenv('AI_SERVICE_URL', 'http://ai-service:8001'),
    service_token=os.getenv('AI_SERVICE_TOKEN')
)

# Make prediction
response = ai_client.post('/api/v1/predictions/student-performance', json={
    'student_id': student_id,
    'historical_grades': grades
})

prediction = response.json()
```

### Publishing Events

```python
from event_bus.pubsub import publish_event

# When a grade is published
publish_event('GRADE_PUBLISHED', {
    'student_id': 'STD-12345',
    'subject': 'Mathematics',
    'grade': 85.5
})
```

---

## 🎓 Next Steps

1. ✅ **Familiarize yourself** with each service's purpose
2. ✅ **Test all endpoints** using curl or Postman
3. ✅ **Review the code** in each service directory
4. ✅ **Read full documentation** in `MULTISERVICE_DEPLOYMENT.md`
5. ✅ **Start developing** your features!

---

## 📚 Additional Resources

- **Full Deployment Guide**: `MULTISERVICE_DEPLOYMENT.md`
- **API Documentation**: Available at `/docs` on each service
- **Original EduFlow Docs**: `README.md`, `DEPLOYMENT.md`

---

## 💡 Tips

- Use `docker-compose ps` frequently to check service status
- Tail logs during development: `docker-compose logs -f`
- Rebuild only changed services to save time
- Keep `.env` file secure and never commit it to Git
- Test inter-service communication early and often

---

**Happy Coding! 🚀**

*Need help? Check logs first, then consult MULTISERVICE_DEPLOYMENT.md*
