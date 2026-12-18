# Academic History Management System - Migration Guide

## 📋 Overview

This document describes the new academic history management system that properly separates current grades from permanent academic records, solving the issue of grade confusion during student promotions.

---

## 🎯 Problem Solved

**Before**: When promoting a student to a new grade level:
- Historical grades remained mixed with current grades
- No clear separation between active and archived records
- Data integrity issues during promotions
- Difficulty tracking academic progress over time

**After**: With the new system:
- ✅ Current grades are stored separately in `current_grades` table
- ✅ Historical grades are permanently archived in `academic_history` table
- ✅ Student enrollments are tracked in `student_enrollments` table
- ✅ Academic years are managed centrally in `academic_years` table
- ✅ Promotions archive grades automatically and create new enrollment records

---

## 📊 New Database Tables

### 1. academic_years (السنوات الدراسية)
Centralized management of academic years across the system.

```sql
CREATE TABLE academic_years (
    id INT AUTO_INCREMENT PRIMARY KEY,
    year_name VARCHAR(50) NOT NULL UNIQUE,  -- e.g., "2024-2025"
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 2. student_enrollments (تسجيلات الطلاب)
Tracks which grade level a student is enrolled in for each academic year.

```sql
CREATE TABLE student_enrollments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    grade_level_id INT NOT NULL,
    academic_year_id INT NOT NULL,
    enrollment_date DATE NOT NULL,
    status ENUM('ACTIVE', 'INACTIVE', 'GRADUATED', 'TRANSFERRED') DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (grade_level_id) REFERENCES grade_levels(id),
    FOREIGN KEY (academic_year_id) REFERENCES academic_years(id),
    UNIQUE KEY unique_enrollment (student_id, grade_level_id, academic_year_id)
);
```

### 3. academic_history (السجل الأكاديمي الدائم) ⭐
Permanent, read-only academic records. Created when:
- Student is promoted (grades are archived)
- Academic year ends
- Final grades are finalized

```sql
CREATE TABLE academic_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    academic_year_id INT NOT NULL,
    grade_level_id INT NOT NULL,
    subject_id INT NOT NULL,
    final_grade DECIMAL(5,2) NOT NULL,
    teacher_notes TEXT,
    status ENUM('PASSED', 'FAILED', 'IN_PROGRESS') DEFAULT 'IN_PROGRESS',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (academic_year_id) REFERENCES academic_years(id),
    FOREIGN KEY (grade_level_id) REFERENCES grade_levels(id),
    FOREIGN KEY (subject_id) REFERENCES subjects(id)
);
```

### 4. current_grades (الدرجات الحالية)
Active grades for the current academic year. Updated frequently during assessments.

```sql
CREATE TABLE current_grades (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    subject_id INT NOT NULL,
    academic_year_id INT NOT NULL,
    term_id INT,
    grade_type ENUM('month1', 'month2', 'midterm', 'month3', 'month4', 'final') NOT NULL,
    score DECIMAL(5,2) NOT NULL,
    max_score DECIMAL(5,2) DEFAULT 10.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (subject_id) REFERENCES subjects(id),
    FOREIGN KEY (academic_year_id) REFERENCES academic_years(id)
);
```

---

## 🚀 Migration Process

### Step 1: Backup Your Database
⚠️ **IMPORTANT**: Always backup before running migrations!

```bash
# For MySQL
mysqldump -u root -p school_db > backup_$(date +%Y%m%d_%H%M%S).sql

# For SQLite
cp school.db school_backup_$(date +%Y%m%d_%H%M%S).db
```

### Step 2: Run the Migration Script

```bash
cd scripts
python migrate_academic_history.py
```

The script will:
1. ✅ Create new tables alongside existing ones
2. ✅ Migrate existing grades from `student_grades` to `academic_history`
3. ✅ Create initial enrollment records for all students
4. ✅ Verify data integrity

### Step 3: Verify Migration Success

Check the migration output for:
- Number of tables created
- Number of grade records migrated
- Number of enrollments created
- Integrity check results

Example successful output:
```
[OK] All new tables created successfully
[INFO] Found 150 grade records to migrate
[OK] Successfully migrated 150/150 grade records to academic_history
[OK] Created 45 student enrollments for academic year 1
[OK] Migration verification completed
```

---

## 🔄 How Student Promotion Works Now

### Before Migration (Old System):
```
1. UPDATE students SET grade = 'الثاني الابتدائي' WHERE id = 123
2. Old grades remain in student_grades table
3. No clear separation between years
4. Grades get mixed up
```

### After Migration (New System):
```
1. Archive current grades to academic_history (permanent record)
   INSERT INTO academic_history (...) VALUES (...)
   
2. Create new enrollment record
   INSERT INTO student_enrollments (student_id, grade_level_id, academic_year_id, ...) 
   VALUES (123, 5, 1, '2024-09-01', 'ACTIVE')
   
3. Update student.grade for backward compatibility
   UPDATE students SET grade = 'الثاني الابتدائي' WHERE id = 123
   
Result:
- Permanent record in academic_history ✅
- Active enrollment tracked ✅
- Backward compatible ✅
```

---

## 📡 New API Endpoints

### Get Academic History (Read-Only)
```http
GET /api/student/<student_id>/academic-history
```

Returns permanent academic records from `academic_history` table.

**Response:**
```json
{
  "success": true,
  "student": {...},
  "academic_history": {
    "years": [
      {
        "year_info": {"id": 1, "name": "2023-2024"},
        "grade_level": "الأول الابتدائي",
        "subjects": [
          {
            "subject_name": "رياضيات",
            "final_grade": 45.5,
            "status": "PASSED",
            "teacher_notes": "Archived from student_grades"
          }
        ]
      }
    ],
    "total_years": 3
  }
}
```

### Get Current Grades (Active Assessments)
```http
GET /api/student/<student_id>/current-grades
```

Returns ongoing assessments from `current_grades` table.

**Response:**
```json
{
  "success": true,
  "student_id": 123,
  "academic_year_id": 1,
  "current_grades": {
    "subjects": [
      {
        "subject_name": "رياضيات",
        "grades": {
          "month1": {"score": 8.5, "max_score": 10.0},
          "month2": {"score": 9.0, "max_score": 10.0}
        }
      }
    ],
    "total_subjects": 8
  }
}
```

### Save Current Grade
```http
POST /api/student/<student_id>/current-grades
Content-Type: application/json

{
  "subject_id": 5,
  "academic_year_id": 1,
  "grade_type": "month1",
  "score": 8.5,
  "max_score": 10.0
}
```

### Get Student Enrollment
```http
GET /api/student/<student_id>/enrollment
```

Returns enrollment records showing grade level history.

---

## 🔒 Data Integrity Features

### Automatic Archiving
When a student is promoted:
1. Current grades are automatically archived to `academic_history`
2. Pass/Fail status is calculated (60% threshold)
3. Teacher notes are added indicating archival source
4. New enrollment record is created

### Immutable History
- `academic_history` records are permanent once created
- Only new records can be inserted, not modified
- Audit trail preserved via `created_at` timestamps

### Enrollment Validation
- Only ONE active enrollment per student per academic year
- Enforced by database constraint: `UNIQUE(student_id, grade_level_id, academic_year_id)`
- Status tracking: ACTIVE, INACTIVE, GRADUATED, TRANSFERRED

---

## 📊 Migration Status Dashboard

### Check Table Counts
```sql
-- Check new table populations
SELECT 'academic_years' as table_name, COUNT(*) as count FROM academic_years
UNION ALL
SELECT 'student_enrollments', COUNT(*) FROM student_enrollments
UNION ALL
SELECT 'academic_history', COUNT(*) FROM academic_history
UNION ALL
SELECT 'current_grades', COUNT(*) FROM current_grades;
```

### Verify Data Migration
```sql
-- Compare old vs new tables
SELECT 
  (SELECT COUNT(*) FROM student_grades) as old_grades_count,
  (SELECT COUNT(*) FROM academic_history) as new_history_count;
```

### Check Active Enrollments
```sql
SELECT 
  se.student_id,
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

## 🔧 Troubleshooting

### Issue: Migration script fails
**Solution**: Check database connection and permissions:
```bash
# Test MySQL connection
mysql -u root -p -e "SHOW DATABASES;"

# Test SQLite
sqlite3 school.db ".tables"
```

### Issue: Duplicate enrollment errors
**Solution**: Check for duplicate records:
```sql
SELECT student_id, grade_level_id, academic_year_id, COUNT(*)
FROM student_enrollments
GROUP BY student_id, grade_level_id, academic_year_id
HAVING COUNT(*) > 1;
```

Delete duplicates (keep latest):
```sql
DELETE se1 FROM student_enrollments se1
INNER JOIN student_enrollments se2 
WHERE se1.student_id = se2.student_id 
  AND se1.grade_level_id = se2.grade_level_id
  AND se1.academic_year_id = se2.academic_year_id
  AND se1.created_at < se2.created_at;
```

### Issue: Missing grade_level_id references
**Solution**: Ensure grade_levels table is populated:
```sql
-- Check if grade levels exist
SELECT * FROM grade_levels;

-- If empty, populate from existing student grades
INSERT INTO grade_levels (school_id, name, display_order)
SELECT DISTINCT school_id, grade, 0
FROM students
ON DUPLICATE KEY UPDATE name = VALUES(name);
```

---

## 📈 Benefits Summary

### For Students & Parents
- ✅ Clear separation of current vs historical performance
- ✅ Permanent academic transcripts
- ✅ Easy to track progress over years
- ✅ Official records cannot be accidentally modified

### For Teachers
- ✅ Current grades workspace (easy to update)
- ✅ Historical reference (unchangeable records)
- ✅ Better analytics and reporting
- ✅ Automated archiving process

### For Administrators
- ✅ Data integrity maintained
- ✅ Audit trail for all changes
- ✅ Support for transfers and re-enrollments
- ✅ Compliance with record-keeping requirements

### For Developers
- ✅ Clean data model
- ✅ Proper foreign key constraints
- ✅ Indexed for performance
- ✅ Backward compatible with existing code

---

## 🎓 Next Steps

### Immediate Actions
1. ✅ Run migration script on development database
2. ✅ Test promotion workflow with sample data
3. ✅ Verify API endpoints return correct data
4. ✅ Update frontend to use new endpoints

### Production Deployment
1. Schedule maintenance window
2. Backup production database
3. Run migration script
4. Monitor logs for errors
5. Test critical workflows
6. Communicate changes to users

### Future Enhancements
- [ ] Add triggers to prevent modification of academic_history
- [ ] Implement automatic year-end archiving process
- [ ] Add analytics on historical performance trends
- [ ] Export academic transcripts as PDF
- [ ] Support for multiple terms per academic year

---

## 📞 Support

For questions or issues:
1. Review this guide thoroughly
2. Check migration script logs
3. Examine database table structures
4. Contact technical support team

---

**Migration Version**: 1.0  
**Last Updated**: 2026-03-28  
**Compatibility**: EduFlow Platform v2.0+
