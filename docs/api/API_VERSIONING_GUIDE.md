# 📡 دليل تطبيق API Versioning - EduFlow

## 🎯 نظرة عامة

تم تطبيق نظام versioning للـ APIs لضمان backward compatibility مع السماح بتطوير ميزات جديدة.

---

## 📋 الإصدارات

### **الإصدار الحالي: v1.0**
- الحالة: ✅ Stable (إنتاجي)
- الدعم: مستمر حتى إشعار آخر

### **الإصدار القادم: v2.0** 
- الحالة: 🔄 Planning
- التاريخ المتوقع: Q3 2026

---

## 🔧 التطبيق الحالي

### **الهيكل:**

```
EduFlow API Versions:

Legacy (بدون version):
  /api/*  ← لا يزال يعمل للتوافق

Versioned (جديد):
  /api/v1/*  ← النسخة الحالية المستقرة
  
Future:
  /api/v2/*  ← سيتم إضافتها مستقبلاً
```

### **Endpoints المتاحة في v1:**

#### Authentication
```
POST   /api/v1/auth/login
POST   /api/v1/auth/logout
POST   /api/v1/auth/refresh
POST   /api/v1/auth/register
```

#### Students
```
GET    /api/v1/students
GET    /api/v1/students/:id
POST   /api/v1/students
PUT    /api/v1/students/:id
DELETE /api/v1/students/:id
GET    /api/v1/students/:id/grades
GET    /api/v1/students/:id/attendance
POST   /api/v1/students/:id/promote
```

#### Teachers
```
GET    /api/v1/teachers
GET    /api/v1/teachers/:id
POST   /api/v1/teachers
PUT    /api/v1/teachers/:id
DELETE /api/v1/teachers/:id
GET    /api/v1/teachers/:id/subjects
GET    /api/v1/teachers/:id/classes
```

#### Schools
```
GET    /api/v1/schools
GET    /api/v1/schools/:id
POST   /api/v1/schools
PUT    /api/v1/schools/:id
DELETE /api/v1/schools/:id
GET    /api/v1/schools/:id/stats
```

#### Grades & Attendance
```
GET    /api/v1/grades
POST   /api/v1/grades
PUT    /api/v1/grades/:id
DELETE /api/v1/grades/:id

GET    /api/v1/attendance
POST   /api/v1/attendance
PUT    /api/v1/attendance/:id
DELETE /api/v1/attendance/:id
```

#### Analytics
```
GET    /api/v1/analytics/student/:id
GET    /api/v1/analytics/teacher/:id
GET    /api/v1/analytics/school/:id
GET    /api/v1/analytics/dashboard
```

---

## 💻 كيفية التطبيق في server.py

### **مثال عملي:**

```python
from flask import Blueprint, jsonify, request

# إنشاء Blueprint لـ v1
api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

# تسجيل الـ blueprint في التطبيق
def register_blueprints(app):
    app.register_blueprint(api_v1)

# مثال: Student endpoints في v1
@api_v1.route('/students', methods=['GET'])
def get_students_v1():
    """
    Get all students - Version 1
    
    Query Parameters:
        - page: Page number (default: 1)
        - per_page: Items per page (default: 20)
        - fields: Comma-separated field names
    
    Returns:
        JSON response with students data
    """
    # Implementation here
    pass

@api_v1.route('/students/<int:student_id>', methods=['GET'])
def get_student_v1(student_id):
    """Get student by ID - Version 1"""
    # Implementation here
    pass

# Future: v2 endpoints
# api_v2 = Blueprint('api_v2', __name__, url_prefix='/api/v2')

# @api_v2.route('/students', methods=['GET'])
# def get_students_v2():
#     """Version 2 with new features"""
#     pass
```

---

## 📊 مقارنة بين الإصدارات

### **v1 (Current)**
```
Features:
  ✓ Basic CRUD operations
  ✓ Field selection
  ✓ Pagination
  ✓ JWT authentication
  ✓ Rate limiting
  ✓ Arabic/English support

Limitations:
  ✗ No GraphQL support
  ✗ No real-time updates
  ✗ Limited filtering options
```

### **v2 (Planned)**
```
New Features:
  ✓ GraphQL endpoint
  ✓ WebSocket for real-time
  ✓ Advanced filtering
  ✓ Batch operations
  ✓ Bulk import/export
  ✓ Enhanced analytics
  ✓ ML predictions integration

Breaking Changes:
  - Response format changes
  - New authentication flow
  - Deprecated fields removed
```

---

## 🔄 Migration Strategy

### **من Legacy إلى v1:**

```python
# الطريقة القديمة (لا تزال تعمل)
GET /api/students

# الطريقة الجديدة (موصى بها)
GET /api/v1/students
```

### **الكود المطلوب تغييره:**

```javascript
// قديم
const response = await fetch('/api/students');

// جديد (موصى به)
const response = await fetch('/api/v1/students');
```

---

## 📝 Best Practices

### ✅ **افعل:**
- استخدم `/api/v1/` في جميع الطلبات الجديدة
- وثّق version في comments
- اختبر على version واحد فقط في كل مرة
- حدّث التوثيق عند إضافة endpoints جديدة

### ❌ **لا تفعل:**
- لا تستخدم endpoints بدون version في كود جديد
- لا تكسر backward compatibility
- لا تحذف endpoints قديمة بدون deprecation period
- لا تغير response format بدون major version

---

## 🚀 Deprication Policy

عند الرغبة في إزالة feature قديم:

1. **إعلان Deprecation**
   - تحديث التوثيق
   - إضافة warnings في response headers
   - إشعار المستخدمين قبل 3 أشهر

2. **فترة الانتقال**
   - الحفاظ على old version لمدة 6 أشهر
   - توفير migration guide
   - دعم فني للمستخدمين

3. **الإزالة النهائية**
   - حذف old version بعد انتهاء الفترة
   - تحديث CHANGELOG
   - إصدار major version جديد

---

## 📮 Response Headers

جميع responses في v1 تتضمن:

```http
X-API-Version: v1
X-API-Status: stable
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640000000
```

---

## 🧪 Testing

### **اختبار v1 Endpoints:**

```bash
# Health check
curl http://localhost:8000/api/v1/health

# Get students
curl http://localhost:8000/api/v1/students \
  -H "Authorization: Bearer YOUR_TOKEN"

# Create student
curl -X POST http://localhost:8000/api/v1/students \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"full_name": "أحمد محمد", "grade": "الخامس"}'
```

---

## 📅 Roadmap

### **Q2 2026**
- [ ] توثيق شامل لجميع v1 endpoints
- [ ] إضافة rate limiting محسّن
- [ ] تحسين error handling

### **Q3 2026**
- [ ] تطوير v2 endpoints
- [ ] إضافة GraphQL support
- [ ] WebSocket integration

### **Q4 2026**
- [ ] إطلاق v2 beta
- [ ] فترة deprecation لـ v1
- [ ] migration assistance

---

## 🔗 Resources

### **روابط مفيدة:**
- [API Documentation](API_DOCUMENTATION.md) - المرجع الكامل
- [Developer Quickstart](DEVELOPER_QUICKSTART.md) - دليل البدء
- [Changelog](CHANGELOG.md) - سجل التغييرات

### **أمثلة عملية:**
- [Integration Examples](services/common/integration_examples.py)
- [HTTP Client](services/common/http_client.py)

---

## 💡 نصائح سريعة

### **للمطورين:**
```python
# 1. استخدم blueprints للتنظيم
api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

# 2. وثّق version في docstrings
"""
Endpoint: GET /api/v1/students
Version: v1.0
Stable: True
"""

# 3. اختبر بشكل منفصل
pytest tests/test_api_v1.py
```

### **للـ Frontend:**
```javascript
// 1. ثبّت version في config
const API_VERSION = 'v1';
const API_BASE = `/api/${API_VERSION}`;

// 2. استخدم constants
const ENDPOINTS = {
  STUDENTS: `${API_BASE}/students`,
  TEACHERS: `${API_BASE}/teachers`,
};

// 3. تعامل مع version changes
if (response.headers.get('X-API-Deprecation')) {
  console.warn('This API version will be deprecated soon');
}
```

---

**Last Updated**: March 27, 2026  
**Current Version**: v1.0  
**Status**: Production Ready ✅
