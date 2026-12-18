# 📱 EduFlow WhatsApp Integration Guide

Complete guide for integrating WhatsApp messaging with EduFlow system.

---

## 🎯 Overview

The EduFlow WhatsApp integration provides automated messaging capabilities for:
- ✅ Grade notifications
- ✅ Attendance alerts
- ✅ Assignment reminders
- ✅ School announcements
- ✅ Parent-teacher meeting invitations
- ✅ Exam schedules

---

## 🏗️ Architecture

```
┌─────────────────┐
│   EduFlow API   │
│    (Flask)      │
└────────┬────────┘
         │ HTTP/REST
         │ Service-to-Service Auth
         ▼
┌─────────────────┐
│  WhatsApp Bot   │
│   (Node.js)     │
│   - Baileys     │
│   - Express     │
└────────┬────────┘
         │ WebSocket
         ▼
┌─────────────────┐
│  WhatsApp Web   │
│    Network      │
└─────────────────┘
```

---

## 📦 Components

### 1. WhatsApp Bot Service (`services/whatsapp-bot/`)

**Main Files:**
- `src/index.js` - Main bot server
- `src/handlers/commands.js` - Message handlers
- `src/whatsapp/client.js` - WhatsApp connection
- `src/utils/logger.js` - Logging utility

**Dependencies:**
- `@whiskeysockets/baileys` - WhatsApp Web JS library
- `express` - Web server
- `socket.io` - Real-time communication
- `axios` - HTTP client

### 2. Message Templates (`src/utils/message_templates.py`)

Pre-formatted message templates for different notification types:
- Bilingual support (English/Arabic)
- Professional formatting with emojis
- Priority levels

### 3. Integration Client (`src/integrations/eduflo_client.py`)

HTTP client for communicating with WhatsApp bot:
- Retry logic
- Circuit breaker pattern
- Service authentication

### 4. Notification Service (`src/notifications/whatsapp_service.py`)

High-level notification service:
- Template management
- Bulk messaging
- Priority handling

### 5. API Routes (`services/integrations/whatsapp_routes.py`)

Flask routes for WhatsApp integration:
- RESTful endpoints
- Authentication
- Validation

---

## 🚀 Setup Instructions

### Prerequisites

1. **Python 3.7+** installed
2. **Node.js 18+** installed
3. **WhatsApp Business phone number** (can be regular number for testing)

### Step 1: Install Dependencies

**WhatsApp Bot (Node.js):**
```bash
cd services/whatsapp-bot
npm install
```

**EduFlow API (Python):**
```bash
pip install -r requirements.txt
```

### Step 2: Configure Environment Variables

Create or update `.env` file:

```bash
# WhatsApp Bot Configuration
WHATSAPP_BOT_URL=http://localhost:3000
WHATSAPP_SERVICE_TOKEN=your_secure_token_here
WHATSAPP_NOTIFICATIONS_ENABLED=true
DEFAULT_LANGUAGE=en
WHATSAPP_TIMEOUT=30

# For Docker deployment
WHATSAPP_SESSION_PATH=./session
PORT=3000
```

### Step 3: Start WhatsApp Bot Service

**Development Mode:**
```bash
cd services/whatsapp-bot
npm run dev
```

**Production Mode:**
```bash
cd services/whatsapp-bot
npm start
```

**What happens:**
1. Bot starts on port 3000
2. QR code appears in terminal
3. Scan QR with WhatsApp mobile app
4. Connection established ✓

### Step 4: Start EduFlow API Server

```bash
python server.py
```

**Verify Integration:**
```bash
curl http://localhost:8000/api/whatsapp/health
```

Expected response:
```json
{
  "success": true,
  "status": "healthy",
  "service": "whatsapp-integration"
}
```

---

## 📤 Sending Messages

### 1. Send Grade Notification

**Endpoint:** `POST /api/whatsapp/send-grade-notification`

**Request:**
```json
{
  "student_phone": "+9647701234567",
  "student_name": "Ahmed Mohammed",
  "subject": "Mathematics",
  "grade": 95.5,
  "max_grade": 100,
  "teacher_name": "Mr. Ali Hassan",
  "language": "en"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Grade notification sent successfully",
  "data": {
    "message_id": "ABC123XYZ",
    "timestamp": "2024-01-15T10:30:00Z",
    "status": "sent"
  }
}
```

### 2. Send Attendance Alert

**Endpoint:** `POST /api/whatsapp/send-attendance-alert`

**Request:**
```json
{
  "parent_phone": "+9647701234567",
  "student_name": "Fatima Ahmed",
  "absence_count": 5,
  "total_days": 30,
  "school_name": "Baghdad International School",
  "language": "ar"
}
```

### 3. Send Assignment Reminder

**Endpoint:** `POST /api/whatsapp/send-assignment-reminder`

**Request:**
```json
{
  "student_phone": "+9647709876543",
  "student_name": "Omar Khalid",
  "assignment_title": "Chapter 5 Problems",
  "subject": "Physics",
  "due_date": "2024-01-20",
  "teacher_name": "Dr. Sarah Mahmood",
  "language": "en"
}
```

### 4. Send School Announcement

**Endpoint:** `POST /api/whatsapp/send-announcement`

**Request:**
```json
{
  "recipients": [
    "+9647701234567",
    "+9647709876543"
  ],
  "title": "School Closure Notice",
  "content": "School will be closed tomorrow due to weather conditions.",
  "sender": "School Administration",
  "priority": "high",
  "language": "en"
}
```

### 5. Send Test Message

**Endpoint:** `POST /api/whatsapp/test-message`

**Request:**
```json
{
  "phone": "+9647701234567",
  "message": "Test message from EduFlow"
}
```

---

## 🔧 Usage Examples

### Python Example (Direct Integration)

```python
from services.whatsapp_bot.src.notifications.whatsapp_service import (
    get_whatsapp_notification_service
)

# Get service instance
service = get_whatsapp_notification_service()

# Send grade notification
result = service.send_grade_notification(
    student_phone="+9647701234567",
    student_name="Ahmed Mohammed",
    subject="Mathematics",
    grade=95.5,
    max_grade=100,
    teacher_name="Mr. Ali Hassan",
    language="en"
)

print(result)
# {'success': True, 'message_id': '...', 'status': 'sent'}
```

### JavaScript Example (HTTP Request)

```javascript
const axios = require('axios');

async function sendGradeNotification() {
  try {
    const response = await axios.post(
      'http://localhost:8000/api/whatsapp/send-grade-notification',
      {
        student_phone: '+9647701234567',
        student_name: 'Ahmed Mohammed',
        subject: 'Mathematics',
        grade: 95.5,
        max_grade: 100,
        teacher_name: 'Mr. Ali Hassan',
        language: 'en'
      },
      {
        headers: {
          'X-Service-Token': 'your_token_here'
        }
      }
    );
    
    console.log('Success:', response.data);
  } catch (error) {
    console.error('Error:', error.response?.data || error.message);
  }
}

sendGradeNotification();
```

### cURL Example

```bash
curl -X POST http://localhost:8000/api/whatsapp/send-grade-notification \
  -H "Content-Type: application/json" \
  -H "X-Service-Token: your_token_here" \
  -d '{
    "student_phone": "+9647701234567",
    "student_name": "Ahmed Mohammed",
    "subject": "Mathematics",
    "grade": 95.5,
    "max_grade": 100,
    "teacher_name": "Mr. Ali Hassan",
    "language": "en"
  }'
```

---

## 🎨 Message Templates

### Grade Notification (English)

```
*New Grade Notification* 🎓

Student: Ahmed Mohammed
Subject: Mathematics
Grade: 95.5 / 100
Percentage: 95.5%
Teacher: Mr. Ali Hassan

Date Issued: 2024-01-15 10:30

Great job! Keep it up! 🌟

_EduFlow Educational System_
```

### Attendance Alert (Arabic)

```
⚠️ *تنبيه حضور وغياب* ⚠️

الطالب: فاطمة أحمد
عدد الغيابات: 5 يوم
إجمالي الأيام الدراسية: 30 يوم
نسبة الحضور: 83.3%
المدرسة: مدرسة بغداد الدولية

يرجى متابعة انتظام الطالب في الحضور.

_نظام EduFlow - قسم الحضور_
```

### Assignment Reminder

```
*Reminder* 📝 *Assignment Reminder*

Student: Omar Khalid
Title: Chapter 5 Problems
Subject: Physics
Due Date: 2024-01-20
Days Remaining: 5 days
Teacher: Dr. Sarah Mahmood

Don't forget to submit on time! ⏰

_EduFlow System - Assignments_
```

---

## 🔒 Security

### Service-to-Service Authentication

All WhatsApp API endpoints require `X-Service-Token` header:

```python
headers = {
    'X-Service-Token': os.getenv('WHATSAPP_SERVICE_TOKEN')
}
```

### Rate Limiting

- Default: 10 messages per second
- Bulk messages: Batched with delays
- Configurable via environment variables

### Phone Number Formatting

```python
from services.whatsapp_bot.src.integrations.eduflo_client import WhatsAppServiceClient

client = WhatsAppServiceClient()
formatted = client.format_phone_number("07701234567", country_code="964")
# Result: "+9647701234567"
```

---

## 📊 Monitoring

### Check Health Status

**Endpoint:** `GET /api/whatsapp/health`

```bash
curl http://localhost:8000/api/whatsapp/health
```

**Response:**
```json
{
  "success": true,
  "status": "healthy",
  "data": {
    "enabled": true,
    "health": {
      "status": "healthy",
      "service": "whatsapp-bot",
      "version": "1.0.0"
    },
    "connection": {
      "state": "connected",
      "connected": true
    }
  }
}
```

### Check Connection Status

**Endpoint:** `GET /api/whatsapp/status`

```bash
curl http://localhost:8000/api/whatsapp/status
```

---

## 🛠️ Troubleshooting

### Issue: QR Code Not Appearing

**Solution:**
```bash
# Clear session data
rm -rf services/whatsapp-bot/session/*

# Restart bot
npm run dev
```

### Issue: Messages Not Sending

**Checklist:**
1. ✓ WhatsApp bot is running (`http://localhost:3000/health`)
2. ✓ Connection status shows "connected"
3. ✓ Phone numbers are correctly formatted
4. ✓ Service token is valid

**Debug:**
```bash
# Check bot logs
docker-compose logs whatsapp-bot

# Test connection
curl http://localhost:3000/api/v1/connection-status
```

### Issue: Service Authentication Failed

**Solution:**
1. Verify `WHATSAPP_SERVICE_TOKEN` in `.env`
2. Ensure token matches in both services
3. Regenerate token if needed:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

---

## 🚀 Production Deployment

### Docker Compose Setup

The WhatsApp bot is already configured in `docker/docker-compose.yml`:

```yaml
whatsapp-bot:
  build:
    context: ..
    dockerfile: docker/Dockerfile.whatsapp-bot
  container_name: whatsapp-bot
  ports:
    - "3000:3000"
  environment:
    WHATSAPP_SESSION_PATH: /app/session
    EDUFLO_API_URL: http://eduflo-api:8000
    SERVICE_TOKEN: ${WHATSAPP_SERVICE_TOKEN}
    PORT: 3000
  volumes:
    - whatsapp_sessions:/app/session
```

### Start All Services

```bash
cd docker
docker-compose up -d
```

### HTTPS Configuration

When using HTTPS, update `WHATSAPP_BOT_URL`:

```bash
WHATSAPP_BOT_URL=https://yourdomain.com/whatsapp
```

---

## 📈 Best Practices

### 1. Message Timing

- **Grade notifications**: Send immediately after grading
- **Attendance alerts**: Send when absence threshold reached (e.g., 3 absences)
- **Assignment reminders**: Send 3 days before due date, then 1 day before
- **Announcements**: Send during business hours only

### 2. Priority Levels

Use appropriate priorities:
- `high`: Urgent alerts (low attendance, imminent deadlines)
- `normal`: Regular notifications (grades, general announcements)
- `low`: Informational messages

### 3. Bulk Messaging

For large announcements:
```python
result = service.send_school_announcement(
    recipients=phone_list,  # Can handle 100s
    title="Important Notice",
    content="...",
    batch_size=10,  # Process 10 at a time
    delay_between_batches=1.0  # 1 second delay
)
```

### 4. Error Handling

Always check results:
```python
if result['success']:
    print(f"Sent: {result['message_id']}")
else:
    print(f"Failed: {result['error']}")
    # Implement retry logic or fallback (email/SMS)
```

---

## 📖 API Reference

### Endpoints Summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/whatsapp/health` | Health check |
| GET | `/api/whatsapp/status` | Connection status |
| POST | `/api/whatsapp/send-grade-notification` | Send grade alert |
| POST | `/api/whatsapp/send-attendance-alert` | Send attendance alert |
| POST | `/api/whatsapp/send-assignment-reminder` | Send assignment reminder |
| POST | `/api/whatsapp/send-announcement` | Send announcement |
| POST | `/api/whatsapp/test-message` | Send test message |

### Response Format

All responses follow this format:

```json
{
  "success": true/false,
  "message": "Description",
  "message_ar": "الوصف بالعربية",
  "data": { ... }
}
```

---

## 🆘 Support

### Documentation
- Main README: `README.md`
- HTTPS Guide: `docker/HTTPS_SETUP_GUIDE.md`
- Quick Start: `docker/QUICKSTART_HTTPS.md`

### Logs
```bash
# View bot logs
docker-compose logs whatsapp-bot

# Follow in real-time
docker-compose logs -f whatsapp-bot
```

### Testing
```bash
# Test health
curl http://localhost:8000/api/whatsapp/health

# Send test message
curl -X POST http://localhost:8000/api/whatsapp/test-message \
  -H "Content-Type: application/json" \
  -H "X-Service-Token: your_token" \
  -d '{"phone":"+9647701234567","message":"Test"}'
```

---

## ✅ Checklist

Before going live:

- [ ] WhatsApp bot connected and showing "connected" status
- [ ] Test message sent successfully
- [ ] All notification types tested
- [ ] Service tokens configured and secure
- [ ] Error handling implemented
- [ ] Rate limiting configured
- [ ] Phone number formatting validated
- [ ] Bilingual messages working (if needed)
- [ ] Logs being monitored
- [ ] Backup communication method available

---

**Happy Messaging! 📱✨**

For questions or issues, refer to the main EduFlow documentation or contact the development team.
