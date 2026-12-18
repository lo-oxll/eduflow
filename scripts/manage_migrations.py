"""
Database Migration Management Script
Handles Alembic migrations for EduFlow
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def run_command(command):
    """Run alembic command"""
    print(f"\n🔄 Running: {command}\n")
    os.system(command)


def init_alembic():
    """Initialize alembic in the project"""
    print("🔧 Initializing Alembic...")
    run_command("alembic init alembic")
    print("✅ Alembic initialized successfully!")


def autogenerate_migration(message="auto migration"):
    """Autogenerate migration from model changes"""
    print(f"📝 Generating migration: {message}")
    run_command(f'alembic revision --autogenerate -m "{message}"')
    print("✅ Migration generated!")


def apply_migrations():
    """Apply all pending migrations"""
    print("⬆️  Applying migrations...")
    run_command("alembic upgrade head")
    print("✅ Migrations applied!")


def rollback(steps=1):
    """Rollback migrations"""
    print(f"⬇️  Rolling back {steps} migration(s)...")
    run_command(f"alembic downgrade -{steps}")
    print("✅ Rollback complete!")


def show_history():
    """Show migration history"""
    print("📜 Migration History:\n")
    run_command("alembic history -v")


def show_current():
    """Show current migration version"""
    print("📍 Current Version:")
    run_command("alembic current")


def create_new_migration(message="new migration"):
    """Create new empty migration"""
    print(f"📝 Creating new migration: {message}")
    run_command(f'alembic revision -m "{message}"')
    print("✅ Migration created!")


def help():
    """Show help"""
    print("""
╔══════════════════════════════════════════════════╗
║     EduFlow Database Migration Manager           ║
╚══════════════════════════════════════════════════╝

Usage:
    python scripts/manage_migrations.py [command]

Commands:
    init          Initialize Alembic
    generate      Autogenerate migration from models
    apply         Apply all pending migrations
    rollback      Rollback migrations (default: 1 step)
    history       Show migration history
    current       Show current version
    new           Create new empty migration
    help          Show this help

Examples:
    python scripts/manage_migrations.py init
    python scripts/manage_migrations.py generate "add student table"
    python scripts/manage_migrations.py apply
    python scripts/manage_migrations.py rollback 2
    python scripts/manage_migrations.py history

Notes:
    - Make sure to review auto-generated migrations before applying
    - Always backup your database before running migrations
    - For production, use MySQL or PostgreSQL connection string
    """)


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        help()
        return
    
    command = sys.argv[1]
    
    if command == "init":
        init_alembic()
    
    elif command == "generate":
        message = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "auto migration"
        autogenerate_migration(message)
    
    elif command == "apply":
        apply_migrations()
    
    elif command == "rollback":
        steps = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        rollback(steps)
    
    elif command == "history":
        show_history()
    
    elif command == "current":
        show_current()
    
    elif command == "new":
        message = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "new migration"
        create_new_migration(message)
    
    elif command == "help":
        help()
    
    else:
        print(f"❌ Unknown command: {command}")
        print("\nUse 'python scripts/manage_migrations.py help' for usage information.")
        sys.exit(1)


if __name__ == "__main__":
    main()
