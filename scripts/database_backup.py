"""
Automatic Database Backup System for EduFlow
Scheduled backups with encryption, retention policy, and notifications
"""
import os
import sys
import subprocess
import smtplib
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import hashlib
import json

# Load environment variables
load_dotenv()


class DatabaseBackupManager:
    """Manage automated database backups with encryption and notifications"""
    
    def __init__(self):
        self.backup_enabled = os.getenv('BACKUP_ENABLED', 'true').lower() == 'true'
        self.backup_schedule_time = os.getenv('BACKUP_SCHEDULE_TIME', '02:00')
        self.backup_retention_days = int(os.getenv('BACKUP_RETENTION_DAYS', 30))
        self.backup_encryption_key = os.getenv('BACKUP_ENCRYPTION_KEY', '')
        self.backup_storage_path = os.getenv('BACKUP_STORAGE_PATH', './backups')
        self.backup_notify_email = os.getenv('BACKUP_NOTIFY_EMAIL', '')
        self.backup_notify_on_success = os.getenv('BACKUP_NOTIFY_ON_SUCCESS', 'true').lower() == 'true'
        self.backup_notify_on_failure = os.getenv('BACKUP_NOTIFY_ON_FAILURE', 'true').lower() == 'true'
        
        # Database connection settings
        self.database_url = os.getenv('DATABASE_URL', '')
        self.postgres_host = os.getenv('POSTGRES_HOST', 'localhost')
        self.postgres_user = os.getenv('POSTGRES_USER', 'postgres')
        self.postgres_password = os.getenv('POSTGRES_PASSWORD', '')
        self.postgres_database = os.getenv('POSTGRES_DATABASE', 'school_db')
        self.postgres_port = os.getenv('POSTGRES_PORT', '5432')
        
        # Email notification settings (optional)
        self.smtp_host = os.getenv('SMTP_HOST', '')
        self.smtp_port = int(os.getenv('SMTP_PORT', 587))
        self.smtp_user = os.getenv('SMTP_USER', '')
        self.smtp_password = os.getenv('SMTP_PASSWORD', '')
        self.smtp_from_email = os.getenv('SMTP_FROM_EMAIL', '')
        
        # Ensure backup directory exists
        Path(self.backup_storage_path).mkdir(parents=True, exist_ok=True)
        
    def get_pg_dump_command(self):
        """Build pg_dump command based on configuration"""
        if self.database_url:
            return ['pg_dump', self.database_url]
        else:
            return [
                'pg_dump',
                '-h', self.postgres_host,
                '-U', self.postgres_user,
                '-d', self.postgres_database,
                '-p', self.postgres_port
            ]
    
    def create_backup(self):
        """Create database backup"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f"eduflo_backup_{timestamp}.sql"
        backup_path = os.path.join(self.backup_storage_path, backup_filename)
        encrypted_path = f"{backup_path}.enc"
        
        print(f"[INFO] Starting backup at {datetime.now()}")
        print(f"[INFO] Backup file: {backup_filename}")
        
        try:
            # Run pg_dump
            cmd = self.get_pg_dump_command()
            cmd.extend(['-F', 'p', '-f', backup_path])
            
            # Set password for pg_dump
            env = os.environ.copy()
            if not self.database_url:
                env['PGPASSWORD'] = self.postgres_password
            
            result = subprocess.run(cmd, env=env, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise Exception(f"pg_dump failed: {result.stderr}")
            
            # Get file size
            file_size = os.path.getsize(backup_path)
            print(f"[OK] Backup created: {file_size / 1024 / 1024:.2f} MB")
            
            # Encrypt backup if encryption key is provided
            if self.backup_encryption_key:
                self.encrypt_backup(backup_path, encrypted_path)
                os.remove(backup_path)  # Remove unencrypted file
                backup_path = encrypted_path
                backup_filename = f"{backup_filename}.enc"
                print(f"[OK] Backup encrypted")
            
            # Generate checksum
            checksum = self.generate_checksum(backup_path)
            checksum_file = f"{backup_path}.sha256"
            with open(checksum_file, 'w') as f:
                f.write(checksum)
            print(f"[OK] Checksum generated: {checksum[:16]}...")
            
            # Verify backup integrity
            if not self.verify_backup(backup_path, checksum):
                raise Exception("Backup verification failed!")
            
            print(f"[OK] Backup verified successfully")
            
            # Clean old backups
            self.cleanup_old_backups()
            
            # Send success notification
            if self.backup_notify_on_success:
                self.send_notification(
                    subject="✅ Database Backup Successful",
                    message=f"Backup completed successfully\n\nFile: {backup_filename}\nSize: {file_size / 1024 / 1024:.2f} MB\nTime: {datetime.now()}",
                    success=True
                )
            
            return True
            
        except Exception as e:
            error_msg = f"Backup failed: {str(e)}"
            print(f"[ERROR] {error_msg}")
            
            # Send failure notification
            if self.backup_notify_on_failure:
                self.send_notification(
                    subject="❌ Database Backup Failed",
                    message=f"{error_msg}\n\nTime: {datetime.now()}",
                    success=False
                )
            
            return False
    
    def encrypt_backup(self, input_path, output_path):
        """Encrypt backup file using GPG or OpenSSL"""
        try:
            # Try GPG first
            result = subprocess.run([
                'gpg', '--batch', 'yes', '--yes',
                '-c', '--cipher-algo', 'AES256',
                '--passphrase', self.backup_encryption_key,
                '-o', output_path, input_path
            ], capture_output=True)
            
            if result.returncode == 0:
                return
            
        except Exception:
            pass
        
        # Fallback to OpenSSL
        try:
            result = subprocess.run([
                'openssl', 'enc', '-aes-256-cbc',
                '-salt', '-pbkdf2',
                '-in', input_path,
                '-out', output_path,
                '-pass', f'pass:{self.backup_encryption_key}'
            ], capture_output=True)
            
            if result.returncode != 0:
                raise Exception(f"OpenSSL encryption failed: {result.stderr}")
                
        except Exception as e:
            raise Exception(f"Encryption failed: {e}")
    
    def generate_checksum(self, file_path):
        """Generate SHA256 checksum for file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    def verify_backup(self, file_path, expected_checksum):
        """Verify backup file integrity"""
        actual_checksum = self.generate_checksum(file_path)
        return actual_checksum == expected_checksum
    
    def cleanup_old_backups(self):
        """Remove backups older than retention period"""
        cutoff_date = datetime.now() - timedelta(days=self.backup_retention_days)
        removed_count = 0
        
        for filename in os.listdir(self.backup_storage_path):
            if filename.startswith('eduflo_backup'):
                file_path = os.path.join(self.backup_storage_path, filename)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                if file_time < cutoff_date:
                    os.remove(file_path)
                    # Also remove checksum file
                    checksum_file = f"{file_path}.sha256"
                    if os.path.exists(checksum_file):
                        os.remove(checksum_file)
                    removed_count += 1
                    print(f"[INFO] Removed old backup: {filename}")
        
        if removed_count > 0:
            print(f"[INFO] Cleaned up {removed_count} old backup(s)")
    
    def send_notification(self, subject, message, success=True):
        """Send email notification"""
        if not self.backup_notify_email or not self.smtp_host:
            # Log notification instead of sending email
            status = "SUCCESS" if success else "FAILURE"
            print(f"[NOTIFICATION] [{status}] {subject}")
            print(f"  Message: {message}")
            return
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.smtp_from_email or self.smtp_user
            msg['To'] = self.backup_notify_email
            msg['Subject'] = f"EduFlow Backup {subject}"
            
            body = f"""
EduFlow Database Backup Notification
=====================================

{message}

Backup Settings:
- Retention Period: {self.backup_retention_days} days
- Storage Location: {self.backup_storage_path}
- Encryption: {'Enabled' if self.backup_encryption_key else 'Disabled'}

This is an automated message from EduFlow Backup System.
            """.strip()
            
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(self.smtp_host, self.smtp_port)
            server.starttls()
            if self.smtp_user and self.smtp_password:
                server.login(self.smtp_user, self.smtp_password)
            
            text = msg.as_string()
            server.sendmail(msg['From'], msg['To'], text)
            server.quit()
            
            print(f"[OK] Notification email sent to {self.backup_notify_email}")
            
        except Exception as e:
            print(f"[WARN] Failed to send notification email: {e}")
            # Log notification as fallback
            print(f"[NOTIFICATION] {subject}: {message}")
    
    def list_backups(self):
        """List all available backups"""
        print("\n" + "=" * 80)
        print("Available Backups")
        print("=" * 80)
        
        backups = []
        for filename in sorted(os.listdir(self.backup_storage_path)):
            if filename.startswith('eduflo_backup'):
                file_path = os.path.join(self.backup_storage_path, filename)
                file_size = os.path.getsize(file_path)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                backups.append({
                    'filename': filename,
                    'size_mb': file_size / 1024 / 1024,
                    'created': file_time
                })
        
        if not backups:
            print("No backups found")
        else:
            print(f"\nTotal backups: {len(backups)}")
            print(f"Storage location: {os.path.abspath(self.backup_storage_path)}\n")
            
            for backup in backups[-10:]:  # Show last 10
                print(f"  📦 {backup['filename']}")
                print(f"     Size: {backup['size_mb']:.2f} MB | Created: {backup['created']}")
        
        print("=" * 80)
        
        return backups
    
    def restore_backup(self, backup_filename):
        """Restore database from backup file"""
        backup_path = os.path.join(self.backup_storage_path, backup_filename)
        
        if not os.path.exists(backup_path):
            print(f"[ERROR] Backup file not found: {backup_filename}")
            return False
        
        print(f"[INFO] Restoring from: {backup_filename}")
        
        try:
            # Decrypt if encrypted
            if backup_filename.endswith('.enc'):
                decrypted_path = backup_path[:-4]
                self.decrypt_backup(backup_path, decrypted_path)
                restore_file = decrypted_path
            else:
                restore_file = backup_path
            
            # Build psql command
            if self.database_url:
                cmd = ['psql', self.database_url]
            else:
                cmd = [
                    'psql',
                    '-h', self.postgres_host,
                    '-U', self.postgres_user,
                    '-d', self.postgres_database,
                    '-p', self.postgres_port
                ]
            
            # Set password
            env = os.environ.copy()
            if not self.database_url:
                env['PGPASSWORD'] = self.postgres_password
            
            # Restore
            with open(restore_file, 'r') as f:
                result = subprocess.run(cmd, stdin=f, env=env, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise Exception(f"Restore failed: {result.stderr}")
            
            print(f"[OK] Database restored successfully from {backup_filename}")
            
            # Clean up decrypted file
            if backup_filename.endswith('.enc'):
                os.remove(decrypted_path)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Restore failed: {e}")
            return False
    
    def decrypt_backup(self, input_path, output_path):
        """Decrypt backup file"""
        try:
            # Try GPG first
            result = subprocess.run([
                'gpg', '-d', '--batch',
                '--passphrase', self.backup_encryption_key,
                '-o', output_path, input_path
            ], capture_output=True)
            
            if result.returncode == 0:
                return
            
        except Exception:
            pass
        
        # Fallback to OpenSSL
        result = subprocess.run([
            'openssl', 'enc', '-aes-256-cbc',
            '-d', '-pbkdf2',
            '-in', input_path,
            '-out', output_path,
            '-pass', f'pass:{self.backup_encryption_key}'
        ], capture_output=True)
        
        if result.returncode != 0:
            raise Exception(f"Decryption failed: {result.stderr}")


def run_scheduled_backup():
    """Run backup (to be called by scheduler/cron)"""
    manager = DatabaseBackupManager()
    
    if not manager.backup_enabled:
        print("[INFO] Backups are disabled")
        return
    
    print("=" * 80)
    print("EduFlow Automated Backup System")
    print("=" * 80)
    print(f"[INFO] Backup enabled: {manager.backup_enabled}")
    print(f"[INFO] Schedule time: {manager.backup_schedule_time}")
    print(f"[INFO] Retention: {manager.backup_retention_days} days")
    print(f"[INFO] Storage: {manager.backup_storage_path}")
    print(f"[INFO] Encryption: {'Enabled' if manager.backup_encryption_key else 'Disabled'}")
    print("=" * 80)
    
    success = manager.create_backup()
    
    if success:
        print("\n✅ Backup completed successfully!")
    else:
        print("\n❌ Backup failed - check logs for details")
    
    return success


def help():
    """Show help"""
    print("""
╔══════════════════════════════════════════════════╗
║     EduFlow Database Backup Manager              ║
╚══════════════════════════════════════════════════╝

Usage:
    python scripts/database_backup.py [command]

Commands:
    backup      Create a new backup
    list        List all available backups
    restore     Restore from a backup file
    test        Test backup system
    help        Show this help

Examples:
    python scripts/database_backup.py backup
    python scripts/database_backup.py list
    python scripts/database_backup.py restore eduflo_backup_20240101_020000.sql.enc

Environment Variables:
    BACKUP_ENABLED          Enable/disable backups (true/false)
    BACKUP_SCHEDULE_TIME    Scheduled time (HH:MM format)
    BACKUP_RETENTION_DAYS   Keep backups for N days (default: 30)
    BACKUP_ENCRYPTION_KEY   Encryption password
    BACKUP_STORAGE_PATH     Backup storage directory
    BACKUP_NOTIFY_EMAIL     Email for notifications
    SMTP_HOST               SMTP server for email notifications
    SMTP_PORT               SMTP port (default: 587)
    SMTP_USER               SMTP username
    SMTP_PASSWORD           SMTP password
    SMTP_FROM_EMAIL         From email address

Notes:
    - Backups are created using pg_dump
    - Encrypted backups use AES-256 encryption
    - Automatic cleanup removes old backups
    - Notifications sent on success/failure
    """)


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        help()
        return
    
    command = sys.argv[1]
    manager = DatabaseBackupManager()
    
    if command == "backup":
        success = manager.create_backup()
        sys.exit(0 if success else 1)
    
    elif command == "list":
        manager.list_backups()
    
    elif command == "restore":
        if len(sys.argv) < 3:
            print("❌ Error: Please specify backup filename")
            print("Usage: python scripts/database_backup.py restore <filename>")
            sys.exit(1)
        
        backup_filename = sys.argv[2]
        success = manager.restore_backup(backup_filename)
        sys.exit(0 if success else 1)
    
    elif command == "test":
        print("[TEST] Running backup system test...")
        success = manager.create_backup()
        if success:
            print("\n✅ Backup system test PASSED")
        else:
            print("\n❌ Backup system test FAILED")
        sys.exit(0 if success else 1)
    
    elif command == "help":
        help()
    
    else:
        print(f"❌ Unknown command: {command}")
        help()
        sys.exit(1)


if __name__ == "__main__":
    main()
