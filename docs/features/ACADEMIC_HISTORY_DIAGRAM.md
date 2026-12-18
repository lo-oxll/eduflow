# Academic History System Architecture Diagram

## System Overview

```mermaid
graph TB
    subgraph "Legacy System (Maintained for Compatibility)"
        SG[student_grades table]
        ST[students.grade field]
    end
    
    subgraph "New Academic History System"
        AY[academic_years table<br/>Centralized Year Management]
        SE[student_enrollments table<br/>Enrollment Tracking]
        AH[academic_history table<br/>Permanent Records]
        CG[current_grades table<br/>Active Assessments]
    end
    
    subgraph "Application Layer"
        PE[Promotion Endpoints]
        AE[Academic History API]
        CE[Current Grades API]
        EE[Enrollment API]
    end
    
    subgraph "User Interface"
        SP[School Portal]
        TP[Teacher Portal]
        STU[Student Portal]
    end
    
    ST --> PE
    SG -.->|Migration| AH
    PE --> AH
    PE --> SE
    PE --> ST
    AE --> AH
    CE --> CG
    EE --> SE
    SP --> PE
    TP --> CE
    STU --> AE
```

---

## Student Promotion Flow

```mermaid
sequenceDiagram
    participant U as User/Admin
    participant API as Promotion API
    participant DB as Database
    participant AH as academic_history
    participant SE as student_enrollments
    participant ST as students table
    
    U->>API: POST /api/student/123/promote<br/>{new_grade, academic_year_id}
    
    API->>DB: Get current grades
    DB-->>API: Return student_grades
    
    API->>API: Calculate final grades
    API->>API: Determine pass/fail status
    
    API->>AH: INSERT archived grades
    Note over AH: Permanent record<br/>cannot be modified
    
    API->>DB: Get grade_level_id
    DB-->>API: Return grade_level_id
    
    API->>SE: INSERT enrollment record
    Note over SE: ACTIVE status<br/>Unique constraint
    
    API->>ST: UPDATE grade field
    Note over ST: Backward compatibility
    
    API-->>U: Success response<br/>+ archived_count<br/>+ enrollment_info
```

---

## Data Lifecycle

```mermaid
stateDiagram-v2
    [*] --> CurrentGrades: Teacher enters assessments
    CurrentGrades --> CurrentGrades: Update ongoing grades
    
    state CurrentGrades {
        [*] --> month1
        month1 --> month2
        month2 --> midterm
        midterm --> month3
        month3 --> month4
        month4 --> final
    }
    
    CurrentGrades --> Archiving: Student promoted OR<br/>Year ends
    Archiving --> AcademicHistory: Permanent record created
    
    state Archiving {
        [*] --> CalculateFinals
        CalculateFinals --> DetermineStatus
        DetermineStatus --> InsertRecord
    }
    
    AcademicHistory --> [*]: Read-only forever
    Note right of AcademicHistory: Cannot be modified\nPreserved permanently
```

---

## Entity Relationship Diagram

```mermaid
erDiagram
    students ||--o{ student_enrollments : "has"
    students ||--o{ academic_history : "owns"
    students ||--o{ current_grades : "actively assessed"
    
    academic_years ||--o{ student_enrollments : "contains"
    academic_years ||--o{ academic_history : "archived in"
    academic_years ||--o{ current_grades : "active in"
    
    grade_levels ||--o{ student_enrollments : "tracks"
    grade_levels ||--o{ academic_history : "recorded for"
    
    subjects ||--o{ academic_history : "final grades in"
    subjects ||--o{ current_grades : "assessments in"
    
    students {
        int id PK
        string full_name
        string grade "Legacy field"
        int school_id FK
    }
    
    student_enrollments {
        int id PK
        int student_id FK
        int grade_level_id FK
        int academic_year_id FK
        date enrollment_date
        enum status "ACTIVE/INACTIVE/..."
    }
    
    academic_history {
        int id PK
        int student_id FK
        int academic_year_id FK
        int grade_level_id FK
        int subject_id FK
        decimal final_grade
        enum status "PASSED/FAILED"
        text teacher_notes
    }
    
    current_grades {
        int id PK
        int student_id FK
        int subject_id FK
        int academic_year_id FK
        enum grade_type "month1/month2/..."
        decimal score
        decimal max_score
    }
    
    academic_years {
        int id PK
        string year_name "2024-2025"
        date start_date
        date end_date
        boolean is_active
    }
    
    grade_levels {
        int id PK
        int school_id FK
        string name "الأول الابتدائي"
        int display_order
    }
    
    subjects {
        int id PK
        int school_id FK
        string name "رياضيات"
        string grade_level
    }
```

---

## Migration Data Flow

```mermaid
flowchart TD
    A[Legacy student_grades table] --> B{Migration Script}
    
    B --> C[Create new tables]
    C --> D[academic_years]
    C --> E[student_enrollments]
    C --> F[academic_history]
    C --> G[current_grades]
    
    B --> H[Migrate existing data]
    A --> H
    H --> F
    
    B --> I[Create enrollments]
    J[students table] --> I
    I --> E
    
    B --> K[Verify integrity]
    K --> L{Checks}
    L --> M[Orphan records?]
    L --> N[Duplicates?]
    L --> O[Foreign keys valid?]
    
    M --> P[Migration Complete]
    N --> P
    O --> P
```

---

## API Architecture

```mermaid
graph LR
    subgraph "Client Applications"
        SP[School Portal JS]
        TP[Teacher Portal]
        AP[Admin Dashboard]
    end
    
    subgraph "REST API Layer"
        PROM[Promotion Endpoints]
        HIST[History Endpoints]
        CURR[Current Grades]
        ENRL[Enrollment API]
    end
    
    subgraph "Business Logic"
        ARCH[Archiving Service]
        VALD[Validation Logic]
        CALC[Grade Calculator]
    end
    
    subgraph "Data Access"
        REPO[Repository Layer]
        CACHE[Query Cache]
    end
    
    subgraph "Database"
        T1[academic_years]
        T2[student_enrollments]
        T3[academic_history]
        T4[current_grades]
    end
    
    SP --> PROM
    TP --> CURR
    AP --> HIST
    PROM --> ARCH
    CURR --> VALD
    HIST --> CALC
    ARCH --> REPO
    VALD --> REPO
    CALC --> REPO
    REPO --> CACHE
    REPO --> T1
    REPO --> T2
    REPO --> T3
    REPO --> T4
```

---

## Security Model

```mermaid
graph TB
    subgraph "Authentication"
        LOGIN[Login Endpoint]
        TOKEN[JWT Token]
    end
    
    subgraph "Authorization"
        RBAC[Role-Based Access Control]
        ADMIN[admin role]
        SCHOOL[school role]
        STUDENT[student role]
    end
    
    subgraph "Access Control"
        PROMO[Promotion APIs]
        HIST[History APIs]
        GRADE[Grade APIs]
    end
    
    LOGIN --> TOKEN
    TOKEN --> RBAC
    
    RBAC -->|Can access| ADMIN
    RBAC -->|Can access| SCHOOL
    RBAC -->|Limited access| STUDENT
    
    ADMIN -->|Full access| PROMO
    SCHOOL -->|Full access| PROMO
    STUDENT -->|Read only| HIST
    
    ADMIN -->|Modify| GRADE
    SCHOOL -->|Modify| GRADE
    STUDENT -->|View only| GRADE
```

---

## Deployment Architecture

```mermaid
graph TB
    subgraph "Client Tier"
        WEB[Web Browser]
        MOB[Mobile App]
    end
    
    subgraph "Application Tier"
        FLASK[Flask Server]
        NGINX[Nginx Reverse Proxy]
    end
    
    subgraph "Data Tier"
        MYSQL[(MySQL Database)]
        SQLITE[(SQLite Database)]
    end
    
    subgraph "Backup & Recovery"
        BACKUP[Automated Backups]
        RESTORE[Restore Procedures]
    end
    
    WEB --> NGINX
    MOB --> NGINX
    NGINX --> FLASK
    FLASK --> MYSQL
    FLASK --> SQLITE
    MYSQL --> BACKUP
    SQLITE --> BACKUP
    BACKUP --> RESTORE
```

---

## Monitoring & Observability

```mermaid
graph LR
    APP[Application Server]
    
    subgraph "Monitoring Stack"
        LOGS[Application Logs]
        METRICS[Performance Metrics]
        ALERTS[Alert System]
    end
    
    subgraph "Key Metrics"
        PROM_MET[Promotion Count]
        ARCH_TIME[Archiving Duration]
        API_LATENCY[API Response Time]
        DB_SIZE[Database Growth]
    end
    
    APP --> LOGS
    APP --> METRICS
    METRICS --> PROM_MET
    METRICS --> ARCH_TIME
    METRICS --> API_LATENCY
    METRICS --> DB_SIZE
    METRICS --> ALERTS
    LOGS --> ALERTS
```

---

## Legend

### Table Types
- 📊 **Operational Table**: Frequently updated (current_grades)
- 📋 **Tracking Table**: Status changes (student_enrollments)  
- 🔒 **Archive Table**: Read-only after insert (academic_history)
- 📅 **Reference Table**: System configuration (academic_years)

### Constraint Symbols
- 🔑 **Primary Key**: Unique identifier
- 🔗 **Foreign Key**: References another table
- ⚠️ **Unique Constraint**: Prevents duplicates
- 📈 **Index**: Optimizes queries

### Status Values
- ✅ **ACTIVE**: Currently enrolled/assessed
- ⏸️ **INACTIVE**: Temporarily paused
- 🎓 **GRADUATED**: Completed program
- 🔄 **TRANSFERRED**: Moved to another school

---

**Diagram Version**: 1.0  
**Last Updated**: 2026-03-28  
**Purpose**: Visual documentation for Academic History Management System
