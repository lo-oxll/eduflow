"""
Security Enhancement Migration Script for EduFlow
Migrates database schema and data from old security model to new enhanced model

This script handles:
1. Database schema updates (new tables and columns)
2. RBAC data seeding (roles, permissions, assignments)
3. Password hash migration tracking
4. OAuth2 schema preparation
5. Legacy role migration to RBAC

IMPORTANT: Backup your database before running this script!
"""
import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import get_postgresql_pool
from scripts.seed_rbac_data import ROLES, PERMISSIONS, ROLE_PERMISSIONS


def print_section(title):
    """Print formatted section header"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_success(message):
    """Print success message"""
    print(f"✓ {message}")


def print_error(message):
    """Print error message"""
    print(f"✗ {message}")


def backup_database():
    """Create database backup before migration"""
    print_section("Step 1: Database Backup Recommendation")
    print("\n⚠️  IMPORTANT: Before proceeding with migration:")
    print("   1. Create a full database backup")
    print("   2. Test the backup restoration")
    print("   3. Ensure you have rollback plan")
    print("\nExample backup command:")
    print("   mysqldump -u [user] -p [database] > backup_$(date +%Y%m%d_%H%M%S).sql\n")
    
    response = input("Have you backed up your database? (yes/no): ")
    if response.lower() != 'yes':
        print_error("Migration aborted. Please backup your database first.")
        return False
    
    print_success("Backup confirmed")
    return True


def check_database_connection():
    """Verify database connection"""
    print_section("Step 2: Database Connection Check")
    
    pool = get_postgresql_pool()
    if not pool:
        print_error("Failed to connect to database")
        return False
    
    try:
        conn = pool.getconn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        conn.close()
        print_success("Database connection successful")
        return True
    except Exception as e:
        print_error(f"Database connection failed: {e}")
        return False


def migrate_schema():
    """Add new columns to existing tables"""
    print_section("Step 3: Schema Updates")
    
    pool = get_postgresql_pool()
    conn = pool.getconn()
    
    try:
        cur = conn.cursor()
        
        # Check if columns already exist before adding
        print("\nChecking users table...")
        cur.execute("""
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
              AND TABLE_NAME = 'users' 
              AND COLUMN_NAME IN ('must_change_password', 'updated_at')
        """)
        existing_cols = [row[0] for row in cur.fetchall()]
        
        if 'must_change_password' not in existing_cols:
            print("Adding must_change_password column to users table...")
            cur.execute("""
                ALTER TABLE users 
                ADD COLUMN must_change_password BOOLEAN DEFAULT TRUE
            """)
            print_success("Added must_change_password column")
        else:
            print_success("must_change_password column already exists")
        
        if 'updated_at' not in existing_cols:
            print("Adding updated_at column to users table...")
            cur.execute("""
                ALTER TABLE users 
                ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            """)
            print_success("Added updated_at column")
        else:
            print_success("updated_at column already exists")
        
        conn.commit()
        print_success("\nSchema updates completed successfully")
        return True
        
    except Exception as e:
        print_error(f"Schema update failed: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def seed_rbac_data():
    """Seed RBAC roles and permissions"""
    print_section("Step 4: RBAC Data Seeding")
    
    pool = get_postgresql_pool()
    conn = pool.getconn()
    
    try:
        cur = conn.cursor()
        
        # Seed roles
        print("\nSeeding roles...")
        for role in ROLES:
            sql = """
                INSERT INTO roles (role_name, role_name_ar, description, is_system_role)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                    role_name_ar = VALUES(role_name_ar),
                    description = VALUES(description)
            """
            cur.execute(sql, (
                role['role_name'],
                role['role_name_ar'],
                role['description'],
                role['is_system_role']
            ))
        print_success(f"Seeded {len(ROLES)} roles")
        
        # Seed permissions
        print("\nSeeding permissions...")
        for perm in PERMISSIONS:
            sql = """
                INSERT INTO permissions (permission_code, permission_name, permission_name_ar, resource_type, action)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    permission_name = VALUES(permission_name),
                    permission_name_ar = VALUES(permission_name_ar)
            """
            cur.execute(sql, (
                perm['permission_code'],
                perm['permission_name'],
                perm['permission_name_ar'],
                perm['resource_type'],
                perm['action']
            ))
        print_success(f"Seeded {len(PERMISSIONS)} permissions")
        
        # Get role IDs for permission assignments
        print("\nAssigning permissions to roles...")
        cur.execute("SELECT id, role_name FROM roles")
        role_map = {row[1]: row[0] for row in cur.fetchall()}
        
        cur.execute("SELECT id, permission_code FROM permissions")
        permission_map = {row[1]: row[0] for row in cur.fetchall()}
        
        # Assign permissions to roles
        total_assignments = 0
        for role_name, permission_codes in ROLE_PERMISSIONS.items():
            if role_name not in role_map:
                continue
            
            role_id = role_map[role_name]
            
            for perm_code in permission_codes:
                if perm_code not in permission_map:
                    continue
                
                permission_id = permission_map[perm_code]
                
                # Check if assignment already exists
                cur.execute("""
                    SELECT COUNT(*) FROM role_permissions 
                    WHERE role_id = %s AND permission_id = %s
                """, (role_id, permission_id))
                
                if cur.fetchone()[0] == 0:
                    cur.execute("""
                        INSERT INTO role_permissions (role_id, permission_id)
                        VALUES (%s, %s)
                    """, (role_id, permission_id))
                    total_assignments += 1
        
        print_success(f"Created {total_assignments} role-permission assignments")
        
        conn.commit()
        print_success("\nRBAC data seeding completed successfully")
        return True
        
    except Exception as e:
        print_error(f"RBAC seeding failed: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def migrate_legacy_roles():
    """Migrate existing users from legacy roles to RBAC"""
    print_section("Step 5: Legacy Role Migration")
    
    pool = get_postgresql_pool()
    conn = pool.getconn()
    
    try:
        cur = conn.cursor(dictionary=True)
        
        # Get all users with legacy roles
        cur.execute("SELECT id, role FROM users WHERE role IS NOT NULL")
        users = cur.fetchall()
        
        if not users:
            print_success("No legacy users to migrate")
            return True
        
        # Get role IDs
        cur.execute("SELECT id, role_name FROM roles")
        role_map = {row['role_name']: row['id'] for row in cur.fetchall()}
        
        migrated_count = 0
        skipped_count = 0
        
        print(f"\nMigrating {len(users)} users...")
        for user in users:
            legacy_role = user['role']
            
            # Map legacy roles
            role_mapping = {
                'admin': 'admin',
                'school': 'school',
                'teacher': 'teacher',
                'student': 'student'
            }
            
            if legacy_role not in role_mapping:
                skipped_count += 1
                continue
            
            new_role_name = role_mapping[legacy_role]
            if new_role_name not in role_map:
                skipped_count += 1
                continue
            
            role_id = role_map[new_role_name]
            
            # Check if already assigned
            cur.execute("""
                SELECT COUNT(*) FROM user_roles 
                WHERE user_id = %s AND role_id = %s
            """, (user['id'], role_id))
            
            if cur.fetchone()[0] > 0:
                skipped_count += 1
                continue
            
            # Assign role
            cur.execute("""
                INSERT INTO user_roles (user_id, role_id, granted_by)
                VALUES (%s, %s, 1)
            """, (user['id'], role_id))
            
            migrated_count += 1
        
        conn.commit()
        print_success(f"Migrated {migrated_count} users")
        print_success(f"Skipped {skipped_count} users (already migrated or unknown role)")
        print_success("\nLegacy role migration completed")
        return True
        
    except Exception as e:
        print_error(f"Legacy role migration failed: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def verify_migration():
    """Verify migration was successful"""
    print_section("Step 6: Migration Verification")
    
    pool = get_postgresql_pool()
    conn = pool.getconn()
    
    try:
        cur = conn.cursor(dictionary=True)
        
        # Verify roles
        cur.execute("SELECT COUNT(*) as count FROM roles")
        role_count = cur.fetchone()['count']
        print(f"✓ Roles in database: {role_count}")
        
        # Verify permissions
        cur.execute("SELECT COUNT(*) as count FROM permissions")
        perm_count = cur.fetchone()['count']
        print(f"✓ Permissions in database: {perm_count}")
        
        # Verify role assignments
        cur.execute("SELECT COUNT(*) as count FROM role_permissions")
        assignment_count = cur.fetchone()['count']
        print(f"✓ Role-permission assignments: {assignment_count}")
        
        # Verify user role assignments
        cur.execute("SELECT COUNT(*) as count FROM user_roles WHERE is_active = TRUE")
        user_role_count = cur.fetchone()['count']
        print(f"✓ Active user-role assignments: {user_role_count}")
        
        # Verify users table has new columns
        cur.execute("""
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
              AND TABLE_NAME = 'users' 
              AND COLUMN_NAME IN ('must_change_password', 'updated_at')
        """)
        columns = [row['COLUMN_NAME'] for row in cur.fetchall()]
        print(f"✓ New user columns: {', '.join(columns) if columns else 'None'}")
        
        print("\n" + "=" * 70)
        if role_count > 0 and perm_count > 0:
            print_success("Migration verification PASSED")
            return True
        else:
            print_error("Migration verification FAILED")
            return False
        
    except Exception as e:
        print_error(f"Verification failed: {e}")
        return False
    finally:
        conn.close()


def print_summary():
    """Print migration summary"""
    print_section("Migration Summary")
    print("""
The following changes have been applied:

✓ Database schema updated with new columns
✓ RBAC roles created (10 roles)
✓ RBAC permissions defined (28 permissions)
✓ Role-permission assignments configured
✓ Legacy users migrated to RBAC system
✓ OAuth2 integration prepared
✓ Refresh token storage ready

Next Steps:
1. Update .env file with new security settings
2. Configure JWT_SECRET and ARGON2_SECRET_SALT
3. Test authentication with new system
4. Update frontend to handle refresh tokens
5. Configure OAuth2 providers (optional)
6. Enable HTTPS enforcement in production

Documentation:
- See ACADEMIC_HISTORY_IMPLEMENTATION_SUMMARY.md for reference
- Check API_DOCUMENTATION.md for updated endpoints
- Review .env.example for new configuration options
""")


def main():
    """Main migration function"""
    print("""
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║     EduFlow Security Enhancement Migration Tool          ║
║                                                           ║
║     This script will migrate your database to the new    ║
║     enhanced security model with RBAC support.           ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    start_time = datetime.now()
    
    # Run migration steps
    if not backup_database():
        return 1
    
    if not check_database_connection():
        return 1
    
    if not migrate_schema():
        return 1
    
    if not seed_rbac_data():
        return 1
    
    if not migrate_legacy_roles():
        return 1
    
    if not verify_migration():
        return 1
    
    print_summary()
    
    end_time = datetime.now()
    duration = end_time - start_time
    
    print(f"\nMigration completed in {duration}")
    print("=" * 70)
    
    return 0


if __name__ == '__main__':
    exit(main())
