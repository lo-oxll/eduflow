"""
Project Structure Migration Script
سكريبت هيكلة المشروع

This script helps migrate files from the root directory to the organized app/ structure.
يساعد هذا السكريبت في نقل الملفات من الجذر إلى هيكل app/ المنظم.

Usage / الاستخدام:
    python scripts/migrate_project_structure.py [--dry-run]
    
Options / الخيارات:
    --dry-run    Show what would be done without actually moving files
                 عرض ما سيتم فعله دون نقل الملفات فعلياً
"""

import os
import shutil
import sys
from pathlib import Path
from datetime import datetime

# Migration mapping: source -> destination
MIGRATION_MAP = {
    # Main application files
    'server.py': 'app/main.py',
    'database.py': 'app/models/database.py',
    'auth.py': 'app/middleware/auth.py',
    'cache.py': 'app/middleware/cache.py',
    'security.py': 'app/middleware/security.py',
    'performance.py': 'app/middleware/performance.py',
    
    # Utility files
    'utils.py': 'app/utils/helpers.py',
    'validation.py': 'app/utils/validation.py',
    'validation_helpers.py': 'app/utils/validation_helpers.py',
    
    # Service layer
    'services.py': 'app/services/business_logic.py',
    
    # Logging
    'edufloiw_logging.py': 'app/utils/logging.py',
    
    # Database helpers
    'database_helpers.py': 'app/models/helpers.py',
}

# Files to copy (not move) - keep originals
COPY_FILES = {
    'requirements.txt': 'app/requirements.txt',
    '.env.example': 'app/.env.example',
}

# Directories to create
DIRECTORIES = [
    'app/routes',
    'app/models',
    'app/services',
    'app/utils',
    'app/middleware',
    'app/templates',
    'app/static',
]


def print_header(message):
    """Print formatted header"""
    print("\n" + "=" * 70)
    print(f"  {message}")
    print("=" * 70 + "\n")


def print_step(step_num, message):
    """Print step message"""
    print(f"\n[{step_num}] {message}")
    print("-" * 70)


def backup_project(backup_dir='backups'):
    """Create project backup before migration"""
    print_step(1, "Creating project backup / إنشاء نسخة احتياطية")
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = Path(backup_dir) / f"backup_{timestamp}"
    
    try:
        # Create backup directory
        backup_path.mkdir(parents=True, exist_ok=True)
        
        # Copy important files
        files_to_backup = [
            'server.py', 'database.py', 'auth.py', 'cache.py',
            'security.py', 'utils.py', 'validation.py', 'services.py',
            'requirements.txt', '.env'
        ]
        
        for file_name in files_to_backup:
            src = Path(file_name)
            if src.exists():
                dst = backup_path / file_name
                shutil.copy2(src, dst)
                print(f"  ✓ Backed up: {file_name}")
        
        print(f"\n✓ Backup created at: {backup_path}")
        return backup_path
    
    except Exception as e:
        print(f"✗ Error creating backup: {e}")
        return None


def create_directories():
    """Create necessary directories"""
    print_step(2, "Creating directory structure / إنشاء هيكل المجلدات")
    
    for directory in DIRECTORIES:
        dir_path = Path(directory)
        if not dir_path.exists():
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"  ✓ Created: {directory}")
            
            # Create __init__.py in packages
            init_file = dir_path / '__init__.py'
            if not init_file.exists():
                init_file.write_text('"""\nEduFlow Application Package\nحزمة تطبيق EduFlow\n"""\n')
                print(f"  ✓ Created: {directory}/__init__.py")
        else:
            print(f"  ∿ Already exists: {directory}")


def migrate_files(dry_run=False):
    """Migrate files to new structure"""
    print_step(3, "Migrating files / نقل الملفات")
    
    migrated = []
    
    for source, dest in MIGRATION_MAP.items():
        src_path = Path(source)
        dest_path = Path(dest)
        
        if not src_path.exists():
            print(f"  ⚠ Source not found: {source}")
            continue
        
        if dry_run:
            print(f"  → Would move: {source} → {dest}")
        else:
            try:
                # Create destination directory
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Move file
                shutil.move(str(src_path), str(dest_path))
                print(f"  ✓ Moved: {source} → {dest}")
                migrated.append((source, dest))
            
            except Exception as e:
                print(f"  ✗ Error moving {source}: {e}")
    
    return migrated


def copy_files(dry_run=False):
    """Copy files (keep originals)"""
    print_step(4, "Copying files / نسخ الملفات")
    
    copied = []
    
    for source, dest in COPY_FILES.items():
        src_path = Path(source)
        dest_path = Path(dest)
        
        if not src_path.exists():
            print(f"  ⚠ Source not found: {source}")
            continue
        
        if dry_run:
            print(f"  → Would copy: {source} → {dest}")
        else:
            try:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(src_path), str(dest_path))
                print(f"  ✓ Copied: {source} → {dest}")
                copied.append((source, dest))
            
            except Exception as e:
                print(f"  ✗ Error copying {source}: {e}")
    
    return copied


def update_imports():
    """Update import statements in moved files"""
    print_step(5, "Updating imports / تحديث عمليات الاستيراد")
    
    # This would require parsing Python files and updating imports
    # For now, provide guidance
    print("""
    Manual steps required for updating imports:
    
    1. Update imports in test files:
       - Change 'from server import' to 'from app.main import'
       - Change 'from database import' to 'from app.models.database import'
       - Change 'from auth import' to 'from app.middleware.auth import'
    
    2. Update imports in service files:
       - Update all relative imports to use new structure
    
    3. Update main entry point:
       - Change server.py references to app/main.py
    
    See: MIGRATION_IMPORTS_GUIDE.md for detailed instructions
    """)


def create_migration_summary(migrated, copied, backup_path):
    """Create migration summary report"""
    print_header("Migration Summary / ملخص الهجرة")
    
    print(f"\nFiles migrated: {len(migrated)}")
    for src, dest in migrated:
        print(f"  • {src} → {dest}")
    
    print(f"\nFiles copied: {len(copied)}")
    for src, dest in copied:
        print(f"  • {src} → {dest}")
    
    if backup_path:
        print(f"\nBackup location: {backup_path}")
    
    print("""
Next Steps / الخطوات التالية:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. ✓ Review the changes above
2. ⚠ Update import statements (see MIGRATION_IMPORTS_GUIDE.md)
3. ⚠ Update test file imports
4. ⚠ Update server.py entry point if needed
5. ✓ Run tests to verify everything works:
   pytest tests/ -v --cov

6. ✓ Update documentation with new structure
7. ✓ Commit changes with message: 'feat: reorganize project structure'
""")


def main():
    """Main migration function"""
    print_header("EduFlow Project Structure Migration / هيكلة مشروع EduFlow")
    
    dry_run = '--dry-run' in sys.argv
    
    if dry_run:
        print("🔍 DRY RUN MODE - No files will be modified")
        print("   وضع المحاكمة - لن يتم تعديل أي ملفات\n")
    
    # Step 1: Backup
    backup_path = backup_project()
    
    # Step 2: Create directories
    create_directories()
    
    # Step 3: Migrate files
    migrated = migrate_files(dry_run)
    
    # Step 4: Copy files
    copied = copy_files(dry_run)
    
    # Step 5: Update imports (guidance)
    if not dry_run:
        update_imports()
    
    # Step 6: Summary
    if not dry_run:
        create_migration_summary(migrated, copied, backup_path)
    else:
        print("\n✅ Dry run complete! Review the changes above.")
        print("   Run without --dry-run to execute migration.\n")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
