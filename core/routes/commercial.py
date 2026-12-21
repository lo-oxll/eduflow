"""Commercial SaaS routes: 2FA, school lifecycle, plans, onboarding, parents, fees."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import os
import secrets
from functools import wraps
from urllib.parse import urlparse

import bcrypt
import jwt
from flask import Blueprint, current_app, g, jsonify, request

from database import get_mysql_pool, get_unique_school_code
from security import TwoFactorAuth

commercial_bp = Blueprint('commercial', __name__)


def _jwt_secret():
    return current_app.config.get('JWT_SECRET') or os.getenv('JWT_SECRET')


# نفس كوكي EduFlow الموحّد؛ صفحات الإدارة لا تستطيع إرسال ترويسة Authorization.
_COOKIE = 'eduflow_token'


def _same_origin():
    origin = (request.headers.get('Origin') or '').strip()
    if not origin:
        referer = (request.headers.get('Referer') or '').strip()
        if not referer:
            return False
        return urlparse(referer).netloc == request.host
    return urlparse(origin).netloc == request.host


def _roles_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            auth_header = request.headers.get('Authorization', '')
            from_cookie = False
            if auth_header.startswith('Bearer '):
                token = auth_header[7:].strip()
            else:
                token = (request.cookies.get(_COOKIE) or '').strip()
                from_cookie = bool(token)
            if not token:
                return jsonify({'error': 'Authentication required', 'error_ar': 'مصادقة مطلوبة'}), 401
            if from_cookie and request.method not in ('GET', 'HEAD', 'OPTIONS') and not _same_origin():
                return jsonify({'error': 'Cross-site request rejected', 'error_ar': 'طلب غير موثوق'}), 403
            try:
                payload = jwt.decode(token, _jwt_secret(), algorithms=['HS256'])
            except jwt.PyJWTError:
                return jsonify({'error': 'Invalid token', 'error_ar': 'رمز غير صالح'}), 401
            if payload.get('role') not in roles:
                return jsonify({'error': 'Forbidden', 'error_ar': 'غير مصرح'}), 403
            g.current_user = payload
            return f(*args, **kwargs)
        return decorated
    return decorator


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def _db():
    pool = get_mysql_pool()
    if not pool:
        return None
    return pool


def _fetch_all(sql, params=()):
    pool = _db()
    if not pool:
        return None, []
    conn = pool.get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return conn, cur.fetchall()
    except Exception:
        conn.close()
        raise


def _execute(sql, params=(), fetchone=False, commit=False):
    pool = _db()
    if not pool:
        return None
    conn = pool.get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        result = cur.fetchone() if fetchone else cur.fetchall()
        last_id = getattr(cur, 'lastrowid', None)
        if commit:
            conn.commit()
        return {'rows': result, 'lastrowid': last_id, 'rowcount': cur.rowcount}
    finally:
        conn.close()


def enforce_plan_limit(school_id: int, kind: str):
    """Return Flask response if school exceeds plan seats, else None."""
    sub = _execute(
        '''SELECT p.max_students, p.max_teachers, ss.status
           FROM school_subscriptions ss
           JOIN plans p ON p.id = ss.plan_id
           WHERE ss.school_id = %s
           ORDER BY ss.id DESC LIMIT 1''',
        (school_id,),
        fetchone=True,
    )
    if not sub or not sub['rows']:
        return None
    row = sub['rows']
    if row.get('status') in ('suspended', 'past_due'):
        return jsonify({
            'error': 'Subscription inactive',
            'error_ar': 'اشتراك المدرسة غير نشط'
        }), 403

    if kind == 'student':
        count = _execute("SELECT COUNT(*) AS c FROM students WHERE school_id = %s AND COALESCE(status, 'active') <> 'transferred_out'", (school_id,), fetchone=True)
        used = (count['rows'] or {}).get('c', 0) if count else 0
        limit = row.get('max_students')
        if limit is not None and int(used) >= int(limit):
            return jsonify({
                'error': 'Student plan limit reached',
                'error_ar': 'تم الوصول إلى حد الطلاب في الخطة'
            }), 403
    elif kind == 'teacher':
        count = _execute('SELECT COUNT(*) AS c FROM teachers WHERE school_id = %s', (school_id,), fetchone=True)
        used = (count['rows'] or {}).get('c', 0) if count else 0
        limit = row.get('max_teachers')
        if limit is not None and int(used) >= int(limit):
            return jsonify({
                'error': 'Teacher plan limit reached',
                'error_ar': 'تم الوصول إلى حد المعلمين في الخطة'
            }), 403
    return None


# ---- 2FA ----
@commercial_bp.route('/api/admin/2fa/status', methods=['GET'])
@_roles_required('admin')
def admin_2fa_status():
    user_id = g.current_user['id']
    result = _execute(
        'SELECT two_factor_enabled, two_factor_enforced FROM users WHERE id = %s',
        (user_id,),
        fetchone=True,
    )
    row = (result or {}).get('rows') or {}
    return jsonify({
        'success': True,
        'enabled': bool(row.get('two_factor_enabled')),
        'enforced': bool(row.get('two_factor_enforced')),
    })


@commercial_bp.route('/api/admin/2fa/setup', methods=['POST'])
@_roles_required('admin')
def admin_2fa_setup():
    user_id = g.current_user['id']
    username = g.current_user.get('username') or 'admin'
    secret = TwoFactorAuth.generate_secret()
    issuer = os.getenv('TWO_FACTOR_ISSUER_NAME', 'EduFlow')
    qr = TwoFactorAuth.generate_qr_code(secret, username, issuer)
    _execute(
        'UPDATE users SET two_factor_secret = %s, two_factor_enabled = FALSE WHERE id = %s',
        (secret, user_id),
        commit=True,
    )
    return jsonify({
        'success': True,
        'secret': secret,
        'qr_code': qr,
        'issuer': issuer,
        'account_name': username,
    })


@commercial_bp.route('/api/admin/2fa/enable', methods=['POST'])
@_roles_required('admin')
def admin_2fa_enable():
    data = request.get_json(silent=True) or {}
    token = str(data.get('token') or data.get('totp_code') or '').strip()
    user_id = g.current_user['id']
    result = _execute('SELECT two_factor_secret FROM users WHERE id = %s', (user_id,), fetchone=True)
    row = (result or {}).get('rows') or {}
    secret = row.get('two_factor_secret')
    if not secret or not TwoFactorAuth.verify_token(secret, token):
        return jsonify({'error': 'Invalid 2FA token', 'error_ar': 'رمز المصادقة غير صحيح'}), 400
    _execute(
        'UPDATE users SET two_factor_enabled = TRUE, updated_at = CURRENT_TIMESTAMP WHERE id = %s',
        (user_id,),
        commit=True,
    )
    return jsonify({'success': True, 'message': 'تم تفعيل المصادقة الثنائية'})


@commercial_bp.route('/api/admin/2fa/disable', methods=['POST'])
@_roles_required('admin')
def admin_2fa_disable():
    data = request.get_json(silent=True) or {}
    token = str(data.get('token') or data.get('totp_code') or '').strip()
    user_id = g.current_user['id']
    result = _execute(
        'SELECT two_factor_secret, two_factor_enabled FROM users WHERE id = %s',
        (user_id,),
        fetchone=True,
    )
    row = (result or {}).get('rows') or {}
    if row.get('two_factor_enabled') and not TwoFactorAuth.verify_token(row.get('two_factor_secret') or '', token):
        return jsonify({'error': 'Invalid 2FA token', 'error_ar': 'رمز المصادقة غير صحيح'}), 400
    _execute(
        'UPDATE users SET two_factor_enabled = FALSE, two_factor_secret = NULL WHERE id = %s',
        (user_id,),
        commit=True,
    )
    return jsonify({'success': True, 'message': 'تم إيقاف المصادقة الثنائية'})


# ---- School lifecycle ----
@commercial_bp.route('/api/schools/<int:school_id>/suspend', methods=['POST'])
@_roles_required('admin')
def suspend_school(school_id):
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or 'تعليق إداري').strip()
    _execute(
        '''UPDATE schools
           SET is_suspended = 1, suspended_at = CURRENT_TIMESTAMP, suspended_reason = %s
           WHERE id = %s''',
        (reason, school_id),
        commit=True,
    )
    _execute(
        '''UPDATE school_subscriptions SET status = 'suspended', notes = %s, updated_at = CURRENT_TIMESTAMP
           WHERE school_id = %s AND status IN ('trial', 'active', 'past_due')''',
        (reason, school_id),
        commit=True,
    )
    return jsonify({'success': True, 'message': 'تم تعليق المدرسة'})


@commercial_bp.route('/api/schools/<int:school_id>/unsuspend', methods=['POST'])
@_roles_required('admin')
def unsuspend_school(school_id):
    _execute(
        '''UPDATE schools
           SET is_suspended = 0, suspended_at = NULL, suspended_reason = NULL
           WHERE id = %s''',
        (school_id,),
        commit=True,
    )
    _execute(
        '''UPDATE school_subscriptions SET status = 'active', updated_at = CURRENT_TIMESTAMP
           WHERE school_id = %s AND status = 'suspended' ''',
        (school_id,),
        commit=True,
    )
    return jsonify({'success': True, 'message': 'تم إلغاء تعليق المدرسة'})


@commercial_bp.route('/api/schools/<int:school_id>/export', methods=['GET'])
@_roles_required('admin')
def export_school(school_id):
    school = _execute('SELECT * FROM schools WHERE id = %s', (school_id,), fetchone=True)
    if not school or not school['rows']:
        return jsonify({'error': 'Not found', 'error_ar': 'المدرسة غير موجودة'}), 404
    students = _execute(
        'SELECT id, full_name, student_code, grade, room FROM students WHERE school_id = %s',
        (school_id,),
    )
    teachers = _execute(
        'SELECT id, full_name, teacher_code, email FROM teachers WHERE school_id = %s',
        (school_id,),
    )
    return jsonify({
        'success': True,
        'exported_at': datetime.datetime.utcnow().isoformat() + 'Z',
        'school': school['rows'],
        'students': (students or {}).get('rows') or [],
        'teachers': (teachers or {}).get('rows') or [],
    })


# ---- Plans & subscriptions ----
@commercial_bp.route('/api/admin/plans', methods=['GET'])
@_roles_required('admin')
def list_plans():
    result = _execute('SELECT * FROM plans ORDER BY id')
    return jsonify({'success': True, 'plans': (result or {}).get('rows') or []})


@commercial_bp.route('/api/admin/plans', methods=['POST'])
@_roles_required('admin')
def create_plan():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip()
    name = str(data.get('name') or '').strip()
    if not code or not name:
        return jsonify({'error': 'code and name required', 'error_ar': 'رمز واسم الخطة مطلوبان'}), 400
    result = _execute(
        '''INSERT INTO plans (code, name, max_students, max_teachers, price_note, is_active)
           VALUES (%s, %s, %s, %s, %s, %s)''',
        (
            code,
            name,
            int(data.get('max_students') or 100),
            int(data.get('max_teachers') or 20),
            str(data.get('price_note') or ''),
            1 if data.get('is_active', True) else 0,
        ),
        commit=True,
    )
    return jsonify({'success': True, 'id': (result or {}).get('lastrowid')}), 201


@commercial_bp.route('/api/admin/plans/<int:plan_id>', methods=['PUT'])
@_roles_required('admin')
def update_plan(plan_id):
    data = request.get_json(silent=True) or {}
    _execute(
        '''UPDATE plans SET name = COALESCE(%s, name), max_students = COALESCE(%s, max_students),
           max_teachers = COALESCE(%s, max_teachers), price_note = COALESCE(%s, price_note),
           is_active = COALESCE(%s, is_active) WHERE id = %s''',
        (
            data.get('name'),
            data.get('max_students'),
            data.get('max_teachers'),
            data.get('price_note'),
            None if 'is_active' not in data else (1 if data.get('is_active') else 0),
            plan_id,
        ),
        commit=True,
    )
    return jsonify({'success': True})


@commercial_bp.route('/api/admin/schools/<int:school_id>/subscription', methods=['GET'])
@_roles_required('admin')
def get_subscription(school_id):
    result = _execute(
        '''SELECT ss.*, p.code AS plan_code, p.name AS plan_name, p.max_students, p.max_teachers
           FROM school_subscriptions ss
           LEFT JOIN plans p ON p.id = ss.plan_id
           WHERE ss.school_id = %s
           ORDER BY ss.id DESC LIMIT 1''',
        (school_id,),
        fetchone=True,
    )
    return jsonify({'success': True, 'subscription': (result or {}).get('rows')})


@commercial_bp.route('/api/admin/schools/<int:school_id>/subscription', methods=['POST'])
@_roles_required('admin')
def set_subscription(school_id):
    data = request.get_json(silent=True) or {}
    plan_id = data.get('plan_id')
    status = str(data.get('status') or 'active').strip()
    notes = str(data.get('notes') or '')
    ends_at = data.get('ends_at')
    if not plan_id:
        return jsonify({'error': 'plan_id required', 'error_ar': 'الخطة مطلوبة'}), 400
    admin_id = g.current_user.get('id')
    existing = _execute(
        'SELECT id FROM school_subscriptions WHERE school_id = %s ORDER BY id DESC LIMIT 1',
        (school_id,),
        fetchone=True,
    )
    if existing and existing.get('rows'):
        _execute(
            '''UPDATE school_subscriptions
               SET plan_id = %s, status = %s, ends_at = %s, notes = %s,
                   updated_by = %s, updated_at = CURRENT_TIMESTAMP
               WHERE id = %s''',
            (plan_id, status, ends_at, notes, admin_id, existing['rows']['id']),
            commit=True,
        )
    else:
        _execute(
            '''INSERT INTO school_subscriptions
               (school_id, plan_id, status, starts_at, ends_at, notes, updated_by)
               VALUES (%s, %s, %s, CURRENT_TIMESTAMP, %s, %s, %s)''',
            (school_id, plan_id, status, ends_at, notes, admin_id),
            commit=True,
        )
    if status == 'suspended':
        _execute(
            '''UPDATE schools SET is_suspended = 1, suspended_at = CURRENT_TIMESTAMP,
               suspended_reason = %s WHERE id = %s''',
            (notes or 'اشتراك موقوف', school_id),
            commit=True,
        )
    elif status in ('active', 'trial'):
        _execute(
            '''UPDATE schools SET is_suspended = 0, suspended_at = NULL, suspended_reason = NULL
               WHERE id = %s''',
            (school_id,),
            commit=True,
        )
    return jsonify({'success': True})


# ---- School applications / onboarding ----
_APPLY_CAPTCHA_PURPOSE = 'apply_captcha'


def _captcha_sig(nonce, answer):
    return hmac.new(str(_jwt_secret()).encode('utf-8'),
                    f'{nonce}:{answer}'.encode('utf-8'), hashlib.sha256).hexdigest()


@commercial_bp.route('/api/public/captcha', methods=['GET'])
def public_captcha():
    """سؤال حسابي بسيط يُتحقق منه في الخادم (يمنع الإرسال الآلي لنموذج الطلب)."""
    a, b = secrets.randbelow(9) + 1, secrets.randbelow(9) + 1
    if secrets.randbelow(2):
        question, answer = f'{a} + {b}', a + b
    else:
        a, b = max(a, b), min(a, b)
        question, answer = f'{a} - {b}', a - b
    nonce = secrets.token_hex(8)
    token = jwt.encode({
        'purpose': _APPLY_CAPTCHA_PURPOSE, 'n': nonce, 's': _captcha_sig(nonce, answer),
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=15),
    }, _jwt_secret(), algorithm='HS256')
    resp = jsonify({'success': True, 'question': question, 'token': token})
    resp.headers['Cache-Control'] = 'no-store'
    return resp


def _captcha_ok(token, answer):
    try:
        payload = jwt.decode(str(token or ''), _jwt_secret(), algorithms=['HS256'])
        if payload.get('purpose') != _APPLY_CAPTCHA_PURPOSE:
            return False
        return hmac.compare_digest(payload.get('s', ''), _captcha_sig(payload.get('n', ''), str(answer).strip()))
    except Exception:
        return False


_GOVERNORATES = {
    'بغداد', 'البصرة', 'نينوى', 'أربيل', 'السليمانية', 'دهوك', 'كركوك', 'الأنبار', 'صلاح الدين',
    'ديالى', 'واسط', 'بابل', 'كربلاء', 'النجف', 'القادسية', 'ذي قار', 'ميسان', 'المثنى',
}


def _clean(data, key, limit=255):
    return str(data.get(key) or '').strip()[:limit]


def _vault_encrypt(plain: str) -> str:
    from cryptography.fernet import Fernet
    secret = os.getenv('PASSWORD_VAULT_KEY') or _jwt_secret()
    key = base64.urlsafe_b64encode(hashlib.sha256(str(secret).encode('utf-8')).digest())
    return Fernet(key).encrypt(plain.encode('utf-8')).decode('utf-8')


@commercial_bp.route('/api/public/school-applications', methods=['POST'])
def submit_school_application():
    data = request.get_json(silent=True) or {}

    # حقل فخّ للروبوتات: يبقى فارغاً عند الإنسان
    if str(data.get('website') or '').strip():
        return jsonify({'success': True}), 201

    if not _captcha_ok(data.get('captcha_token'), data.get('captcha_answer')):
        return jsonify({
            'error': 'Captcha answer is wrong or expired',
            'error_ar': 'الإجابة عن سؤال التحقق غير صحيحة أو انتهت صلاحيته'
        }), 400

    school_name = _clean(data, 'school_name')
    contact_name = _clean(data, 'contact_name')
    contact_phone = _clean(data, 'contact_phone', 50)
    contact_email = _clean(data, 'contact_email').lower()
    governorate = _clean(data, 'governorate', 100)
    accepted_terms = bool(data.get('accepted_terms'))

    digits = ''.join(ch for ch in contact_phone if ch.isdigit())
    if not school_name or not contact_name or not accepted_terms:
        return jsonify({
            'error': 'Missing required fields or terms not accepted',
            'error_ar': 'الحقول المطلوبة أو الموافقة على الشروط ناقصة'
        }), 400
    if not (10 <= len(digits) <= 15):
        return jsonify({'error': 'Invalid phone', 'error_ar': 'رقم هاتف المدير غير صحيح'}), 400
    if contact_email and ('@' not in contact_email or '.' not in contact_email.split('@')[-1]):
        return jsonify({'error': 'Invalid email', 'error_ar': 'البريد الإلكتروني غير صحيح'}), 400
    if governorate not in _GOVERNORATES:
        return jsonify({'error': 'Invalid governorate', 'error_ar': 'اختر المحافظة'}), 400

    try:
        approx_students = max(0, min(int(data.get('approx_students') or 0), 100000))
    except (TypeError, ValueError):
        approx_students = 0
    subscription_type = _clean(data, 'subscription_type', 100) or 'المنصة فقط'

    result = _execute(
        '''INSERT INTO school_applications
           (school_name, contact_name, contact_email, contact_phone, study_type, level, gender_type,
            school_type, approx_students, authorized_name, authorized_phone, subscription_type,
            governorate, district, subdistrict, village, landmark, status)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')''',
        (school_name, contact_name, contact_email, contact_phone,
         _clean(data, 'study_type', 100) or 'صباحي',
         _clean(data, 'level', 100) or 'ابتدائي',
         _clean(data, 'gender_type', 50) or 'مختلطة',
         _clean(data, 'school_type', 50) or 'حكومي', approx_students,
         _clean(data, 'authorized_name'), _clean(data, 'authorized_phone', 50), subscription_type,
         governorate, _clean(data, 'district', 150), _clean(data, 'subdistrict', 150),
         _clean(data, 'village', 150), _clean(data, 'landmark')),
        commit=True,
    )
    if contact_email:
        try:
            from core.email import send_email
            send_email(
                contact_email,
                'طلب انضمام EduFlow',
                f'تم استلام طلب انضمام مدرسة {school_name}. سيتم مراجعته من الإدارة والتواصل معكم.',
            )
        except Exception:
            pass
    return jsonify({'success': True, 'id': (result or {}).get('lastrowid')}), 201


@commercial_bp.route('/api/admin/school-applications', methods=['GET'])
@_roles_required('admin')
def list_school_applications():
    status = request.args.get('status')
    if status:
        result = _execute(
            'SELECT * FROM school_applications WHERE status = %s ORDER BY created_at DESC',
            (status,),
        )
    else:
        result = _execute('SELECT * FROM school_applications ORDER BY created_at DESC')
    return jsonify({'success': True, 'applications': (result or {}).get('rows') or []})


@commercial_bp.route('/api/admin/school-applications/<int:app_id>/approve', methods=['POST'])
@_roles_required('admin')
def approve_school_application(app_id):
    app_row = _execute('SELECT * FROM school_applications WHERE id = %s', (app_id,), fetchone=True)
    row = (app_row or {}).get('rows')
    if not row:
        return jsonify({'error': 'Not found', 'error_ar': 'الطلب غير موجود'}), 404
    if row.get('status') != 'pending':
        return jsonify({'error': 'Already processed', 'error_ar': 'تمت معالجة الطلب مسبقاً'}), 400

    code = get_unique_school_code()
    temp_password = secrets.token_urlsafe(10)
    password_hash = _hash_password(temp_password)
    created = _execute(
        '''INSERT INTO schools (name, code, password_hash, password_enc, study_type, level, gender_type)
           VALUES (%s, %s, %s, %s, %s, %s, %s)''',
        (row['school_name'], code, password_hash, _vault_encrypt(temp_password),
         row['study_type'], row['level'], row['gender_type']),
        commit=True,
    )
    school_id = (created or {}).get('lastrowid')
    plan = _execute("SELECT id FROM plans WHERE code = 'starter' AND is_active = 1 LIMIT 1", fetchone=True)
    plan_id = ((plan or {}).get('rows') or {}).get('id')
    if not plan_id:
        plan = _execute('SELECT id FROM plans WHERE is_active = 1 ORDER BY id LIMIT 1', fetchone=True)
        plan_id = ((plan or {}).get('rows') or {}).get('id')
    if plan_id and school_id:
        _execute(
            '''INSERT INTO school_subscriptions
               (school_id, plan_id, status, starts_at, notes, updated_by)
               VALUES (%s, %s, 'trial', CURRENT_TIMESTAMP, 'Approved application', %s)''',
            (school_id, plan_id, g.current_user.get('id')),
            commit=True,
        )
    _execute(
        '''UPDATE school_applications
           SET status = 'approved', reviewed_at = CURRENT_TIMESTAMP, school_id = %s
           WHERE id = %s''',
        (school_id, app_id),
        commit=True,
    )
    try:
        if not row.get('contact_email'):
            raise ValueError('no email')
        from core.email import send_email
        send_email(
            row['contact_email'],
            'تمت الموافقة على طلب EduFlow',
            f'رمز المدرسة: {code}\nكلمة المرور المؤقتة: {temp_password}\nيُنصح بتغييرها فوراً.',
        )
    except Exception:
        pass
    return jsonify({
        'success': True,
        'school_id': school_id,
        'school_code': code,
        'temporary_password': temp_password,
    })


@commercial_bp.route('/api/admin/school-applications/<int:app_id>/reject', methods=['POST'])
@_roles_required('admin')
def reject_school_application(app_id):
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or 'مرفوض')
    _execute(
        '''UPDATE school_applications
           SET status = 'rejected', review_notes = %s, reviewed_at = CURRENT_TIMESTAMP
           WHERE id = %s''',
        (reason, app_id),
        commit=True,
    )
    return jsonify({'success': True})


# ---- Parent portal ----
@commercial_bp.route('/api/parent/login', methods=['POST'])
def parent_login():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email') or '').strip().lower()
    password = str(data.get('password') or '')
    result = _execute('SELECT * FROM parents WHERE email = %s', (email,), fetchone=True)
    parent = (result or {}).get('rows')
    if not parent or not parent.get('password_hash'):
        return jsonify({'error': 'Invalid credentials', 'error_ar': 'بيانات الدخول غير صحيحة'}), 401
    if not bcrypt.checkpw(password.encode('utf-8'), parent['password_hash'].encode('utf-8')):
        return jsonify({'error': 'Invalid credentials', 'error_ar': 'بيانات الدخول غير صحيحة'}), 401
    token = jwt.encode({
        'id': parent['id'],
        'role': 'parent',
        'email': parent['email'],
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24),
    }, _jwt_secret(), algorithm='HS256')
    return jsonify({
        'success': True,
        'token': token,
        'parent': {'id': parent['id'], 'full_name': parent.get('full_name'), 'email': parent['email']},
    })


@commercial_bp.route('/api/parent/children', methods=['GET'])
@_roles_required('parent')
def parent_children():
    parent_id = g.current_user['id']
    result = _execute(
        '''SELECT s.id, s.full_name, s.student_code, s.grade, s.room, s.school_id
           FROM parent_students ps
           JOIN students s ON s.id = ps.student_id
           WHERE ps.parent_id = %s''',
        (parent_id,),
    )
    return jsonify({'success': True, 'children': (result or {}).get('rows') or []})


@commercial_bp.route('/api/parent/children/<int:student_id>/grades', methods=['GET'])
@_roles_required('parent')
def parent_child_grades(student_id):
    parent_id = g.current_user['id']
    link = _execute(
        'SELECT 1 AS ok FROM parent_students WHERE parent_id = %s AND student_id = %s',
        (parent_id, student_id),
        fetchone=True,
    )
    if not link or not link.get('rows'):
        return jsonify({'error': 'Forbidden', 'error_ar': 'غير مصرح'}), 403
    grades = _execute(
        '''SELECT sg.*, sg.subject_name AS subject_name
           FROM student_grades sg
           WHERE sg.student_id = %s
           ORDER BY sg.id DESC LIMIT 200''',
        (student_id,),
    )
    return jsonify({'success': True, 'grades': (grades or {}).get('rows') or []})


@commercial_bp.route('/api/school/parents', methods=['POST'])
@_roles_required('admin', 'school')
def create_parent():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email') or '').strip().lower()
    full_name = str(data.get('full_name') or '').strip()
    password = str(data.get('password') or secrets.token_urlsafe(8))
    student_ids = data.get('student_ids') or []
    if not email or not full_name:
        return jsonify({'error': 'email and full_name required', 'error_ar': 'البريد والاسم مطلوبان'}), 400
    created = _execute(
        'INSERT INTO parents (full_name, email, password_hash, phone) VALUES (%s, %s, %s, %s)',
        (full_name, email, _hash_password(password), str(data.get('phone') or '')),
        commit=True,
    )
    parent_id = (created or {}).get('lastrowid')
    for sid in student_ids:
        _execute(
            'INSERT INTO parent_students (parent_id, student_id) VALUES (%s, %s)',
            (parent_id, int(sid)),
            commit=True,
        )
    return jsonify({'success': True, 'id': parent_id, 'temporary_password': password}), 201


# ---- Student fees (school-internal, not platform billing) ----
@commercial_bp.route('/api/schools/<int:school_id>/fees', methods=['GET'])
@_roles_required('admin', 'school')
def list_fees(school_id):
    user = g.current_user
    if user.get('role') == 'school' and int(user.get('id')) != int(school_id):
        return jsonify({'error': 'Forbidden', 'error_ar': 'غير مصرح'}), 403
    result = _execute(
        '''SELECT f.*, s.full_name AS student_name, s.student_code
           FROM student_fees f
           JOIN students s ON s.id = f.student_id
           WHERE f.school_id = %s
           ORDER BY f.id DESC''',
        (school_id,),
    )
    return jsonify({'success': True, 'fees': (result or {}).get('rows') or []})


@commercial_bp.route('/api/schools/<int:school_id>/fees', methods=['POST'])
@_roles_required('admin', 'school')
def create_fee(school_id):
    user = g.current_user
    if user.get('role') == 'school' and int(user.get('id')) != int(school_id):
        return jsonify({'error': 'Forbidden', 'error_ar': 'غير مصرح'}), 403
    data = request.get_json(silent=True) or {}
    student_id = data.get('student_id')
    title = str(data.get('title') or '').strip()
    amount = float(data.get('amount') or 0)
    if not student_id or not title:
        return jsonify({'error': 'student_id and title required', 'error_ar': 'الطالب والعنوان مطلوبان'}), 400
    result = _execute(
        '''INSERT INTO student_fees (school_id, student_id, title, amount, status, due_date, notes)
           VALUES (%s, %s, %s, %s, %s, %s, %s)''',
        (
            school_id,
            student_id,
            title,
            amount,
            str(data.get('status') or 'unpaid'),
            data.get('due_date'),
            str(data.get('notes') or ''),
        ),
        commit=True,
    )
    return jsonify({'success': True, 'id': (result or {}).get('lastrowid')}), 201


@commercial_bp.route('/api/fees/<int:fee_id>', methods=['PUT'])
@_roles_required('admin', 'school')
def update_fee(fee_id):
    data = request.get_json(silent=True) or {}
    status = data.get('status')
    _execute(
        '''UPDATE student_fees
           SET status = COALESCE(%s, status),
               paid_at = CASE WHEN %s = 'paid' THEN CURRENT_TIMESTAMP ELSE paid_at END,
               notes = COALESCE(%s, notes)
           WHERE id = %s''',
        (status, status, data.get('notes'), fee_id),
        commit=True,
    )
    return jsonify({'success': True})
