# EduFlow Quick Start Guide
# دليل البداية السريعة لـ EduFlow

## 🚀 Get Started in 5 Minutes / ابدأ في 5 دقائق

### Prerequisites / المتطلبات

- Python 3.9+
- pip (Python package manager)
- Git (optional, for version control)

---

## ⚡ Installation / التثبيت

```bash
# 1. Navigate to project directory
cd "c:\Users\Milano\Desktop\EduFlow oficc"

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
python server.py

# 4. Open browser
http://localhost:8000
```

---

## 🧪 Run Tests / تشغيل الاختبارات

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest --cov=. --cov-report=html

# View coverage report
# Open: htmlcov/index.html
```

---

## 📚 Access Documentation / الوصول إلى التوثيق

### After Installing Swagger Dependencies:

```bash
# Install Swagger dependencies
pip install flasgger PyYAML jsonschema

# Start server
python server.py

# Access Swagger UI
http://localhost:8000/apidocs/
```

---

## 📋 What Was Delivered / ما تم تسليمه

### ✅ Task 1: Comprehensive Testing Framework
- New test files in `tests/unit/` and `tests/integration/`
- Test coverage target: 80%+
- Complete testing guide: [`TESTING_GUIDE.md`](TESTING_GUIDE.md)

### ✅ Task 2: Project Structure Reorganization
- Migration script: [`scripts/migrate_project_structure.py`](scripts/migrate_project_structure.py)
- Migration guide: [`STRUCTURE_MIGRATION_GUIDE.md`](STRUCTURE_MIGRATION_GUIDE.md)

### ✅ Task 3: Swagger/OpenAPI Documentation
- Swagger config: [`app/config/swagger_config.py`](app/config/swagger_config.py)
- Integration guide: [`SWAGGER_INTEGRATION_GUIDE.md`](SWAGGER_INTEGRATION_GUIDE.md)
- Example routes: [`app/routes/swagger_examples.py`](app/routes/swagger_examples.py)

### ✅ Task 4: Release Management System
- Release script: [`scripts/create_release.py`](scripts/create_release.py)
- Release guide: [`RELEASE_MANAGEMENT.md`](RELEASE_MANAGEMENT.md)
- GitHub template: [`.github/RELEASE_TEMPLATE.md`](.github/RELEASE_TEMPLATE.md)

---

## 🎯 Next Steps / الخطوات التالية

### Option 1: Run Tests First / تشغيل الاختبارات أولاً

```bash
# Verify everything works
pytest tests/ --cov=.
```

### Option 2: Create Your First Release / إنشاء أول إصدار

```bash
# Dry run
python scripts/create_release.py 2.2.0 --dry-run

# Create actual release
python scripts/create_release.py 2.2.0

# Push to GitHub
git push origin v2.2.0
```

### Option 3: Migrate Project Structure / هيكلة المشروع

```bash
# Preview migration
python scripts/migrate_project_structure.py --dry-run

# Execute migration
python scripts/migrate_project_structure.py

# Update imports manually (see STRUCTURE_MIGRATION_GUIDE.md)
```

### Option 4: Enable Swagger Documentation / تفعيل Swagger

```python
# Add to server.py or app/main.py:
from flasgger import Swagger

# Initialize after creating Flask app
Swagger(app, config={
    "openapi": "3.0.0",
    "info": {"title": "EduFlow API", "version": "2.2.0"}
})
```

Then access at: http://localhost:8000/apidocs/

---

## 📖 Read More / اقرأ المزيد

| Guide | Description | Link |
|-------|-------------|------|
| **Testing Guide** | Complete testing documentation | [`TESTING_GUIDE.md`](TESTING_GUIDE.md) |
| **Structure Guide** | Project reorganization guide | [`STRUCTURE_MIGRATION_GUIDE.md`](STRUCTURE_MIGRATION_GUIDE.md) |
| **Swagger Guide** | API documentation integration | [`SWAGGER_INTEGRATION_GUIDE.md`](SWAGGER_INTEGRATION_GUIDE.md) |
| **Release Guide** | Release management system | [`RELEASE_MANAGEMENT.md`](RELEASE_MANAGEMENT.md) |
| **Summary** | Complete task summary | [`DEVELOPMENT_TASKS_COMPLETION_SUMMARY.md`](DEVELOPMENT_TASKS_COMPLETION_SUMMARY.md) |

---

## 🆘 Troubleshooting / استكشاف الأخطاء

### Issue: Module not found errors / أخطاء وحدة غير موجودة

```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

### Issue: Tests failing / فشل الاختبارات

```bash
# Run specific test file
pytest tests/test_validation.py -v

# Run with more output
pytest -v -s
```

### Issue: Server won't start / الخادم لا يعمل

```bash
# Check if port is in use
netstat -ano | findstr :8000

# Use different port
python server.py --port 8001
```

---

## 📞 Support / الدعم

- **Documentation**: See guides listed above
- **Issues**: Check existing documentation files
- **Examples**: See `app/routes/swagger_examples.py`

---

## ✅ Verification Checklist / قائمة التحقق

After setup, verify:

- [ ] Server starts successfully at http://localhost:8000
- [ ] Health endpoint responds: http://localhost:8000/api/health
- [ ] Tests run: `pytest tests/ -v`
- [ ] Coverage report generated: `htmlcov/index.html`
- [ ] Documentation accessible (if Swagger installed)

---

**Ready to go! 🎉**  
**جاهز للانطلاق!**

---

**Last Updated**: March 28, 2026  
**Version**: 2.1.0
