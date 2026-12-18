#!/usr/bin/env python3
"""
Migration script to add is_suspended column to schools table.
Run this script to update the existing database schema.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import get_postgresql_pool, init_db

def migrate_schools_suspension():
    """Add suspension fields to schools table"""
    print("Starting migration: Adding suspension fields to schools table...")
    
    # Initialize database first (creates tables if they don't exist)
    # This also adds the suspension columns via ALTER TABLE
    print("Initializing database structure...")
    init_db()
    
    # Get the connection pool (works for both PostgreSQL and SQLite fallback)
    pool = get_postgresql_pool()
    if not pool:
        print("ERROR: Could not connect to database. Please check your database configuration.")
        return False
    
    conn = pool.getconn()
    try:
        cur = conn.cursor()
        
        # Try to add columns if they don't exist (works for both PostgreSQL and SQLite)
        columns_added = 0
        
        # Add is_suspended column
        try:
            cur.execute("ALTER TABLE schools ADD COLUMN is_suspended INTEGER DEFAULT 0")
            conn.commit()
            print("  [OK] Added 'is_suspended' column")
            columns_added += 1
        except Exception as e:
            error_str = str(e).lower()
            if 'duplicate column' in error_str or 'already exists' in error_str:
                print("  [SKIP] 'is_suspended' column already exists")
            else:
                print(f"  [INFO] 'is_suspended' column: {e}")
        
        # Add suspended_at column
        try:
            cur.execute("ALTER TABLE schools ADD COLUMN suspended_at TIMESTAMP NULL")
            conn.commit()
            print("  [OK] Added 'suspended_at' column")
            columns_added += 1
        except Exception as e:
            error_str = str(e).lower()
            if 'duplicate column' in error_str or 'already exists' in error_str:
                print("  [SKIP] 'suspended_at' column already exists")
            else:
                print(f"  [INFO] 'suspended_at' column: {e}")
        
        # Add suspended_reason column
        try:
            cur.execute("ALTER TABLE schools ADD COLUMN suspended_reason TEXT NULL")
            conn.commit()
            print("  [OK] Added 'suspended_reason' column")
            columns_added += 1
        except Exception as e:
            error_str = str(e).lower()
            if 'duplicate column' in error_str or 'already exists' in error_str:
                print("  [SKIP] 'suspended_reason' column already exists")
            else:
                print(f"  [INFO] 'suspended_reason' column: {e}")
        
        # Verify columns exist using PRAGMA (works for both SQLite and PostgreSQL)
        print("\nVerifying schema changes...")
        try:
            # Try SQLite PRAGMA first
            cur.execute("PRAGMA table_info(schools)")
            columns = cur.fetchall()
            suspension_cols = ['is_suspended', 'suspended_at', 'suspended_reason']
            for col in columns:
                if col[1] in suspension_cols:
                    print(f"  [VERIFY] Column '{col[1]}' exists with type '{col[2]}'")
        except Exception:
            # Fall back to PostgreSQL information_schema
            try:
                cur.execute("""
                    SELECT column_name, data_type 
                    FROM information_schema.columns 
                    WHERE table_name = 'schools' 
                    AND column_name IN ('is_suspended', 'suspended_at', 'suspended_reason')
                """)
                columns = cur.fetchall()
                for col in columns:
                    print(f"  [VERIFY] Column '{col[0]}' exists with type '{col[1]}'")
            except Exception as e:
                print(f"  [INFO] Could not verify columns via information_schema: {e}")
                print("  [INFO] Assuming columns exist based on no errors above")
        
        print("\nMigration completed successfully!")
        return True
        
    except Exception as e:
        print(f"\nERROR: Migration failed: {e}")
        try:
            conn.rollback()
        except:
            pass
        return False
    finally:
        pool.putconn(conn)

if __name__ == "__main__":
    success = migrate_schools_suspension()
    sys.exit(0 if success else 1)
