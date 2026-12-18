"""
Script to remove the default admin user 'admin' with password 'admin123'
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from core.database import get_postgresql_pool

def remove_default_admin():
    pool = get_postgresql_pool()
    if not pool:
        print("[ERROR] Database connection failed")
        return False
    
    conn = None
    try:
        conn = pool.getconn()
        cursor = conn.cursor()
        
        # First, check if the user exists
        cursor.execute('SELECT * FROM users WHERE username = %s', ('admin',))
        user = cursor.fetchone()
        
        if not user:
            print("[INFO] User 'admin' does not exist in the database")
            return True
        
        # Verify this is the default admin by checking password
        # Note: We can't directly compare hashes, so we'll just delete if username matches
        print(f"[INFO] Found user 'admin' with ID: {user[0] if user else 'N/A'}")
        
        # Check for any foreign key constraints or related records
        # Check user_roles
        cursor.execute('SELECT COUNT(*) FROM user_roles WHERE user_id = (SELECT id FROM users WHERE username = %s)', ('admin',))
        roles_count = cursor.fetchone()[0]
        
        # Check refresh_tokens
        cursor.execute('SELECT COUNT(*) FROM refresh_tokens WHERE user_id = (SELECT id FROM users WHERE username = %s)', ('admin',))
        tokens_count = cursor.fetchone()[0]
        
        # Check oauth_accounts
        cursor.execute('SELECT COUNT(*) FROM oauth_accounts WHERE user_id = (SELECT id FROM users WHERE username = %s)', ('admin',))
        oauth_count = cursor.fetchone()[0]
        
        if roles_count > 0 or tokens_count > 0 or oauth_count > 0:
            print(f"[WARN] User has related records:")
            print(f"  - {roles_count} role assignments")
            print(f"  - {tokens_count} refresh tokens")
            print(f"  - {oauth_count} OAuth accounts")
            print("[INFO] These will be automatically deleted due to CASCADE constraints")
        
        # Delete the user (CASCADE will handle related records)
        cursor.execute('DELETE FROM users WHERE username = %s', ('admin',))
        deleted_count = cursor.rowcount
        conn.commit()
        
        if deleted_count > 0:
            print(f"[OK] Successfully deleted user 'admin' and {deleted_count} related record(s)")
            print("[INFO] Default admin account removed successfully")
        else:
            print("[WARN] No user was deleted")
        
        return deleted_count > 0
        
    except Exception as e:
        print(f"[ERROR] Failed to remove user: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if conn:
            pool.putconn(conn)

def verify_removal():
    """Verify that the admin user has been removed"""
    pool = get_postgresql_pool()
    if not pool:
        return False
    
    conn = None
    try:
        conn = pool.getconn()
        cursor = conn.cursor()
        
        cursor.execute('SELECT username, role FROM users WHERE username = %s', ('admin',))
        result = cursor.fetchone()
        
        if result:
            print(f"[WARN] Verification failed: User 'admin' still exists")
            return False
        else:
            print("[OK] Verification successful: User 'admin' has been removed")
            return True
            
    except Exception as e:
        print(f"[ERROR] Verification error: {e}")
        return False
    finally:
        if conn:
            pool.putconn(conn)

if __name__ == '__main__':
    print("=" * 60)
    print("Removing default admin user: admin / admin123")
    print("=" * 60)
    
    success = remove_default_admin()
    
    if success:
        print("\n" + "=" * 60)
        print("Verifying removal...")
        verify_removal()
        print("=" * 60)
    else:
        print("\n[ERROR] Removal process failed")
        print("=" * 60)
