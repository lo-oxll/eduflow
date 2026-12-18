"""
Database Backup Script
Creates timestamped backups of the EduFlow database
"""
import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path
import shutil
import sqlite3
import mysql.connector
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class DatabaseBackup:
    """Handle database backups for SQLite and MySQL"""
    
    def __init__(self):
        self.backup_dir = Path(__file__).parent.parent / 'backups'
        self.backup_dir.mkdir(exist_ok=True)
        
        # Database configuration
        self.db_type = os.getenv('DB_TYPE', 'sqlite')
        self.sqlite_db_path = os.getenv('SQLITE_DB_PATH', 'school.db')
        
        # MySQL configuration
        self.mysql_host = os.getenv('MYSQL_HOST', 'localhost')
        self.mysql_user = os.getenv('MYSQL_USER', 'root')
        self.mysql_password = os.getenv('MYSQL_PASSWORD', '')
        self.mysql_database = os.getenv('MYSQL_DATABASE', 'school_db')
        self.mysql_port = int(os.getenv('MYSQL_PORT', 3306))
    
    def create_backup(self):
        """Create database backup based on database type"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if self.db_type == 'sqlite':
            return self._backup_sqlite(timestamp)
        elif self.db_type == 'mysql':
            return self._backup_mysql(timestamp)
        else:
            print(f"❌ Unsupported database type: {self.db_type}")
            return False
    
    def _backup_sqlite(self, timestamp):
        """Backup SQLite database"""
        db_file = Path(self.sqlite_db_path)
        
        if not db_file.exists():
            print(f"❌ Database file not found: {db_file}")
            return False
        
        backup_filename = f"eduflo_sqlite_{timestamp}.db"
        backup_path = self.backup_dir / backup_filename
        
        try:
            shutil.copy2(db_file, backup_path)
            print(f"✅ SQLite backup created successfully: {backup_path}")
            
            # Compress backup
            compressed_path = self._compress_backup(backup_path)
            
            # Cleanup old backups (keep last 10)
            self._cleanup_old_backups(pattern="eduflo_sqlite_*.db")
            
            return True
            
        except Exception as e:
            print(f"❌ Backup failed: {str(e)}")
            return False
    
    def _backup_mysql(self, timestamp):
        """Backup MySQL database using mysqldump"""
        backup_filename = f"eduflo_mysql_{timestamp}.sql"
        backup_path = self.backup_dir / backup_filename
        
        try:
            # Avoid shell interpolation: run mysqldump with an argv list and
            # pass the password via MYSQL_PWD env so it stays out of argv
            dump_cmd = [
                "mysqldump",
                "-h", str(self.mysql_host),
                "-P", str(self.mysql_port),
                "-u", str(self.mysql_user),
                "--databases", str(self.mysql_database),
                "--single-transaction",
                "--quick",
                "--lock-tables=false",
            ]
            env = {**os.environ, "MYSQL_PWD": str(self.mysql_password)}
            with open(backup_path, "wb") as out:
                result = subprocess.run(dump_cmd, env=env, stdout=out, stderr=subprocess.PIPE)

            if result.returncode != 0:
                raise RuntimeError(f"mysqldump failed: {result.stderr.decode(errors='replace')[:200]}")
            
            if backup_path.exists() and backup_path.stat().st_size > 0:
                print(f"✅ MySQL backup created successfully: {backup_path}")
                
                # Compress backup
                compressed_path = self._compress_backup(backup_path)
                
                # Cleanup old backups
                self._cleanup_old_backups(pattern="eduflo_mysql_*.sql")
                
                return True
            else:
                print("❌ MySQL backup failed - empty file")
                return False
                
        except Exception as e:
            print(f"❌ MySQL backup failed: {str(e)}")
            return False
    
    def _compress_backup(self, backup_path):
        """Compress backup file using gzip"""
        import gzip
        
        compressed_path = Path(str(backup_path) + '.gz')
        
        try:
            with open(backup_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            print(f"📦 Compressed backup: {compressed_path}")
            
            # Remove uncompressed file to save space
            backup_path.unlink()
            
            return compressed_path
            
        except Exception as e:
            print(f"⚠️ Compression failed: {str(e)}")
            return backup_path
    
    def _cleanup_old_backups(self, pattern):
        """Keep only the last N backups"""
        import glob
        
        backups = sorted(glob.glob(str(self.backup_dir / pattern)))
        
        # Keep last 10 backups
        if len(backups) > 10:
            for old_backup in backups[:-10]:
                try:
                    Path(old_backup).unlink()
                    print(f"🗑️ Cleaned up old backup: {old_backup}")
                except Exception as e:
                    print(f"⚠️ Failed to delete {old_backup}: {str(e)}")
    
    def list_backups(self):
        """List all available backups"""
        import glob
        
        patterns = ['eduflo_sqlite_*.db.gz', 'eduflo_mysql_*.sql.gz']
        all_backups = []
        
        for pattern in patterns:
            all_backups.extend(glob.glob(str(self.backup_dir / pattern)))
        
        if not all_backups:
            print("📭 No backups found")
            return
        
        print("\n📁 Available Backups:")
        print("=" * 60)
        for backup in sorted(all_backups, reverse=True):
            backup_path = Path(backup)
            size_mb = backup_path.stat().st_size / (1024 * 1024)
            mtime = datetime.fromtimestamp(backup_path.stat().st_mtime)
            print(f"{mtime.strftime('%Y-%m-%d %H:%M')} | {size_mb:.2f} MB | {backup_path.name}")
        print("=" * 60)
        print(f"Total: {len(all_backups)} backup(s)")


def main():
    """Main entry point"""
    backup_manager = DatabaseBackup()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == 'backup':
            print("🔄 Starting database backup...")
            success = backup_manager.create_backup()
            sys.exit(0 if success else 1)
        
        elif command == 'list':
            backup_manager.list_backups()
        
        elif command == 'help':
            print("""
📊 Database Backup Script

Usage:
    python scripts/backup_database.py [command]

Commands:
    backup    Create a new database backup
    list      List all available backups
    help      Show this help message

Examples:
    python scripts/backup_database.py backup
    python scripts/backup_database.py list
            """)
        else:
            print(f"❌ Unknown command: {command}")
            print("Use 'help' for usage information")
            sys.exit(1)
    else:
        # Default: create backup
        print("🔄 Starting database backup...")
        success = backup_manager.create_backup()
        sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
