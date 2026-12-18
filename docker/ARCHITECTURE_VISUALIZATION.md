# EduFlow HTTPS Architecture & Flow Diagrams

Visual representation of the HTTPS configuration and request flow.

---

## System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         INTERNET                                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTPS (Port 443)
                              │ or HTTP (Port 80)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    NGINX GATEWAY (Container)                    │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  SSL/TLS Termination Layer                               │  │
│  │  • TLS 1.2/1.3 Encryption                                │  │
│  │  • Certificate Validation                                │  │
│  │  • HTTP → HTTPS Redirect (301)                           │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Security Headers                                        │  │
│  │  • HSTS                                                  │  │
│  │  • X-Frame-Options                                       │  │
│  │  • X-Content-Type-Options                                │  │
│  │  • X-XSS-Protection                                      │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Rate Limiting                                           │  │
│  │  • API: 10 req/s                                         │  │
│  │  • WhatsApp: 5 req/s                                     │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ Internal Docker Network (HTTP)
                              │ Isolated & Secure
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   DOCKER NETWORK (Internal)                     │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ EduFlow API  │  │  AI Service  │  │WhatsApp Bot  │         │
│  │   Port 8000  │  │   Port 8001  │  │   Port 3000  │         │
│  │   (Flask)    │  │  (FastAPI)   │  │  (Node.js)   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  Analytics   │  │    MySQL     │  │    Redis     │         │
│  │   Port 8002  │  │   Port 3306  │  │   Port 6379  │         │
│  │   (Python)   │  │  (Database)  │  │   (Cache)    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

---

## HTTPS Request Flow

### Scenario 1: Client Makes HTTPS Request

```
┌──────────┐                              ┌──────────┐
│  Client  │                              │  Nginx   │
│ Browser  │                              │ Gateway  │
└────┬─────┘                              └────┬─────┘
     │                                        │
     │  1. HTTPS GET /api/students            │
     │  (Encrypted with TLS)                  │
     ├───────────────────────────────────────►│
     │                                        │
     │                                        │ 2. Decrypt TLS
     │                                        │ 3. Check headers
     │                                        │ 4. Apply rate limiting
     │                                        │
     │                                        │ 5. Forward to backend
     │                                        │ (Add X-Forwarded-SSL)
     │                                        ├──────────────┐
     │                                        │              │
     │                                        │              ▼
     │                                        │      ┌───────────────┐
     │                                        │      │ EduFlow API   │
     │                                        │      │ Port 8000     │
     │                                        │      └───────┬───────┘
     │                                        │              │
     │                                        │              │ 6. Process request
     │                                        │              │ 7. Query database
     │                                        │              │
     │                                        │◄─────────────┤
     │                                        │              │
     │  8. Response (JSON)                    │              │
     │  (Encrypted with TLS)                  │              │
     │◄───────────────────────────────────────┤              │
     │                                        │
     └────────────────────────────────────────┘
```

### Scenario 2: HTTP to HTTPS Redirect

```
┌──────────┐                              ┌──────────┐
│  Client  │                              │  Nginx   │
│ Browser  │                              │ Gateway  │
└────┬─────┘                              └────┬─────┘
     │                                        │
     │  1. HTTP GET http://localhost/api      │
     │  (Unencrypted)                         │
     ├───────────────────────────────────────►│
     │                                        │
     │                                        │ Detect HTTP
     │                                        │ Generate 301
     │                                        │
     │  2. 301 Moved Permanently              │
     │     Location: https://localhost/api    │
     │◄───────────────────────────────────────┤
     │                                        │
     │ [Browser automatically redirects]      │
     │                                        │
     │  3. HTTPS GET https://localhost/api    │
     │  (Now encrypted)                       │
     ├───────────────────────────────────────►│
     │                                        │
     │     ... continues as HTTPS ...         │
     │                                        │
```

### Scenario 3: WebSocket Connection (WhatsApp)

```
┌──────────┐                              ┌──────────┐
│  Client  │                              │  Nginx   │
│ Browser  │                              │ Gateway  │
└────┬─────┘                              └────┬─────┘
     │                                        │
     │  1. WebSocket Upgrade Request          │
     │  Connection: Upgrade                   │
     │  Upgrade: websocket                    │
     ├───────────────────────────────────────►│
     │                                        │
     │                                        │ Validate upgrade
     │                                        │ Set headers
     │                                        │
     │                                        │ 2. Forward upgrade
     │                                        ├──────────────┐
     │                                        │              │
     │                                        │              ▼
     │                                        │      ┌───────────────┐
     │                                        │      │ WhatsApp Bot  │
     │                                        │      │ Port 3000     │
     │                                        │      │ (Node.js)     │
     │                                        │      └───────┬───────┘
     │                                        │              │
     │                                        │              │ 3. WebSocket established
     │                                        │◄═════════════╡
     │                                        │              │
     │  4. WebSocket Tunnel Established       │              │
     │  (Bidirectional encrypted channel)     │              │
     │◄═══════════════════════════════════════┴══════════════┤
     │                                        │
```

---

## SSL/TLS Handshake Flow

```
Client                          Nginx Gateway
  │                                  │
  │  ClientHello                     │
  │  (Supported protocols, ciphers)  │
  ├─────────────────────────────────►│
  │                                  │ Select best cipher
  │                                  │ Load certificate
  │                                  │
  │  ServerHello                     │
  │  (Selected protocol, cipher)     │
  │  Certificate                     │
  │  (SSL cert, public key)          │
  │◄─────────────────────────────────┤
  │                                  │
  │  Verify certificate              │
  │  Generate pre-master secret      │
  │  Encrypt with server's pubkey    │
  │                                  │
  │  Encrypted pre-master secret     │
  ├─────────────────────────────────►│
  │                                  │ Decrypt with private key
  │                                  │ Generate session keys
  │                                  │
  │  ChangeCipherSpec                │
  │  (Switch to encryption)          │
  ├─────────────────────────────────►│
  │  Finished (encrypted)            │
  ├─────────────────────────────────►│
  │                                  │ Verify
  │  Finished (encrypted)            │
  │◄─────────────────────────────────┤
  │                                  │
  │  ═══════════════════════════════ │
  │  Secure connection established   │
  │  All further data encrypted      │
  │  ═══════════════════════════════ │
  │                                  │
```

---

## Certificate Chain (Production)

```
┌─────────────────────────────────────┐
│   Let's Encrypt Root CA (R3)        │  ← Trusted by browsers
│   (Self-signed root certificate)    │
└──────────────┬──────────────────────┘
               │ Signs
               ▼
┌─────────────────────────────────────┐
│   Let's Encrypt Intermediate CA     │  ← Intermediate certificate
│   (R3)                              │
└──────────────┬──────────────────────┘
               │ Signs
               ▼
┌─────────────────────────────────────┐
│   yourdomain.com                    │  ← Your certificate
│   (End-entity certificate)          │
└─────────────────────────────────────┘
```

**In Development (Self-Signed):**

```
┌─────────────────────────────────────┐
│   localhost (Self-Signed)           │  ← Both issuer and subject
│   Issuer: EduFlow                   │     (Browser shows warning)
│   Subject: EduFlow                  │
└─────────────────────────────────────┘
```

---

## Data Flow with Headers

```
┌──────────────────────────────────────────────────────────────┐
│ Client Request                                               │
│                                                              │
│ GET /api/students/123                                        │
│ Host: localhost                                              │
│ User-Agent: Mozilla/5.0                                      │
│ Accept: application/json                                     │
│                                                              │
└──────────────────────────────────────────────────────────────┘
                            │
                            ▼ (HTTPS on port 443)
┌──────────────────────────────────────────────────────────────┐
│ Nginx Processing                                             │
│                                                              │
│ 1. Decrypt TLS                                               │
│ 2. Add security headers                                      │
│ 3. Add proxy headers                                         │
│                                                              │
└──────────────────────────────────────────────────────────────┘
                            │
                            ▼ (Internal HTTP)
┌──────────────────────────────────────────────────────────────┐
│ Request to Backend (EduFlow API)                             │
│                                                              │
│ GET /api/students/123                                        │
│ Host: eduflo-api:8000                                        │
│ X-Real-IP: 203.0.113.1                                       │
│ X-Forwarded-For: 203.0.113.1                                 │
│ X-Forwarded-Proto: https          ← Important!               │
│ X-Forwarded-SSL: on               ← Indicates HTTPS origin   │
│                                                              │
└──────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────┐
│ Backend Response                                             │
│                                                              │
│ Can detect HTTPS via X-Forwarded-SSL header                 │
│ Can generate HTTPS URLs if needed                           │
│ Can enforce HTTPS-only cookies                              │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

## Security Layers

```
┌─────────────────────────────────────────────────────────┐
│ Layer 7: Application                                    │
│ • Input validation                                      │
│ • Authentication (JWT)                                  │
│ • Authorization (RBAC)                                  │
└─────────────────────────────────────────────────────────┘
              ▲
              │
┌─────────────────────────────────────────────────────────┐
│ Layer 6: Presentation                                   │
│ • HTTPS encryption (TLS 1.2/1.3)                       │
│ • Certificate validation                                │
│ • Security headers (HSTS, X-Frame-Options, etc.)       │
└─────────────────────────────────────────────────────────┘
              ▲
              │
┌─────────────────────────────────────────────────────────┐
│ Layer 5: Session                                        │
│ • Rate limiting                                         │
│ • Session management                                    │
│ • Connection timeouts                                   │
└─────────────────────────────────────────────────────────┘
              ▲
              │
┌─────────────────────────────────────────────────────────┐
│ Layer 4: Transport                                      │
│ • TCP connections                                       │
│ • Port filtering (80, 443 only)                        │
│ • Keepalive connections                                 │
└─────────────────────────────────────────────────────────┘
              ▲
              │
┌─────────────────────────────────────────────────────────┐
│ Layer 3: Network                                        │
│ • Docker network isolation                              │
│ • Internal service communication                        │
│ • No direct external access to backends                │
└─────────────────────────────────────────────────────────┘
```

---

## Deployment Topology

```
┌────────────────────────────────────────────────────────────┐
│                      Host Machine                          │
│  IP: 0.0.0.0                                               │
│  Ports: 80, 443 exposed                                    │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │           Docker Bridge Network                      │ │
│  │           (172.x.x.x internal)                       │ │
│  │                                                       │ │
│  │  ┌──────────────┐                                    │ │
│  │  │    Nginx     │◄─── External traffic enters here   │ │
│  │  │  (Gateway)   │    Ports: 80, 443                  │ │
│  │  └──────┬───────┘                                    │ │
│  │         │                                            │ │
│  │         ├──────────────────────────────────┐         │ │
│  │         │                                  │         │ │
│  │         ▼                                  ▼         │ │
│  │  ┌─────────────┐                    ┌─────────────┐  │ │
│  │  │EduFlow API  │                    │ AI Service  │  │ │
│  │  │  :8000      │                    │  :8001      │  │ │
│  │  └─────────────┘                    └─────────────┘  │ │
│  │                                                       │ │
│  │  ┌─────────────┐                    ┌─────────────┐  │ │
│  │  │WhatsApp Bot │                    │ Analytics   │  │ │
│  │  │  :3000      │                    │  :8002      │  │ │
│  │  └─────────────┘                    └─────────────┘  │ │
│  │                                                       │ │
│  │  ┌─────────────┐                    ┌─────────────┐  │ │
│  │  │    MySQL    │                    │    Redis    │  │ │
│  │  │  :3306      │                    │  :6379      │  │ │
│  │  └─────────────┘                    └─────────────┘  │ │
│  │                                                       │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  Volumes:                                                  │
│  • ./ssl:/etc/nginx/ssl (Certificates)                    │
│  • mysql_data (Database persistence)                      │
│  • redis_data (Cache persistence)                         │
│  • ai_models (ML models)                                  │
│  • whatsapp_sessions (Bot sessions)                       │
│  • analytics_reports (Reports)                            │
└────────────────────────────────────────────────────────────┘
```

---

## High Availability Flow

```
Client Request
      │
      ▼
┌─────────────────┐
│ Load Balancer   │ (Optional for HA)
│ (HAProxy/ELB)   │
└────────┬────────┘
         │
         ├──────────────────┐
         │                  │
         ▼                  ▼
┌─────────────────┐  ┌─────────────────┐
│   Nginx #1      │  │   Nginx #2      │
│   (Active)      │  │   (Standby)     │
└────────┬────────┘  └─────────────────┘
         │
         ├──────────────────┐
         │                  │
         ▼                  ▼
┌─────────────────┐  ┌─────────────────┐
│  EduFlow API #1 │  │  EduFlow API #2 │
└────────┬────────┘  └─────────────────┘
         │
         ▼
┌─────────────────┐
│  MySQL Cluster  │
│  (Master/Slave) │
└─────────────────┘
```

---

## Monitoring Points

```
┌────────────────────────────────────────────────────────┐
│ Health Checks                                          │
├────────────────────────────────────────────────────────┤
│                                                        │
│  /health          → Nginx health check                │
│  /api/health      → EduFlow API health                │
│  /ai/health       → AI Service health                 │
│  /whatsapp/health → WhatsApp Bot health               │
│  /analytics/health→ Analytics Service health          │
│                                                        │
└────────────────────────────────────────────────────────┘

Monitoring Metrics:
• SSL certificate expiration (days remaining)
• HTTPS response times
• TLS handshake success rate
• HTTP→HTTPS redirect count
• Rate limit violations
• Error rates by status code
• Connection pool usage
```

---

This visual guide provides a complete understanding of how HTTPS is implemented in EduFlow.
For detailed technical information, see the accompanying documentation files.
