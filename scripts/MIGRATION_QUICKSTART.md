# Academic History Migration - Quick Start Guide

## 🚀 Quick Migration Steps

### Prerequisites
- ✅ Python 3.8+ installed
- ✅ Database access (MySQL or SQLite)
- ✅ `.env` file configured with database credentials
- ✅ **BACKUP YOUR DATABASE BEFORE PROCEEDING**

---

## Step 1: Backup Database ⚠️

**CRITICAL**: Create a backup before running migration!

### For MySQL:
```bash
mysqldump -u root -p school_db > backup_$(date +%Y%m%d_%H%M%S).sql
```

### For SQLite:
```bash
cp school.db school_backup_$(date +%Y%m%d_%H%M%S).db
```

---

## Step 2: Run Migration Script

Navigate to the scripts directory and run the migration:

```bash
cd scripts
python migrate_academic_history.py
```

### Expected Output:
```
======================================================================
Academic History Database Migration
======================================================================
[INFO] Creating new academic history tables...
[INFO] Creating academic_years table...
[INFO] Creating student_enrollments table...
[INFO] Creating academic_history table...
[INFO] Creating current_grades table...
[OK] All new tables created successfully
[INFO] Starting data migration...
[INFO] Found 150 grade records to migrate
[OK] Successfully migrated 150/150 grade records to academic_history
[INFO] Creating initial student enrollments...
[OK] Created 45 student enrollments for academic year 1
[OK] Migration verification completed

======================================================================
[SUCCESS] Migration completed successfully!
======================================================================
```

---

## Step 3: Verify Migration (Optional)

Run the test script to verify everything works:

```bash
python test_academic_history.py
```

This will test:
- ✅ New database tables exist
- ✅ Student enrollment API works
- ✅ Academic history API works
- ✅ Current grades API works
- ✅ Promotion workflow is functional

---

## Step 4: Test in Application

### 1. Start the Server
```bash
python server.py
```

### 2. Test Student Promotion
1. Login as admin or school user
2. Navigate to school dashboard
3. Select a student
4. Click "ترقية الطالب" (Promote Student)
5. Choose new grade level and academic year
6. Click promote

### 3. Verify Results
After promotion, check:
- ✅ Success message shows archived grades count
- ✅ Student's grade level updated
- ✅ Enrollment record created
- ✅ Historical grades preserved in academic_history

---

## 🔍 Verification Queries

### Check New Tables
```sql
-- MySQL
SHOW TABLES LIKE '%academic%';
SHOW TABLES LIKE '%enrollment%';
SHOW TABLES LIKE '%current_grades%';

-- SQLite
.tables
```

### View Migrated Data
```sql
-- Count records in each table
SELECT 'academic_years' as table_name, COUNT(*) as count FROM academic_years
UNION ALL
SELECT 'student_enrollments', COUNT(*) FROM student_enrollments
UNION ALL
SELECT 'academic_history', COUNT(*) FROM academic_history
UNION ALL
SELECT 'current_grades', COUNT(*) FROM current_grades;

-- View a student's complete academic history
SELECT 
    s.full_name,
    ay.year_name,
    gl.name as grade_level,
    ah.final_grade,
    ah.status,
    ah.created_at
FROM academic_history ah
JOIN students s ON ah.student_id = s.id
JOIN academic_years ay ON ah.academic_year_id = ay.id
LEFT JOIN grade_levels gl ON ah.grade_level_id = gl.id
WHERE s.id = 1  -- Change student ID as needed
ORDER BY ay.start_date DESC;

-- View current active enrollments
SELECT 
    s.full_name,
    gl.name as grade_level,
    ay.year_name,
    se.status,
    se.enrollment_date
FROM student_enrollments se
JOIN students s ON se.student_id = s.id
JOIN grade_levels gl ON se.grade_level_id = gl.id
JOIN academic_years ay ON se.academic_year_id = ay.id
WHERE se.status = 'ACTIVE'
ORDER BY s.full_name;
```

---

## ⚠️ Troubleshooting

### Issue: Migration script fails with "Table already exists"
**Solution**: Tables were already created. Check if migration completed partially:
```sql
SELECT COUNT(*) FROM academic_history;
SELECT COUNT(*) FROM student_enrollments;
```

If counts are > 0, migration already ran. Skip to testing.

### Issue: Foreign key constraint errors
**Solution**: Ensure `grade_levels` table has data:
```sql
-- Check if grade levels exist
SELECT * FROM grade_levels LIMIT 10;

-- If empty, populate from existing students
INSERT INTO grade_levels (school_id, name, display_order)
SELECT DISTINCT school_id, SUBSTRING_INDEX(grade, ' - ', -1), 0
FROM students
ON DUPLICATE KEY UPDATE name = VALUES(name);
```

### Issue: No grades were migrated
**Solution**: Check if `student_grades` table has data:
```sql
SELECT COUNT(*) FROM student_grades;
```

If count is 0, there are no historical grades to migrate. This is normal for new installations.

### Issue: API endpoints return 404
**Solution**: Ensure server was restarted after migration:
```bash
# Stop server (Ctrl+C)
# Then restart
python server.py
```

---

## 📊 What Changed

### Before Migration:
- Single `student_grades` table mixing current and historical data
- Student promotion only updates `students.grade` field
- No enrollment tracking
- Grades can be accidentally modified

### After Migration:
- ✅ `academic_history` - Permanent, read-only records
- ✅ `current_grades` - Active assessments workspace
- ✅ `student_enrollments` - Tracks grade level per year
- ✅ `academic_years` - Centralized year management
- ✅ Automatic archiving during promotions
- ✅ Data integrity constraints

---

## 🎯 Next Steps

### For Development:
1. ✅ Run migration on dev database
2. ✅ Test all promotion workflows
3. ✅ Verify API endpoints
4. ✅ Update frontend if needed

### For Production:
1. Schedule maintenance window
2. Create full database backup
3. Run migration script
4. Run test suite (`test_academic_history.py`)
5. Monitor application logs
6. Test critical user journeys
7. Document any issues

### Ongoing:
- Monitor `academic_history` table growth
- Review enrollment records periodically
- Archive old years when needed
- Generate reports from historical data

---

## 📞 Support

If you encounter issues:

1. **Check Logs**: Review migration script output for errors
2. **Verify Backups**: Ensure you can restore if needed
3. **Test Environment**: Always test migration on dev first
4. **Documentation**: Review `ACADEMIC_HISTORY_MIGRATION.md` for details
5. **Database Schema**: Check foreign key relationships

---

## 📝 Rollback Procedure

If you need to rollback:

### Option 1: Restore Backup (Recommended)
```bash
# MySQL
mysql -u root -p school_db < backup_YYYYMMDD_HHMMSS.sql

# SQLite
cp school_backup_YYYYMMDD_HHMMSS.db school.db
```

### Option 2: Drop New Tables
```sql
DROP TABLE IF EXISTS current_grades;
DROP TABLE IF EXISTS academic_history;
DROP TABLE IF EXISTS student_enrollments;
DROP TABLE IF EXISTS academic_years;
```

⚠️ **Warning**: Rolling back will lose any data created in new tables!

---

**Migration Version**: 1.0  
**Created**: 2026-03-28  
**Status**: READY FOR PRODUCTION ✅
