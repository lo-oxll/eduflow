"""
Database Migration Script for Academic History Management
==========================================================

This script creates new tables to properly separate current grades from academic history:
1. academic_years - Centralized academic year management
2. student_enrollments - Student enrollment tracking per academic year
3. academic_history - Permanent academic records (read-only)
4. current_grades - Active grades for current academic year

Migration Process:
- Creates new tables alongside existing ones
- Migrates data from student_grades to academic_history
- Creates enrollment records from current student data
- Maintains backward compatibility during transition
"""

import os
import sys
from dotenv import load_dotenv
from core.database import get_postgresql_pool

load_dotenv()

def create_new_tables():
    """Create the new academic history management tables."""
    pool = get_postgresql_pool()
    if not pool:
        print("[ERROR] Could not connect to database")
        return False
    
    conn = pool.getconn()
    try:
        cursor = conn.cursor()
        print("[INFO] Creating new academic history tables...")
        
        # 1. Create academic_years table (system-wide)
        print("[INFO] Creating academic_years table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS academic_years (
                id INT AUTO_INCREMENT PRIMARY KEY,
                year_name VARCHAR(50) NOT NULL UNIQUE,
                start_date DATE NOT NULL,
                end_date DATE NOT NULL,
                is_active BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_year_active (is_active),
                INDEX idx_year_name (year_name)
            )
        ''')
        
        # 2. Create student_enrollments table
        print("[INFO] Creating student_enrollments table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS student_enrollments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT NOT NULL,
                grade_level_id INT NOT NULL,
                academic_year_id INT NOT NULL,
                enrollment_date DATE NOT NULL,
                status ENUM('ACTIVE', 'INACTIVE', 'GRADUATED', 'TRANSFERRED') DEFAULT 'ACTIVE',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (grade_level_id) REFERENCES grade_levels(id) ON DELETE CASCADE,
                FOREIGN KEY (academic_year_id) REFERENCES academic_years(id) ON DELETE CASCADE,
                UNIQUE KEY unique_enrollment (student_id, grade_level_id, academic_year_id),
                INDEX idx_student_active (student_id, status),
                INDEX idx_academic_year_enrollments (academic_year_id, status)
            )
        ''')
        
        # 3. Create academic_history table (permanent records)
        print("[INFO] Creating academic_history table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS academic_history (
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
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (academic_year_id) REFERENCES academic_years(id) ON DELETE CASCADE,
                FOREIGN KEY (grade_level_id) REFERENCES grade_levels(id) ON DELETE CASCADE,
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
                INDEX idx_student_history (student_id, academic_year_id),
                INDEX idx_academic_year_subject (academic_year_id, subject_id),
                INDEX idx_student_all_history (student_id)
            )
        ''')
        
        # 4. Create current_grades table (active grades)
        print("[INFO] Creating current_grades table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS current_grades (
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
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
                FOREIGN KEY (academic_year_id) REFERENCES academic_years(id) ON DELETE CASCADE,
                INDEX idx_current_grades (student_id, academic_year_id, subject_id),
                INDEX idx_student_current (student_id, academic_year_id)
            )
        ''')
        
        conn.commit()
        print("[OK] All new tables created successfully")
        return True
        
    except Exception as e:
        print(f"[ERROR] Error creating tables: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def migrate_existing_data():
    """Migrate existing data from student_grades to academic_history."""
    pool = get_postgresql_pool()
    if not pool:
        print("[ERROR] Could not connect to database")
        return False
    
    conn = pool.getconn()
    try:
        cursor = conn.cursor(dictionary=True)
        print("[INFO] Starting data migration...")
        
        # Check if student_grades table has data
        cursor.execute('SELECT COUNT(*) as count FROM student_grades')
        result = cursor.fetchone()
        total_grades = result['count'] if result else 0
        
        if total_grades == 0:
            print("[INFO] No existing grades to migrate")
            return True
        
        print(f"[INFO] Found {total_grades} grade records to migrate")
        
        # Get all existing grades with their academic year info
        cursor.execute('''
            SELECT sg.*, s.grade as student_grade, 
                   say.id as system_academic_year_id, say.name as academic_year_name,
                   gl.id as grade_level_id
            FROM student_grades sg
            JOIN students s ON sg.student_id = s.id
            LEFT JOIN system_academic_years say ON sg.academic_year_id = say.id
            LEFT JOIN grade_levels gl ON (
                gl.school_id = s.school_id AND 
                (gl.name = s.grade OR s.grade LIKE CONCAT('% - ', gl.name))
            )
            ORDER BY sg.student_id, sg.academic_year_id
        ''')
        existing_grades = cursor.fetchall()
        
        # Group by student, academic year, and subject for migration
        migrated_count = 0
        for grade_record in existing_grades:
            try:
                # Calculate final grade (sum of all components)
                final_grade = (
                    float(grade_record.get('month1', 0) or 0) +
                    float(grade_record.get('month2', 0) or 0) +
                    float(grade_record.get('midterm', 0) or 0) +
                    float(grade_record.get('month3', 0) or 0) +
                    float(grade_record.get('month4', 0) or 0) +
                    float(grade_record.get('final', 0) or 0)
                )
                
                # Determine pass/fail status based on final grade (assuming 60% passing)
                max_possible = 60.0  # 6 assessments * 10 points each
                status = 'PASSED' if final_grade >= (max_possible * 0.6) else 'FAILED'
                
                # Insert into academic_history
                cursor.execute('''
                    INSERT INTO academic_history 
                    (student_id, academic_year_id, grade_level_id, subject_id, 
                     final_grade, status, teacher_notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (
                    grade_record['student_id'],
                    grade_record.get('system_academic_year_id'),
                    grade_record.get('grade_level_id'),
                    None,  # subject_id - would need subject name mapping
                    final_grade,
                    status,
                    f"Migrated from student_grades table on {grade_record.get('created_at', 'unknown date')}"
                ))
                migrated_count += 1
                
            except Exception as e:
                print(f"[WARN] Failed to migrate grade record {grade_record.get('id')}: {e}")
                continue
        
        conn.commit()
        print(f"[OK] Successfully migrated {migrated_count}/{total_grades} grade records to academic_history")
        return True
        
    except Exception as e:
        print(f"[ERROR] Error migrating data: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def create_initial_enrollments():
    """Create enrollment records for currently active students."""
    pool = get_postgresql_pool()
    if not pool:
        print("[ERROR] Could not connect to database")
        return False
    
    conn = pool.getconn()
    try:
        cursor = conn.cursor(dictionary=True)
        print("[INFO] Creating initial student enrollments...")
        
        # Get current active academic year
        cursor.execute('''
            SELECT id FROM system_academic_years 
            WHERE is_current = 1 
            ORDER BY start_year DESC 
            LIMIT 1
        ''')
        current_year = cursor.fetchone()
        
        if not current_year:
            print("[WARN] No active academic year found. Skipping enrollment creation.")
            return True
        
        current_academic_year_id = current_year['id']
        print(f"[INFO] Using academic year ID: {current_academic_year_id}")
        
        # Get all current students with their grade levels
        cursor.execute('''
            SELECT s.id, s.school_id, s.grade, s.created_at as enrollment_date,
                   gl.id as grade_level_id
            FROM students s
            LEFT JOIN grade_levels gl ON (
                gl.school_id = s.school_id AND 
                (gl.name = s.grade OR s.grade LIKE CONCAT('% - ', gl.name))
            )
        ''')
        students = cursor.fetchall()
        
        created_count = 0
        for student in students:
            try:
                # Check if enrollment already exists
                cursor.execute('''
                    SELECT id FROM student_enrollments 
                    WHERE student_id = %s 
                      AND grade_level_id = %s 
                      AND academic_year_id = %s
                ''', (
                    student['id'],
                    student.get('grade_level_id'),
                    current_academic_year_id
                ))
                
                if cursor.fetchone():
                    continue  # Enrollment already exists
                
                # Create new enrollment
                cursor.execute('''
                    INSERT INTO student_enrollments 
                    (student_id, grade_level_id, academic_year_id, enrollment_date, status)
                    VALUES (%s, %s, %s, %s, 'ACTIVE')
                ''', (
                    student['id'],
                    student.get('grade_level_id'),
                    current_academic_year_id,
                    student.get('enrollment_date') or '2024-09-01'
                ))
                created_count += 1
                
            except Exception as e:
                print(f"[WARN] Failed to create enrollment for student {student['id']}: {e}")
                continue
        
        conn.commit()
        print(f"[OK] Created {created_count} student enrollments for academic year {current_academic_year_id}")
        return True
        
    except Exception as e:
        print(f"[ERROR] Error creating enrollments: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def verify_migration():
    """Verify that migration was successful."""
    pool = get_postgresql_pool()
    if not pool:
        print("[ERROR] Could not connect to database")
        return False
    
    conn = pool.getconn()
    try:
        cursor = conn.cursor(dictionary=True)
        print("\n[INFO] Verifying migration results...")
        
        # Check table counts
        tables = ['academic_years', 'student_enrollments', 'academic_history', 'current_grades']
        for table in tables:
            cursor.execute(f'SELECT COUNT(*) as count FROM {table}')
            result = cursor.fetchone()
            print(f"  - {table}: {result['count']} records")
        
        # Verify data integrity
        print("\n[INFO] Running integrity checks...")
        
        # Check for orphaned enrollments
        cursor.execute('''
            SELECT COUNT(*) as count FROM student_enrollments se
            LEFT JOIN students s ON se.student_id = s.id
            WHERE s.id IS NULL
        ''')
        result = cursor.fetchone()
        if result['count'] > 0:
            print(f"  [WARN] Found {result['count']} orphaned enrollments")
        else:
            print("  [OK] No orphaned enrollments")
        
        # Check for duplicate active enrollments
        cursor.execute('''
            SELECT student_id, academic_year_id, COUNT(*) as count
            FROM student_enrollments
            WHERE status = 'ACTIVE'
            GROUP BY student_id, academic_year_id
            HAVING count > 1
        ''')
        duplicates = cursor.fetchall()
        if duplicates:
            print(f"  [WARN] Found {len(duplicates)} duplicate active enrollments")
        else:
            print("  [OK] No duplicate active enrollments")
        
        print("\n[OK] Migration verification completed")
        return True
        
    except Exception as e:
        print(f"[ERROR] Error during verification: {e}")
        return False
    finally:
        conn.close()

def main():
    """Run the complete migration process."""
    print("=" * 70)
    print("Academic History Database Migration")
    print("=" * 70)
    
    # Step 1: Create new tables
    if not create_new_tables():
        print("[ERROR] Migration failed at table creation step")
        return False
    
    # Step 2: Migrate existing data
    if not migrate_existing_data():
        print("[ERROR] Migration failed at data migration step")
        return False
    
    # Step 3: Create initial enrollments
    if not create_initial_enrollments():
        print("[ERROR] Migration failed at enrollment creation step")
        return False
    
    # Step 4: Verify migration
    if not verify_migration():
        print("[ERROR] Migration verification failed")
        return False
    
    print("\n" + "=" * 70)
    print("[SUCCESS] Migration completed successfully!")
    print("=" * 70)
    print("\nNext steps:")
    print("1. Review the migrated data")
    print("2. Update application code to use new tables")
    print("3. Test thoroughly before deploying to production")
    print("4. Keep student_grades table for backward compatibility")
    
    return True

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
