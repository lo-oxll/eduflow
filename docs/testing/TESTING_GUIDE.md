# EduFlow Testing Guide
# دليل الاختبار لـ EduFlow

## 📋 Overview / نظرة عامة

This document provides comprehensive guidance for running tests, understanding the test structure, and maintaining test quality in the EduFlow project.

توفر هذه الوثيقة إرشادات شاملة لتشغيل الاختبارات وفهم هيكل الاختبار والحفاظ على جودة الاختبار في مشروع EduFlow.

---

## 🎯 Testing Strategy / استراتيجية الاختبار

### Test Pyramid / هرم الاختبار

```
        E2E Tests (10%)
      /¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯\
     / Integration (30%) \
    /¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯\
   /    Unit Tests (60%)   \
  /_________________________\
```

### Coverage Targets / أهداف التغطية

- **Unit Tests**: 80%+ coverage
- **Integration Tests**: 60%+ coverage
- **Critical Paths**: 100% coverage
- **Overall Target**: 75%+ minimum

---

## 📁 Test Structure / هيكل الاختبار

```
tests/
├── __init__.py
├── conftest.py              # Shared fixtures and configuration
├── unit/                    # Unit tests
│   ├── test_database.py     # Database operations
│   ├── test_validation.py   # Validation logic
│   ├── test_auth.py         # Authentication
│   ├── test_utils.py        # Utility functions
│   ├── test_security.py     # Security features
│   └── test_cache.py        # Caching layer
├── integration/             # Integration tests
│   ├── test_api_endpoints.py # API endpoint tests
│   ├── test_services.py     # Service layer tests
│   ├── test_database.py     # Database integration
│   └── test_workflow.py     # Workflow tests
├── e2e/                     # End-to-end tests
│   ├── test_student_workflow.py
│   ├── test_teacher_workflow.py
│   └── test_admin_workflow.py
└── fixtures/                # Test data fixtures
    ├── sample_students.json
    ├── sample_schools.json
    └── sample_teachers.json
```

---

## 🚀 Running Tests / تشغيل الاختبارات

### Quick Start / بداية سريعة

```bash
# Run all tests with coverage
pytest --cov=. --cov-report=html

# Run tests with detailed output
pytest -v --cov=. --cov-report=term-missing

# Run specific test file
pytest tests/unit/test_validation.py -v

# Run specific test class
pytest tests/unit/test_validation.py::TestStudentValidation -v

# Run specific test function
pytest tests/unit/test_validation.py::TestStudentValidation::test_validate_student_name -v
```

### Test Markers / علامات الاختبار

Use markers to run specific test categories:

```bash
# Run only unit tests
pytest -m unit -v

# Run only integration tests
pytest -m integration -v

# Run only security tests
pytest -m security -v

# Run only database tests
pytest -m database -v

# Skip slow tests
pytest -m "not slow" -v

# Run smoke tests for quick verification
pytest -m smoke -v
```

### Available Markers / العلامات المتاحة

- `unit` - Unit tests
- `integration` - Integration tests
- `e2e` - End-to-end tests
- `database` - Requires database
- `api` - API endpoint tests
- `auth` - Authentication tests
- `security` - Security-related tests
- `validation` - Data validation tests
- `slow` - Slow running tests
- `smoke` - Quick verification tests

---

## 📊 Coverage Reports / تقارير التغطية

### Generate Coverage Reports / إنشاء تقارير التغطية

```bash
# Terminal report
pytest --cov=. --cov-report=term-missing

# HTML report (opens in browser)
pytest --cov=. --cov-report=html
# Open: htmlcov/index.html

# XML report (for CI/CD)
pytest --cov=. --cov-report=xml
# Output: coverage.xml

# All formats
pytest --cov=. --cov-report=term-missing --cov-report=html --cov-report=xml
```

### Coverage Thresholds / عتبات التغطية

Configure minimum coverage in `pytest.ini`:

```ini
[tool:pytest]
addopts = 
    --cov-fail-under=80  # Fail if coverage < 80%
```

### View Coverage Summary / عرض ملخص التغطية

```bash
# Show missing lines
pytest --cov=. --cov-report=term-missing

# Show coverage by module
coverage report -m

# Show coverage in browser
coverage html
```

---

## 🔧 Test Configuration / إعدادات الاختبار

### pytest.ini Configuration / إعدادات pytest.ini

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = 
    -v
    --strict-markers
    --cov=.
    --cov-report=term-missing
    --cov-report=html
    --cov-report=xml
    --maxfail=1
    --tb=short

markers =
    unit: Unit tests
    integration: Integration tests
    database: Database tests
    api: API tests
    auth: Authentication tests
    security: Security tests
    validation: Validation tests
    slow: Slow tests
    smoke: Smoke tests

asyncio_mode = auto
filterwarnings =
    ignore::DeprecationWarning
```

### Environment Variables / متغيرات البيئة

Set these for testing:

```bash
# Development/Testing
export TESTING=true
export DEBUG=false
export DATABASE_URL=sqlite:///:memory:
export JWT_SECRET=test-secret-key
export REDIS_URL=redis://localhost:6379
```

Or use `.env.test` file:

```bash
TESTING=true
DEBUG=false
DATABASE_URL=sqlite:///:memory:
JWT_SECRET=test-secret-key-for-testing
REDIS_URL=redis://localhost:6379
```

---

## 🏗️ Writing Tests / كتابة الاختبارات

### Test File Template / قالب ملف الاختبار

```python
"""
Unit tests for [module name]
اختبارات وحدة لـ [اسم الوحدة]
"""
import pytest
from unittest.mock import Mock, patch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


class TestClassName:
    """اختبارات [وصف الفئة]"""
    
    @pytest.fixture
    def mock_dependency(self):
        """Setup mock dependency"""
        with patch('module.Dependency') as MockDep:
            yield MockDep
    
    @pytest.mark.unit
    def test_feature_success(self, mock_dependency):
        """Test successful feature execution"""
        # Arrange
        input_data = {'key': 'value'}
        expected_output = {'result': 'success'}
        
        # Act
        result = function_under_test(input_data)
        
        # Assert
        assert result == expected_output
    
    @pytest.mark.unit
    def test_feature_failure(self, mock_dependency):
        """Test feature failure handling"""
        # Arrange
        invalid_input = {'key': None}
        
        # Act & Assert
        with pytest.raises(ValueError):
            function_under_test(invalid_input)
```

### Best Practices / أفضل الممارسات

#### DO ✅

- Use descriptive test names: `test_create_student_with_valid_data()`
- Follow AAA pattern: Arrange, Act, Assert
- Keep tests independent and isolated
- Use fixtures for common setup
- Test edge cases and error conditions
- Write both positive and negative tests
- Mock external dependencies
- Use parametrize for multiple scenarios

#### DON'T ❌

- Don't test implementation details
- Don't write interdependent tests
- Don't skip cleanup (use fixtures)
- Don't test with real databases in unit tests
- Don't write overly complex tests (simplify code instead)
- Don't ignore failing tests

---

## 🧪 Test Examples / أمثلة الاختبار

### Unit Test Example / مثال اختبار الوحدة

```python
@pytest.mark.unit
@pytest.mark.validation
def test_validate_student_email():
    """Test email validation for students"""
    from validation import validate_email
    
    # Valid emails
    assert validate_email('student@school.edu') is True
    assert validate_email('parent@example.com') is True
    
    # Invalid emails
    assert validate_email('invalid-email') is False
    assert validate_email('@missing-local.com') is False
    assert validate_email('missing-domain@') is False
```

### Integration Test Example / مثال اختبار التكامل

```python
@pytest.mark.integration
@pytest.mark.api
def test_create_student_endpoint(client, admin_token):
    """Test creating student via API endpoint"""
    # Arrange
    student_data = {
        'full_name': 'Ahmed Mohamed',
        'date_of_birth': '2015-05-15',
        'grade': '5',
        'school_id': 1
    }
    
    # Act
    response = client.post(
        '/api/school/1/student',
        json=student_data,
        headers={'Authorization': f'Bearer {admin_token}'}
    )
    
    # Assert
    assert response.status_code == 201
    assert response.json['success'] is True
    assert 'student_id' in response.json['data']
```

### Parametrized Test Example / مثال الاختبار المعمم

```python
@pytest.mark.unit
@pytest.mark.validation
@pytest.mark.parametrize("email,expected", [
    ('valid@school.edu', True),
    ('parent@example.com', True),
    ('invalid-email', False),
    ('@missing-local.com', False),
    ('missing-domain@', False),
    ('spaces in@email.com', False),
])
def test_email_validation_parametrized(email, expected):
    """Test email validation with multiple cases"""
    from validation import validate_email
    assert validate_email(email) == expected
```

---

## 🔄 CI/CD Integration / تكامل CI/CD

### GitHub Actions / إجراءات GitHub

Tests run automatically on:
- Push to `main` or `develop` branches
- Pull requests

View results at: https://github.com/your-org/eduflo/actions

### Local Pre-commit Hooks / خطاطيف ما قبل الالتزام

```bash
# Install pre-commit hooks
pre-commit install

# Run hooks manually
pre-commit run --all-files

# Run tests before commit
pytest --cov=. --cov-fail-under=80
```

---

## 🐛 Debugging Tests / تصحيح الأخطاء

### Verbose Output / إخراج مفصل

```bash
# Show full test output
pytest -v -s

# Print statements during test
pytest -s tests/test_file.py::test_function

# Show local variables on failure
pytest --showlocals
```

### Debug Specific Test / تصحيح اختبار محدد

```bash
# Run single test with pdb (Python debugger)
pytest --pdb tests/test_file.py::test_function

# Stop on first failure
pytest -x

# Run last failed tests
pytest --lf
```

---

## 📈 Performance Testing / اختبار الأداء

### Load Testing with Locust / اختبار الحمل مع Locust

```bash
# Start Locust web UI
locust -f tests/performance/locustfile.py

# Run headless load test
locust -f tests/performance/locustfile.py --headless -u 100 -r 10 --run-time 5m
```

### Benchmark Tests / اختبارات المعيارية

```bash
# Run benchmark tests
pytest --benchmark-only tests/performance/test_benchmarks.py

# Compare with previous runs
pytest --benchmark-compare tests/performance/test_benchmarks.py
```

---

## 🎓 Test Maintenance / صيانة الاختبارات

### When to Update Tests / متى يتم تحديث الاختبارات

Update tests when:
- ✅ Adding new features
- ✅ Fixing bugs
- ✅ Refactoring code
- ✅ Changing business logic
- ✅ Performance optimization

### Test Debt Management / إدارة ديون الاختبار

- Review test coverage monthly
- Remove duplicate tests
- Update outdated fixtures
- Document complex test scenarios
- Keep test data realistic

---

## 📚 Additional Resources / موارد إضافية

### Documentation / الوثائق

- [pytest Documentation](https://docs.pytest.org/)
- [Coverage.py Guide](https://coverage.readthedocs.io/)
- [Mock Library](https://docs.python.org/3/library/unittest.mock.html)
- [pytest-cov Plugin](https://pytest-cov.readthedocs.io/)

### Internal Documents / الوثائق الداخلية

- `API_DOCUMENTATION.md` - API endpoint reference
- `DEVELOPER_QUICKSTART.md` - Developer setup guide
- `CONTRIBUTING.md` - Contribution guidelines

---

## 🆘 Troubleshooting / استكشاف الأخطاء

### Common Issues / المشاكل الشائعة

**Issue**: Tests fail with import errors  
**Solution**: Ensure `sys.path` includes parent directory

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
```

**Issue**: Database connection errors  
**Solution**: Use in-memory SQLite for unit tests

```python
TEST_DB_URL = 'sqlite:///:memory:'
```

**Issue**: Coverage below threshold  
**Solution**: Add tests for uncovered modules

```bash
# Identify uncovered files
coverage report -m | grep "0%\"
```

---

## 📊 Coverage Dashboard / لوحة معلومات التغطية

### Current Coverage Status / حالة التغطية الحالية

| Module | Coverage | Target | Status |
|--------|----------|--------|---------|
| Validation | 85% | 80% | ✅ |
| Authentication | 82% | 80% | ✅ |
| Database | 78% | 80% | ⚠️ |
| Services | 75% | 80% | ⚠️ |
| API Routes | 70% | 80% | ⚠️ |
| **Overall** | **78%** | **80%** | ⚠️ |

### Improving Coverage / تحسين التغطية

1. Run coverage report to identify gaps
2. Add tests for uncovered functions
3. Test edge cases and error handlers
4. Include integration tests for workflows
5. Add E2E tests for critical paths

---

**Last Updated**: March 28, 2026  
**Version**: 1.0.0  
**Maintained By**: EduFlow Development Team
