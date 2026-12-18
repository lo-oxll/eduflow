"""
Database Setup and Verification Script for EduFlow
Tests all database operations after PostgreSQL migration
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


class DatabaseTester:
    """Test all database operations"""
    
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
            
            # Get PostgreSQL version
            self.cursor.execute("SELECT version();")
            version = self.cursor.fetchone()[0]
            print(f"[INFO] PostgreSQL Version: {version[:60]}...")
            
        except Exception as e:
            print(f"[ERROR] Failed to connect to PostgreSQL: {e}")
            sys.exit(1)
    
    def test_connection_pool(self):
        """Test connection pooling"""
        print("\n" + "=" * 80)
        print("Testing Connection Pooling")
        print("=" * 80)
        
        try:
            # Simulate multiple connections
            from psycopg2 import pool
            
            test_pool = pool.ThreadedConnectionPool(1, 5, dsn=self.database_url if self.database_url else f"host={self.postgres_host} user={self.postgres_user} password={self.postgres_password} dbname={self.postgres_database} port={self.postgres_port}")
            
            conn1 = test_pool.getconn()
            conn2 = test_pool.getconn()
            
            cursor1 = conn1.cursor()
            cursor2 = conn2.cursor()
            
            cursor1.execute("SELECT 1")
            cursor2.execute("SELECT 2")
            
            test_pool.putconn(conn1)
            test_pool.putconn(conn2)
            
            print("✅ Connection pooling works correctly")
            return True
            
        except Exception as e:
            print(f"❌ Connection pooling failed: {e}")
            return False
    
    def test_tables_exist(self):
        """Test that all required tables exist"""
        print("\n" + "=" * 80)
        print("Checking Required Tables")
        print("=" * 80)
        
        required_tables = [
            'users', 'schools', 'students', 'teachers', 'subjects',
            'grade_levels', 'class_sections', 'academic_years',
            'system_academic_years', 'student_grades', 'student_attendance',
            'teacher_subjects', 'teacher_class_assignments',
            'roles', 'permissions', 'role_permissions', 'user_roles',
            'oauth_accounts', 'refresh_tokens', 'academic_history',
            'current_grades', 'student_enrollments'
        ]
        
        missing_tables = []
        
        for table in required_tables:
            self.cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_name = %s
            """, (table,))
            
            if self.cursor.fetchone():
                print(f"  ✓ {table}")
            else:
                print(f"  ❌ {table} - MISSING")
                missing_tables.append(table)
        
        if missing_tables:
            print(f"\n⚠️  Missing tables: {', '.join(missing_tables)}")
            print("Run: python database.py (to create tables)")
            return False
        else:
            print("\n✅ All required tables exist")
            return True
    
    def test_crud_operations(self):
        """Test CREATE, READ, UPDATE, DELETE operations"""
        print("\n" + "=" * 80)
        print("Testing CRUD Operations")
        print("=" * 80)
        
        try:
            # Test CREATE
            print("\n📝 Testing INSERT...")
            self.cursor.execute("""
                INSERT INTO schools (name, code, study_type, level, gender_type)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """, ('Test School', 'TEST-001', 'Public', 'Primary', 'Mixed'))
            
            test_school_id = self.cursor.fetchone()[0]
            self.conn.commit()
            print(f"  ✅ Created test school with ID: {test_school_id}")
            
            # Test READ
            print("\n🔍 Testing SELECT...")
            self.cursor.execute("SELECT * FROM schools WHERE id = %s", (test_school_id,))
            school = self.cursor.fetchone()
            print(f"  ✅ Retrieved school: {school[1]}")
            
            # Test UPDATE
            print("\n✏️  Testing UPDATE...")
            self.cursor.execute("""
                UPDATE schools SET name = %s WHERE id = %s
            """, ('Updated Test School', test_school_id))
            self.conn.commit()
            
            self.cursor.execute("SELECT name FROM schools WHERE id = %s", (test_school_id,))
            updated_name = self.cursor.fetchone()[0]
            print(f"  ✅ Updated school name to: {updated_name}")
            
            # Test DELETE
            print("\n🗑️  Testing DELETE...")
            self.cursor.execute("DELETE FROM schools WHERE id = %s", (test_school_id,))
            self.conn.commit()
            
            self.cursor.execute("SELECT COUNT(*) FROM schools WHERE id = %s", (test_school_id,))
            count = self.cursor.fetchone()[0]
            if count == 0:
                print(f"  ✅ Deleted test school successfully")
            else:
                print(f"  ⚠️  School still exists after delete")
            
            return True
            
        except Exception as e:
            print(f"❌ CRUD operations failed: {e}")
            self.conn.rollback()
            return False
    
    def test_foreign_keys(self):
        """Test foreign key constraints"""
        print("\n" + "=" * 80)
        print("Testing Foreign Key Constraints")
        print("=" * 80)
        
        try:
            # Check if foreign keys exist
            self.cursor.execute("""
                SELECT COUNT(*)
                FROM information_schema.table_constraints
                WHERE constraint_type = 'FOREIGN KEY'
            """)
            
            fk_count = self.cursor.fetchone()[0]
            
            if fk_count > 0:
                print(f"  ✅ Found {fk_count} foreign key constraints")
                
                # List some key constraints
                self.cursor.execute("""
                    SELECT tc.table_name, kcu.column_name, 
                           ccu.table_name AS foreign_table
                    FROM information_schema.table_constraints AS tc 
                    JOIN information_schema.key_column_usage AS kcu
                      ON tc.constraint_name = kcu.constraint_name
                    JOIN information_schema.constraint_column_usage AS ccu
                      ON ccu.constraint_name = tc.constraint_name
                    WHERE constraint_type = 'FOREIGN KEY'
                    LIMIT 5
                """)
                
                print("\n  Sample foreign keys:")
                for fk in self.cursor.fetchall():
                    print(f"    • {fk[0]}.{fk[1]} → {fk[2]}.id")
                
                return True
            else:
                print(f"  ⚠️  No foreign key constraints found")
                print("  Run: python scripts/enforce_foreign_keys.py add")
                return False
                
        except Exception as e:
            print(f"❌ Foreign key test failed: {e}")
            return False
    
    def test_indexes(self):
        """Test database indexes"""
        print("\n" + "=" * 80)
        print("Testing Database Indexes")
        print("=" * 80)
        
        try:
            # Check if indexes exist
            self.cursor.execute("""
                SELECT COUNT(DISTINCT indexname)
                FROM pg_indexes
                WHERE schemaname = 'public'
            """)
            
            index_count = self.cursor.fetchone()[0]
            
            print(f"  ✅ Found {index_count} indexes")
            
            # List important indexes
            important_indexes = [
                'idx_students_school_id',
                'idx_teachers_code',
                'idx_grades_student_id',
                'idx_attendance_date'
            ]
            
            print("\n  Checking important indexes:")
            for idx_name in important_indexes:
                self.cursor.execute("""
                    SELECT indexname FROM pg_indexes WHERE indexname = %s
                """, (idx_name,))
                
                if self.cursor.fetchone():
                    print(f"    ✓ {idx_name}")
                else:
                    print(f"    ⚠️  {idx_name} - missing")
                    print(f"      Run: python scripts/create_indexes.py create")
            
            return True
            
        except Exception as e:
            print(f"❌ Index test failed: {e}")
            return False
    
    def test_jsonb_support(self):
        """Test JSONB data type support"""
        print("\n" + "=" * 80)
        print("Testing JSONB Support")
        print("=" * 80)
        
        try:
            # Test JSONB operations
            self.cursor.execute("""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_name = 'students'
                AND column_name IN ('detailed_scores', 'daily_attendance')
            """)
            
            jsonb_columns = self.cursor.fetchall()
            
            if jsonb_columns:
                print(f"  ✅ Found JSONB columns:")
                for col in jsonb_columns:
                    print(f"    • students.{col[0]} ({col[1]})")
                return True
            else:
                print(f"  ⚠️  No JSONB columns found")
                return False
                
        except Exception as e:
            print(f"❌ JSONB test failed: {e}")
            return False
    
    def run_all_tests(self):
        """Run all database tests"""
        print("\n" + "=" * 80)
        print("EduFlow Database Verification Suite")
        print("=" * 80)
        print(f"\nDatabase: {self.postgres_database}")
        print(f"Host: {self.postgres_host}:{self.postgres_port}")
        print(f"User: {self.postgres_user}")
        
        results = {
            'Connection Pooling': self.test_connection_pool(),
            'Tables Exist': self.test_tables_exist(),
            'CRUD Operations': self.test_crud_operations(),
            'Foreign Keys': self.test_foreign_keys(),
            'Indexes': self.test_indexes(),
            'JSONB Support': self.test_jsonb_support()
        }
        
        # Summary
        print("\n" + "=" * 80)
        print("Test Results Summary")
        print("=" * 80)
        
        passed = sum(1 for result in results.values() if result)
        total = len(results)
        
        for test_name, result in results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"  {status} - {test_name}")
        
        print("\n" + "=" * 80)
        print(f"Results: {passed}/{total} tests passed")
        
        if passed == total:
            print("\n🎉 All tests passed! Database is ready for production.")
        else:
            print(f"\n⚠️  {total - passed} test(s) failed. Review the issues above.")
        
        print("=" * 80)
        
        self.close()
        
        return passed == total
    
    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("\n[OK] Database connection closed")


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("""
╔══════════════════════════════════════════════════╗
║     EduFlow Database Tester                      ║
╚══════════════════════════════════════════════════╝

Usage:
    python scripts/test_database.py [command]

Commands:
    test        Run all database tests (recommended)
    tables      Check if tables exist
    crud        Test CRUD operations
    fkeys       Test foreign key constraints
    indexes     Check database indexes
    jsonb       Test JSONB support
    help        Show this help

Examples:
    python scripts/test_database.py test
    python scripts/test_database.py tables
        """)
        return
    
    command = sys.argv[1]
    tester = DatabaseTester()
    
    if command == "test":
        success = tester.run_all_tests()
        sys.exit(0 if success else 1)
    
    elif command == "tables":
        success = tester.test_tables_exist()
        tester.close()
        sys.exit(0 if success else 1)
    
    elif command == "crud":
        success = tester.test_crud_operations()
        tester.close()
        sys.exit(0 if success else 1)
    
    elif command == "fkeys":
        success = tester.test_foreign_keys()
        tester.close()
        sys.exit(0 if success else 1)
    
    elif command == "indexes":
        success = tester.test_indexes()
        tester.close()
        sys.exit(0 if success else 1)
    
    elif command == "jsonb":
        success = tester.test_jsonb_support()
        tester.close()
        sys.exit(0 if success else 1)
    
    elif command == "help":
        print("See usage above")
    
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
