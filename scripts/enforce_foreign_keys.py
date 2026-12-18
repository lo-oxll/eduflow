"""
Foreign Key Constraint Enforcement Script for EduFlow
Ensures all foreign key constraints are properly enforced in PostgreSQL
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    import psycopg2
except ImportError:
    print("ERROR: psycopg2 not installed. Run: pip install psycopg2-binary")
    sys.exit(1)


class ForeignKeyEnforcer:
    """Manage and enforce foreign key constraints in PostgreSQL"""
    
    def __init__(self):
        """Initialize PostgreSQL connection"""
        self.database_url = os.getenv('DATABASE_URL', '')
        self.postgres_host = os.getenv('POSTGRES_HOST', 'localhost')
        self.postgres_user = os.getenv('POSTGRES_USER', 'postgres')
        self.postgres_password = os.getenv('POSTGRES_PASSWORD', '')
        self.postgres_database = os.getenv('POSTGRES_DATABASE', 'school_db')
        self.postgres_port = os.getenv('POSTGRES_PORT', '5432')
        
        self.conn = None
        self.cursor = None
        self.connect()
    
    def connect(self):
        """Connect to PostgreSQL database"""
        try:
            if self.database_url:
                self.conn = psycopg2.connect(self.database_url)
            else:
                self.conn = psycopg2.connect(
                    host=self.postgres_host,
                    user=self.postgres_user,
                    password=self.postgres_password,
                    database=self.postgres_database,
                    port=self.postgres_port
                )
            
            self.cursor = self.conn.cursor()
            print(f"[OK] Connected to PostgreSQL: {self.postgres_database}")
            
        except Exception as e:
            print(f"[ERROR] Failed to connect to PostgreSQL: {e}")
            sys.exit(1)
    
    def check_foreign_keys(self):
        """Check existing foreign key constraints"""
        print("\n" + "=" * 80)
        print("Checking Foreign Key Constraints")
        print("=" * 80)
        
        self.cursor.execute("""
            SELECT
                tc.table_name, 
                kcu.column_name, 
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name,
                rc.update_rule,
                rc.delete_rule
            FROM 
                information_schema.table_constraints AS tc 
                JOIN information_schema.key_column_usage AS kcu
                  ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                  ON ccu.constraint_name = tc.constraint_name
                JOIN information_schema.referential_constraints AS rc
                  ON tc.constraint_name = rc.constraint_name
            WHERE constraint_type = 'FOREIGN KEY'
            ORDER BY tc.table_name
        """)
        
        foreign_keys = self.cursor.fetchall()
        
        if not foreign_keys:
            print("⚠️  No foreign key constraints found!")
            return []
        
        print(f"\n✅ Found {len(foreign_keys)} foreign key constraints:\n")
        
        current_table = None
        for fk in foreign_keys:
            table, column, fk_table, fk_column, update_rule, delete_rule = fk
            
            if table != current_table:
                current_table = table
                print(f"\n📁 Table: {table}")
                print("-" * 80)
            
            print(f"  • {column} → {fk_table}.{fk_column}")
            print(f"    ON UPDATE: {update_rule} | ON DELETE: {delete_rule}")
        
        print("\n" + "=" * 80)
        return foreign_keys
    
    def add_missing_foreign_keys(self):
        """Add missing foreign key constraints"""
        print("\n" + "=" * 80)
        print("Adding Missing Foreign Key Constraints")
        print("=" * 80)
        
        # Define expected foreign keys
        expected_fks = [
            # students table
            ("students", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            
            # teachers table
            ("teachers", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            
            # subjects table
            ("subjects", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            
            # grade_levels table
            ("grade_levels", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            
            # class_sections table
            ("class_sections", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            ("class_sections", "grade_level_id", "grade_levels", "id", "SET NULL", "CASCADE"),
            
            # teacher_subjects table
            ("teacher_subjects", "teacher_id", "teachers", "id", "CASCADE", "CASCADE"),
            ("teacher_subjects", "subject_id", "subjects", "id", "CASCADE", "CASCADE"),
            
            # teacher_class_assignments table
            ("teacher_class_assignments", "teacher_id", "teachers", "id", "CASCADE", "CASCADE"),
            ("teacher_class_assignments", "subject_id", "subjects", "id", "CASCADE", "CASCADE"),
            ("teacher_class_assignments", "academic_year_id", "system_academic_years", "id", "SET NULL", "CASCADE"),
            
            # academic_years (legacy) table
            ("academic_years", "school_id", "schools", "id", "CASCADE", "CASCADE"),
            
            # student_grades table
            ("student_grades", "student_id", "students", "id", "CASCADE", "CASCADE"),
            ("student_grades", "academic_year_id", "system_academic_years", "id", "CASCADE", "CASCADE"),
            
            # student_attendance table
            ("student_attendance", "student_id", "students", "id", "CASCADE", "CASCADE"),
            ("student_attendance", "academic_year_id", "system_academic_years", "id", "CASCADE", "CASCADE"),
            
            # user_roles table
            ("user_roles", "user_id", "users", "id", "CASCADE", "CASCADE"),
            ("user_roles", "role_id", "roles", "id", "CASCADE", "CASCADE"),
            ("user_roles", "school_id", "schools", "id", "SET NULL", "CASCADE"),
            ("user_roles", "granted_by", "users", "id", "RESTRICT", "CASCADE"),
            
            # role_permissions table
            ("role_permissions", "role_id", "roles", "id", "CASCADE", "CASCADE"),
            ("role_permissions", "permission_id", "permissions", "id", "CASCADE", "CASCADE"),
            
            # oauth_accounts table
            ("oauth_accounts", "user_id", "users", "id", "CASCADE", "CASCADE"),
            
            # refresh_tokens table
            ("refresh_tokens", "user_id", "users", "id", "CASCADE", "CASCADE"),
            
            # student_enrollments table
            ("student_enrollments", "student_id", "students", "id", "CASCADE", "CASCADE"),
            ("student_enrollments", "grade_level_id", "grade_levels", "id", "CASCADE", "CASCADE"),
            ("student_enrollments", "academic_year_id", "academic_years", "id", "CASCADE", "CASCADE"),
            
            # academic_history table
            ("academic_history", "student_id", "students", "id", "CASCADE", "CASCADE"),
            ("academic_history", "academic_year_id", "academic_years", "id", "CASCADE", "CASCADE"),
            ("academic_history", "grade_level_id", "grade_levels", "id", "CASCADE", "CASCADE"),
            ("academic_history", "subject_id", "subjects", "id", "CASCADE", "CASCADE"),
            
            # current_grades table
            ("current_grades", "student_id", "students", "id", "CASCADE", "CASCADE"),
            ("current_grades", "subject_id", "subjects", "id", "CASCADE", "CASCADE"),
            ("current_grades", "academic_year_id", "academic_years", "id", "CASCADE", "CASCADE"),
        ]
        
        # Get existing foreign keys
        existing_fks = set()
        self.cursor.execute("""
            SELECT 
                tc.table_name, 
                kcu.column_name, 
                ccu.table_name AS foreign_table_name
            FROM 
                information_schema.table_constraints AS tc 
                JOIN information_schema.key_column_usage AS kcu
                  ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                  ON ccu.constraint_name = tc.constraint_name
            WHERE constraint_type = 'FOREIGN KEY'
        """)
        
        for fk in self.cursor.fetchall():
            existing_fks.add((fk[0], fk[1], fk[2]))
        
        # Add missing foreign keys
        added_count = 0
        for table, column, ref_table, ref_column, update_rule, delete_rule in expected_fks:
            fk_key = (table, column, ref_table)
            
            if fk_key in existing_fks:
                print(f"  ✓ {table}.{column} → {ref_table}.{ref_column} (already exists)")
                continue
            
            # Check if column exists
            self.cursor.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = %s AND column_name = %s
            """, (table, column))
            
            if not self.cursor.fetchone():
                print(f"  ⚠️  Column {table}.{column} does not exist - skipping")
                continue
            
            # Create constraint name
            constraint_name = f"fk_{table}_{column}"
            
            try:
                # Check if constraint already exists with different name
                self.cursor.execute("""
                    SELECT conname 
                    FROM pg_constraint 
                    WHERE conrelid = %s::regclass
                """, (table,))
                
                existing_constraints = [row[0] for row in self.cursor.fetchall()]
                if constraint_name in existing_constraints:
                    print(f"  ✓ {constraint_name} (already exists)")
                    continue
                
                # Add foreign key
                sql = f"""
                    ALTER TABLE {table}
                    ADD CONSTRAINT {constraint_name}
                    FOREIGN KEY ({column})
                    REFERENCES {ref_table}({ref_column})
                    ON UPDATE {update_rule}
                    ON DELETE {delete_rule}
                """
                
                self.cursor.execute(sql)
                self.conn.commit()
                
                print(f"  ✅ Added: {table}.{column} → {ref_table}.{ref_column}")
                print(f"     (ON UPDATE {update_rule} | ON DELETE {delete_rule})")
                added_count += 1
                
            except Exception as e:
                print(f"  ⚠️  Failed to add FK for {table}.{column}: {str(e)}")
                self.conn.rollback()
        
        print("\n" + "=" * 80)
        print(f"✅ Added {added_count} new foreign key constraint(s)")
        print("=" * 80)
        
        return added_count
    
    def validate_data_integrity(self):
        """Validate that existing data doesn't violate foreign key constraints"""
        print("\n" + "=" * 80)
        print("Validating Data Integrity")
        print("=" * 80)
        
        validation_queries = [
            # Check students reference valid schools
            ("SELECT COUNT(*) FROM students s WHERE NOT EXISTS (SELECT 1 FROM schools sch WHERE sch.id = s.school_id)", 
             "Students with invalid school references"),
            
            # Check teachers reference valid schools
            ("SELECT COUNT(*) FROM teachers t WHERE NOT EXISTS (SELECT 1 FROM schools sch WHERE sch.id = t.school_id)",
             "Teachers with invalid school references"),
            
            # Check subjects reference valid schools
            ("SELECT COUNT(*) FROM subjects sub WHERE NOT EXISTS (SELECT 1 FROM schools sch WHERE sch.id = sub.school_id)",
             "Subjects with invalid school references"),
            
            # Check teacher_subjects reference valid teachers and subjects
            ("SELECT COUNT(*) FROM teacher_subjects ts WHERE NOT EXISTS (SELECT 1 FROM teachers t WHERE t.id = ts.teacher_id)",
             "Teacher-subjects with invalid teacher references"),
            
            ("SELECT COUNT(*) FROM teacher_subjects ts WHERE NOT EXISTS (SELECT 1 FROM subjects s WHERE s.id = ts.subject_id)",
             "Teacher-subjects with invalid subject references"),
        ]
        
        issues_found = 0
        
        for query, description in validation_queries:
            try:
                self.cursor.execute(query)
                count = self.cursor.fetchone()[0]
                
                if count > 0:
                    print(f"  ❌ {description}: {count} orphaned record(s)")
                    issues_found += count
                else:
                    print(f"  ✓ {description}: OK")
                    
            except Exception as e:
                print(f"  ⚠️  Error checking {description}: {e}")
        
        print("\n" + "=" * 80)
        if issues_found == 0:
            print("✅ All data integrity checks passed!")
        else:
            print(f"⚠️  Found {issues_found} data integrity issue(s)")
        print("=" * 80)
        
        return issues_found == 0
    
    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("\n[OK] Database connection closed")
    
    def run_all_checks(self):
        """Run all foreign key enforcement checks"""
        print("\n" + "=" * 80)
        print("EduFlow Foreign Key Constraint Enforcement")
        print("=" * 80)
        
        # Check existing foreign keys
        self.check_foreign_keys()
        
        # Add missing foreign keys
        self.add_missing_foreign_keys()
        
        # Validate data integrity
        self.validate_data_integrity()
        
        self.close()
        
        print("\n✅ Foreign key enforcement completed!")


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("""
╔══════════════════════════════════════════════════╗
║     EduFlow Foreign Key Enforcer                 ║
╚══════════════════════════════════════════════════╝

Usage:
    python scripts/enforce_foreign_keys.py [command]

Commands:
    check       Check existing foreign keys
    add         Add missing foreign keys
    validate    Validate data integrity
    all         Run all checks (recommended)
    help        Show this help

Examples:
    python scripts/enforce_foreign_keys.py check
    python scripts/enforce_foreign_keys.py all
        """)
        return
    
    command = sys.argv[1]
    enforcer = ForeignKeyEnforcer()
    
    if command == "check":
        enforcer.check_foreign_keys()
        enforcer.close()
    
    elif command == "add":
        enforcer.add_missing_foreign_keys()
        enforcer.close()
    
    elif command == "validate":
        enforcer.validate_data_integrity()
        enforcer.close()
    
    elif command == "all":
        enforcer.run_all_checks()
    
    elif command == "help":
        print("See usage above")
    
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
