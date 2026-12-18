# EduFlow Release Management Guide
# دليل إدارة إصدارات EduFlow

## 📋 Overview / نظرة عامة

This guide describes the complete release management process for EduFlow, including versioning strategy, release procedures, and deployment artifacts.

يصف هذا الدليل عملية إدارة الإصدارات الكاملة لـ EduFlow، بما في ذلك استراتيجية الترقيم وإجراءات الإصدار وعناصر النشر.

---

## 🎯 Semantic Versioning Strategy

### Version Format / تنسيق الإصدار

EduFlow follows [Semantic Versioning 2.0.0](https://semver.org/):

```
MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]
```

Examples:
- `2.1.0` - Current stable release
- `3.0.0-beta.1` - Beta pre-release
- `2.1.5+build.123` - Build metadata

### Version Numbers / أرقام الإصدار

| Component | When to Increment | Example |
|-----------|------------------|---------|
| **MAJOR** | Breaking changes, incompatible API | `1.x.x` → `2.0.0` |
| **MINOR** | New features, backward-compatible | `2.1.x` → `2.2.0` |
| **PATCH** | Bug fixes, backward-compatible | `2.1.0` → `2.1.1` |

### Pre-release Versions / إصدارات ما قبل الإصدار

For testing and beta releases:

```
2.2.0-alpha.1    # First alpha
2.2.0-beta.1     # First beta
2.2.0-rc.1       # First release candidate
2.2.0            # Final release
```

---

## 📦 Release Types / أنواع الإصدارات

### Major Release / الإصدار الرئيسي

**When**: Quarterly (every 3 months)  
**Contains**: Breaking changes, major features  
**Testing**: Extensive QA, migration guides required

Example:
```bash
python scripts/create_release.py 3.0.0
```

### Minor Release / الإصدار الثانوي

**When**: Monthly  
**Contains**: New features, enhancements  
**Testing**: Full test suite, integration tests

Example:
```bash
python scripts/create_release.py 2.2.0
```

### Patch Release / إصدار التصحيح

**When**: Weekly or as needed  
**Contains**: Bug fixes, security patches  
**Testing**: Regression tests for affected areas

Example:
```bash
python scripts/create_release.py 2.1.1
```

---

## 🚀 Creating a Release / إنشاء إصدار

### Step-by-Step Process / عملية خطوة بخطوة

#### 1. Prepare for Release / التحضير للإصدار

```bash
# Ensure you're on main branch
git checkout main
git pull origin main

# Run all tests
pytest tests/ --cov=. --cov-report=html

# Check code quality
flake8 .
black --check .
```

#### 2. Create Release / إنشاء الإصدار

```bash
# Dry run first (recommended)
python scripts/create_release.py 2.2.0 --dry-run

# Create actual release
python scripts/create_release.py 2.2.0
```

The script will:
- ✅ Validate version format
- ✅ Run pre-release checks
- ✅ Generate release notes from Git commits
- ✅ Update CHANGELOG.md
- ✅ Update version in files
- ✅ Create release artifacts
- ✅ Create Git tag

#### 3. Push Release / دفع الإصدار

```bash
# Push Git tag
git push origin v2.2.0

# Or push all tags
git push origin --tags
```

#### 4. Create GitHub Release / إنشاء إصدار GitHub

Go to: https://github.com/YOUR_ORG/eduflo/releases/new

**Tag version**: `v2.2.0`  
**Release title**: `EduFlow v2.2.0`  
**Description**: Copy from generated release notes

---

## 📝 Release Notes Template / قالب ملاحظات الإصدار

```markdown
# EduFlow v2.2.0

## 🎉 What's New / الجديد

### Features / الميزات
- Added Swagger/OpenAPI documentation for all endpoints
- Implemented comprehensive testing framework with 80%+ coverage
- Reorganized project structure for better maintainability
- Created release management automation

### Improvements / التحسينات
- Enhanced API endpoint documentation with examples
- Improved test coverage across all modules
- Better separation of concerns in code organization

### Bug Fixes / إصلاحات الأخطاء
- Fixed validation edge cases in student enrollment
- Resolved caching layer fallback issues
- Corrected timezone handling in attendance tracking

### Documentation / التوثيق
- Added Swagger UI at /apidocs/
- Updated TESTING_GUIDE.md with comprehensive examples
- Created STRUCTURE_MIGRATION_GUIDE.md
- New RELEASE_MANAGEMENT.md guide

### Technical Details / التفاصيل التقنية
- **Minimum Python Version**: 3.9
- **Database**: SQLite (dev), MySQL (prod)
- **Breaking Changes**: None
- **Migration Required**: No

## 📦 Installation / التثبيت

```bash
# Clone repository
git clone https://github.com/YOUR_ORG/eduflo.git
cd eduflo

# Install dependencies
pip install -r requirements.txt

# Run application
python app/main.py
```

## 🧪 Testing / الاختبار

```bash
# Run full test suite
pytest tests/ --cov=. --cov-report=html

# Run specific test category
pytest -m integration
```

## 📊 Statistics / إحصائيات

- **Commits**: 47
- **Files Changed**: 23
- **Lines Added**: 2,847
- **Lines Removed**: 412
- **Test Coverage**: 82.3%

## 🙏 Contributors / المساهمون

Thanks to everyone who contributed to this release!

## 📅 Release Date / تاريخ الإصدار

March 28, 2026

---

**Full Changelog**: https://github.com/YOUR_ORG/eduflo/compare/v2.1.0...v2.2.0
```

---

## 🔧 Release Artifacts / عناصر الإصدار

### Generated Files / الملفات التي تم إنشاؤها

After running `create_release.py`, these files are created:

```
releases/
└── v2.2.0/
    ├── manifest.json          # Release metadata
    ├── openapi_spec.yaml      # OpenAPI specification
    ├── docker-images/         # Docker image exports
    └── checksums.txt          # File checksums
```

### manifest.json Example

```json
{
  "version": "2.2.0",
  "release_date": "2026-03-28T10:00:00Z",
  "git_tag": "v2.2.0",
  "artifacts": [
    "eduflo-api-2.2.0.tar.gz",
    "ai-service-2.2.0.tar.gz",
    "analytics-service-2.2.0.tar.gz"
  ],
  "checksums": {
    "eduflo-api-2.2.0.tar.gz": "sha256:abc123...",
    "openapi_spec.yaml": "sha256:def456..."
  }
}
```

---

## 🐳 Docker Release / إصدار Docker

### Building Docker Images / إنشاء صور Docker

```bash
# Build all service images
docker-compose -f docker/docker-compose.yml build

# Tag with version
docker tag eduflo-api:latest eduflo-api:v2.2.0
docker tag ai-service:latest ai-service:v2.2.0

# Push to registry
docker push eduflo-api:v2.2.0
docker push ai-service:v2.2.0
```

### Docker Compose Version Update

Update `docker/docker-compose.yml`:

```yaml
services:
  eduflo-api:
    image: your-org/eduflo-api:v2.2.0  # Update version
    # ... rest of config
```

---

## 📊 Release Checklist / قائمة التحقق من الإصدار

### Pre-Release / قبل الإصدار

- [ ] All tests passing (`pytest tests/`)
- [ ] Code coverage ≥ 80%
- [ ] No critical bugs in issue tracker
- [ ] Documentation updated
- [ ] CHANGELOG.md entries added
- [ ] Git working tree clean
- [ ] Main branch up to date
- [ ] Dependencies up to date
- [ ] Security scan passed
- [ ] Performance benchmarks acceptable

### Release Day / يوم الإصدار

- [ ] Run release creation script
- [ ] Review generated release notes
- [ ] Verify all artifacts created
- [ ] Push Git tag
- [ ] Create GitHub release
- [ ] Upload release artifacts
- [ ] Update documentation website
- [ ] Notify team members
- [ ] Deploy to staging environment
- [ ] Smoke test in staging

### Post-Release / بعد الإصدار

- [ ] Deploy to production
- [ ] Monitor error logs
- [ ] Check performance metrics
- [ ] Update user documentation
- [ ] Announce release to users
- [ ] Create release blog post (if major)
- [ ] Archive old documentation
- [ ] Update demo environment

---

## 🔍 Quality Gates / بوابات الجودة

### Automated Checks / الفحوصات الآلية

GitHub Actions automatically runs:

```yaml
✓ Lint with flake8
✓ Code style check with black
✓ Type checking with mypy
✓ Test suite with coverage
✓ Security scan with bandit
✓ Dependency vulnerability check
✓ Docker build verification
```

### Manual Verification / التحقق اليدوي

```bash
# Verify Swagger UI loads
curl http://localhost:8000/apidocs/

# Check health endpoint
curl http://localhost:8000/api/health

# Test authentication
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'

# Verify API response time < 200ms
ab -n 1000 -c 10 http://localhost:8000/api/health
```

---

## 🚨 Hotfix Process / عملية الإصلاح العاجل

### For Critical Production Issues

1. **Create hotfix branch**:
   ```bash
   git checkout -b hotfix/issue-description main
   ```

2. **Fix the issue**:
   - Minimal changes only
   - Add regression test
   - Document the fix

3. **Create patch release**:
   ```bash
   python scripts/create_release.py 2.1.1
   ```

4. **Fast-track deployment**:
   - Skip monthly release cycle
   - Deploy immediately after testing
   - Notify all stakeholders

---

## 📈 Release Metrics / مقاييس الإصدار

### Track These Metrics / تتبع هذه المقاييس

| Metric | Target | Tool |
|--------|--------|------|
| Test Coverage | ≥ 80% | pytest-cov |
| Code Quality | Grade A | SonarQube |
| Build Time | < 10 min | GitHub Actions |
| Deployment Time | < 5 min | Docker Compose |
| Rollback Time | < 2 min | Kubernetes |
| Mean Time to Recovery | < 1 hour | Monitoring |

---

## 🎓 Best Practices / أفضل الممارسات

### DO ✅

- Follow semantic versioning strictly
- Write descriptive release notes
- Test thoroughly before release
- Keep releases atomic and focused
- Document breaking changes prominently
- Provide migration guides
- Maintain changelog religiously
- Automate repetitive tasks

### DON'T ❌

- Don't release on Fridays (unless urgent)
- Don't skip testing to meet deadlines
- Don't include untested features
- Don't forget to update documentation
- Don't ignore failing CI checks
- Don't release without code review
- Don't mix unrelated changes
- Don't skip pre-release checks

---

## 🔗 Integration with CI/CD / التكامل مع CI/CD

### GitHub Actions Workflow

`.github/workflows/release.yml`:

```yaml
name: Create Release

on:
  push:
    tags:
      - 'v*.*.*'

jobs:
  release:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v4
    
    - name: Set up Python
      uses: actions/setup-python@v5
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
    
    - name: Run tests
      run: |
        pytest tests/ --cov=. --cov-report=xml
    
    - name: Build Docker images
      run: |
        docker-compose build
    
    - name: Create Release
      uses: softprops/action-gh-release@v1
      with:
        generate_release_notes: true
        draft: true
      env:
        GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

---

## 📚 Additional Resources / موارد إضافية

### Internal Documents / الوثائق الداخلية

- `CHANGELOG.md` - Complete change history
- `scripts/create_release.py` - Release automation script
- `.github/workflows/release.yml` - CI/CD configuration
- `docker/docker-compose.yml` - Docker configuration

### External Tools / الأدوات الخارجية

- [Semantic Versioning Calculator](https://semver.org/)
- [Keep a Changelog](https://keepachangelog.com/)
- [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github)
- [Conventional Commits](https://www.conventionalcommits.org/)

---

## 🆘 Troubleshooting / استكشاف الأخطاء

### Issue: Release script fails validation

**Solution**: Check version format matches semver:
```bash
# Valid
2.2.0
3.0.0-beta.1
1.0.0+build.456

# Invalid
2.2
v2.2.0  # Remove 'v' prefix or keep consistently
latest
```

### Issue: Tests fail during release

**Solution**: 
1. Fix failing tests first
2. Or use `--skip-tests` flag (not recommended)
3. Consider delaying release until tests pass

### Issue: Git tag already exists

**Solution**:
```bash
# List existing tags
git tag -l

# Delete local tag
git tag -d v2.2.0

# Delete remote tag
git push origin :refs/tags/v2.2.0

# Recreate
python scripts/create_release.py 2.2.0
```

---

**Last Updated**: March 28, 2026  
**Version**: 1.0.0  
**Maintained By**: EduFlow Development Team
