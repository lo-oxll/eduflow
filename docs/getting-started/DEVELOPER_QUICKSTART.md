# 🚀 دليل التطوير السريع - EduFlow Developer Quickstart

## ⚡ البدء السريع (5 دقائق)

### 1. تثبيت المتطلبات
```bash
# تثبيت Python packages
pip install -r requirements.txt

# تثبيت dependencies للخدمات الإضافية
cd services/whatsapp-bot && npm install
```

### 2. إعداد البيئة
```bash
# نسخ ملف البيئة
cp .env.example .env

# تعديل القيم في .env
# على الأقل غيّر:
# JWT_SECRET=your-secret-key-here
# MYSQL_PASSWORD=your-password
```

### 3. تشغيل قاعدة البيانات
```bash
# خيار 1: SQLite (للتطوير السريع)
# لا حاجة لأي شيء - سيتم الإنشاء تلقائياً

# خيار 2: MySQL + Redis (مع Docker - للإنتاج)
cd docker
docker-compose up -d mysql redis
```

### 4. تشغيل التطبيق
```bash
# الطريقة 1: مباشرة
python server.py

# الطريقة 2: باستخدام bat file (Windows)
start_eduflo.bat

# الطريقة 3: مع جميع الخدمات (Docker)
cd docker
docker-compose up -d
```

### 5. ملء قاعدة البيانات ببيانات تجريبية
```bash
# إنشاء بيانات وهمية للاختبار
python scripts/seed_data.py
```

---

## 🧪 اختبار التطبيق

### تشغيل الاختبارات
```bash
# كل الاختبارات
pytest

# مع coverage
pytest --cov=. --cov-report=html

# اختبار محدد
pytest tests/test_utils.py -v

# فتح تقرير coverage
open htmlcov/index.html
```

### اختبار APIs
```bash
# Health check
curl http://localhost:8000/health

# Get students (بدون authentication)
curl http://localhost:8000/api/students

# Get students (مع authentication)
curl http://localhost:8000/api/v1/students \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

---

## 📦 هيكل المشروع الجديد

```
EduFlow/
├── app/                          # الكود الرئيسي المنظم
│   ├── routes/                   # API endpoints
│   ├── models/                   # Database models
│   ├── services/                 # Business logic
│   ├── utils/                    # Utility functions
│   └── middleware/               # Request middleware
│
├── services/                     # Microservices
│   ├── ai-service/              # AI و Machine Learning
│   ├── analytics-service/       # Analytics و Reporting
│   ├── notification-service/    # Email/SMS/Push
│   └── whatsapp-bot/            # WhatsApp integration
│
├── tests/                        # Test suite
│   ├── test_utils.py
│   ├── test_auth.py
│   └── conftest.py
│
├── scripts/                      # Utility scripts
│   ├── backup_database.py       # Database backup
│   └── seed_data.py             # Seed sample data
│
├── docker/                       # Docker configuration
│   ├── docker-compose.yml
│   ├── Dockerfile.*
│   └── nginx.conf
│
├── public/                       # Frontend files
│   ├── assets/
│   └── *.html
│
├── uploads/                      # File uploads
├── backups/                      # Database backups (auto-created)
└── logs/                         # Application logs (auto-created)
```

---

## 🔧 أدوات التطوير

### 1. Database Management
```bash
# Backup قاعدة البيانات
python scripts/backup_database.py backup

# عرض النسخ الاحتياطية
python scripts/backup_database.py list

# ملء قاعدة البيانات ببيانات تجريبية
python scripts/seed_data.py
```

### 2. Code Quality
```bash
# فحص الأخطاء
flake8 .

# تنسيق الكود
black .

# فحص الأنواع
mypy --ignore-missing-imports .
```

### 3. Performance Monitoring
```bash
# تشغيل مع monitoring
python -m cProfile -o output.prof server.py

# تحليل الأداء
# استخدم snakeviz أو py-spy
```

---

## 🐛 Debugging

### Log Files
```bash
# عرض logs
tail -f logs/eduflo.log

# عرض error logs فقط
grep ERROR logs/eduflo.log | tail -f
```

### Debug Mode
في `.env`:
```bash
DEBUG=True
FLASK_ENV=development
LOG_LEVEL=DEBUG
```

### Database Debugging
```python
# في database.py أو أي ملف
import logging
logging.basicConfig(level=logging.DEBUG)

# سترى جميع استعلامات SQL
```

---

## 🚀 النشر والإنتاج

### 1. Docker Deployment
```bash
cd docker

# بناء وتشغيل جميع الخدمات
docker-compose up -d --build

# عرض الحالة
docker-compose ps

# عرض logs
docker-compose logs -f eduflo-api

# إيقاف
docker-compose down
```

### 2. Production Checklist
- [ ] تغيّر `JWT_SECRET` إلى قيمة قوية
- [ ] ضبط `DEBUG=False`
- [ ] استخدام MySQL بدلاً من SQLite
- [ ] تفعيل Redis caching
- [ ] ضبط CORS origins
- [ ] تفعيل HTTPS
- [ ] إعداد Rate limiting
- [ ] تكوين Log aggregation
- [ ] إعداد Monitoring (Prometheus)
- [ ] جدولة Backups تلقائية

### 3. Environment Variables (Production)
```bash
# Required
NODE_ENV=production
DEBUG=False
JWT_SECRET=<strong-random-string>
DATABASE_URL=mysql://user:pass@host:3306/db
REDIS_URL=redis://host:6379

# Optional but recommended
LOG_LEVEL=INFO
RATE_LIMIT_ENABLED=True
BACKUP_ENABLED=True
MONITORING_ENABLED=True
```

---

## 📊 Monitoring & Metrics

### Prometheus Metrics
```bash
# تشغيل مع Prometheus
docker-compose up -d prometheus grafana

# الوصول إلى Grafana
# http://localhost:3000
# admin/admin
```

### Health Checks
```bash
# API health
curl http://localhost:8000/health

# Service health
curl http://localhost:8001/health  # AI service
curl http://localhost:8002/health  # Analytics service
```

---

## 🔐 Security Best Practices

### 1. Secrets Management
```bash
# أبداً لا ترفع .env إلى Git
# استخدم python-dotenv

# لإنشاء JWT_SECRET قوي:
python -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Rate Limiting
مفعّل افتراضياً:
- Auth endpoints: 5 requests / 5 minutes
- API endpoints: 100 requests / minute
- Default: 200 requests / 5 minutes

### 3. Input Validation
```python
# استخدم validation.py
from validation import validate_student_data

errors = validate_student_data(request_data)
if errors:
    return jsonify({'error': errors}), 400
```

---

## 📚 Resources

### Documentation
- [API Documentation](API_DOCUMENTATION.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [Docker Setup](docker/HTTPS_SETUP_GUIDE.md)
- [Changelog](CHANGELOG.md)

### Development Tools
- **Testing**: pytest + coverage
- **Linting**: flake8
- **Formatting**: black
- **Type checking**: mypy
- **Debugging**: pdb, flask-debugtoolbar

---

## 🆘 Troubleshooting

### مشكلة: Database connection error
```bash
# تحقق من .env
cat .env | grep DATABASE

# تأكد من أن MySQL يعمل
docker ps | grep mysql

# اختبر الاتصال
mysql -u root -p -e "SHOW DATABASES;"
```

### مشكلة: Port already in use
```bash
# اعرف العملية التي تستخدم البورت
netstat -ano | findstr :8000

# أو غيّر البورت في .env
PORT=8001
```

### مشكلة: Module not found
```bash
# أعد تثبيت dependencies
pip install -r requirements.txt --upgrade

# تحقق من PYTHONPATH
export PYTHONPATH=$PYTHONPATH:$(pwd)
```

---

## 🎯 Next Steps

### للمساهمين الجدد:
1. ✅ اقرأ هذا الدليل
2. ✅ شغّل التطبيق محلياً
3. ✅ جرّب `seed_data.py` لإنشاء بيانات
4. ✅ اكتب بعض الاختبارات
5. ✅ اختر issue من GitHub Issues

### للنشر:
1. ✅ اختبر محلياً بشكل شامل
2. ✅ شغّل `pytest` وتأكد من نجاح جميع الاختبارات
3. ✅ راجع Production Checklist
4. ✅ استخدم Docker للإنتاج
5. ✅ فعّل Monitoring و Backups

---

**Happy Coding! 🎉**

للأسئلة: راجع GitHub Issues أو تواصل مع الفريق
