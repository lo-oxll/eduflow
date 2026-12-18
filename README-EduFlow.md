# EduFlow - School Management System

A comprehensive school management system built with Python and Flask.

## 📋 Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Database Setup](#database-setup)
- [Deployment](#deployment)
- [Hosting Configuration](#hosting-configuration)
- [System Features](#system-features)
- [API Optimization](#api-optimization)
- [Security](#security)
- [Database Cleanup](#database-cleanup)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---

## ✨ Features

### Core Modules
- **Student Management** - Complete lifecycle management with auto-generated codes (STD-xxx)
- **School Management** - Multi-school support with unique codes (SCH-xxx)
- **Teacher Portal** - Subject assignment, grade management, class analytics
- **Admin Dashboard** - System-wide administration and monitoring
- **Grade Tracking** - 10-point and 100-point scales with trend analysis
- **Attendance System** - Comprehensive tracking and reporting

### Technical Features
- JWT Authentication with refresh tokens
- Redis Caching (with in-memory fallback)
- Advanced validation framework
- Structured error logging
- API optimization with field selection & pagination
- Responsive UI with Material Design 3
- Full Arabic language support

---

## 🚀 Installation

### Quick Start
```bash
# Clone the repository
git clone <your-repo-url>
cd EduFlow

# Install dependencies
pip install -r requirements.txt

# Set up environment variables (see .env.example)
cp .env.example .env

# Run the development server
python server.py

# Or run the production WSGI entrypoint (gunicorn / waitress)
gunicorn wsgi:app --bind 0.0.0.0:8000
```

### Requirements
- Python 3.9+
- PostgreSQL (production) or SQLite (development, `school.db`)
- Redis (optional, for caching)
- Generate a strong `JWT_SECRET` before starting:
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```

---

## 🗄️ Database Setup

### Development (SQLite)
Leave `DATABASE_URL` empty and the app uses a local SQLite file
(`SQLITE_PATH`, default `school.db`). Tables and indexes are created on startup.

### Production (PostgreSQL)
1. **Create the database** on your provider (Railway, Render, Supabase, etc.).

2. **Configure `.env`:**
```bash
DATABASE_URL=postgresql://username:password@host:5432/school_db
JWT_SECRET=your_strong_secret_key_here
NODE_ENV=production
```

3. **Run the app** through the WSGI entrypoint (`wsgi.py`).

The app will automatically connect, create tables, and create indexes. It does
**not** create a default admin in production; bootstrap one explicitly:

```bash
python scripts/create_admin_user.py
```

Development-only bootstrap can be enabled with `ALLOW_BOOTSTRAP_ADMIN=true`
and `BOOTSTRAP_ADMIN_PASSWORD`. The generated password is printed only in
development and must be changed on first login.

In production the app never falls back to SQLite: if PostgreSQL cannot be
reached it fails fast instead of silently using an ephemeral local database.

### Supabase (recommended production database)
1. Create a project at [supabase.com](https://supabase.com).
2. Open **Project Settings → Database → Connection string** and copy the
   **Session pooler** URI (port `5432`). The pooler works over IPv4; the direct
   `db.<ref>.supabase.co` host requires IPv6 or the IPv4 add-on.
   `sslmode=require` is appended automatically for Supabase hosts.
3. Configure `.env` locally:
```bash
DATABASE_URL=postgresql://postgres.[project-ref]:[password]@aws-0-[region].pooler.supabase.com:5432/postgres?sslmode=require
JWT_SECRET=your_strong_secret_key_here
NODE_ENV=production
DB_POOL_MIN_SIZE=1
DB_POOL_MAX_SIZE=10
```
4. Create the schema and the first admin:
```bash
python scripts/check_database.py --init
python scripts/create_admin_user.py
```
5. Add GitHub repository secrets (**Settings → Secrets and variables → Actions**):
   `DATABASE_URL`, `JWT_SECRET`, and optionally `ADMIN_PASSWORD`.
6. Run the **Initialize Supabase Schema** workflow from the Actions tab
   (optionally tick *Create or reset the admin account*).

### GitHub
The repository is at `github.com/lo-oxll/EduFlow-python`.
```bash
git push origin main
```
GitHub hosts the code and runs CI on every push/PR:
- `.github/workflows/ci.yml` — linting, security scan, 149 tests on Python 3.9–3.11.
- `.github/workflows/supabase-init.yml` — manual, one-click schema bootstrap.

GitHub alone does not keep a Flask server running; deploy the app to Render,
Railway, or another host (both configs use `gunicorn wsgi:app` and read
`DATABASE_URL`). Add the same `DATABASE_URL`/`JWT_SECRET` as secrets on that
platform.

---

## 🌐 Deployment

### Recommended Platforms

#### 1. Railway (Easiest)
```bash
# Push to GitHub
git add . && git commit -m "Initial commit" && git push origin main

# Deploy on Railway.app
# 1. Go to railway.app
# 2. Sign up with GitHub
# 3. New Project → Deploy from GitHub repo
# 4. Select your repository
```

**Environment Variables:**
```bash
JWT_SECRET=your_super_secret_key_change_in_production
NODE_ENV=production
```

#### 2. Render (Free Tier)
```yaml
# render.yaml already configured
# Build Command: pip install -r requirements.txt
# Start Command: gunicorn wsgi:app --bind 0.0.0.0:$PORT
```

#### 3. Vercel
```bash
npm i -g vercel
vercel --prod
```

#### 4. Heroku
```bash
heroku create your-app-name
git push heroku main
```

### Pre-Deployment Checklist
✅ Files present:
- `railway.json` - Railway configuration
- `render.yaml` - Render configuration  
- `vercel.json` - Vercel configuration

✅ Code updates:
- CORS configured for production domains
- Database initialization on deployment
- Environment variables support

### Post-Deployment
1. Set `CORS_ORIGINS` to your real domain(s)
2. Create the admin account with `python scripts/create_admin_user.py`
3. Provision portal passwords with `python scripts/set_portal_passwords.py`,
   then set `REQUIRE_PORTAL_PASSWORDS=true` to reject code-only logins
4. Set `TRUST_PROXY=1` only when running behind a reverse proxy/load balancer
5. Test all features:
   - Admin login
   - School registration and login
   - Student management
   - Grades and attendance

---

## ⚙️ Hosting Configuration

### Production Environment Variables

**Required:**
```bash
NODE_ENV=production
# Supabase Session pooler (sslmode is added automatically for Supabase hosts)
DATABASE_URL=postgresql://postgres.[project-ref]:[password]@aws-0-[region].pooler.supabase.com:5432/postgres
JWT_SECRET=your_super_secure_random_string_here_at_least_32_characters_long
PORT=auto-detected on most platforms
DB_POOL_MIN_SIZE=1
DB_POOL_MAX_SIZE=10
```

**Recommended / optional:**
```bash
TZ=Asia/Baghdad  # Timezone
REDIS_URL=redis://localhost:6379  # For caching (in-memory fallback otherwise)
CORS_ORIGINS=https://your-domain.example  # Same-origin only when empty
TRUST_PROXY=1  # Behind nginx / load balancer
REQUIRE_PORTAL_PASSWORDS=true  # After provisioning portal passwords
ALLOW_BOOTSTRAP_ADMIN=false  # Keep disabled in production
```

### Platform-Specific Setup

#### Render.com
1. Go to Environment tab
2. Add variables listed above
3. For database: Use Render PostgreSQL or Supabase (free)

#### Railway.app
1. Add PostgreSQL plugin
2. Railway auto-provides `DATABASE_URL`
3. Add remaining environment variables

#### Supabase (Free Database Option)
Use the **Session pooler** URI (IPv4-compatible); see the
[Supabase setup](#supabase-recommended-production-database) section above.
```bash
DATABASE_URL=postgresql://postgres.[PROJECT-REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:5432/postgres?sslmode=require
```

### Verification Checklist
After deployment, verify:
- [ ] `NODE_ENV` = "production"
- [ ] `DATABASE_URL` configured (Supabase pooler + SSL)
- [ ] `JWT_SECRET` set (not default)
- [ ] `python scripts/check_database.py` succeeds locally
- [ ] Health check shows "PostgreSQL"
- [ ] Platform detected correctly
- [ ] No warnings in health check
- [ ] App functions correctly

Visit `https://your-app-url/health?debug=true` for detailed diagnostics.

---

## 🎯 System Features

### Version 2.0 - Current Release

#### Centralized Utility Modules (`utils.py`)
- Standardized validation functions
- Data sanitization (XSS prevention)
- Centralized response formatting with Arabic support
- Grade validation logic
- Student/school code generation

#### Comprehensive Validation Framework (`validation.py`)
- Modular validation rules (Required, String, Email, Number, etc.)
- Entity-specific validators
- Flask route decorators for automatic validation
- Detailed error reporting with Arabic support

#### Advanced Error Logging (`edufloiw_logging.py`)
- Structured JSON logging
- Multiple log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- Automatic log rotation
- Business rule violation tracking
- Performance monitoring

#### Enhanced JWT Authentication (`auth.py`)
- Secure token generation
- Refresh token mechanism
- Token blacklisting
- Role-based access control

#### Redis Caching Layer (`cache.py`)
- Redis with in-memory fallback
- Decorator-based caching
- TTL configuration per cache type:
  - School data: 30 minutes
  - Student data: 15 minutes
  - Teacher data: 15 minutes
  - Academic year: 1 hour
  - Grades/attendance: 10 minutes

#### API Optimization (`api_optimization.py`)
- Field selection: `?fields=id,name,email`
- Pagination: `?page=1&per_page=20`
- Query batching
- Optimized endpoints:
  - `/api/optimized/schools`
  - `/api/optimized/students`
  - `/api/optimized/teachers`

### UI/UX Enhancements

#### Responsive Design
- Flexible grid system
- Breakpoint-based responsive behavior
- Mobile-first approach
- Professional Material Design 3 components

#### Accessibility
- Skip-to-content links
- ARIA roles and labels
- Keyboard navigation support
- Screen reader compatibility
- High contrast mode
- Reduced motion preferences

#### Teacher Portal
- Teacher code authentication (TCHR-XXXXX-XXXX)
- Subject assignment system
- Grade management (10-point & 100-point scales)
- Class insights and analytics

#### Student Portal
- Grade viewing with trend analysis
- Attendance tracking
- Performance insights
- Academic history by year

---

## 🔒 Security

### Protection Measures
- **Authentication:**
  - Passwords hashed with bcrypt (never returned by any API)
  - JWT (HS256) tokens valid for 24 hours; `JWT_SECRET` is required in production
  - Account lockout after repeated failed logins (per-account lock key)

- **Portal passwords:**
  - Schools, teachers, and students can each have their own password
  - Provision with `python scripts/set_portal_passwords.py`
  - Set `REQUIRE_PORTAL_PASSWORDS=true` to reject code-only logins

- **Tenant isolation:**
  - Every school-scoped query is filtered by `school_id`
  - Cross-school reads/writes return 403/404

- **Rate Limiting:**
  - Auth endpoints: 5 requests per 5 minutes
  - API endpoints: 100 requests per minute
  - Client IP comes from `X-Forwarded-For` only when `TRUST_PROXY` is enabled

- **Input Sanitization:**
  - XSS prevention
  - SQL injection protection via parameterized queries
  - HTML sanitization with whitelist

- **Audit Logging:**
  - Database-backed logging
  - Security event tracking
  - Data modification tracking

### Security Headers
- Content-Security-Policy
- HSTS
- `X-Frame-Options: DENY`
- `X-Content-Type-Options: nosniff`
- Referrer-Policy

---

## 🧹 Database Cleanup

### Orphaned Data Cleanup Utility

Remove orphaned records to maintain database integrity.

#### CLI Usage:
```bash
# Full cleanup
python scripts/cleanup_database.py

# Specific cleanup types
python scripts/cleanup_database.py students      # Only orphaned students
python scripts/cleanup_database.py teachers      # Only orphaned teachers
python scripts/cleanup_database.py subjects      # Only orphaned subjects
python scripts/cleanup_database.py grade-levels  # Only orphaned grade levels
python scripts/cleanup_database.py all           # Same as no arguments
```

#### API Endpoint:
```bash
POST /api/admin/cleanup/orphaned-data
Content-Type: application/json
Authorization: Bearer YOUR_ADMIN_TOKEN

{
  "type": "all"  // or "students", "teachers", "subjects", "grade-levels"
}
```

#### Safety Features:
- ✅ Admin authentication required
- ✅ Shows what will be deleted before deletion
- ✅ Asks for confirmation (CLI version)
- ✅ Uses transactions (rollback on error)
- ✅ Detailed deletion reports

#### When to Use:
- Students/teachers appearing without schools
- After manually deleting schools
- After failed bulk imports/exports
- Monthly maintenance recommended

---

## 📊 Performance Improvements

Expected improvements after optimization:

| Metric | Improvement |
|--------|-------------|
| Response Time (cached data) | 30-50% faster |
| Database Load | 40-60% reduction |
| API Response Size | 40-60% reduction |
| User Experience | Significant improvement |

### Performance Monitoring
- Memory usage tracking
- Request timing logs
- Slow query detection
- Cache hit rate statistics

---

## 🔧 Troubleshooting

### Common Issues

#### Database Connection Errors
- Check `.env` has a correct `DATABASE_URL` (leave empty to use SQLite)
- Ensure the PostgreSQL server is running and reachable
- Verify the database exists and the user has privileges

#### Still Showing "development" After Deployment
- Redeploy after setting `NODE_ENV=production`
- Check environment variables are set on platform

#### Still Using SQLite Instead of PostgreSQL
- Set `DATABASE_URL` with valid connection string
- Verify format: `postgresql://user:pass@host:5432/dbname`

#### Import Errors
```bash
export PYTHONPATH=/path/to/edufloiw:$PYTHONPATH
```

#### Health Check Issues
Visit debug endpoint:
```
https://your-app-url/health?debug=true
```

### Default Credentials
- **Admin**: no default account. Create one with
  `python scripts/create_admin_user.py` (the development bootstrap admin
  generated at startup must have its password changed on first login).
- **First School**: Created via admin dashboard
- **Students**: Generated codes from school dashboard
- **Portal passwords**: Provisioned by `python scripts/set_portal_passwords.py`

---

## 📁 File Structure

```
├── public/
│   ├── assets/
│   │   ├── css/          # Stylesheets
│   │   └── js/           # JavaScript files
│   ├── admin-dashboard.html
│   ├── index.html
│   ├── school-dashboard.html
│   ├── student-portal.html
│   └── teacher-portal.html
├── uploads/              # File uploads directory
├── auth.py               # Authentication module
├── cache.py              # Caching layer
├── database.py           # Database operations
├── database_helpers.py   # Database helper functions
├── edufloiw_logging.py   # Logging system
├── performance.py        # Performance monitoring
├── security.py           # Security middleware
├── server.py             # Main Flask application
├── services.py           # Business logic services
├── utils.py              # Utility functions
├── validation.py         # Validation framework
└── validation_helpers.py # Validation utilities
```

---

## 🛠️ Technology Stack

- **Backend**: Python 3.x, Flask
- **Database**: SQLite (development), PostgreSQL (production)
- **Caching**: Redis (optional), in-memory fallback
- **Frontend**: Vanilla JavaScript, CSS3
- **Authentication**: JWT (HS256, 24h) with bcrypt-hashed passwords

### Key Dependencies
- `flask` - Web framework
- `flask-cors` - CORS support
- `jwt` - JSON Web Tokens
- `bcrypt` - Password hashing
- `redis` - Caching client
- `bleach` - HTML sanitization
- `psutil` - System monitoring

---

## 📞 Support

For issues:
1. Check console output for error messages
2. Review database logs
3. Verify environment variables
4. Run health check endpoint
5. Contact system administrator

---

## 📄 License

MIT Licensed

---

## 🎉 Ready for Production!

Your EduFlow system is now fully configured with:
- ✅ Zero-downtime deployments
- ✅ Automatic scaling support
- ✅ Multi-region compatibility
- ✅ Enterprise-grade security
- ✅ Arabic-first user experience
- ✅ Full database persistence
- ✅ Comprehensive API documentation

**Next Steps**: Deploy to your preferred hosting platform and enjoy a robust, production-ready school management system! 🎓

---

*Last Updated: March 6, 2026*  
*EduFlow Team - Professional School Management Solutions*