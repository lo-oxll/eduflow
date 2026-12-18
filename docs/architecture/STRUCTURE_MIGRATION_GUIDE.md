# Project Structure Migration Guide
# دليل هيكلة المشروع

## 📋 Overview / نظرة عامة

This guide details the migration from flat structure to organized `app/` directory structure.

يوضح هذا الدليل الهجرة من الهيكل المسطح إلى هيكل مجلد `app/` المنظم.

---

## 🎯 Current Structure (Before Migration)

```
EduFlow oficc/
├── server.py                 # Main application (ROOT)
├── database.py               # Database operations (ROOT)
├── auth.py                   # Authentication (ROOT)
├── cache.py                  # Caching layer (ROOT)
├── security.py               # Security middleware (ROOT)
├── utils.py                  # Utilities (ROOT)
├── validation.py             # Validation (ROOT)
├── services.py               # Business logic (ROOT)
├── tests/                    # Tests
├── app/                      # Partial structure exists
└── ...
```

## 📁 Target Structure (After Migration)

```
EduFlow oficc/
├── app/                      # Main application package
│   ├── main.py              # Main Flask application (was server.py)
│   ├── models/              # Data models
│   │   ├── database.py      # Database operations
│   │   └── helpers.py       # Database helpers
│   ├── middleware/          # Middleware components
│   │   ├── auth.py          # Authentication
│   │   ├── cache.py         # Caching layer
│   │   ├── security.py      # Security middleware
│   │   └── performance.py   # Performance monitoring
│   ├── utils/               # Utility functions
│   │   ├── helpers.py       # General utilities
│   │   ├── validation.py    # Validation framework
│   │   ├── validation_helpers.py
│   │   └── logging.py       # Logging system
│   ├── services/            # Business logic
│   │   └── business_logic.py
│   ├── routes/              # API routes
│   ├── templates/           # HTML templates
│   └── static/              # Static files
├── tests/                   # Test suite
├── scripts/                 # Utility scripts
├── services/                # Microservices
├── docker/                  # Docker configuration
├── public/                  # Public assets
└── requirements.txt         # Dependencies
```

---

## 🔄 Migration Process

### Step 1: Backup Project / احتياط المشروع

```bash
# Create manual backup
mkdir backups
cp server.py database.py auth.py cache.py security.py backups/
cp utils.py validation.py services.py requirements.txt backups/
```

### Step 2: Run Migration Script / تشغيل سكريبت الهجرة

```bash
# Dry run (preview)
python scripts/migrate_project_structure.py --dry-run

# Execute migration
python scripts/migrate_project_structure.py
```

### Step 3: Update Imports / تحديث عمليات الاستيراد

#### In Test Files / في ملفات الاختبار

**Before:**
```python
from server import app
from database import create_student
from auth import generate_token
```

**After:**
```python
from app.main import app
from app.models.database import create_student
from app.middleware.auth import generate_token
```

#### In Service Files / في ملفات الخدمة

**Before:**
```python
from database import get_student_by_id
from utils import sanitize_input
```

**After:**
```python
from app.models.database import get_student_by_id
from app.utils.helpers import sanitize_input
```

#### In Main Application / في التطبيق الرئيسي

**Before:**
```python
from database import db, init_db
from auth import token_required
from cache import cached
```

**After:**
```python
from app.models.database import db, init_db
from app.middleware.auth import token_required
from app.middleware.cache import cached
```

---

## 📝 File Migration Map

| Source File | Destination | Purpose |
|------------|-------------|---------|
| `server.py` | `app/main.py` | Main Flask application |
| `database.py` | `app/models/database.py` | Database operations |
| `auth.py` | `app/middleware/auth.py` | Authentication & JWT |
| `cache.py` | `app/middleware/cache.py` | Redis caching layer |
| `security.py` | `app/middleware/security.py` | Security middleware |
| `performance.py` | `app/middleware/performance.py` | Performance monitoring |
| `utils.py` | `app/utils/helpers.py` | Utility functions |
| `validation.py` | `app/utils/validation.py` | Validation framework |
| `validation_helpers.py` | `app/utils/validation_helpers.py` | Validation utilities |
| `services.py` | `app/services/business_logic.py` | Business logic |
| `database_helpers.py` | `app/models/helpers.py` | Database helpers |
| `edufloiw_logging.py` | `app/utils/logging.py` | Logging system |

---

## 🔧 Post-Migration Tasks

### 1. Update Import Paths in All Files

Search and replace in all Python files:

```bash
# Using sed (Linux/Mac)
find . -name "*.py" -type f -exec sed -i 's/from server import/from app.main import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from database import/from app.models.database import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from auth import/from app.middleware.auth import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from cache import/from app.middleware.cache import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from utils import/from app.utils.helpers import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from validation import/from app.utils.validation import/g' {} \;
find . -name "*.py" -type f -exec sed -i 's/from services import/from app.services.business_logic import/g' {} \;
```

### 2. Update Test Configuration

Update `tests/conftest.py`:

```python
# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import from new location
from app.main import create_app
from app.models.database import db
```

### 3. Update Main Entry Point

If you have a start script, update it:

**Before (start_server.bat):**
```batch
python server.py
```

**After:**
```batch
python app/main.py
```

Or better, create a CLI entry point:

```python
#!/usr/bin/env python
"""EduFlow Application Entry Point"""
from app.main import app

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8000)
```

### 4. Update Requirements

Ensure `requirements.txt` is in root or copied to `app/`:

```bash
# Root requirements.txt (recommended)
# Contains all dependencies

# OR

# app/requirements.txt (if using Docker)
# Used by Dockerfile.eduflow-api
```

---

## ✅ Verification Checklist

After migration, verify:

- [ ] All files moved successfully
- [ ] Directory structure created
- [ ] `__init__.py` files in all packages
- [ ] Import statements updated in all files
- [ ] Tests run successfully: `pytest tests/ -v`
- [ ] Application starts: `python app/main.py`
- [ ] API endpoints respond
- [ ] Database connections work
- [ ] Caching layer functional
- [ ] Authentication works

---

## 🐛 Troubleshooting

### Issue: ModuleNotFoundError: No module named 'server'

**Solution:** Update imports to use new structure:
```python
# Old
from server import app

# New
from app.main import app
```

### Issue: ImportError: cannot import name 'db' from 'app.models.database'

**Solution:** Check that `db` is properly exported in `app/models/__init__.py`:
```python
from app.models.database import db, init_db

__all__ = ['db', 'init_db']
```

### Issue: Tests fail after migration

**Solution:** Update test imports in `conftest.py` and test files:
```python
# In conftest.py
from app.main import create_app
from app.models.database import db
```

---

## 📚 Additional Resources

- **Migration Script**: `scripts/migrate_project_structure.py`
- **Testing Guide**: `TESTING_GUIDE.md`
- **Developer Quickstart**: `DEVELOPER_QUICKSTART.md`
- **API Documentation**: `API_DOCUMENTATION.md`

---

## 🎓 Best Practices

### DO ✅

- Keep `requirements.txt` in root for easy dependency management
- Use `__init__.py` to expose public API from packages
- Update all documentation with new import paths
- Run full test suite after migration
- Commit migration in separate commit from feature work

### DON'T ❌

- Don't keep old files in root (remove after successful migration)
- Don't mix old and new import styles
- Don't forget to update CI/CD configuration
- Don't skip running tests after migration

---

**Migration Date**: March 28, 2026  
**Version**: 1.0.0  
**Status**: Ready for Execution
