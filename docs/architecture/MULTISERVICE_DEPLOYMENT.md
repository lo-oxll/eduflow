# EduFlow Multi-Service Architecture - Deployment Guide

## 📋 Table of Contents

- [Architecture Overview](#architecture-overview)
- [Services Description](#services-description)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Deployment Options](#deployment-options)
- [API Endpoints](#api-endpoints)
- [Inter-Service Communication](#inter-service-communication)
- [Monitoring & Troubleshooting](#monitoring--troubleshooting)

---

## Architecture Overview

EduFlow is now a microservices-based educational platform consisting of 5 independent services:

```
┌─────────────────────────────────────────────────────────────┐
│                      Nginx API Gateway                       │
│                         Port 80/443                          │
└──────────────┬────────────────────────────────┬──────────────┘
               │                                │
        ┌──────▼──────┐                  ┌─────▼──────┐
        │ EduFlow API │                  │ WhatsApp   │
        │   (Flask)   │                  │    Bot     │
        │  Port 8000  │                  │  Port 3000 │
        └──────┬──────┘                  └────────────┘
               │                                
        ┌──────▼─────────────────────────────────────┐
        │      MySQL Database    Redis Cache         │
        │       Port 3306         Port 6379          │
        └────────────────────────────────────────────┘
               │                                │
        ┌──────▼──────┐                  ┌─────▼──────┐
        │ AI Service  │                  │ Analytics  │
        │  (FastAPI)  │                  │  Service   │
        │  Port 8001  │                  │  Port 8002 │
        └──────┬──────┘                  └────────────┘
               │
        ┌──────▼──────────────────┐
        │ Notification Service    │
        │   (Celery Worker)       │
        └─────────────────────────┘
```

---

## Services Description

### 1. **EduFlow API** (Flask)
- **Port**: 8000
- **Purpose**: Core educational management system
- **Features**:
  - Student management
  - School administration
  - Teacher portal
  - Grade tracking
  - Attendance system
  - JWT authentication

### 2. **AI Models Service** (FastAPI)
- **Port**: 8001
- **Purpose**: Machine learning and AI capabilities
- **Features**:
  - Student performance prediction
  - Personalized learning recommendations
  - Attendance pattern analysis
  - Grade trend forecasting
  - Model versioning and registry

### 3. **WhatsApp Bot** (Node.js + Baileys)
- **Port**: 3000
- **Purpose**: WhatsApp communication interface
- **Features**:
  - Interactive menu system
  - Grade notifications
  - Attendance alerts
  - Assignment reminders
  - QR code authentication

### 4. **Notification Service** (Celery)
- **Port**: 5555 (worker)
- **Purpose**: Asynchronous notification delivery
- **Features**:
  - Email notifications (SMTP)
  - SMS notifications (Twilio)
  - Push notifications (FCM/APNs)
  - Scheduled tasks (Celery Beat)
  - Priority queues

### 5. **Analytics Service** (Flask)
- **Port**: 8002
- **Purpose**: Data analytics and reporting
- **Features**:
  - Student analytics
  - School performance metrics
  - Teacher effectiveness analysis
  - Dashboard visualizations
  - Report generation

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Node.js 18+
- MySQL 8.0+
- Redis 7+

### 1. Clone Repository

```bash
cd "c:\Users\Milano\Desktop\EduFlow oficc"
```

### 2. Configure Environment

```bash
# Copy environment template
cp docker/.env.docker .env

# Edit .env with your credentials
# CRITICAL: Change all default passwords and tokens!
```

### 3. Start All Services

```bash
# Using Docker Compose (Recommended)
docker-compose -f docker/docker-compose.yml up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

### 4. Verify Services

```bash
# Health checks
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:3000/health
curl http://localhost:8002/health
```

### 5. Access API Gateway

All services are accessible through Nginx:

- Main API: `http://localhost/api/`
- AI Service: `http://localhost/ai/`
- WhatsApp Bot: `http://localhost/whatsapp/`
- Analytics: `http://localhost/analytics/`

---

## Configuration

### Environment Variables

#### Database Configuration
```bash
MYSQL_ROOT_PASSWORD=secure_root_password
MYSQL_DATABASE=eduflo_db
MYSQL_USER=eduflo_user
MYSQL_PASSWORD=secure_user_password
REDIS_PASSWORD=secure_redis_password
```

#### Service Authentication Tokens
```bash
EDUFLO_API_TOKEN=generate_secure_token_1
AI_SERVICE_TOKEN=generate_secure_token_2
WHATSAPP_SERVICE_TOKEN=generate_secure_token_3
NOTIFICATION_SERVICE_TOKEN=generate_secure_token_4
ANALYTICS_SERVICE_TOKEN=generate_secure_token_5
JWT_SECRET=generate_secure_jwt_secret
```

#### External Services
```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password

TWILIO_SID=your_twilio_sid
TWILIO_TOKEN=your_twilio_token
TWILIO_FROM_NUMBER=+1234567890

FIREBASE_KEY=your_firebase_key
```

### Generate Secure Tokens

```bash
# Python
python -c "import secrets; print(secrets.token_hex(32))"

# Or use OpenSSL
openssl rand -hex 32
```

---

## Deployment Options

### Option 1: Docker Compose (Development)

```bash
# Start all services
docker-compose -f docker/docker-compose.yml up -d

# Stop all services
docker-compose down

# Rebuild specific service
docker-compose build ai-service
docker-compose up -d ai-service

# View logs
docker-compose logs -f ai-service
```

### Option 2: Individual Services (Production)

Each service can be deployed independently:

#### Deploy EduFlow API
```bash
cd c:\Users\Milano\Desktop\EduFlow oficc
pip install -r requirements.txt
python server.py
```

#### Deploy AI Service
```bash
cd services\ai-service
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8001
```

#### Deploy WhatsApp Bot
```bash
cd services\whatsapp-bot
npm install
npm start
```

#### Deploy Notification Service
```bash
cd services\notification-service
celery -A celery_app worker --loglevel=info
```

#### Deploy Analytics Service
```bash
cd services\analytics-service
pip install -r requirements.txt
python main.py
```

### Option 3: Kubernetes (Enterprise)

Create Kubernetes manifests for each service with:
- Deployments
- Services
- ConfigMaps
- Secrets
- HorizontalPodAutoscaler
- Ingress

---

## API Endpoints

### EduFlow API (Port 8000)

```
GET  /health                    # Health check
POST /api/auth/login            # User login
POST /api/students              # Create student
GET  /api/students              # List students
GET  /api/students/:id          # Get student details
POST /api/grades                # Add grade
GET  /api/grades/:student_id    # Get student grades
```

### AI Service (Port 8001)

```
GET  /health                            # Health check
POST /api/v1/predictions/student-performance  # Predict performance
POST /api/v1/predictions/recommendations      # Get recommendations
POST /api/v1/predictions/attendance-risk      # Analyze attendance
POST /api/v1/predictions/grade-forecast       # Forecast grades
GET  /api/v1/models/active                    # List active models
```

### WhatsApp Bot (Port 3000)

```
GET  /health                        # Connection status
GET  /                              # Service info
POST /api/v1/send-message           # Send WhatsApp message
GET  /api/v1/connection-status      # Get connection state
```

### Notification Service (Celery)

```python
# Async tasks (called via Celery)
send_email.delay(recipient, subject, body)
send_sms.delay(phone_number, message)
send_push_notification.delay(device_token, title, body)
```

### Analytics Service (Port 8002)

```
GET  /health                                    # Health check
GET  /api/v1/analytics/students/:id             # Student analytics
GET  /api/v1/analytics/schools/:id              # School analytics
GET  /api/v1/analytics/teachers/:id             # Teacher analytics
GET  /api/v1/analytics/dashboard/overview       # Dashboard data
```

---

## Inter-Service Communication

### HTTP Client Example

```python
from common.http_client import ServiceHTTPClient

# Initialize client
client = ServiceHTTPClient(
    base_url='http://ai-service:8001',
    service_token=os.getenv('AI_SERVICE_TOKEN')
)

# Make request
response = client.post('/api/v1/predictions/student-performance', json={
    'student_id': 'STD-12345',
    'historical_grades': [...]
})

data = response.json()
```

### Event Bus Example

```python
from event_bus.pubsub import get_event_bus, publish_event

# Publish event
publish_event('STUDENT_CREATED', {
    'student_id': 'STD-12345',
    'school_id': 'SCH-001'
})

# Subscribe to events
from event_bus.pubsub import subscribe_to_event

def handle_student_created(data):
    print(f"New student created: {data['student_id']}")

subscribe_to_event('STUDENT_CREATED', handle_student_created)
```

---

## Monitoring & Troubleshooting

### Service Health Checks

```bash
# Check all services
curl http://localhost/health
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:3000/health
curl http://localhost:8002/health
```

### Docker Logs

```bash
# View all logs
docker-compose logs -f

# View specific service
docker-compose logs -f ai-service
docker-compose logs -f whatsapp-bot
```

### Common Issues

#### 1. WhatsApp Bot Not Connecting
- Check QR code in terminal
- Ensure session directory exists
- Verify phone has internet connection

#### 2. Database Connection Errors
```bash
# Check MySQL is running
docker-compose ps mysql

# Test connection
docker-compose exec mysql mysql -u eduflo_user -p eduflo_db
```

#### 3. Redis Connection Issues
```bash
# Check Redis is running
docker-compose ps redis

# Test connection
docker-compose exec redis redis-cli ping
```

#### 4. Service Communication Failures
- Verify network configuration
- Check service tokens match
- Ensure all services on same network

### Performance Monitoring

Each service includes built-in monitoring:
- Request timing logs
- Error tracking
- Health check endpoints
- Resource usage metrics

For advanced monitoring, integrate:
- Prometheus + Grafana
- ELK Stack (Elasticsearch, Logstash, Kibana)
- Jaeger for distributed tracing

---

## Security Considerations

### Production Checklist

✅ Change all default passwords
✅ Generate secure service tokens
✅ Enable HTTPS/TLS
✅ Configure CORS properly
✅ Implement rate limiting
✅ Set up firewall rules
✅ Enable logging and monitoring
✅ Regular security updates
✅ Backup strategy
✅ Disaster recovery plan

### Network Security

```bash
# Restrict access to database ports
# Only allow from application network
# Block direct external access
```

### Authentication

- JWT tokens for user authentication
- Service tokens for inter-service calls
- API key rotation policy
- Token expiration handling

---

## Scaling Strategy

### Horizontal Scaling

Each service can be scaled independently:

```bash
# Scale specific service
docker-compose up -d --scale ai-service=3
docker-compose up -d --scale notification-service=5
```

### Load Balancing

Nginx automatically load balances across service instances.

### Database Optimization

- Read replicas for analytics
- Connection pooling
- Query optimization
- Indexing strategy

---

## Backup & Recovery

### Database Backup

```bash
# Backup MySQL
docker-compose exec mysql mysqldump -u root -p eduflo_db > backup.sql

# Restore
docker-compose exec -T mysql mysql -u root -p eduflo_db < backup.sql
```

### Session Backup

```bash
# Backup WhatsApp sessions
docker-compose cp whatsapp-bot:/app/session ./backup/whatsapp-session
```

---

## Support & Documentation

- **GitHub Issues**: Report bugs and feature requests
- **API Documentation**: `/docs` endpoint on each service
- **Logs**: Check Docker logs or service-specific log files

---

## Next Steps

1. ✅ Deploy to staging environment
2. ✅ Test all service integrations
3. ✅ Configure production settings
4. ✅ Set up monitoring and alerting
5. ✅ Train staff on new features
6. ✅ Roll out to production

---

*Last Updated: March 24, 2026*  
*EduFlow Team - Professional Educational Platform Solutions*
