# EduFlow Multi-Service Architecture - Visual Guide

## System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         INTERNET / CLIENTS                           │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
                    ┌──────────────────┐
                    │   Nginx Gateway  │
                    │   Port 80/443    │
                    │  (Load Balancer) │
                    └─────────┬────────┘
                              │
            ┌─────────────────┼─────────────────┐
            │                 │                 │
            ▼                 ▼                 ▼
    ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
    │  EduFlow API │  │ WhatsApp Bot │  │ AI Service   │
    │   (Flask)    │  │  (Node.js)   │  │  (FastAPI)   │
    │  Port 8000   │  │  Port 3000   │  │  Port 8001   │
    └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
           │                 │                  │
           └─────────────────┼──────────────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
     ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
     │ MySQL DB    │ │ Redis Cache │ │ Event Bus   │
     │ Port 3306   │ │ Port 6379   │ │ (Pub/Sub)   │
     │ (Data Store)│ │ (Cache)     │ │ (Messaging) │
     └─────────────┘ └─────────────┘ └─────────────┘
              │              │              │
              ▼              ▼              ▼
     ┌─────────────────────────────────────────────┐
     │         Analytics Service                   │
     │            (Flask)                          │
     │          Port 8002                          │
     └─────────────────────────────────────────────┘
              │
              ▼
     ┌─────────────────────────────────────────────┐
     │      Notification Service (Celery)          │
     │         Background Workers                  │
     │    - Email Tasks                            │
     │    - SMS Tasks                              │
     │    - Push Notifications                     │
     └─────────────────────────────────────────────┘
```

---

## Data Flow Examples

### Example 1: Student Checks Grades via WhatsApp

```
┌──────────┐      ┌──────────┐      ┌──────────┐      ┌──────────┐
│ Student  │─────▶│ WhatsApp │─────▶│ EduFlow  │─────▶│  MySQL   │
│  Phone   │      │   Bot    │      │   API    │      │ Database │
└──────────┘      └──────────┘      └──────────┘      └──────────┘
                      │                 │
                      │                 ▼
                      │          ┌──────────┐
                      │          │   Redis  │
                      │          │  Cache   │
                      │          └──────────┘
                      │                 │
                      ◀─────────────────┘
                      │
                      ▼
                ┌──────────┐
                │  Student │
                │  Receives│
                │  Message │
                └──────────┘
```

### Example 2: Teacher Publishes Grade → Multiple Services React

```
Teacher publishes grade via EduFlow API
         │
         ▼
┌─────────────────┐
│ 1. Save to DB   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 2. Call AI      │◀───── AI Service predicts performance
│    Service      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 3. Publish      │
│    Event        │─────▶ Redis Pub/Sub
└────────┬────────┘         │
         │                  ├──────────────┬──────────────┐
         │                  │              │              │
         ▼                  ▼              ▼              ▼
   ┌──────────┐      ┌──────────┐  ┌──────────┐  ┌──────────┐
   │Notification│    │Analytics │  │ WhatsApp │  │   Log    │
   │  Service  │    │ Service  │  │   Bot    │  │ Aggregator│
   └──────────┘      └──────────┘  └──────────┘  └──────────┘
        │                │              │
        ▼                ▼              ▼
   Send Emails     Update         Alert Parents
   Send SMS        Dashboards     via WhatsApp
```

---

## Service Communication Matrix

```
                    ┌─────────────┬─────────────┬──────────────┬──────────────┬─────────────┐
                    │ EduFlow API │ AI Service  │ WhatsApp Bot │ Notification │  Analytics  │
┌───────────────────┼─────────────┼─────────────┼──────────────┼──────────────┼─────────────┤
│ EduFlow API       │     —       │ HTTP/REST   │ HTTP/REST    │ Celery Task  │ HTTP/REST   │
├───────────────────┼─────────────┼─────────────┼──────────────┼──────────────┼─────────────┤
│ AI Service        │ HTTP/REST   │     —       │    Event     │ Celery Task  │ HTTP/REST   │
├───────────────────┼─────────────┼─────────────┼──────────────┼──────────────┼─────────────┤
│ WhatsApp Bot      │ HTTP/REST   │    Event    │      —       │ HTTP/REST    │ HTTP/REST   │
├───────────────────┼─────────────┼─────────────┼──────────────┼──────────────┼─────────────┤
│ Notification Svc  │ Celery Task │ Celery Task │ HTTP/REST    │      —       │    Event    │
├───────────────────┼─────────────┼─────────────┼──────────────┼──────────────┼─────────────┤
│ Analytics Service │ HTTP/REST   │ HTTP/REST   │    Event     │    Event     │      —      │
└───────────────────┴─────────────┴─────────────┴──────────────┴──────────────┴─────────────┘

Legend:
- HTTP/REST: Synchronous API calls
- Celery Task: Async task queue
- Event: Redis Pub/Sub messaging
```

---

## Deployment Architecture (Docker Compose)

```
┌──────────────────────────────────────────────────────────────┐
│                     Docker Host                               │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │               eduflo-network (bridge)                  │  │
│  │                                                         │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │  │
│  │  │ eduflo-api   │  │ ai-service   │  │ whatsapp-bot │ │  │
│  │  │ :8000        │  │ :8001        │  │ :3000        │ │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │  │
│  │                                                         │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │  │
│  │  │ analytics    │  │ notification │  │ celery-beat  │ │  │
│  │  │ :8002        │  │ worker       │  │ scheduler    │ │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │  │
│  │                                                         │  │
│  │  ┌──────────────┐  ┌──────────────┐                    │  │
│  │  │ mysql:3306   │  │ redis:6379   │                    │  │
│  │  │ (persistent) │  │ (cache)      │                    │  │
│  │  └──────────────┘  └──────────────┘                    │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ nginx (gateway)                                        │  │
│  │ Ports: 80, 443                                         │  │
│  │ Routes to all services                                 │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ Volumes                                                │  │
│  │ - mysql_data (database)                                │  │
│  │ - redis_data (cache)                                   │  │
│  │ - ai_models (ML models)                                │  │
│  │ - whatsapp_sessions (auth sessions)                    │  │
│  │ - analytics_reports (generated reports)                │  │
│  └────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────┘
```

---

## Technology Stack Layers

```
┌─────────────────────────────────────────────────────────┐
│                  Presentation Layer                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │   Web    │  │  Mobile  │  │ WhatsApp │  │  API   │ │
│  │Dashboard │  │   App    │  │   Bot    │  │Clients │ │
│  └──────────┘  └──────────┘  └──────────┘  └────────┘ │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                  API Gateway Layer                       │
│              Nginx (Routing, LB, SSL)                    │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                 Microservices Layer                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │ EduFlow  │  │    AI    │  │ WhatsApp │  │Analytics│ │
│  │   API    │  │ Service  │  │   Bot    │  │ Service │ │
│  └──────────┘  └──────────┘  └──────────┘  └────────┘ │
│                                                        │
│  ┌──────────────────────────────────────────────────┐ │
│  │         Notification Service (Celery)            │ │
│  └──────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                  Data Layer                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │  MySQL   │  │  Redis   │  │   File   │              │
│  │Database  │  │  Cache   │  │ Storage  │              │
│  └──────────┘  └──────────┘  └──────────┘              │
└─────────────────────────────────────────────────────────┘
```

---

## Security Architecture

```
┌─────────────────────────────────────────────────────────┐
│                 Security Layers                          │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Perimeter Security                                 │ │
│  │ - Nginx Rate Limiting                              │ │
│  │ - DDoS Protection                                  │ │
│  │ - SSL/TLS Termination                              │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Authentication & Authorization                     │ │
│  │ - JWT Tokens (Users)                               │ │
│  │ - Service Tokens (Inter-service)                   │ │
│  │ - HMAC Request Signing                             │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Network Security                                   │ │
│  │ - Docker Network Isolation                         │ │
│  │ - Port Exposure Control                            │ │
│  │ - Firewall Rules                                   │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Data Security                                      │ │
│  │ - Encrypted Passwords (bcrypt)                     │ │
│  │ - Secure Token Generation                          │ │
│  │ - Input Validation                                 │ │
│  └────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

---

## Fault Tolerance Design

```
Service A calls Service B:

┌─────────────┐
│  Service A  │
└──────┬──────┘
       │
       ▼
┌─────────────────┐
│ Circuit Breaker │◄──── Monitors failures
└──────┬──────────┘
       │
       ├──── CLOSED (Normal) ────▶ Request goes through
       │
       ├──── OPEN (Failure) ────▶ Request blocked, fallback executed
       │
       └──── HALF_OPEN (Test) ──▶ One test request allowed
       
If Service B recovers:
   Circuit → CLOSED
   Normal operation resumes
```

---

## Event-Driven Architecture

```
                    Redis Pub/Sub (Event Bus)
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│  Publisher   │  │  Publisher   │  │  Publisher   │
│ (EduFlow API)│  │(AI Service)  │  │(Analytics)   │
└──────────────┘  └──────────────┘  └──────────────┘
        │                 │                 │
        └─────────────────┼─────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│  Subscriber  │  │  Subscriber  │  │  Subscriber  │
│(Notification)│  │ (Analytics)  │  │(WhatsApp Bot)│
└──────────────┘  └──────────────┘  └──────────────┘

Event Types:
- STUDENT_CREATED
- GRADE_PUBLISHED
- ATTENDANCE_MARKED
- TEACHER_ASSIGNED
- NOTIFICATION_SENT
```

---

## Scaling Strategy

```
Initial State (Low Load):
┌──────────┐  ┌──────────┐  ┌──────────┐
│   API    │  │    AI    │  │ WhatsApp │
│    x1    │  │    x1    │  │    x1    │
└──────────┘  └──────────┘  └──────────┘

High Load on AI Service:
┌──────────┐  ┌──────────┐  ┌──────────┐
│   API    │  │    AI    │  │ WhatsApp │
│    x1    │  │    x3    │  │    x1    │
└──────────┘  └──────────┘  └──────────┘
                    ▲
                    │
            Auto-scaled based on CPU/Memory

Very High Notification Load:
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│   API    │  │    AI    │  │ WhatsApp │  │ Notify   │
│    x2    │  │    x2    │  │    x2    │  │    x5    │
└──────────┘  └──────────┘  └──────────┘  └──────────┘
                                              ▲
                                              │
                                    Celery workers auto-scale
```

---

This visual guide provides a comprehensive understanding of how all components fit together in the EduFlow multi-service platform!
