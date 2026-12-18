# Swagger/OpenAPI Integration Guide
# دليل دمج Swagger/OpenAPI

## 📋 Overview / نظرة عامة

This guide provides complete instructions for integrating Swagger/OpenAPI documentation into the EduFlow API.

يوفر هذا الدليل تعليمات كاملة لدمج توثيق Swagger/OpenAPI في واجهة EduFlow البرمجية.

---

## 🎯 Benefits / الفوائد

### For Developers / للمطورين

- **Interactive Documentation**: Test APIs directly from the browser
- **Auto-generated**: Documentation stays in sync with code
- **Multi-language Support**: English and Arabic
- **Schema Validation**: Automatic request/response validation

### For Users / للمستخدمين

- **Easy to Use**: Visual interface for exploring APIs
- **Try It Out**: Execute requests without external tools
- **Clear Examples**: Request/response examples
- **Authentication Built-in**: JWT token management

---

## 📦 Installation / التثبيت

### Step 1: Install Dependencies / تثبيت المتطلبات

```bash
pip install flasgger PyYAML jsonschema
```

Or update requirements.txt (already added):

```txt
flasgger==0.9.7.1
PyYAML==6.0.1
jsonschema==4.20.0
```

### Step 2: Install New Dependencies / تثبيت المتطلبات الجديدة

```bash
pip install -r requirements.txt
```

---

## 🔧 Configuration / الإعدادات

### Basic Setup / الإعداد الأساسي

Add to your Flask application (`app/main.py`):

```python
from flask import Flask
from flasgger import Swagger
from app.config.swagger_config import SWAGGER_CONFIG, COMPONENTS, SWAGGER_UI_CONFIG

app = Flask(__name__)

# Initialize Swagger
swagger = Swagger(app, config=SWAGGER_CONFIG, template=COMPONENTS)

# Custom UI configuration
app.config['SWAGGER'] = {
    'title': 'EduFlow API Documentation',
    'uiversion': '3.52.0',
    'docExpansion': 'list',
    'defaultModelsExpandDepth': 2,
    'displayRequestDuration': True
}
```

### Alternative: Minimal Setup / بديل: إعداد الحد الأدنى

```python
from flask import Flask
from flasgger import Swagger

app = Flask(__name__)

# Simple setup with defaults
swagger = Swagger(app)

@app.route('/api/health')
def health():
    """Health check endpoint
    ---
    tags:
      - Health
    summary: Check system health
    responses:
      200:
        description: System is healthy
        schema:
          type: object
          properties:
            status:
              type: string
              example: healthy
    """
    return {"status": "healthy"}
```

---

## 📝 Documenting Endpoints / توثيق النقاط

### Method 1: YAML in Docstring (Recommended) / الطريقة 1: YAML في Docstring

```python
from flask import request, jsonify
from flasgger import swag_from

@app.route('/api/schools', methods=['POST'])
@swag_from({
    'tags': ['Schools'],
    'summary': 'Create New School',
    'description': 'Create a new school in the system',
    'responses': {
        201: {
            'description': 'School created successfully'
        },
        400: {
            'description': 'Validation error'
        }
    }
})
def create_school():
    data = request.get_json()
    # Implementation
    return jsonify({'success': True}), 201
```

### Method 2: Inline YAML / الطريقة 2: YAML مضمن

```python
@app.route('/api/students', methods=['GET'])
def get_students():
    """Get all students
    ---
    tags:
      - Students
    parameters:
      - name: page
        in: query
        type: integer
        default: 1
        description: Page number
      - name: per_page
        in: query
        type: integer
        default: 20
        description: Results per page
    responses:
      200:
        description: List of students
        schema:
          type: object
          properties:
            success:
              type: boolean
            data:
              type: array
              items:
                $ref: '#/definitions/Student'
    """
    # Implementation
    return jsonify(students)
```

### Method 3: External YAML File / الطريقة 3: ملف YAML خارجي

Create `app/routes/specs/student_specs.yml`:

```yaml
get_students:
  get:
    tags:
      - Students
    summary: Get All Students
    description: Retrieve a list of all students
    parameters:
      - name: page
        in: query
        type: integer
        default: 1
    responses:
      200:
        description: Successful response
        schema:
          $ref: '#/definitions/StudentListResponse'
```

Then in your route:

```python
from flasgger import swag_from

@app.route('/api/students', methods=['GET'])
@swag_from('specs/student_specs.yml', endpoint='get_students')
def get_students():
    # Implementation
    pass
```

---

## 🏷️ Complete Example for Login Endpoint

### Full Implementation / التنفيذ الكامل

```python
from flask import Blueprint, request, jsonify
from flasgger import swag_from
from datetime import datetime

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

@auth_bp.route('/login', methods=['POST'])
@swag_from({
    'tags': ['Authentication'],
    'summary': 'User Login',
    'description': '''
        Authenticate user credentials and return JWT tokens.
        
        Supports multiple user roles:
        - Admin: Full system access
        - School: School-level management
        - Teacher: Class and grade management
        - Student: View-only access
        
        Returns both access token (24h) and refresh token (7d).
    ''',
    'security': [],  # No auth required
    'parameters': [
        {
            'name': 'lang',
            'in': 'query',
            'type': 'string',
            'enum': ['en', 'ar'],
            'default': 'en',
            'description': 'Language preference for response messages'
        }
    ],
    'requestBody': {
        'required': True,
        'content': {
            'application/json': {
                'schema': {
                    'type': 'object',
                    'required': ['username', 'password'],
                    'properties': {
                        'username': {
                            'type': 'string',
                            'example': 'admin',
                            'description': 'Username or email'
                        },
                        'password': {
                            'type': 'string',
                            'format': 'password',
                            'example': 'admin123',
                            'description': 'User password'
                        },
                        'role': {
                            'type': 'string',
                            'enum': ['admin', 'school', 'teacher', 'student'],
                            'example': 'admin',
                            'description': 'Expected role (optional)'
                        }
                    }
                }
            }
        }
    },
    'responses': {
        200: {
            'description': 'Authentication successful',
            'schema': {
                'type': 'object',
                'properties': {
                    'success': {
                        'type': 'boolean',
                        'example': True
                    },
                    'message': {
                        'type': 'string',
                        'example': 'Login successful'
                    },
                    'data': {
                        'type': 'object',
                        'properties': {
                            'access_token': {
                                'type': 'string',
                                'description': 'JWT access token (valid for 24 hours)'
                            },
                            'refresh_token': {
                                'type': 'string',
                                'description': 'JWT refresh token (valid for 7 days)'
                            },
                            'user': {
                                'type': 'object',
                                'properties': {
                                    'id': {'type': 'string'},
                                    'username': {'type': 'string'},
                                    'role': {'type': 'string'},
                                    'school_id': {'type': 'integer'}
                                }
                            }
                        }
                    },
                    'metadata': {
                        'type': 'object',
                        'properties': {
                            'timestamp': {
                                'type': 'string',
                                'format': 'date-time'
                            },
                            'expires_in': {
                                'type': 'integer',
                                'description': 'Token expiration time in seconds'
                            }
                        }
                    }
                }
            }
        },
        400: {
            'description': 'Bad Request - Missing required fields',
            'schema': {
                'type': 'object',
                'properties': {
                    'success': {'type': 'boolean', 'example': False},
                    'message': {
                        'type': 'string',
                        'example': 'Username and password are required'
                    }
                }
            }
        },
        401: {
            'description': 'Unauthorized - Invalid credentials',
            'schema': {
                'type': 'object',
                'properties': {
                    'success': {'type': 'boolean', 'example': False},
                    'message': {
                        'type': 'string',
                        'example': 'Invalid username or password'
                    }
                }
            }
        }
    }
})
def login():
    """
    User authentication endpoint
    
    Returns:
        JSON response with JWT tokens
    """
    from auth import authenticate_user
    
    data = request.get_json()
    
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({
            'success': False,
            'message': 'Username and password are required'
        }), 400
    
    # Authenticate user
    user = authenticate_user(
        data['username'],
        data['password'],
        data.get('role')
    )
    
    if not user:
        return jsonify({
            'success': False,
            'message': 'Invalid username or password'
        }), 401
    
    # Generate tokens
    from auth import generate_token
    access_token = generate_token(user, token_type='access')
    refresh_token = generate_token(user, token_type='refresh')
    
    return jsonify({
        'success': True,
        'message': 'Login successful',
        'data': {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user['id'],
                'username': user['username'],
                'role': user['role'],
                'school_id': user.get('school_id')
            }
        },
        'metadata': {
            'timestamp': datetime.utcnow().isoformat(),
            'expires_in': 86400  # 24 hours in seconds
        }
    }), 200
```

---

## 🎨 Customizing Swagger UI / تخصيص واجهة Swagger

### Custom CSS / تخصيص CSS

Create `public/assets/css/swagger-custom.css`:

```css
/* Custom branding */
.topbar {
    background-color: #1a73e8 !important;
}

.info-title {
    color: #1a73e8;
    font-size: 2.5rem;
}

.scheme-container {
    background-color: #f5f5f5;
    padding: 20px;
    border-radius: 8px;
}

.btn.authorize {
    background-color: #1a73e8;
    color: white;
}

.btn.authorize:hover {
    background-color: #1557b0;
}

.opblock-tag {
    font-size: 1.2rem;
    font-weight: 600;
}

.opblock-summary-post {
    border-color: #10ad2f;
}

.opblock-summary-get {
    border-color: #1a73e8;
}

.opblock-summary-delete {
    border-color: #ef3842;
}

.opblock-summary-put {
    border-color: #fca130;
}
```

### Custom Logo / شعار مخصص

Update Swagger template to include logo:

```html
<div class="logo">
    <img src="/public/assets/images/eduflo-logo.png" alt="EduFlow Logo" height="50">
</div>
```

---

## 🔐 Authentication Handling / معالجة المصادقة

### JWT Authorization Button / زر تفويض JWT

Swagger UI automatically creates an "Authorize" button based on security definitions.

Users can:
1. Click "Authorize" button
2. Enter JWT token: `Bearer eyJhbGciOiJIUzI1NiIs...`
3. Click "Authorize"
4. All requests will include the token

### Example Authorization Flow / مثال على تدفق التفويض

```javascript
// In Swagger UI
// 1. Click "Authorize"
// 2. Enter: Bearer your-jwt-token-here
// 3. All API calls now authenticated
```

---

## 📊 Advanced Features / ميزات متقدمة

### Response Examples / أمثلة الاستجابة

```python
'responses': {
    200: {
        'description': 'Successful response',
        'content': {
            'application/json': {
                'schema': {
                    '$ref': '#/definitions/Student'
                },
                'examples': {
                    'application/json': {
                        'success': True,
                        'data': {
                            'id': 1,
                            'full_name': 'Ahmed Mohamed',
                            'grade': '5',
                            'student_code': 'STU-2026-0001'
                        }
                    }
                }
            }
        }
    }
}
```

### Request Validation / التحقق من الطلب

```python
from flasgger import validate

@app.route('/api/students', methods=['POST'])
@validate(validationFunction=lambda x: x.get('full_name') is not None)
def create_student():
    # This will validate the request
    pass
```

### Versioning / الإصدارات

```python
# v1 endpoints
api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')
swagger_v1 = Swagger(app, config={**SWAGGER_CONFIG, 'info': {'version': '1.0.0'}})

# v2 endpoints (future)
api_v2 = Blueprint('api_v2', __name__, url_prefix='/api/v2')
```

---

## 🌐 Multi-Language Support / دعم متعدد اللغات

### Arabic Documentation / التوثيق بالعربية

All descriptions support Arabic text:

```python
'description': '''
    إنشاء طالب جديد في النظام
    
    يتطلب البيانات التالية:
    - الاسم الكامل
    - تاريخ الميلاد
    - الصف الدراسي
    - معلومات ولي الأمر
'''
```

### Language Switching / تبديل اللغة

Add language selector in Swagger UI:

```javascript
// Add custom language switcher
const langSwitcher = document.createElement('select');
langSwitcher.innerHTML = `
    <option value="en">English</option>
    <option value="ar">العربية</option>
`;
document.querySelector('.topbar').appendChild(langSwitcher);
```

---

## 🧪 Testing Swagger Documentation / اختبار توثيق Swagger

### Verify Swagger UI Loads / التحقق من تحميل واجهة Swagger

```bash
# Start server
python app/main.py

# Open in browser
http://localhost:8000/apidocs/
```

### Validate OpenAPI Spec / التحقق من صحة مواصفات OpenAPI

```python
import yaml
from app.config.swagger_config import SWAGGER_CONFIG, COMPONENTS

# Export spec
spec = {
    **SWAGGER_CONFIG,
    'components': COMPONENTS
}

# Save to file
with open('openapi_spec.yaml', 'w') as f:
    yaml.dump(spec, f)
```

### Test API Calls from Swagger UI / اختبار استدعاءات API من واجهة Swagger

1. Navigate to endpoint
2. Click "Try it out"
3. Fill in parameters
4. Click "Execute"
5. View request/response

---

## 📁 File Structure / هيكل الملفات

```
app/
├── config/
│   └── swagger_config.py       # Swagger configuration
├── routes/
│   ├── specs/                  # YAML specifications
│   │   ├── auth_specs.yml
│   │   ├── student_specs.yml
│   │   └── school_specs.yml
│   └── auth.py                 # Auth endpoints with Swagger
├── main.py                     # Flask app with Swagger init
└── templates/
    └── swagger.html            # Custom Swagger template
public/
└── assets/
    └── css/
        └── swagger-custom.css  # Custom styles
```

---

## 🚀 Deployment Considerations / اعتبارات النشر

### Production Configuration / إعدادات الإنتاج

```python
# Disable Swagger in production (optional)
if not app.config['DEBUG']:
    app.config['SWAGGER_ENABLED'] = False
```

### Security / الأمان

- Keep Swagger UI accessible only in development
- In production, protect with authentication:

```python
@app.route('/apidocs/')
@admin_required
def swagger_docs():
    return render_template('swagger.html')
```

### Performance / الأداء

- Cache OpenAPI spec generation
- Use external YAML files for large specs
- Lazy load endpoint documentation

---

## 📚 Resources / الموارد

### Official Documentation / التوثيق الرسمي

- [Flasgger Documentation](https://github.com/flasgger/flasgger)
- [Swagger UI](https://swagger.io/tools/swagger-ui/)
- [OpenAPI Specification](https://swagger.io/specification/)

### Tools / الأدوات

- [Swagger Editor](https://editor.swagger.io/) - Online YAML editor
- [Swagger Inspector](https://inspector.swagger.io/) - API testing tool
- [OpenAPI Generator](https://openapi-generator.tech/) - Code generation

---

## ✅ Checklist / قائمة التحقق

After implementing Swagger:

- [ ] All endpoints documented
- [ ] Request/response schemas defined
- [ ] Authentication configured
- [ ] Examples provided
- [ ] Error responses documented
- [ ] Multi-language support added
- [ ] Swagger UI accessible at `/apidocs/`
- [ ] Custom branding applied
- [ ] Tested all "Try it out" examples
- [ ] Production deployment configured

---

## 🎯 Quick Reference / مرجع سريع

### Access Swagger UI / الوصول إلى واجهة Swagger

```
Development: http://localhost:8000/apidocs/
Production: https://your-domain.com/apidocs/
```

### Download OpenAPI Spec / تنزيل مواصفات OpenAPI

```
http://localhost:8000/apispec_1.json
http://localhost:8000/apispec_1.yaml
```

### Common Annotations / التعليقات التوضيحية الشائعة

```python
@swag_from({
    'tags': ['TagName'],
    'summary': 'Brief description',
    'responses': {
        200: {'description': 'Success'},
        400: {'description': 'Bad Request'},
        401: {'description': 'Unauthorized'},
        404: {'description': 'Not Found'}
    }
})
```

---

**Integration Date**: March 28, 2026  
**Version**: 1.0.0  
**Status**: Ready for Implementation
