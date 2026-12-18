# 📊 WhatsApp Integration Architecture & Flow Diagrams

Visual representation of the WhatsApp bot integration with EduFlow.

---

## System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         EduFlow System                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │
        ┌─────────────────────┴─────────────────────┐
        │                                           │
        ▼                                           ▼
┌──────────────────┐                    ┌──────────────────┐
│   EduFlow API    │                    │  Database Layer  │
│     (Flask)      │◄──────────────────►│   - MySQL/SQLite │
│   Port: 8000     │                    │   - Students     │
│                  │                    │   - Grades       │
│  REST Endpoints  │                    │   - Attendance   │
│  - /api/grades   │                    │   - Parents      │
│  - /api/attendance│                   │   - Phone Numbers│
│  - /api/assignments                 └──────────────────┘
└────────┬─────────┘
         │
         │ HTTP/REST
         │ Service-to-Service Auth
         │ Token: X-Service-Token
         ▼
┌───────────────────────────────────────────────────────────────┐
│              WhatsApp Bot Service (Node.js)                   │
│                       Port: 3000                              │
│                                                               │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │ Express Server  │  │  Baileys Lib    │  │ Message Queue│ │
│  │  - Routes       │  │  - WebSocket    │  │  - Batching  │ │
│  │  - Middleware   │  │  - Encryption   │  │  - Retry     │ │
│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
│                                                               │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │ Command Handler │  │ Session Manager │  │ Logger       │ │
│  │  - Incoming Msg │  │  - QR Code      │  │  - Winston   │ │
│  │  - Auto-reply   │  │  - Connection   │  │  - Debug     │ │
│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
└───────────────────────────┬───────────────────────────────────┘
                            │
                            │ WebSocket
                            │ Encrypted Connection
                            ▼
┌───────────────────────────────────────────────────────────────┐
│                    WhatsApp Web Network                       │
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ Student      │  │ Parent       │  │ Teacher      │       │
│  │ Phone        │  │ Phone        │  │ Phone        │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└───────────────────────────────────────────────────────────────┘
```

---

## Message Flow: Grade Notification

```
┌─────────────┐
│   Teacher   │
│  Submits    │
│   Grade     │
└──────┬──────┘
       │
       │ 1. POST /api/grades
       ▼
┌─────────────────────────────────────────────────────────────┐
│                    EduFlow API (Flask)                      │
│                                                             │
│  ✓ Validate grade data                                     │
│  ✓ Save to database                                        │
│  ✓ Check if WhatsApp enabled                               │
│  ✓ Get student/parent phone                                │
└──────────────┬──────────────────────────────────────────────┘
               │
               │ 2. Internal call
               ▼
┌─────────────────────────────────────────────────────────────┐
│            WhatsApp Notification Service                    │
│                                                             │
│  ✓ Select template (grade_notification)                    │
│  ✓ Format message (English/Arabic)                         │
│  ✓ Calculate percentage                                    │
│  ✓ Set priority (normal/high)                              │
└──────────────┬──────────────────────────────────────────────┘
               │
               │ 3. send_message()
               ▼
┌─────────────────────────────────────────────────────────────┐
│              WhatsApp Service Client                        │
│                                                             │
│  ✓ Add service token                                       │
│  ✓ Format phone number (+964...)                           │
│  ✓ Set timeout (30s)                                       │
│  ✓ Retry logic (3 attempts)                                │
└──────────────┬──────────────────────────────────────────────┘
               │
               │ 4. POST http://whatsapp-bot:3000/api/v1/send-message
               ▼
┌─────────────────────────────────────────────────────────────┐
│              WhatsApp Bot (Node.js/Express)                 │
│                                                             │
│  ✓ Validate service token                                  │
│  ✓ Check connection status                                 │
│  ✓ Queue message                                           │
│  ✓ Send via Baileys                                        │
└──────────────┬──────────────────────────────────────────────┘
               │
               │ 5. Encrypted WhatsApp Message
               ▼
┌─────────────────────────────────────────────────────────────┐
│              Parent's WhatsApp Mobile App                   │
│                                                             │
│  📱 *New Grade Notification* 🎓                            │
│                                                             │
│  Student: Ahmed Mohammed                                   │
│  Subject: Mathematics                                      │
│  Grade: 95.5 / 100                                         │
│  Percentage: 95.5%                                         │
│  Teacher: Mr. Ali Hassan                                   │
│                                                             │
│  Great job! Keep it up! 🌟                                 │
└─────────────────────────────────────────────────────────────┘
```

---

## Component Interaction Sequence

```
EduFlow API    WhatsApp Service    WhatsApp Bot    WhatsApp Network
     │               │                  │                │
     │───Event──────►│                  │                │
     │  Trigger      │                  │                │
     │               │                  │                │
     │               │──Format Template─►│                │
     │               │  (Message + Meta)│                │
     │               │                  │                │
     │               │                  │──Validate Auth─►│
     │               │                  │  (Token Check) │
     │               │                  │                │
     │               │                  │◄──Connected─────│
     │               │                  │  (Status OK)   │
     │               │                  │                │
     │               │                  │──Send Message──►│
     │               │                  │  (Encrypted)   │
     │               │                  │                │
     │               │◄──Result─────────│                │
     │               │  (Success/Fail)  │                │
     │               │                  │                │
     │◄──Response────│                  │                │
     │  (JSON)       │                  │                │
     │               │                  │                │
```

---

## Authentication Flow

```
┌──────────────────┐
│  Request Arrives│
│  at EduFlow API │
└────────┬─────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Extract X-Service-Token from Headers   │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Compare with WHATSAPP_SERVICE_TOKEN    │
│  from Environment Variables             │
└────────┬────────────────────────────────┘
         │
         ├──────────────┐
         │              │
         ▼              ▼
    ┌────────┐    ┌──────────┐
    │ Match  │    │ No Match │
    └───┬────┘    └────┬─────┘
        │              │
        │              ▼
        │       ┌──────────────────┐
        │       │ Return 401       │
        │       │ Invalid Token    │
        │       └──────────────────┘
        ▼
┌──────────────────────────────┐
│ Proceed with Request         │
│ Forward to WhatsApp Bot      │
│ Include Token in Headers     │
└──────────────────────────────┘
```

---

## Bulk Messaging Flow

```
┌────────────────────────────────────────────────────────────┐
│           School Announcement (100 Recipients)             │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 1. POST /api/whatsapp/send-announcement
                            ▼
┌────────────────────────────────────────────────────────────┐
│              EduFlow API Receives Request                  │
│  - recipients: [phone1, phone2, ..., phone100]            │
│  - title: "School Closure"                                 │
│  - content: "..."                                          │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 2. Create Batch Jobs
                            ▼
┌────────────────────────────────────────────────────────────┐
│              Batch Processing Logic                        │
│                                                            │
│  Batch 1: phones[0:10]   → Send → Wait 1s                 │
│  Batch 2: phones[10:20]  → Send → Wait 1s                 │
│  Batch 3: phones[20:30]  → Send → Wait 1s                 │
│  ...                                                        │
│  Batch 10: phones[90:100] → Send → Complete               │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 3. Track Results
                            ▼
┌────────────────────────────────────────────────────────────┐
│              Aggregated Results                            │
│                                                            │
│  Total: 100                                                │
│  Successful: 98                                            │
│  Failed: 2                                                 │
│  Details: [                                                │
│    {phone: "...", success: true, id: "ABC123"},           │
│    {phone: "...", success: false, error: "..."}           │
│  ]                                                         │
└────────────────────────────────────────────────────────────┘
```

---

## Error Handling & Retry Flow

```
┌────────────────────────────────────────────────────────────┐
│              Attempt to Send Message                       │
└────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────────┐
│          Try: client.send_message()                        │
└────────────────────────────────────────────────────────────┘
                            │
                            ▼
                    ┌───────────────┐
                    │   Success?    │
                    └───────┬───────┘
                            │
              ┌─────────────┴─────────────┐
              │                           │
             YES                         NO
              │                           │
              ▼                           ▼
       ┌─────────────┐          ┌──────────────────┐
       │ Return OK   │          │ Catch Exception  │
       │ Status: 200 │          │ Log Error        │
       └─────────────┘          └────────┬─────────┘
                                         │
                                         ▼
                                  ┌───────────────┐
                                  │ Retry Count?  │
                                  └───────┬───────┘
                                          │
                          ┌───────────────┴───────────────┐
                          │                               │
                       < 3 times                      ≥ 3 times
                          │                               │
                          │                               ▼
                          │                      ┌──────────────────┐
                          │                      │ Mark as Failed   │
                          │                      │ Return Error     │
                          │                      │ Log Final Error  │
                          │                      └──────────────────┘
                          │
                          ▼
                   ┌──────────────────┐
                   │ Exponential      │
                   │ Backoff:         │
                   │ Wait 0.1s, 0.2s, │
                   │ 0.4s...          │
                   └────────┬─────────┘
                            │
                            ▼
                   ┌──────────────────┐
                   │ Retry Request    │
                   └──────────────────┘
```

---

## Data Flow: Phone Number Management

```
┌────────────────────────────────────────────────────────────┐
│              Student Registration Form                     │
│  - Student Name: Ahmed Mohammed                            │
│  - Parent Phone: 07701234567                               │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 1. Submit
                            ▼
┌────────────────────────────────────────────────────────────┐
│              EduFlow API Validation                        │
│  ✓ Required fields present                                │
│  ✓ Phone format valid                                      │
│  ✓ No duplicates                                           │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 2. Format & Store
                            ▼
┌────────────────────────────────────────────────────────────┐
│              Database Storage                              │
│                                                            │
│  students table:                                           │
│  +----+------------+---------------+---------------------+ │
│  | id | name     | parent_phone  | parent_phone_formatted│ │
│  +----+------------+---------------+---------------------+ │
│  | 1  | Ahmed    | 07701234567   | +9647701234567      │ │
│  +----+------------+---------------+---------------------+ │
└────────────────────────────────────────────────────────────┘
                            │
                            │ 3. Retrieve for Notification
                            ▼
┌────────────────────────────────────────────────────────────┐
│              WhatsApp Service                              │
│                                                            │
│  phone = student.parent_phone_formatted                    │
│  OR                                                        │
│  phone = format_phone_number(student.parent_phone)        │
│                                                            │
│  Result: "+9647701234567"                                 │
└────────────────────────────────────────────────────────────┘
```

---

## Configuration Hierarchy

```
┌────────────────────────────────────────────────────────────┐
│              Environment Variables (.env)                  │
│                                                            │
│  WHATSAPP_BOT_URL=http://localhost:3000                   │
│  WHATSAPP_SERVICE_TOKEN=secure_token_123                  │
│  WHATSAPP_NOTIFICATIONS_ENABLED=true                      │
│  DEFAULT_LANGUAGE=en                                      │
│  WHATSAPP_TIMEOUT=30                                      │
└────────────────────────────────────────────────────────────┘
                            │
                            │ Loaded by dotenv
                            ▼
┌────────────────────────────────────────────────────────────┐
│              Python Application                            │
│                                                            │
│  os.getenv('WHATSAPP_BOT_URL')                            │
│  os.getenv('WHATSAPP_SERVICE_TOKEN')                      │
│  os.getenv('WHATSAPP_NOTIFICATIONS_ENABLED')              │
└────────────────────────────────────────────────────────────┘
                            │
                            │ Used by
                            ▼
┌────────────────────────────────────────────────────────────┐
│              WhatsAppServiceClient                         │
│                                                            │
│  self.base_url = "http://localhost:3000"                  │
│  self.service_token = "secure_token_123"                  │
│  self.timeout = 30                                        │
│  self.enabled = True                                      │
└────────────────────────────────────────────────────────────┘
```

---

## Deployment Architecture (Docker)

```
┌──────────────────────────────────────────────────────────────┐
│                      Docker Host                             │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │           eduflo-network (Bridge)                      │ │
│  │                                                        │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │ │
│  │  │ eduflo-api   │  │ whatsapp-bot │  │   mysql      │ │ │
│  │  │ :8000        │  │ :3000        │  │   :3306      │ │ │
│  │  │ Internal     │  │ Internal     │  │   Internal   │ │ │
│  │  └──────┬───────┘  └──────┬───────┘  └──────────────┘ │ │
│  │         │                 │                            │ │
│  │         └────────┬────────┘                            │ │
│  │                  │                                     │ │
│  │         ┌────────▼────────┐                           │ │
│  │         │     nginx       │                           │ │
│  │         │    Gateway      │                           │ │
│  │         │  :80 / :443     │                           │ │
│  │         └────────┬────────┘                           │ │
│  └──────────────────│────────────────────────────────────┘ │
│                     │                                      │
│              External Access                               │
│              (Internet)                                    │
└──────────────────────────────────────────────────────────────┘
```

---

This visual guide provides a complete understanding of how the WhatsApp integration works within EduFlow.
For detailed technical information, see `WHATSAPP_INTEGRATION_GUIDE.md`.
