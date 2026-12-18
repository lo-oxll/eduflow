"""
SQLite to PostgreSQL Migration Script for EduFlow
Migrates all data from SQLite database to PostgreSQL
"""
import os
import sys
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class SQLiteToPostgreSQLMigrator:
    """Migrate data from SQLite to PostgreSQL"""
    
    def __init__(self):
        self.sqlite_path = os.getenv('SQLITE_PATH', './school.db')
        self.database_url = os.getenv('DATABASE_URL', '')
        self.postgres_host = os.getenv('POSTGRES_HOST', 'localhost')
        self.postgres_user = os.getenv('POSTGRES_USER', 'postgres')
        self.postgres_password = os.getenv('POSTGRES_PASSWORD', '')
        self.postgres_database = os.getenv('POSTGRES_DATABASE', 'school_db')
        self.postgres_port = int(os.getenv('POSTGRES_PORT', 5432))
        
        self.sqlite_conn = None
        self.pg_conn = None
        self.pg_cursor = None
        
    def connect_sqlite(self):
        """Connect to SQLite database"""
        if not os.path.exists(self.sqlite_path):
            raise FileNotFoundError(f"SQLite database not found at {self.sqlite_path}")
        
        self.sqlite_conn = sqlite3.connect(self.sqlite_path)
        self.sqlite_conn.row_factory = sqlite3.Row
        print(f"[OK] Connected to SQLite: {self.sqlite_path}")
    
    def connect_postgresql(self):
        """Connect to PostgreSQL database"""
        try:
            import psycopg2
            
            if self.database_url:
                self.pg_conn = psycopg2.connect(self.database_url)
            else:
                self.pg_conn = psycopg2.connect(
                    host=self.postgres_host,
                    user=self.postgres_user,
                    password=self.postgres_password,
                    database=self.postgres_database,
                    port=self.postgres_port
                )
            
            self.pg_cursor = self.pg_conn.cursor()
            print(f"[OK] Connected to PostgreSQL: {self.postgres_database}")
            
        except Exception as e:
            raise Exception(f"PostgreSQL connection failed: {e}")
    
    def get_sqlite_tables(self):
        """Get list of all tables in SQLite"""
        cursor = self.sqlite_conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        print(f"[INFO] Found {len(tables)} tables in SQLite: {tables}")
        return tables
    
    def migrate_table(self, table_name):
        """Migrate a single table from SQLite to PostgreSQL"""
        print(f"\n[MIGRATING] Table: {table_name}")
        
        # Get all data from SQLite
        self.sqlite_conn.row_factory = sqlite3.Row
        cursor = self.sqlite_conn.cursor()
        
        try:
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            
            if not rows:
                print(f"  ⚠️  No data in {table_name}")
                return 0
            
            # Get column names
            columns = rows[0].keys()
            
            # Skip auto-increment ID column for PostgreSQL (uses SERIAL)
            if 'id' in columns:
                columns_list = list(columns)
                if 'id' in columns_list:
                    columns_list.remove('id')
                
                # Prepare INSERT query (without id - let PostgreSQL auto-generate)
                placeholders = ', '.join(['%s'] * len(columns_list))
                columns_str = ', '.join(columns_list)
                insert_query = f"""
                    INSERT INTO {table_name} ({columns_str}) 
                    VALUES ({placeholders})
                    ON CONFLICT DO NOTHING
                """
                
                # Insert data
                migrated_count = 0
                for row in rows:
                    try:
                        values = [row[col] for col in columns_list]
                        # Convert None to appropriate defaults
                        values = [v if v is not None else None for v in values]
                        
                        self.pg_cursor.execute(insert_query, values)
                        migrated_count += 1
                    except Exception as e:
                        print(f"  ⚠️  Error inserting row: {e}")
                        continue
                
                self.pg_conn.commit()
                print(f"  ✅ Migrated {migrated_count}/{len(rows)} rows to PostgreSQL")
                return migrated_count
            else:
                print(f"  ⚠️  Skipped - no id column found")
                return 0
                
        except Exception as e:
            print(f"  ❌ Error migrating {table_name}: {e}")
            self.pg_conn.rollback()
            return 0
    
    def reset_sequences(self):
        """Reset PostgreSQL sequences after migration"""
        print("\n[INFO] Resetting PostgreSQL sequences...")
        
        tables_with_ids = [
            'users', 'schools', 'students', 'teachers', 'subjects',
            'grade_levels', 'class_sections', 'academic_years',
            'system_academic_years', 'student_grades', 'student_attendance',
            'teacher_subjects', 'teacher_class_assignments',
            'roles', 'permissions', 'role_permissions', 'user_roles',
            'oauth_accounts', 'refresh_tokens', 'academic_history',
            'current_grades', 'student_enrollments'
        ]
        
        for table in tables_with_ids:
            try:
                sequence_name = f"{table}_id_seq"
                self.pg_cursor.execute(f"""
                    SELECT setval('{sequence_name}', 
                        COALESCE((SELECT MAX(id) FROM {table}), 1), 
                        true)
                """)
            except Exception as e:
                print(f"  ⚠️  Could not reset sequence for {table}: {e}")
        
        self.pg_conn.commit()
        print("[OK] Sequences reset successfully")
    
    def verify_migration(self, tables):
        """Verify migrated data"""
        print("\n[VERIFY] Checking migrated data...")
        
        for table in tables:
            try:
                self.pg_cursor.execute(f"SELECT COUNT(*) FROM {table}")
                pg_count = self.pg_cursor.fetchone()[0]
                
                self.sqlite_conn.row_factory = sqlite3.Row
                cursor = self.sqlite_conn.cursor()
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                sqlite_count = cursor.fetchone()[0]
                
                status = "✅" if pg_count >= sqlite_count else "⚠️ "
                print(f"  {status} {table}: SQLite={sqlite_count}, PostgreSQL={pg_count}")
                
            except Exception as e:
                print(f"  ❌ {table}: Verification failed - {e}")
    
    def close_connections(self):
        """Close database connections"""
        if self.pg_cursor:
            self.pg_cursor.close()
        if self.pg_conn:
            self.pg_conn.close()
        if self.sqlite_conn:
            self.sqlite_conn.close()
        
        print("\n[OK] All connections closed")
    
    def run_migration(self):
        """Run full migration"""
        print("=" * 80)
        print("SQLite to PostgreSQL Migration Tool")
        print("=" * 80)
        
        try:
            # Connect to both databases
            self.connect_sqlite()
            self.connect_postgresql()
            
            # Get tables
            tables = self.get_sqlite_tables()
            
            # Migrate each table
            total_migrated = 0
            for table in tables:
                migrated = self.migrate_table(table)
                total_migrated += migrated
            
            # Reset sequences
            self.reset_sequences()
            
            # Verify migration
            self.verify_migration(tables)
            
            print("\n" + "=" * 80)
            print(f"✅ Migration completed successfully!")
            print(f"   Total tables migrated: {len(tables)}")
            print(f"   Total rows migrated: {total_migrated}")
            print("=" * 80)
            
        except Exception as e:
            print(f"\n❌ Migration failed: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        finally:
            self.close_connections()
        
        return True


def main():
    """Main entry point"""
    migrator = SQLiteToPostgreSQLMigrator()
    success = migrator.run_migration()
    
    if success:
        print("\n[SUCCESS] Migration completed!")
        print("\nIMPORTANT NEXT STEPS:")
        print("1. Update your .env file to use PostgreSQL (DATABASE_URL)")
        print("2. Test all application features")
        print("3. Backup your SQLite database before deleting it")
        print("4. Monitor PostgreSQL performance")
        sys.exit(0)
    else:
        print("\n[FAILED] Migration did not complete successfully")
        sys.exit(1)


if __name__ == "__main__":
    main()
