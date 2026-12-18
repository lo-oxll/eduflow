# Database Configuration & Optimization Guide

## Overview

This guide covers the complete database configuration for EduFlow, including migration from SQLite to PostgreSQL, automated backups, performance optimization through indexing, and foreign key constraint enforcement.

## Table of Contents

1. [PostgreSQL Migration](#postgresql-migration)
2. [Database Configuration](#database-configuration)
3. [Automated Backup System](#automated-backup-system)
4. [Database Indexes](#database-indexes)
5. [Foreign Key Constraints](#foreign-key-constraints)
6. [Maintenance Scripts](#maintenance-scripts)
7. [Troubleshooting](#troubleshooting)

---

## PostgreSQL Migration

### Why PostgreSQL?

PostgreSQL is now required for production deployment due to:
- **Better Performance**: Advanced query optimization and indexing
- **Scalability**: Better handling of large datasets and concurrent users
- **Reliability**: ACID compliance and robust transaction support
- **Features**: Advanced data types, full-text search, JSONB support
- **Production-Ready**: Battle-tested in enterprise environments

### Migration Steps

#### Prerequisites

1. Install PostgreSQL 12+ on your server
2. Install Python dependencies:
   ```bash
   pip install psycopg2-binary
   ```

3. Create PostgreSQL database:
   ```bash
   sudo -u postgres psql
   CREATE DATABASE school_db;
   CREATE USER eduflo_user WITH PASSWORD 'your_secure_password';
   GRANT ALL PRIVILEGES ON DATABASE school_db TO eduflo_user;
   \q
   ```

#### Step 1: Update Environment Variables

Edit your `.env` file (copy from `.env.example`):

```bash
# PostgreSQL Configuration (REQUIRED)
DATABASE_URL=postgresql://eduflo_user:your_secure_password@localhost:5432/school_db

# Alternative configuration method
POSTGRES_HOST=localhost
POSTGRES_USER=eduflo_user
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DATABASE=school_db
POSTGRES_PORT=5432

# Connection Pool Settings
DB_POOL_MIN_SIZE=5
DB_POOL_MAX_SIZE=20
DB_POOL_TIMEOUT=30
```

#### Step 2: Migrate Data from SQLite

Use the automated migration script:

```bash
python scripts/migrate_to_postgresql.py
```

The script will:
- Connect to both SQLite and PostgreSQL databases
- Migrate all tables and data
- Reset sequences for auto-increment fields
- Verify migrated data

**Expected Output:**
```
================================================================================
SQLite to PostgreSQL Migration Tool
================================================================================
[OK] Connected to SQLite: ./school.db
[OK] Connected to PostgreSQL: school_db
[INFO] Found 20 tables in SQLite: ['users', 'schools', 'students', ...]

[MIGRATING] Table: students
  ✅ Migrated 150/150 rows to PostgreSQL
  
...

[OK] Sequences reset successfully

[VERIFY] Checking migrated data...
  ✅ users: SQLite=5, PostgreSQL=5
  ✅ schools: SQLite=10, PostgreSQL=10
  ✅ students: SQLite=150, PostgreSQL=150

================================================================================
✅ Migration completed successfully!
   Total tables migrated: 20
   Total rows migrated: 523
================================================================================
```

#### Step 3: Verify Application

After migration:

1. Test the application with PostgreSQL:
   ```bash
   python server.py
   ```

2. Verify all features work correctly:
   - User authentication
   - School management
   - Student records
   - Grade management
   - Attendance tracking
   - Teacher assignments

#### Step 4: Backup Old SQLite Database

Before removing SQLite:
```bash
cp school.db school.db.backup
```

Keep this backup for at least 30 days as a safety measure.

---

## Database Configuration

### Connection Pooling

The application uses PostgreSQL connection pooling for optimal performance:

```python
from psycopg2 import pool

connection_pool = pool.ThreadedConnectionPool(
    minconn=5,      # Minimum connections
    maxconn=20,     # Maximum connections
    dsn=DATABASE_URL,
    connect_timeout=30
)
```

### Best Practices

1. **Connection Management**: Always return connections to pool after use
2. **Error Handling**: Use try-finally blocks to ensure connections are returned
3. **Timeout Settings**: Configure appropriate timeouts for your environment

### Example Usage

```python
pool = get_postgresql_pool()
conn = None
try:
    conn = pool.getconn()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students")
    results = cursor.fetchall()
finally:
    if conn:
        pool.putconn(conn)
```

---

## Automated Backup System

### Features

- **Scheduled Backups**: Automatic daily backups at configured time
- **Encryption**: AES-256 encryption for backup files
- **Retention Policy**: Automatic cleanup of old backups
- **Verification**: Checksum verification for backup integrity
- **Notifications**: Email alerts on success/failure

### Configuration

Add to `.env`:

```bash
# Backup Configuration
BACKUP_ENABLED=true
BACKUP_SCHEDULE_TIME=02:00
BACKUP_RETENTION_DAYS=30
BACKUP_ENCRYPTION_KEY=your_super_secure_encryption_key
BACKUP_STORAGE_PATH=./backups
BACKUP_NOTIFY_EMAIL=admin@example.com
BACKUP_NOTIFY_ON_SUCCESS=true
BACKUP_NOTIFY_ON_FAILURE=true

# Email Notifications (Optional)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_smtp_user
SMTP_PASSWORD=your_smtp_password
SMTP_FROM_email=noreply@eduflo.com
```

### Usage

#### Manual Backup

```bash
# Create backup
python scripts/database_backup.py backup

# List available backups
python scripts/database_backup.py list

# Restore from backup
python scripts/database_backup.py restore eduflo_backup_20240101_020000.sql.enc

# Test backup system
python scripts/database_backup.py test
```

#### Scheduled Backups (Linux/Mac)

Add to crontab (`crontab -e`):

```bash
# Daily backup at 2:00 AM
0 2 * * * /usr/bin/python3 /path/to/scripts/database_backup.py backup
```

#### Scheduled Backups (Windows)

Create a scheduled task using Task Scheduler:

1. Open Task Scheduler
2. Create Basic Task
3. Trigger: Daily at 2:00 AM
4. Action: Start a program
   - Program: `python.exe`
   - Arguments: `scripts/database_backup.py backup`
   - Start in: `C:\path\to\EduFlow`

### Backup File Structure

```
backups/
├── eduflo_backup_20240101_020000.sql.enc
├── eduflo_backup_20240101_020000.sql.enc.sha256
├── eduflo_backup_20240102_020000.sql.enc
├── eduflo_backup_20240102_020000.sql.enc.sha256
└── ...
```

### Encryption

Backups are encrypted using:
- **GPG** (preferred): AES-256 cipher
- **OpenSSL** (fallback): AES-256-CBC with PBKDF2

### Retention Policy

- Backups older than `BACKUP_RETENTION_DAYS` are automatically deleted
- Checksum files are deleted with their corresponding backups
- Cleanup runs after each new backup

---

## Database Indexes

### Purpose

Indexes dramatically improve query performance by:
- Reducing disk I/O
- Speeding up WHERE clauses
- Optimizing JOIN operations
- Accelerating ORDER BY and GROUP BY

### Pre-configured Indexes

The following indexes are automatically created:

#### Students Table
- `idx_students_school_id` - Filter by school
- `idx_students_code` - Search by student code
- `idx_students_grade` - Filter by grade level
- `idx_students_name` - Search by name
- `idx_students_room` - Filter by room

#### Teachers Table
- `idx_teachers_school_id` - Filter by school
- `idx_teachers_code` - Search by teacher code
- `idx_teachers_email` - Search by email
- `idx_teachers_grade_level` - Filter by grade level

#### Student Grades Table
- `idx_grades_student_id` - Get grades by student
- `idx_grades_subject` - Filter by subject
- `idx_grades_academic_year` - Filter by year
- `idx_grades_composite` - Composite index (student, subject)

#### Attendance Table
- `idx_attendance_student_id` - Get attendance by student
- `idx_attendance_date` - Filter by date
- `idx_attendance_status` - Filter by status
- `idx_attendance_composite` - Composite index (student, date)
- `idx_attendance_academic_year` - Filter by academic year

#### Additional Indexes
- Subjects, Schools, Academic Years
- Teacher-Subject relationships
- Class assignments
- User roles and permissions
- OAuth accounts
- Refresh tokens

### Creating Indexes

```bash
# Create all recommended indexes
python scripts/create_indexes.py create

# View index statistics
python scripts/create_indexes.py stats

# Drop all custom indexes (use with caution)
python scripts/create_indexes.py drop
```

### Performance Impact

Typical performance improvements:
- **SELECT queries**: 10-100x faster
- **JOIN operations**: 5-50x faster
- **WHERE clauses**: 10-100x faster
- **ORDER BY**: 5-20x faster

### Monitoring Index Usage

Check index usage in PostgreSQL:

```sql
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

---

## Foreign Key Constraints

### Importance

Foreign keys ensure:
- **Data Integrity**: Prevent orphaned records
- **Referential Integrity**: Maintain valid relationships
- **Cascade Operations**: Automatic cleanup on delete/update
- **Validation**: Prevent invalid data insertion

### Enforced Constraints

The following foreign keys are enforced:

#### Core Tables
- `students.school_id` → `schools.id` (CASCADE/CASCADE)
- `teachers.school_id` → `schools.id` (CASCADE/CASCADE)
- `subjects.school_id` → `schools.id` (CASCADE/CASCADE)

#### Relationship Tables
- `teacher_subjects.teacher_id` → `teachers.id`
- `teacher_subjects.subject_id` → `subjects.id`
- `teacher_class_assignments.teacher_id` → `teachers.id`
- `teacher_class_assignments.subject_id` → `subjects.id`

#### Academic Records
- `student_grades.student_id` → `students.id`
- `student_attendance.student_id` → `students.id`
- `academic_history.student_id` → `students.id`
- `current_grades.student_id` → `students.id`

#### RBAC Tables
- `user_roles.user_id` → `users.id`
- `role_permissions.role_id` → `roles.id`
- `oauth_accounts.user_id` → `users.id`

### Enforcing Constraints

```bash
# Check existing foreign keys
python scripts/enforce_foreign_keys.py check

# Add missing foreign keys
python scripts/enforce_foreign_keys.py add

# Validate data integrity
python scripts/enforce_foreign_keys.py validate

# Run all checks (recommended)
python scripts/enforce_foreign_keys.py all
```

### Cascade Rules

| Operation | CASCADE | RESTRICT | SET NULL |
|-----------|---------|----------|----------|
| **ON DELETE** | Delete child records | Prevent deletion | Set FK to NULL |
| **ON UPDATE** | Update child records | Prevent update | Set FK to NULL |

### Data Validation

The validation script checks for:
- Orphaned student records (invalid school references)
- Orphaned teacher records (invalid school references)
- Orphaned subject records (invalid school references)
- Invalid relationship records

---

## Maintenance Scripts

### Quick Reference

```bash
# Migration
python scripts/migrate_to_postgresql.py

# Backups
python scripts/database_backup.py backup
python scripts/database_backup.py list
python scripts/database_backup.py restore <filename>
python scripts/database_backup.py test

# Indexes
python scripts/create_indexes.py create
python scripts/create_indexes.py stats
python scripts/create_indexes.py drop

# Foreign Keys
python scripts/enforce_foreign_keys.py check
python scripts/enforce_foreign_keys.py add
python scripts/enforce_foreign_keys.py validate
python scripts/enforce_foreign_keys.py all
```

### Recommended Maintenance Schedule

#### Daily
- Automated backup at 2:00 AM
- Verify backup success notification

#### Weekly
- Review backup storage usage
- Check index performance statistics

#### Monthly
- Run full data integrity validation
- Review and optimize slow queries
- Clean up old test data

#### Quarterly
- Full database performance audit
- Review and update retention policies
- Test disaster recovery procedures

---

## Troubleshooting

### Common Issues

#### 1. PostgreSQL Connection Failed

**Error:**
```
psycopg2.OperationalError: could not connect to server
```

**Solutions:**
- Verify PostgreSQL is running: `sudo systemctl status postgresql`
- Check connection string format
- Ensure firewall allows port 5432
- Verify credentials in `.env` file

#### 2. Migration Script Fails

**Error:**
```
FileNotFoundError: SQLite database not found
```

**Solution:**
- Ensure `school.db` exists in the project root
- Check `SQLITE_PATH` environment variable
- Verify file permissions

#### 3. Backup Encryption Fails

**Error:**
```
Encryption failed: GPG not found
```

**Solution:**
- Install GPG: `sudo apt-get install gnupg` (Linux) or download from gpgtools.org (Mac)
- Or use OpenSSL fallback (automatic)

#### 4. Index Creation Fails

**Error:**
```
psycopg2.errors.DuplicateTable: relation "idx_name" already exists
```

**Solution:**
- Script handles this automatically - indexes are skipped if they exist
- To recreate, drop first: `python scripts/create_indexes.py drop`

#### 5. Foreign Key Violation

**Error:**
```
psycopg2.errors.ForeignKeyViolation: insert or update violates foreign key constraint
```

**Solution:**
- Ensure referenced record exists before inserting
- Run validation: `python scripts/enforce_foreign_keys.py validate`
- Fix orphaned data manually if needed

### Performance Tuning

#### Slow Queries

Enable query logging in `postgresql.conf`:
```conf
log_min_duration_statement = 1000  # Log queries > 1 second
```

#### Connection Pool Tuning

Adjust pool size based on load:
```bash
# High traffic
DB_POOL_MIN_SIZE=10
DB_POOL_MAX_SIZE=50

# Low traffic
DB_POOL_MIN_SIZE=3
DB_POOL_MAX_SIZE=10
```

#### Vacuum and Analyze

Run periodically:
```sql
VACUUM ANALYZE;
```

Or schedule autovacuum in `postgresql.conf`:
```conf
autovacuum = on
autovacuum_naptime = 1min
```

### Support

For additional help:
1. Check application logs: `logs/`
2. Review PostgreSQL logs: `/var/log/postgresql/`
3. Run diagnostic scripts
4. Contact support team

---

## Conclusion

Your EduFlow application is now configured with:
- ✅ PostgreSQL database with connection pooling
- ✅ Automated daily backups with encryption
- ✅ Comprehensive database indexes for optimal performance
- ✅ Enforced foreign key constraints for data integrity
- ✅ Maintenance scripts for ongoing management

**Next Steps:**
1. Schedule regular maintenance tasks
2. Monitor backup success/failure notifications
3. Review performance metrics regularly
4. Keep PostgreSQL updated to latest stable version

---

*Last Updated: April 2, 2026*
*Version: 2.0.0*
