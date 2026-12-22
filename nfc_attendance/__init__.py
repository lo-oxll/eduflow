"""وحدة حضور البطاقات (NFC) — Flask Blueprint.

الدمج في EduFlow:
    from nfc_attendance import register_nfc
    register_nfc(app, login_check=my_check)   # my_check: دالة تُرجع None أو Response (مثلاً تتحقق من JWT)
الجداول تبدأ بـ nfc_ وتُنشأ تلقائياً في نفس قاعدة البيانات (DATABASE_URL).
لربطها بجدول طلاب EduFlow الحالي: عدّل استعلامات nfc_students أدناه فقط.
"""
import csv
import glob
import hmac
import io
import base64
import json
import logging
import os
import secrets
import shutil
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from flask import (make_response, Blueprint, Response, abort, current_app, g, jsonify, redirect, render_template,
                   request, session, stream_with_context, url_for)
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from . import reader

bp = Blueprint("nfc", __name__, url_prefix="/nfc", template_folder="templates",
               static_folder="static", static_url_path="/nfc-static")
_engine = None
_auth_enabled = False
_backup_started = False
_last_backup = {"at": None, "file": None, "error": None, "mirror": None, "mirror_dir": None,
                "mirrors": [], "verify": None}
_login_check = None
_dispatcher_started = False
_enroll_until = 0.0          # أثناء فتح صفحة ربط البطاقات لا تُسجَّل مسحات الحضور
_scan_lock = threading.Lock()  # معالجة المسحات متسلسلة (تمنع سباق الدخول/الخروج)
_last_seen = {}              # uid -> (reader, time) لكشف استنساخ البطاقة
_fail, _fail_lock = {}, threading.Lock()
_DUMMY_HASH = generate_password_hash("nfc-dummy")
log = logging.getLogger("nfc")


def _json():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _kiosk_allowed():
    """قصر بث شاشة المسح على عناوين محددة عند ضبط NFC_KIOSK_IPS."""
    raw = (os.getenv("NFC_KIOSK_IPS") or "").strip()
    if not raw:
        return True
    allowed = {x.strip() for x in raw.replace(";", ",").split(",") if x.strip()}
    addr = request.remote_addr or ""
    if addr in allowed or addr in ("127.0.0.1", "::1"):
        return True
    fwd = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return bool(fwd and fwd in allowed)


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        abort(400, "قيمة رقمية غير صالحة")


def q(sql, **p):
    with _engine.begin() as c:
        r = c.execute(text(sql), p)
        return [dict(x._mapping) for x in r] if r.returns_rows else r.rowcount


def init_db(url):
    global _engine
    url = url.replace("postgres://", "postgresql://", 1)
    # SQLAlchemy 2.1 غيّر المشغّل الافتراضي إلى psycopg (v3)؛ المشروع يثبّت psycopg2 فقط.
    url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    opts = dict(future=True, pool_pre_ping=True)
    if not url.startswith("sqlite"):
        # Supabase poolers cap client connections: keep this pool small and alive.
        opts.update(
            pool_size=int(os.getenv("NFC_DB_POOL_SIZE", "3")), max_overflow=2, pool_recycle=300,
            connect_args={"keepalives": 1, "keepalives_idle": 30,
                          "keepalives_interval": 10, "keepalives_count": 5})
    _engine = create_engine(url, **opts)
    if _engine.dialect.name == "sqlite":
        @event.listens_for(_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if _engine.dialect.name == "sqlite" else "SERIAL PRIMARY KEY"
    for s in (
        f"CREATE TABLE IF NOT EXISTS nfc_students (id {pk}, name TEXT NOT NULL, class_name TEXT, info TEXT, address TEXT, created_at TEXT)",
        "CREATE TABLE IF NOT EXISTS nfc_cards (uid TEXT PRIMARY KEY, student_id INTEGER NOT NULL, created_at TEXT)",
        f"CREATE TABLE IF NOT EXISTS nfc_subjects (id {pk}, name TEXT NOT NULL, class_name TEXT)",
        f"CREATE TABLE IF NOT EXISTS nfc_attendance (id {pk}, student_id INTEGER NOT NULL, subject_id INTEGER NOT NULL, "
        "att_date TEXT NOT NULL, att_time TEXT, uid TEXT, exit_time TEXT, UNIQUE(student_id, subject_id, att_date))",
        f"CREATE TABLE IF NOT EXISTS nfc_teachers (id {pk}, name TEXT NOT NULL, info TEXT, created_at TEXT)",
        "CREATE TABLE IF NOT EXISTS nfc_teacher_homerooms (teacher_id INTEGER NOT NULL, class_name TEXT NOT NULL, "
        "PRIMARY KEY (teacher_id, class_name))",
        "CREATE TABLE IF NOT EXISTS nfc_teacher_cards (uid TEXT PRIMARY KEY, teacher_id INTEGER NOT NULL, created_at TEXT)",
        "CREATE TABLE IF NOT EXISTS nfc_teacher_subjects (teacher_id INTEGER NOT NULL, subject_id INTEGER NOT NULL, "
        "PRIMARY KEY (teacher_id, subject_id))",
        f"CREATE TABLE IF NOT EXISTS nfc_sessions (id {pk}, teacher_id INTEGER NOT NULL, subject_id INTEGER NOT NULL, "
        "class_name TEXT NOT NULL, att_date TEXT NOT NULL, checkin_time TEXT NOT NULL, checkout_time TEXT, ends_at TEXT)",
        "CREATE TABLE IF NOT EXISTS nfc_readers (reader_key TEXT PRIMARY KEY, class_name TEXT NOT NULL, label TEXT)",
        f"CREATE TABLE IF NOT EXISTS nfc_schedule (id {pk}, teacher_id INTEGER NOT NULL, subject_id INTEGER NOT NULL, "
        "day INTEGER NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL)",
        f"CREATE TABLE IF NOT EXISTS nfc_users (id {pk}, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL, "
        "role TEXT NOT NULL, created_at TEXT)",
        "CREATE TABLE IF NOT EXISTS nfc_meta (k TEXT PRIMARY KEY, v TEXT)",
        f"CREATE TABLE IF NOT EXISTS nfc_scans (id {pk}, ts TEXT, uid TEXT, reader_key TEXT, class_name TEXT, "
        "kind TEXT, who TEXT, status TEXT, error TEXT)",
        "CREATE INDEX IF NOT EXISTS nfc_scans_reader ON nfc_scans (reader_key, ts)",
        f"CREATE TABLE IF NOT EXISTS nfc_alerts (id {pk}, ts TEXT, uid TEXT, who TEXT, reader_a TEXT, \
reader_b TEXT, seconds INTEGER)",
    ):
        q(s)
    for col, ddl in (
        ("session_id", "ALTER TABLE nfc_attendance ADD COLUMN session_id INTEGER"),
        ("exit_time", "ALTER TABLE nfc_attendance ADD COLUMN exit_time TEXT"),
        ("exit_auto", "ALTER TABLE nfc_attendance ADD COLUMN exit_auto INTEGER DEFAULT 0"),
        ("ends_at", "ALTER TABLE nfc_sessions ADD COLUMN ends_at TEXT"),
        ("manual", "ALTER TABLE nfc_attendance ADD COLUMN manual INTEGER DEFAULT 0"),
        ("manual_by", "ALTER TABLE nfc_attendance ADD COLUMN manual_by TEXT"),
        ("manual_note", "ALTER TABLE nfc_attendance ADD COLUMN manual_note TEXT"),
        ("active", "ALTER TABLE nfc_students ADD COLUMN active INTEGER DEFAULT 1"),
        ("address", "ALTER TABLE nfc_students ADD COLUMN address TEXT"),
        ("external_ref", "ALTER TABLE nfc_students ADD COLUMN external_ref TEXT"),
        ("external_ref", "ALTER TABLE nfc_teachers ADD COLUMN external_ref TEXT"),
        ("must_change", "ALTER TABLE nfc_users ADD COLUMN must_change INTEGER DEFAULT 0"),
        ("school_id", "ALTER TABLE nfc_students ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_teachers ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_subjects ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_readers ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_sessions ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_scans ADD COLUMN school_id INTEGER"),
        ("school_id", "ALTER TABLE nfc_alerts ADD COLUMN school_id INTEGER"),
    ):
        try:
            q(ddl)
        except Exception:
            pass  # العمود موجود مسبقاً
    for idx in (
        "CREATE INDEX IF NOT EXISTS nfc_attendance_student_date ON nfc_attendance (student_id, att_date)",
        "CREATE INDEX IF NOT EXISTS nfc_attendance_session ON nfc_attendance (session_id)",
        "CREATE INDEX IF NOT EXISTS nfc_attendance_date ON nfc_attendance (att_date)",
        "CREATE INDEX IF NOT EXISTS nfc_sessions_teacher_date ON nfc_sessions (teacher_id, att_date)",
        "CREATE INDEX IF NOT EXISTS nfc_sessions_open ON nfc_sessions (checkout_time)",
        "CREATE INDEX IF NOT EXISTS nfc_schedule_day ON nfc_schedule (day, start_time, end_time)",
        "CREATE INDEX IF NOT EXISTS nfc_students_school ON nfc_students (school_id, class_name)",
        "CREATE INDEX IF NOT EXISTS nfc_teachers_school ON nfc_teachers (school_id)",
        "CREATE INDEX IF NOT EXISTS nfc_subjects_school ON nfc_subjects (school_id, class_name)",
        "CREATE INDEX IF NOT EXISTS nfc_sessions_school_date ON nfc_sessions (school_id, att_date)",
        "CREATE INDEX IF NOT EXISTS nfc_scans_school ON nfc_scans (school_id, ts)",
    ):
        try:
            q(idx)
        except Exception:
            pass
    # صور الطلاب للبطاقة، مفتاحها رقم الطالب في EduFlow (جدول إضافي لا يمسّ الموجود)
    q("CREATE TABLE IF NOT EXISTS nfc_photos (ext_id INTEGER PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT)")
    _migrate_timestamps()
    _backfill_school_ids()
    _seed_admin()


def _migrate_timestamps():
    """تحويل الأوقات القديمة HH:MM:SS إلى تاريخ ووقت كاملين (آمن للتكرار)."""
    for sql in (
        "UPDATE nfc_attendance SET att_time = att_date || ' ' || att_time "
        "WHERE att_time IS NOT NULL AND LENGTH(att_time)=8",
        "UPDATE nfc_attendance SET exit_time = att_date || ' ' || exit_time "
        "WHERE exit_time IS NOT NULL AND LENGTH(exit_time)=8",
        "UPDATE nfc_sessions SET checkin_time = att_date || ' ' || checkin_time WHERE LENGTH(checkin_time)=8",
        "UPDATE nfc_sessions SET checkout_time = att_date || ' ' || checkout_time "
        "WHERE checkout_time IS NOT NULL AND LENGTH(checkout_time)=8",
    ):
        try:
            q(sql)
        except Exception:
            pass


def _backfill_school_ids():
    """يملأ school_id للسجلات القديمة المستوردة من EduFlow (يُستنتج من external_ref). آمن للتكرار.
    المواد القديمة المشتركة بين مدارس والقرّاء اليدويون تبقى بلا مدرسة (يعيّنها المدير)."""
    try:
        for r in q("SELECT id, external_ref FROM nfc_students WHERE school_id IS NULL AND external_ref LIKE 'eduflow:%'"):
            p = str(r["external_ref"]).split(":")
            if len(p) == 3 and p[1].isdigit():
                q("UPDATE nfc_students SET school_id=:s WHERE id=:i", s=int(p[1]), i=r["id"])
        for r in q("SELECT id, external_ref FROM nfc_teachers WHERE school_id IS NULL AND external_ref LIKE 'eduflow:t:%'"):
            p = str(r["external_ref"]).split(":")
            if len(p) == 4 and p[2].isdigit():
                q("UPDATE nfc_teachers SET school_id=:s WHERE id=:i", s=int(p[2]), i=r["id"])
        q("UPDATE nfc_sessions SET school_id=(SELECT t.school_id FROM nfc_teachers t WHERE t.id=nfc_sessions.teacher_id) "
          "WHERE school_id IS NULL")
        rows = q("SELECT ts.subject_id AS sid, MIN(t.school_id) AS lo, MAX(t.school_id) AS hi "
                 "FROM nfc_teacher_subjects ts JOIN nfc_teachers t ON t.id=ts.teacher_id "
                 "JOIN nfc_subjects s ON s.id=ts.subject_id "
                 "WHERE s.school_id IS NULL AND t.school_id IS NOT NULL GROUP BY ts.subject_id")
        for r in rows:
            if r["lo"] == r["hi"]:
                q("UPDATE nfc_subjects SET school_id=:s WHERE id=:i", s=r["lo"], i=r["sid"])
    except Exception:  # noqa: BLE001
        log.exception("backfill school_id")


def _seed_admin():
    if q("SELECT id FROM nfc_users LIMIT 1"):
        return
    pw = os.getenv("NFC_ADMIN_PASSWORD")
    generated = not pw
    if generated:
        pw = secrets.token_urlsafe(9)
    q("INSERT INTO nfc_users (username,pw_hash,role,created_at,must_change) VALUES (:u,:p,'admin',:t,:m)",
      u="admin", p=generate_password_hash(pw), t=_now(), m=1 if generated else 0)
    if generated:
        print("[nfc] تم إنشاء حساب المدير — المستخدم: admin  كلمة المرور المؤقتة: %s  "
              "(تُعرض مرة واحدة؛ سيُطلب تغييرها عند أول دخول)" % pw, flush=True)


def _secret_key():
    env = os.getenv("NFC_SECRET_KEY")
    if env:
        return env
    r = q("SELECT v FROM nfc_meta WHERE k='secret_key'")
    if r:
        return r[0]["v"]
    key = os.urandom(24).hex()
    q("INSERT INTO nfc_meta (k,v) VALUES ('secret_key',:v)", v=key)
    return key


def register_nfc(app, database_url=None, login_check=None, start_reader=True, start_dispatcher=True):
    global _auth_enabled, _login_check
    init_db(database_url or os.getenv("NFC_DATABASE_URL") or os.getenv("DATABASE_URL") or "sqlite:///nfc_attendance.db")
    _login_check = login_check
    _auth_enabled = login_check is None
    _warn_weak_users()
    app.config.setdefault("SEND_FILE_MAX_AGE_DEFAULT", 0)
    if _auth_enabled:
        if not app.secret_key:
            app.secret_key = _secret_key()
        app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
        if not app.config.get("SESSION_COOKIE_SAMESITE"):
            app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
        if os.getenv("NFC_COOKIE_SECURE") == "1":
            app.config["SESSION_COOKIE_SECURE"] = True
    app.register_blueprint(bp)
    primary = not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    if start_reader and primary:
        reader.start()
    if start_dispatcher and primary:
        _start_dispatcher(app)
    if primary:
        _start_backup()
    if primary and start_reader and os.getenv("NFC_AUTO_IMPORT", "1") != "0":
        threading.Thread(target=_auto_sync_eduflow, daemon=True, name="nfc-eduflow-sync").start()


@bp.context_processor
def _ctx():
    user = None
    row = getattr(g, "nfc_row", None)
    if _auth_enabled and row:
        user = {"id": row["id"], "username": row["username"], "role": row["role"]}
    sso = getattr(g, "nfc_sso_user", None)
    if user is None and sso:
        user = {"id": sso.get("id"), "username": sso.get("username") or sso.get("name") or "",
                "role": sso.get("role")}
    admin = bool(user and user["role"] in ("admin", "school"))
    teacher = bool(user and user["role"] == "teacher")
    return {"nfc_sim": os.getenv("NFC_SIMULATE") == "1" and (not _auth_enabled or admin),
            "nfc_auth": _auth_enabled, "nfc_sso": not _auth_enabled, "nfc_user": user, "nfc_admin": admin,
            "nfc_teacher": teacher,
            "nfc_picker": bool(sso and sso.get("role") == "admin"),
            "nfc_must_change": bool(row and row.get("must_change")),
            "csp_nonce": getattr(g, "csp_nonce", "")}


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------ security layer
@bp.before_request
def _nonce():
    g.csp_nonce = secrets.token_urlsafe(16)


@bp.before_request
def _csrf_guard():
    """حماية CSRF: الطلبات المعدِّلة يجب أن تكون من نفس الأصل، وواجهات API تقبل JSON فقط."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    origin = request.headers.get("Origin")
    if origin and urlparse(origin).netloc != request.host:
        if request.path.startswith("/nfc/api/"):
            return jsonify(error="طلب من أصل غير مسموح"), 403
        return "طلب من أصل غير مسموح", 403
    if request.path.startswith("/nfc/api/") and not request.is_json:
        return jsonify(error="يجب أن يكون الطلب JSON"), 415
    return None


@bp.before_request
def _gate():
    if _login_check is not None:
        return _login_check()
    if _auth_enabled:
        return _auth_guard()
    return None


@bp.after_request
def _headers(resp):
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "same-origin")
    h.setdefault("Content-Security-Policy",
                 "default-src 'self'; script-src 'self' 'nonce-%s'; style-src 'self' 'unsafe-inline'; "
                 "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; "
                 "form-action 'self'" % getattr(g, "csp_nonce", ""))
    if resp.mimetype == "application/json":
        h.setdefault("Cache-Control", "no-store")
    return resp


# 404 صراحةً: معالج 404 العام في server.py يردّ بصفحة index.html (200) فيُخفي أخطاء واجهات /nfc/api
@bp.errorhandler(404)
@bp.errorhandler(HTTPException)
def _http_error(e):
    if request.path.startswith("/nfc/api/"):
        return jsonify(error=e.description), e.code
    return e


_OPERATOR_ALLOWED = {
    "nfc.index", "nfc.attendance_page", "nfc.login", "nfc.logout", "nfc.admin_entry",
    "nfc.status", "nfc.events", "nfc.attend",
    "nfc.session_current", "nfc.readers_list", "nfc.account_page",
    "nfc.change_password",
}
_MUST_CHANGE_OK = {"nfc.account_page", "nfc.change_password", "nfc.logout", "nfc.status", "nfc.login"}
_PUBLIC_ENDPOINTS = {
    "nfc.login", "nfc.static", "nfc.index", "nfc.attendance_page",
    "nfc.status", "nfc.events", "nfc.admin_entry", "nfc.phone_page",
}


def _current_user():
    uid = session.get("nfc_user")
    if not uid:
        return None
    r = q("SELECT id,username,role,must_change FROM nfc_users WHERE id=:i", i=uid)
    return r[0] if r else None


def _warn_weak_users():
    try:
        rows = q("SELECT username,pw_hash FROM nfc_users")
    except Exception:
        return
    for u in rows:
        try:
            if check_password_hash(u["pw_hash"], "admin123"):
                log.warning("المستخدم %s يستخدم كلمة المرور الافتراضية — غيّرها", u["username"])
        except Exception:
            continue


def _admin_idle_seconds():
    try:
        minutes = float(os.getenv("NFC_ADMIN_IDLE_MINUTES", "15"))
    except ValueError:
        minutes = 15.0
    return max(0, minutes * 60)


def _auth_guard():
    ep = request.endpoint or ""
    if ep in _PUBLIC_ENDPOINTS:
        return None
    is_api = request.path.startswith("/nfc/api/")
    row = _current_user()  # الدور يُقرأ من القاعدة في كل طلب: حذف/تغيير المستخدم يسري فوراً
    if not row:
        session.clear()
        if is_api:
            return jsonify(error="يجب تسجيل الدخول"), 401
        return redirect(url_for("nfc.login", next=request.path))
    g.nfc_row = row
    idle = _admin_idle_seconds()
    if row["role"] == "admin" and idle:
        now = time.time()
        try:
            last = float(session.get("nfc_last") or now)
        except (TypeError, ValueError):
            last = now
        if now - last > idle:
            session.clear()
            if is_api:
                return jsonify(error="انتهت جلسة الإدارة — أعد الدخول"), 401
            return redirect(url_for("nfc.index"))
        session["nfc_last"] = now
    if row.get("must_change") and ep not in _MUST_CHANGE_OK:
        if is_api:
            return jsonify(error="يجب تغيير كلمة المرور أولاً"), 403
        return redirect(url_for("nfc.account_page"))
    if row["role"] != "admin" and ep not in _OPERATOR_ALLOWED:
        if is_api:
            return jsonify(error="صلاحية المدير مطلوبة"), 403
        return redirect(url_for("nfc.attendance_page"))
    return None


def _login_limits():
    try:
        mx = int(os.getenv("NFC_LOGIN_MAX", "5"))
        win = int(os.getenv("NFC_LOGIN_LOCK_SECONDS", "300"))
    except ValueError:
        mx, win = 5, 300
    return max(1, mx), max(1, win)


def _login_wait(keys):
    mx, win = _login_limits()
    now = time.time()
    with _fail_lock:
        if len(_fail) > 10000:
            for k in [k for k, v in _fail.items() if not v or now - v[-1] > win]:
                _fail.pop(k, None)
        for k, lim in zip(keys, (mx, mx * 4)):
            ts = [t for t in _fail.get(k, []) if now - t < win]
            _fail[k] = ts
            if len(ts) >= lim:
                return int(ts[-lim] + win - now) + 1
    return 0


def _login_fail(keys):
    now = time.time()
    with _fail_lock:
        for k in keys:
            _fail.setdefault(k, []).append(now)


def _login_ok(key):
    with _fail_lock:
        _fail.pop(key, None)


# ------------------------------------------------ المدارس: عزل البيانات وتفعيل الميزة
_FLAGS_TTL = 5.0
_flags = {"at": 0.0, "rows": {}}
_flags_lock = threading.Lock()


def _ef_rows(sql, **p):
    """قراءة من قاعدة EduFlow: المحرك نفسه مع PostgreSQL، وملف school.db (للقراءة فقط) مع SQLite."""
    if _engine is not None and _engine.dialect.name != "sqlite":
        return q(sql, **p)
    path = _eduflow_db_path()
    if not os.path.exists(path):
        raise FileNotFoundError("قاعدة EduFlow غير موجودة في هذا المسار")
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA query_only = ON")
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, p).fetchall()]
    finally:
        conn.close()


def _schools_info(force=False):
    """{school_id: {id, name, enabled}} — enabled = ميزة NFC مفعّلة والمدرسة غير موقوفة."""
    now = time.time()
    with _flags_lock:
        if not force and now - _flags["at"] < _FLAGS_TTL:
            return _flags["rows"]
    try:
        rows = _ef_rows("SELECT id, name, nfc_enabled, is_suspended FROM schools")
    except Exception:  # noqa: BLE001
        log.exception("تعذّر قراءة إعدادات المدارس")
        return {}
    info = {int(r["id"]): {"id": int(r["id"]), "name": r["name"],
                           "enabled": bool(r["nfc_enabled"]) and not r["is_suspended"]} for r in rows}
    with _flags_lock:
        _flags.update(at=now, rows=info)
    return info


def school_nfc_enabled(school_id):
    """هل ميزة بطاقات NFC مفعّلة لهذه المدرسة؟ (تُقرأ من حقل schools.nfc_enabled)."""
    if _auth_enabled:      # الوضع المستقل بلا EduFlow: مدرسة واحدة ضمنياً، الميزة مفعّلة
        return True
    try:
        sid = int(school_id)
    except (TypeError, ValueError):
        return False
    return bool(_schools_info().get(sid, {}).get("enabled"))


def _is_global():
    """مدير النظام (أو وضع الحسابات المستقل): يرى كل المدارس."""
    u = _sso_user()
    return u is None or u.get("role") == "admin"


def _own_school():
    u = _sso_user() or {}
    raw = u.get("id") if u.get("role") == "school" else u.get("school_id")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _sid(required=False):
    """مدرسة الطلب: لحساب المدرسة/المعلم مدرستهما دائماً، ولمدير النظام المدرسة المختارة
    (ترويسة X-School-Id أو school_id) أو None لكل المدارس."""
    if _auth_enabled:
        return None
    if not _is_global():
        sid = _own_school()
        if sid is None:
            abort(403, "حسابك غير مرتبط بمدرسة")
        return sid
    raw = request.headers.get("X-School-Id") or request.args.get("school_id")
    if not raw and request.method not in ("GET", "HEAD", "OPTIONS") and request.is_json:
        raw = _json().get("school_id")
    try:
        sid = int(raw) if raw not in (None, "") else None
    except (TypeError, ValueError):
        sid = None
    if required and sid is None:
        abort(400, "اختر المدرسة أولاً من أعلى الصفحة")
    return sid


def _and(col, sid, p, key="sch"):
    """شرط SQL لتقييد الاستعلام بمدرسة (فارغ لمدير النظام بلا تحديد)."""
    if sid is None:
        return ""
    p[key] = sid
    return " AND %s=:%s" % (col, key)


_OWNED = {"nfc_students": "id", "nfc_teachers": "id", "nfc_subjects": "id", "nfc_readers": "reader_key"}


def _owned(table, rid, sid):
    """يعيد السجل إن كان ضمن مدرسة الطلب، وإلا 404 (لا يُكشف وجود سجلات مدارس أخرى)."""
    r = q("SELECT * FROM %s WHERE %s=:i" % (table, _OWNED[table]), i=rid)
    if not r or (sid is not None and r[0].get("school_id") != sid):
        abort(404, "السجل غير موجود")
    return r[0]


def _card_school(uid):
    """(موجودة؟، مدرسة مالك البطاقة) لأي بطاقة مربوطة بطالب أو معلم."""
    r = q("SELECT s.school_id FROM nfc_cards c JOIN nfc_students s ON s.id=c.student_id WHERE c.uid=:u", u=uid)
    if not r:
        r = q("SELECT t.school_id FROM nfc_teacher_cards c JOIN nfc_teachers t ON t.id=c.teacher_id WHERE c.uid=:u", u=uid)
    return (True, r[0]["school_id"]) if r else (False, None)


def _check_card_free(uid, school_id):
    found, owner = _card_school(uid)
    if found and owner is not None and school_id is not None and owner != school_id:
        abort(409, "هذه البطاقة مرتبطة بشخص من مدرسة أخرى")


def _link(student_id, uid):
    uid = uid.strip().upper()
    st = q("SELECT school_id FROM nfc_students WHERE id=:i", i=student_id)
    _check_card_free(uid, st[0]["school_id"] if st else None)
    q("DELETE FROM nfc_teacher_cards WHERE uid=:u", u=uid)
    q("DELETE FROM nfc_cards WHERE uid=:u OR student_id=:s", u=uid, s=student_id)
    q("INSERT INTO nfc_cards (uid, student_id, created_at) VALUES (:u,:s,:t)", u=uid, s=student_id, t=_now())


def _qr_code(student_id):
    key = str(current_app.config.get("JWT_SECRET") or current_app.secret_key).encode()
    sig = hmac.new(key, b"card:%d" % int(student_id), "sha256").hexdigest()[:16]
    return ("EFS:%d.%s" % (int(student_id), sig)).upper()


def _qr_student_id(code):
    head, _, _sig = code.partition(".")
    if not (head.startswith("EFS:") and head[4:].isdigit() and len(head) < 16):
        return None
    sid = int(head[4:])
    return sid if hmac.compare_digest(code.encode(), _qr_code(sid).encode()) else None


def _valid_code(uid):
    if uid.startswith("EFS:"):
        return _qr_student_id(uid) is not None
    return 4 <= len(uid) <= 32 and all(c in "0123456789ABCDEF" for c in uid)


def _lookup(uid):
    if uid.strip().upper().startswith("EFS:"):
        sid = _qr_student_id(uid.strip().upper())
        r = q("SELECT * FROM nfc_students WHERE id=:i AND COALESCE(active,1)=1", i=sid) if sid else []
        return r[0] if r else None
    r = q("SELECT s.* FROM nfc_cards c JOIN nfc_students s ON s.id=c.student_id "
          "WHERE c.uid=:u AND COALESCE(s.active,1)=1", u=uid.strip().upper())
    return r[0] if r else None


def _link_teacher(teacher_id, uid):
    uid = uid.strip().upper()
    te = q("SELECT school_id FROM nfc_teachers WHERE id=:i", i=teacher_id)
    _check_card_free(uid, te[0]["school_id"] if te else None)
    q("DELETE FROM nfc_cards WHERE uid=:u", u=uid)
    q("DELETE FROM nfc_teacher_cards WHERE uid=:u OR teacher_id=:t", u=uid, t=teacher_id)
    q("INSERT INTO nfc_teacher_cards (uid, teacher_id, created_at) VALUES (:u,:t,:n)", u=uid, t=teacher_id, n=_now())


def _lookup_teacher(uid):
    r = q("SELECT t.* FROM nfc_teacher_cards c JOIN nfc_teachers t ON t.id=c.teacher_id WHERE c.uid=:u",
          u=uid.strip().upper())
    return r[0] if r else None


def _teacher_subjects(teacher_id):
    # مواد مدرسة المعلم فقط (لا تظهر مواد مدرسة أخرى حتى لو رُبطت قديماً)
    return q("SELECT s.id, s.name, s.class_name FROM nfc_teacher_subjects ts "
             "JOIN nfc_subjects s ON s.id=ts.subject_id JOIN nfc_teachers t ON t.id=ts.teacher_id "
             "WHERE ts.teacher_id=:t AND (s.school_id=t.school_id OR (s.school_id IS NULL AND t.school_id IS NULL)) "
             "ORDER BY s.class_name, s.name", t=teacher_id)


def _set_teacher_subjects(teacher_id, ids):
    te = q("SELECT school_id FROM nfc_teachers WHERE id=:t", t=teacher_id)
    school = te[0]["school_id"] if te else None
    q("DELETE FROM nfc_teacher_subjects WHERE teacher_id=:t", t=teacher_id)
    for sid in ids or []:
        sid = _int(sid)
        sub = q("SELECT school_id FROM nfc_subjects WHERE id=:i", i=sid)
        if sub and sub[0]["school_id"] == school:
            q("INSERT INTO nfc_teacher_subjects (teacher_id, subject_id) VALUES (:t,:s)", t=teacher_id, s=sid)


def _scheduled_for(subs):
    now = datetime.now()
    rows = q("SELECT subject_id FROM nfc_schedule WHERE day=:d AND start_time<=:h AND end_time>=:h",
             d=now.weekday(), h=now.strftime("%H:%M"))
    ids = {r["subject_id"] for r in rows}
    return [s for s in subs if s["id"] in ids]


def _open_session(teacher_id, day=None):
    r = q("SELECT * FROM nfc_sessions WHERE teacher_id=:t AND att_date=:d AND checkout_time IS NULL "
          "ORDER BY id DESC LIMIT 1", t=teacher_id, d=day or date.today().isoformat())
    return r[0] if r else None


def _session_subject(session):
    r = q("SELECT * FROM nfc_subjects WHERE id=:i", i=session["subject_id"])
    return r[0] if r else None


def _duration_minutes():
    try:
        return float(os.getenv("NFC_SESSION_MINUTES", "45"))
    except ValueError:
        return 45.0


def _session_end(s):
    if s.get("ends_at"):
        return datetime.strptime(s["ends_at"], "%Y-%m-%d %H:%M:%S")
    start = datetime.strptime(s["checkin_time"], "%Y-%m-%d %H:%M:%S")
    return start + timedelta(minutes=_duration_minutes())


def _close_session(s, when):
    stamp = when.strftime("%Y-%m-%d %H:%M:%S")
    q("UPDATE nfc_sessions SET checkout_time=:t WHERE id=:i", t=stamp, i=s["id"])
    # خروج المعلم يُسجّل خروج كل الحاضرين الذين لم يسجّلوا خروجهم
    q("UPDATE nfc_attendance SET exit_time=:t, exit_auto=1 WHERE session_id=:x AND exit_time IS NULL",
      t=stamp, x=s["id"])


def _room(reader_key):
    if not reader_key:
        return None
    r = q("SELECT * FROM nfc_readers WHERE reader_key=:k", k=reader_key)
    return r[0] if r else None


# ------------------------------------------------------------------ pages
def _kiosk_hint():
    want, see_all = _kiosk_scope()
    if want is None and not see_all:
        return "حدّد المدرسة: سجّل الدخول من لوحة المدرسة أو افتح هذه الصفحة بالرابط ‎/nfc/attendance?school=رقم_المدرسة"
    return ""


def _attendance_screen():
    resp = make_response(render_template("nfc/attendance.html", kiosk_hint=_kiosk_hint()))
    resp.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=()"
    return resp


_PHOTO_PREFIX = "data:image/jpeg;base64,"


def _photo_of(ext_id):
    r = q("SELECT data FROM nfc_photos WHERE ext_id=:i", i=ext_id)
    return r[0]["data"] if r else None


@bp.route("/api/my-photo", methods=["GET", "POST"])
def my_photo():
    """الطالب يقرأ/يرفع صورته فقط؛ الهوية من التوكن لا من الطلب."""
    u = _sso_user() or {}
    if u.get("role") != "student":
        return jsonify(error="للطلاب فقط"), 403
    me = int(u["id"])
    if request.method == "GET":
        return jsonify(photo=_photo_of(me))
    data = str(_json().get("photo") or "")
    if len(data) > 300000 or not data.startswith(_PHOTO_PREFIX):
        return jsonify(error="صورة غير صالحة"), 400
    try:
        raw = base64.b64decode(data[len(_PHOTO_PREFIX):], validate=True)
    except ValueError:
        return jsonify(error="صورة غير صالحة"), 400
    if not (raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9")):
        return jsonify(error="صورة غير صالحة"), 400
    q("INSERT INTO nfc_photos (ext_id, data, updated_at) VALUES (:i,:d,:t) "
      "ON CONFLICT (ext_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
      i=me, d=data, t=_now())
    return jsonify(ok=True)


@bp.get("/api/students/<int:sid>/photo")
def student_photo(sid):
    school = _sid()
    r = q("SELECT external_ref, school_id FROM nfc_students WHERE id=:i", i=sid)
    if not r or (school is not None and r[0]["school_id"] != school):
        return jsonify(error="الطالب غير موجود"), 404
    p = str(r[0]["external_ref"] or "").split(":")
    ok = len(p) == 3 and p[0] == "eduflow" and p[2].isdigit()
    return jsonify(photo=_photo_of(int(p[2])) if ok else None)


@bp.post("/api/portal-scan")
def portal_scan():
    """مسحة من كاميرا/NFC جهاز مستخدم داخل (مدرسة أو معلم أو مدير)، مقيّدة بمدرسته."""
    d = _json()
    uid = str(d.get("uid") or "").strip().upper()
    if not _valid_code(uid):
        return jsonify(error="رمز غير صالح"), 400
    sc = _sid()
    with _scan_lock:
        if uid.startswith("EFS:"):
            st = _lookup(uid)
            found, school = bool(st), (st or {}).get("school_id")
        else:
            found, school = _card_school(uid)
        if found and sc is not None and school != sc:
            return jsonify(error="هذه البطاقة تابعة لمدرسة أخرى"), 403
        data, code = _process_scan(uid, "", d.get("subject_id"))
    return jsonify(data), code


@bp.get("/")
def index():
    return _attendance_screen()


@bp.route("/login", methods=["GET", "POST"])
def login():
    if not _auth_enabled:
        return redirect(url_for("nfc.index"))
    if request.method == "GET" and _current_user():
        return redirect(url_for("nfc.index"))
    if not session.get("nfc_csrf"):
        session["nfc_csrf"] = secrets.token_urlsafe(24)
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        ip = request.remote_addr or ""
        keys = ("u:%s:%s" % (ip, username.lower()), "i:%s" % ip)
        if not hmac.compare_digest(session["nfc_csrf"], request.form.get("csrf") or ""):
            error = "انتهت صلاحية الصفحة، أعد المحاولة"
        elif _login_wait(keys):
            error = "محاولات كثيرة فاشلة. حاول بعد %d ثانية" % _login_wait(keys)
        else:
            row = q("SELECT * FROM nfc_users WHERE username=:u", u=username)
            ok = check_password_hash(row[0]["pw_hash"] if row else _DUMMY_HASH, password) and bool(row)
            if ok:
                _login_ok(keys[0])
                must = bool(row[0].get("must_change"))
                if password == "admin123" and not must:  # كلمة المرور الافتراضية القديمة
                    q("UPDATE nfc_users SET must_change=1 WHERE id=:i", i=row[0]["id"])
                    must = True
                session.clear()
                session["nfc_user"] = row[0]["id"]
                session["nfc_last"] = time.time()
                if must:
                    return redirect(url_for("nfc.account_page"))
                nxt = (request.form.get("next") or "").strip()
                if not nxt.startswith("/nfc") or nxt.startswith("/nfc/login"):
                    nxt = url_for("nfc.reports_page") if row[0]["role"] == "admin" else url_for("nfc.index")
                return redirect(nxt)
            _login_fail(keys)
            error = "اسم المستخدم أو كلمة المرور غير صحيحة"
    return render_template("nfc/login.html", error=error, csrf=session["nfc_csrf"])


@bp.get("/logout")
def logout():
    if not _auth_enabled:
        return redirect(url_for("nfc.index"))
    session.clear()
    return redirect(url_for("nfc.login"))


@bp.route("/admin", methods=["GET", "POST"])
def admin_entry():
    """مدخل مخصّص للمدير: زر من صفحة الحضور، والحساب يجب أن يكون بدور مدير."""
    if not _auth_enabled:
        return redirect(url_for("nfc.reports_page"))
    if not session.get("nfc_csrf"):
        session["nfc_csrf"] = secrets.token_urlsafe(24)
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        ip = request.remote_addr or ""
        keys = ("a:%s:%s" % (ip, username.lower()), "ai:%s" % ip)
        if not hmac.compare_digest(session["nfc_csrf"], request.form.get("csrf") or ""):
            error = "انتهت صلاحية الصفحة، أعد المحاولة"
        elif _login_wait(keys):
            error = "محاولات كثيرة فاشلة. حاول بعد %d ثانية" % _login_wait(keys)
        else:
            r = q("SELECT * FROM nfc_users WHERE username=:u", u=username)
            ok = check_password_hash(r[0]["pw_hash"] if r else _DUMMY_HASH, password) and bool(r)
            if not ok:
                _login_fail(keys)
                error = "اسم المستخدم أو كلمة المرور غير صحيحة"
            elif r[0]["role"] != "admin":
                _login_fail(keys)
                error = "هذا الحساب ليس مديراً — استخدم حساب المدير"
            else:
                _login_ok(keys[0])
                must = bool(r[0].get("must_change"))
                session.clear()
                session["nfc_user"] = r[0]["id"]
                session["nfc_last"] = time.time()
                if must:
                    return redirect(url_for("nfc.account_page"))
                return redirect(url_for("nfc.reports_page"))
    return render_template("nfc/admin_login.html", error=error, csrf=session["nfc_csrf"])


@bp.get("/account")
def account_page():
    if not _auth_enabled:
        return redirect(url_for("nfc.index"))
    return render_template("nfc/account.html")


@bp.get("/qr-cards")
def qr_cards_page():
    return render_template("nfc/qr_cards.html")


@bp.get("/cards")
def cards_page():
    return render_template("nfc/cards.html")


@bp.get("/attendance")
def attendance_page():
    return _attendance_screen()


@bp.get("/phone")
def phone_page():
    """صفحة تحوّل هاتفاً يدعم NFC إلى قارئ بعيد (Web NFC). لا أسرار فيها: المسحات تُرسل بمفتاح الجهاز."""
    resp = make_response(render_template("nfc/phone.html"))
    # الكاميرا (مسح QR) مسموحة لهذه الصفحة فقط؛ server.py يمنعها افتراضياً عبر setdefault
    resp.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=()"
    return resp


@bp.get("/live")
def live_page():
    return render_template("nfc/live.html")


@bp.get("/reports")
def reports_page():
    return render_template("nfc/reports.html")


@bp.get("/users")
def users_page():
    return render_template("nfc/users.html")


@bp.get("/teachers")
def teachers_page():
    return render_template("nfc/teachers.html")


def _sso_user():
    return getattr(g, "nfc_sso_user", None)


def _sso_teacher(teacher_id=None):
    u = _sso_user()
    if not u:
        return None, "سجّل الدخول بحساب معلم"
    role = u.get("role")
    if role in ("admin", "school"):
        if not teacher_id:
            return None, None
        row = q("SELECT id,name,school_id FROM nfc_teachers WHERE id=:i", i=_int(teacher_id))
        if not row or (role == "school" and row[0]["school_id"] != _own_school()):
            return None, "المعلم غير موجود"
        return row[0], None
    if role != "teacher":
        return None, "ليس لديك صلاحية"
    ref = "eduflow:t:%s:%s" % (u.get("school_id"), u.get("id"))
    row = q("SELECT id,name,school_id FROM nfc_teachers WHERE external_ref=:r", r=ref)
    if not row:
        row = q("SELECT id,name,school_id FROM nfc_teachers WHERE name=:n AND school_id=:s",
                n=(u.get("name") or "").strip(), s=_own_school())
    return (row[0], None) if row else (
        None, "لم يُنشأ ملفك في نظام الحضور بعد — اطلب من المدير تشغيل الاستيراد من EduFlow")


def _homeroom_classes(tid):
    return [r["class_name"] for r in q(
        "SELECT class_name FROM nfc_teacher_homerooms WHERE teacher_id=:t ORDER BY class_name", t=tid)]


def _students_in_homerooms(tid):
    classes = _homeroom_classes(tid)
    if not classes:
        return []
    names = {f"c{i}": c for i, c in enumerate(classes)}
    ph = ",".join(":" + k for k in names)
    return q(f"SELECT s.id, s.name, s.class_name, s.address, s.info, c.uid "
             f"FROM nfc_students s LEFT JOIN nfc_cards c ON c.student_id = s.id "
             f"WHERE COALESCE(s.active,1)=1 AND s.class_name IN ({ph}) "
             f"AND s.school_id=(SELECT school_id FROM nfc_teachers WHERE id=:_tid) "
             f"ORDER BY s.class_name, s.name", _tid=tid, **names)


def _api_my_teacher():
    tid = request.args.get("teacher_id")
    if not tid and request.method not in ("GET", "HEAD", "OPTIONS"):
        tid = (_json() or {}).get("teacher_id")
    return _sso_teacher(tid)


@bp.get("/my-class")
def my_class_page():
    u = _sso_user()
    if not u:
        return redirect(url_for("nfc.login")) if _auth_enabled else redirect("/")
    teacher, err = _sso_teacher(request.args.get("teacher_id"))
    is_admin = u.get("role") in ("admin", "school")
    p = {}
    all_teachers = q("SELECT id,name FROM nfc_teachers WHERE 1=1" + _and("school_id", _sid(), p)
                     + " ORDER BY name", **p) if is_admin else []
    return render_template(
        "nfc/my_class.html", teacher=teacher, error=err,
        classes=_homeroom_classes(teacher["id"]) if teacher else [],
        is_admin=is_admin, all_teachers=all_teachers)


@bp.post("/api/my/lesson")
def my_lesson():
    """المعلم الداخل بحسابه يبدأ/ينهي حصته الحالية بدون بطاقة."""
    teacher, err = _api_my_teacher()
    if err or not teacher:
        return jsonify(error=err or "هذا الزر لحساب المعلم"), 403
    with _scan_lock:
        _close_stale_sessions()
        data, code = _unwrap(_teacher_scan(teacher))
    if data.get("status") == "need_subject":
        return jsonify(error="أضف حصتك إلى الجدول لتحديد المادة"), 400
    return jsonify(data), code


@bp.get("/api/my/classes")
def my_classes():
    teacher, err = _api_my_teacher()
    if err:
        return jsonify(error=err), 404 if "لم يُنشأ" in err or "غير موجود" in err else 403
    if not teacher:
        return jsonify(error="اختر معلماً لعرض صفوفه"), 400
    return jsonify(teacher=teacher["name"], classes=_homeroom_classes(teacher["id"]))


@bp.get("/api/my/students")
def my_students():
    teacher, err = _api_my_teacher()
    if err:
        return jsonify(error=err), 404 if "لم يُنشأ" in err or "غير موجود" in err else 403
    if not teacher:
        return jsonify(error="اختر معلماً لعرض طلابه"), 400
    return jsonify(students=_students_in_homerooms(teacher["id"]), classes=_homeroom_classes(teacher["id"]))


@bp.post("/api/my/students")
def my_add_student():
    teacher, err = _api_my_teacher()
    if err:
        return jsonify(error=err), 404 if "لم يُنشأ" in err or "غير موجود" in err else 403
    if not teacher:
        return jsonify(error="اختر معلماً أولاً"), 400
    if teacher.get("school_id") is None:
        return jsonify(error="المعلم غير مرتبط بمدرسة"), 400
    d = _json()
    name = (d.get("name") or "").strip()
    cls = (d.get("class_name") or "").strip()
    if not name:
        return jsonify(error="اسم الطالب مطلوب"), 400
    if cls not in _homeroom_classes(teacher["id"]):
        return jsonify(error="يمكنك إضافة طلاب صفوفك المسؤول عنها فقط"), 403
    sid = q("INSERT INTO nfc_students (name,class_name,info,address,created_at,school_id) "
            "VALUES (:n,:c,:i,:a,:t,:s) RETURNING id",
            n=name, c=cls, i=(d.get("info") or "").strip(),
            a=(d.get("address") or "").strip(), t=_now(), s=teacher["school_id"])[0]["id"]
    uid = (d.get("uid") or "").strip()
    if uid:
        _link(sid, uid)
    return jsonify(id=sid)


@bp.post("/api/my/link")
def my_link_card():
    teacher, err = _api_my_teacher()
    if err:
        return jsonify(error=err), 404 if "لم يُنشأ" in err or "غير موجود" in err else 403
    if not teacher:
        return jsonify(error="اختر معلماً أولاً"), 400
    d = _json()
    uid = (d.get("uid") or "").strip()
    if not uid:
        return jsonify(error="امسح بطاقة أولاً"), 400
    sid = _int(d.get("student_id"))
    row = q("SELECT class_name, school_id FROM nfc_students WHERE id=:s AND COALESCE(active,1)=1", s=sid)
    if (not row or row[0]["school_id"] != teacher.get("school_id")
            or row[0]["class_name"] not in _homeroom_classes(teacher["id"])):
        return jsonify(error="هذا الطالب ليس ضمن صفوفك المسؤول عنها"), 403
    _link(sid, uid)
    return jsonify(ok=True)



@bp.get("/rooms")
def rooms_page():
    return render_template("nfc/rooms.html")


@bp.get("/schedule")
def schedule_page():
    return render_template("nfc/schedule.html")


# -------------------------------------------------------------------- API
@bp.get("/api/status")
def status():
    if not _kiosk_allowed():
        return jsonify(error="هذا الجهاز غير مسموح له بعرض شاشة المسح"), 403
    s = dict(reader.STATUS)
    if s.get("state") != "ready":
        online = _remote_online()
        if online:   # قارئ بعيد (هاتف أو وكيل) متصل: قارئ الخادم المحلي غير مطلوب
            s.update(state="ready", msg="", remote=online)
        elif s.get("state") == "no_pyscard":
            s["msg"] = "لا يوجد قارئ متصل"
    return jsonify(s)


def _kiosk_scope():
    """(school_id, يرى_الكل) لشاشة المسح العامة: حساب مدرسة/معلم → مدرسته؛ مدير النظام → المدرسة
    المطلوبة أو الكل؛ شاشة مجهولة → المدرسة في ?school= وإلا لا شيء (لا تسرّب بيانات مدارس)."""
    if _auth_enabled:
        return None, True
    role, sid = None, None
    tok = request.cookies.get("eduflow_token")
    if tok:
        try:
            import jwt
            d = jwt.decode(tok, current_app.config["JWT_SECRET"], algorithms=["HS256"])
            role = d.get("role")
            sid = d.get("id") if role == "school" else (d.get("school_id") if role == "teacher" else None)
        except Exception:  # noqa: BLE001
            role = None
    raw = request.args.get("school") or ""
    asked = int(raw) if raw.isdigit() else None
    if role in ("school", "teacher"):
        try:
            return int(sid), False
        except (TypeError, ValueError):
            return None, False
    if role == "admin":
        return asked, asked is None
    return asked, False


@bp.get("/api/events")
def events():
    if not _kiosk_allowed():
        return jsonify(error="هذا الجهاز غير مسموح له بعرض شاشة المسح"), 403
    last = request.headers.get("Last-Event-ID", "")
    start = int(last) if last.isdigit() else reader.seq()
    want, see_all = _kiosk_scope()

    def gen():
        n, idle = start, 0
        while True:
            ev = reader.after(n, "result")
            for e in ev:
                n = e["seq"]
                if time.time() - e["ts"] > 30:  # لا تُعرض نتائج قديمة بعد إعادة الاتصال
                    continue
                if not see_all and (want is None or e.get("school_id") != want):
                    continue   # حدث مدرسة أخرى (أو شاشة بلا مدرسة): لا يُعرض
                yield "id: %d\ndata: %s\n\n" % (e["seq"], json.dumps(
                    {"uid": e["uid"], "reader": e.get("reader", ""), "result": e.get("result"),
                     "held": bool(e.get("held"))}))
            idle = 0 if ev else idle + 1
            if idle and idle % 50 == 0:
                yield ": ping\n\n"
            time.sleep(0.2)
    return Response(stream_with_context(gen()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@bp.post("/api/simulate")
def simulate():
    if os.getenv("NFC_SIMULATE") != "1":
        return jsonify(error="غير مفعّل"), 403
    d = _json()
    uid = (d.get("uid") or "").strip().upper()
    if not uid:
        return jsonify(error="UID مطلوب"), 400
    reader.push(uid, (d.get("reader_key") or "").strip())
    return jsonify(ok=True)


@bp.post("/api/enroll/hold")
def enroll_hold():
    """تُستدعى من صفحات ربط البطاقات: تعلّق تسجيل الحضور مؤقتاً كي لا تُسجَّل مسحات الربط."""
    global _enroll_until
    _enroll_until = time.time() + 10
    return jsonify(ok=True)


@bp.get("/api/alerts")
def alerts():
    p = {}
    return jsonify(q("SELECT * FROM nfc_alerts WHERE 1=1" + _and("school_id", _sid(), p)
                     + " ORDER BY id DESC LIMIT 50", **p))


# ------------------------------------------------------------ users/account
@bp.post("/api/account/password")
def change_password():
    d = _json()
    old, new = d.get("old") or "", d.get("new") or ""
    if len(new) < 8 or new == "admin123":
        return jsonify(error="كلمة المرور الجديدة يجب أن تكون 8 أحرف على الأقل وغير افتراضية"), 400
    row = q("SELECT * FROM nfc_users WHERE id=:i", i=session.get("nfc_user"))
    if not row or not check_password_hash(row[0]["pw_hash"], old):
        return jsonify(error="كلمة المرور الحالية غير صحيحة"), 400
    q("UPDATE nfc_users SET pw_hash=:p, must_change=0 WHERE id=:i", p=generate_password_hash(new), i=row[0]["id"])
    return jsonify(ok=True)


@bp.get("/api/users")
def users_list():
    rows = q("SELECT id,username,role,created_at,pw_hash FROM nfc_users ORDER BY username")
    for u in rows:
        try:
            u["weak"] = check_password_hash(u.pop("pw_hash"), "admin123")
        except Exception:
            u.pop("pw_hash", None)
            u["weak"] = False
    return jsonify(rows)


@bp.post("/api/users")
def add_user():
    d = _json()
    username = (d.get("username") or "").strip()
    password = d.get("password") or ""
    role = d.get("role") or "operator"
    if not username or len(password) < 8 or role not in ("admin", "operator"):
        return jsonify(error="اسم المستخدم وكلمة مرور 8 أحرف على الأقل والصلاحية مطلوبة"), 400
    try:
        q("INSERT INTO nfc_users (username,pw_hash,role,created_at) VALUES (:u,:p,:r,:t)",
          u=username, p=generate_password_hash(password), r=role, t=_now())
    except IntegrityError:
        return jsonify(error="اسم المستخدم مستخدم مسبقاً"), 400
    return jsonify(ok=True)


@bp.delete("/api/users/<int:uid>")
def delete_user(uid):
    if uid == session.get("nfc_user"):
        return jsonify(error="لا يمكنك حذف حسابك الحالي"), 400
    row = q("SELECT * FROM nfc_users WHERE id=:i", i=uid)
    if row and row[0]["role"] == "admin":
        admins = q("SELECT COUNT(*) AS n FROM nfc_users WHERE role='admin'")[0]["n"]
        if admins <= 1:
            return jsonify(error="لا يمكن حذف آخر مدير"), 400
    q("DELETE FROM nfc_users WHERE id=:i", i=uid)
    return jsonify(ok=True)


@bp.get("/api/schools")
def schools_list():
    """قائمة المدارس لمنتقي المدرسة (مدير النظام فقط)."""
    if not _is_global():
        abort(403, "صلاحية مدير النظام مطلوبة")
    return jsonify(sorted(_schools_info(force=True).values(), key=lambda x: x["name"] or ""))


@bp.get("/api/lookup/<uid>")
def lookup(uid):
    sid = _sid()
    st, te = _lookup(uid), _lookup_teacher(uid)
    if sid is not None:   # لا تُكشف بيانات أشخاص من مدارس أخرى
        st = st if st and st.get("school_id") == sid else None
        te = te if te and te.get("school_id") == sid else None
    return jsonify(student=st, teacher=te)


@bp.get("/api/students")
def students():
    p = {}
    sql = ("SELECT s.id,s.name,s.class_name,s.info,s.address,s.school_id,c.uid FROM nfc_students s "
           "LEFT JOIN nfc_cards c ON c.student_id=s.id WHERE COALESCE(s.active,1)=1"
           + _and("s.school_id", _sid(), p) + " ORDER BY s.class_name, s.name")
    rows, schools = q(sql, **p), _schools_info()
    return jsonify([dict(r, school_name=schools.get(r["school_id"], {}).get("name") or "",
                         qr=_qr_code(r["id"])) for r in rows])


@bp.post("/api/students")
def add_student():
    d = _json()
    school = _sid(required=True)
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify(error="الاسم مطلوب"), 400
    sid = q("INSERT INTO nfc_students (name,class_name,info,address,created_at,school_id) "
            "VALUES (:n,:c,:i,:a,:t,:s) RETURNING id",
            n=name, c=(d.get("class_name") or "").strip(), i=(d.get("info") or "").strip(),
            a=(d.get("address") or "").strip(), t=_now(), s=school)[0]["id"]
    if (d.get("uid") or "").strip():
        _link(sid, d["uid"])
    return jsonify(id=sid)


_AR_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": ""})


def _norm_class(name):
    """اسم الصف الموحّد: EduFlow يخزّن صف الطالب «ابتدائي - الأول الابتدائي» وصف المادة «الأول الابتدائي»؛
    نحذف بادئة المرحلة كي يتطابق الاسمان (وإلا لا تعمل القاعات المربوطة ولا الحضور)."""
    name = " ".join(str(name or "").split())
    if " - " in name:
        name = name.split(" - ", 1)[1].strip()
    return name


def _ckey(name):
    """مفتاح مقارنة متسامح (بادئة المرحلة، الهمزات، التاء المربوطة، المسافات)."""
    return _norm_class(name).translate(_AR_FOLD).replace(" ", "")


def _split_grades(value):
    out = []
    for part in str(value or "").replace(",", "،").split("،"):
        part = _norm_class(part)
        if part and part not in out:
            out.append(part)
    return out


def _migrate_class_names():
    """يوحّد أسماء الصفوف المستوردة سابقاً (طلاب/مواد/قرّاء/صفوف إرشاد) بحذف بادئة المرحلة."""
    for table in ("nfc_students", "nfc_subjects", "nfc_readers", "nfc_teacher_homerooms", "nfc_sessions"):
        try:
            rows = q(f"SELECT DISTINCT class_name FROM {table} WHERE class_name LIKE '% - %'")
        except Exception:  # noqa: BLE001
            continue
        for r in rows:
            new = _norm_class(r["class_name"])
            if new and new != r["class_name"]:
                try:
                    q(f"UPDATE {table} SET class_name=:n WHERE class_name=:o", n=new, o=r["class_name"])
                except IntegrityError:
                    pass  # الاسم الموحّد موجود مسبقاً في صف آخر: نترك القديم


def _eduflow_db_path():
    return os.getenv("EDUFLOW_DB_PATH") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "school.db")


_EF_STUDENTS_SQL = (
    "SELECT s.id, s.school_id, s.full_name, s.student_code, s.grade, s.room, "
    "sc.name AS school_name FROM students s JOIN schools sc ON sc.id = s.school_id "
    "WHERE COALESCE(sc.is_suspended, 0) = 0 AND COALESCE(s.status, 'active') = 'active' {flt} "
    "ORDER BY s.school_id, s.full_name")
_EF_TEACHERS_SQL = (
    "SELECT t.id, t.school_id, t.full_name, t.teacher_code, t.specialization, "
    "t.grade_level, sc.name AS school_name FROM teachers t JOIN schools sc ON sc.id = t.school_id "
    "WHERE COALESCE(sc.is_suspended, 0) = 0 {flt} ORDER BY t.school_id, t.full_name")
_EF_SUBJECTS_SQL = (
    "SELECT sb.id, sb.school_id, sb.name, sb.grade_level FROM subjects sb "
    "JOIN schools sc ON sc.id = sb.school_id "
    "WHERE COALESCE(sc.is_suspended, 0) = 0 {flt} ORDER BY sb.school_id, sb.grade_level, sb.name")
_EF_ASSIGNMENTS_SQL = (
    "SELECT t.id AS teacher_id, t.school_id, a.class_name, sb.name AS subject_name, "
    "sb.grade_level FROM teacher_class_assignments a "
    "JOIN teachers t ON t.id = a.teacher_id "
    "JOIN subjects sb ON sb.id = a.subject_id "
    "JOIN schools sc ON sc.id = t.school_id "
    "WHERE COALESCE(sc.is_suspended, 0) = 0 {flt}")
_EF_TEACHER_SUBJECTS_SQL = (
    "SELECT t.id AS teacher_id, t.school_id, sb.name AS subject_name, sb.grade_level, '' AS class_name "
    "FROM teacher_subjects ts JOIN teachers t ON t.id = ts.teacher_id "
    "JOIN subjects sb ON sb.id = ts.subject_id "
    "JOIN schools sc ON sc.id = t.school_id "
    "WHERE COALESCE(sc.is_suspended, 0) = 0 {flt}")


def _ef_sql(base, alias, sid):
    """مدرسة محددة، أو (بلا تحديد) كل المدارس المفعّلة لها ميزة NFC فقط."""
    flt = ("AND %s.school_id = :sid" % alias) if sid is not None else "AND COALESCE(sc.nfc_enabled, 0) = 1"
    return base.replace("{flt}", flt)


def _sync_error(message):
    return {"error": message,
            "students_added": 0, "students_updated": 0, "students_skipped": 0, "students_total": 0,
            "teachers_added": 0, "teachers_skipped": 0, "teachers_total": 0,
            "subjects_added": 0, "homerooms_added": 0, "links_added": 0}


def _sync_eduflow_people(school_id=None):
    """يستورد طلاب ومعلمي ومواد مدرسة واحدة من EduFlow (قراءة فقط). آمن للتكرار.
    school_id=None (مدير النظام/التشغيل التلقائي): كل المدارس المفعّلة لها ميزة NFC فقط.
    كل سجل يُحفظ مع school_id، فلا تختلط بيانات المدارس حتى لو تشابهت أسماء الصفوف."""
    if school_id is not None and not school_nfc_enabled(school_id):
        return _sync_error("ميزة بطاقات NFC غير مفعّلة لهذه المدرسة")
    params = {"sid": school_id} if school_id is not None else {}
    jobs = ((_EF_STUDENTS_SQL, "s"), (_EF_TEACHERS_SQL, "t"), (_EF_SUBJECTS_SQL, "sb"),
            (_EF_ASSIGNMENTS_SQL, "t"), (_EF_TEACHER_SUBJECTS_SQL, "t"))
    sqls = [_ef_sql(b, a, school_id) for b, a in jobs]
    try:
        students, teachers, subjects, assign_a, assign_b = [_ef_rows(sql, **params) for sql in sqls]
    except FileNotFoundError as exc:
        return _sync_error(str(exc))
    except Exception as exc:  # noqa: BLE001
        return _sync_error(f"تعذر قراءة بيانات EduFlow: {exc}")
    assignments = list(assign_a) + list(assign_b)

    _migrate_class_names()
    res = {"students_added": 0, "students_updated": 0, "students_skipped": 0, "students_total": len(students),
           "teachers_added": 0, "teachers_skipped": 0, "teachers_total": len(teachers),
           "subjects_added": 0, "homerooms_added": 0, "links_added": 0}

    for row in students:
        name = (row["full_name"] or "").strip()
        if not name:
            continue
        school = row["school_id"]
        class_name = _norm_class(row["grade"])
        ref = f"eduflow:{school}:{row['id']}"
        found = q("SELECT id, name, class_name, school_id FROM nfc_students WHERE external_ref=:r LIMIT 1", r=ref)
        if not found:
            # طالب أُدخل يدوياً بلا مرجع في المدرسة نفسها (أو بلا مدرسة): يُربط بدل تكراره
            found = q("SELECT id, name, class_name, school_id FROM nfc_students "
                      "WHERE COALESCE(external_ref,'')='' AND name=:n AND COALESCE(class_name,'')=:c "
                      "AND COALESCE(active,1)=1 AND (school_id=:s OR school_id IS NULL) LIMIT 1",
                      n=name, c=class_name, s=school)
        if found:
            f = found[0]
            if (f["name"], f["class_name"] or "", f["school_id"]) != (name, class_name, school):
                q("UPDATE nfc_students SET name=:n, class_name=:c, school_id=:s, external_ref=:r WHERE id=:i",
                  n=name, c=class_name, s=school, r=ref, i=f["id"])   # نُقل لصف آخر/صُحّح اسمه
                res["students_updated"] += 1
            else:
                q("UPDATE nfc_students SET external_ref=:r WHERE id=:i AND COALESCE(external_ref,'')=''",
                  r=ref, i=f["id"])
                res["students_skipped"] += 1
            continue
        info = " • ".join(part for part in (
            f"كود: {row['student_code']}" if row["student_code"] else "",
            f"مدرسة: {row['school_name']}" if row["school_name"] else "",
            f"غرفة: {row['room']}" if row["room"] else "",
        ) if part)
        q("INSERT INTO nfc_students (name,class_name,info,address,created_at,external_ref,school_id) "
          "VALUES (:n,:c,:i,'',:t,:r,:s)", n=name, c=class_name, i=info, t=_now(), r=ref, s=school)
        res["students_added"] += 1

    teacher_ids = {}
    for row in teachers:
        name = (row["full_name"] or "").strip()
        if not name:
            continue
        school = row["school_id"]
        ref = f"eduflow:t:{school}:{row['id']}"
        found = q("SELECT id FROM nfc_teachers WHERE external_ref=:r LIMIT 1", r=ref)
        if not found:   # معلم يدوي بلا مرجع في المدرسة نفسها فقط (لا دمج بين مدارس)
            found = q("SELECT id FROM nfc_teachers WHERE COALESCE(external_ref,'')='' AND name=:n "
                      "AND (school_id=:s OR school_id IS NULL) LIMIT 1", n=name, s=school)
        if found:
            tid = found[0]["id"]
            q("UPDATE nfc_teachers SET name=:n, school_id=:s, external_ref=:r WHERE id=:i",
              n=name, s=school, r=ref, i=tid)
            res["teachers_skipped"] += 1
        else:
            info = " • ".join(part for part in (
                f"كود: {row['teacher_code']}" if row["teacher_code"] else "",
                f"مدرسة: {row['school_name']}" if row["school_name"] else "",
                f"تخصص: {row['specialization']}" if row["specialization"] else "",
            ) if part)
            tid = q("INSERT INTO nfc_teachers (name,info,created_at,external_ref,school_id) "
                    "VALUES (:n,:i,:t,:r,:s) RETURNING id",
                    n=name, i=info, t=_now(), r=ref, s=school)[0]["id"]
            res["teachers_added"] += 1
        teacher_ids[(school, row["id"])] = tid
        if not q("SELECT 1 FROM nfc_teacher_homerooms WHERE teacher_id=:t LIMIT 1", t=tid):
            for grade in _split_grades(row["grade_level"]):   # قد يحوي أكثر من صف: «أ، ب»
                q("INSERT INTO nfc_teacher_homerooms (teacher_id,class_name) VALUES (:t,:c)", t=tid, c=grade)
                res["homerooms_added"] += 1

    subject_ids = {}
    for row in subjects:
        name = (row["name"] or "").strip()
        if not name:
            continue
        school = row["school_id"]
        class_name = _norm_class(row["grade_level"])
        found = q("SELECT id FROM nfc_subjects WHERE name=:n AND COALESCE(class_name,'')=:c AND school_id=:s LIMIT 1",
                  n=name, c=class_name, s=school)
        if found:
            sid = found[0]["id"]
        else:
            sid = q("INSERT INTO nfc_subjects (name,class_name,school_id) VALUES (:n,:c,:s) RETURNING id",
                    n=name, c=class_name, s=school)[0]["id"]
            res["subjects_added"] += 1
        subject_ids[(school, name, class_name)] = sid

    for row in assignments:
        school = row["school_id"]
        tid = teacher_ids.get((school, row["teacher_id"]))
        if not tid:
            continue
        name = (row["subject_name"] or "").strip()
        class_name = _norm_class(row["grade_level"] or row["class_name"])
        sid = subject_ids.get((school, name, _norm_class(row["grade_level"])))
        if not sid:
            found = q("SELECT id FROM nfc_subjects WHERE name=:n AND COALESCE(class_name,'')=:c AND school_id=:s LIMIT 1",
                      n=name, c=class_name, s=school)
            if not found:
                continue
            sid = found[0]["id"]
        if q("SELECT 1 FROM nfc_teacher_subjects WHERE teacher_id=:t AND subject_id=:s LIMIT 1",
             t=tid, s=sid):
            continue
        q("INSERT INTO nfc_teacher_subjects (teacher_id,subject_id) VALUES (:t,:s)", t=tid, s=sid)
        res["links_added"] += 1
    return res


def archive_eduflow_student(school_id, student_id):
    """طالب غادر مدرسته: يُؤرشف في وحدة البطاقات وتُفكّ بطاقته (تبقى سجلات حضوره القديمة)."""
    ref = f"eduflow:{school_id}:{student_id}"
    for r in q("SELECT id FROM nfc_students WHERE external_ref=:r", r=ref):
        q("DELETE FROM nfc_cards WHERE student_id=:s", s=r["id"])
        q("UPDATE nfc_students SET active=0 WHERE id=:s", s=r["id"])


def purge_eduflow_student(school_id, student_id):
    """حذف نهائي لكل ما يخص الطالب في وحدة البطاقات (بعد انقضاء مدة الاحتفاظ)."""
    ref = f"eduflow:{school_id}:{student_id}"
    for r in q("SELECT id FROM nfc_students WHERE external_ref=:r", r=ref):
        for table in ("nfc_cards", "nfc_attendance"):
            q(f"DELETE FROM {table} WHERE student_id=:s", s=r["id"])
        q("DELETE FROM nfc_students WHERE id=:s", s=r["id"])


def _auto_sync_eduflow():
    time.sleep(5)  # أول تشغيل: اترك EduFlow ينشئ جداوله وأعمدته (schools.nfc_enabled) أولاً
    try:
        res = _sync_eduflow_people()
        if res.get("error"):
            log.warning("sync eduflow: %s", res["error"])
        else:
            log.info("sync eduflow: students +%s/%s، teachers +%s/%s، subjects +%s، homerooms +%s، links +%s",
                     res["students_added"], res["students_total"], res["teachers_added"],
                     res["teachers_total"], res["subjects_added"], res["homerooms_added"],
                     res["links_added"])
    except Exception as exc:  # noqa: BLE001
        log.exception("sync eduflow failed: %s", exc)


def _sync_response(extra):
    res = _sync_eduflow_people(_sid())
    if res.get("error"):
        code = 403 if "غير مفعّلة" in res["error"] else (404 if "غير موجودة" in res["error"] else 500)
        return jsonify(error=res["error"]), code
    return jsonify(**extra(res))


@bp.post("/api/students/import-eduflow")
def import_eduflow_students():
    return _sync_response(lambda res: dict(added=res["students_added"], skipped=res["students_skipped"],
                                           total=res["students_total"], **res))


@bp.post("/api/people/sync-eduflow")
def sync_eduflow_people():
    return _sync_response(lambda res: dict(success=True, **res))


@bp.put("/api/students/<int:sid>")
def edit_student(sid):
    _owned("nfc_students", sid, _sid())
    d = _json()
    q("UPDATE nfc_students SET name=:n, class_name=:c, info=:i, address=:a WHERE id=:id",
      n=(d.get("name") or "").strip(), c=(d.get("class_name") or "").strip(),
      i=(d.get("info") or "").strip(), a=(d.get("address") or "").strip(), id=sid)
    return jsonify(ok=True)


@bp.delete("/api/students/<int:sid>")
def del_student(sid):
    _owned("nfc_students", sid, _sid())
    # أرشفة لا حذف: تبقى سجلات الحضور وتُفكّ البطاقة
    q("DELETE FROM nfc_cards WHERE student_id=:s", s=sid)
    q("UPDATE nfc_students SET active=0 WHERE id=:s", s=sid)
    return jsonify(ok=True)


@bp.post("/api/cards/link")
def link_card():
    d = _json()
    if not (d.get("uid") or "").strip():
        return jsonify(error="امسح بطاقة أولاً"), 400
    sid = _int(d.get("student_id"))
    _owned("nfc_students", sid, _sid())
    _link(sid, d["uid"])
    return jsonify(ok=True)


@bp.delete("/api/cards/<uid>")
def unlink_card(uid):
    sc = _sid()
    if sc is not None:
        r = q("SELECT s.school_id FROM nfc_cards c JOIN nfc_students s ON s.id=c.student_id WHERE c.uid=:u",
              u=uid.upper())
        if not r or r[0]["school_id"] != sc:
            abort(404, "البطاقة غير موجودة")
    q("DELETE FROM nfc_cards WHERE uid=:u", u=uid.upper())
    return jsonify(ok=True)


@bp.get("/api/subjects")
def subjects():
    p = {}
    return jsonify(q("SELECT * FROM nfc_subjects WHERE 1=1" + _and("school_id", _sid(), p)
                     + " ORDER BY class_name, name", **p))


@bp.post("/api/subjects")
def add_subject():
    d = _json()
    school = _sid(required=True)
    if not (d.get("name") or "").strip():
        return jsonify(error="اسم المادة مطلوب"), 400
    q("INSERT INTO nfc_subjects (name,class_name,school_id) VALUES (:n,:c,:s)",
      n=d["name"].strip(), c=(d.get("class_name") or "").strip(), s=school)
    return jsonify(ok=True)


# ---------------------------------------------------------- readers/rooms
@bp.get("/api/classes")
def classes():
    p = {}
    a = _and("school_id", _sid(), p)
    rows = q("SELECT DISTINCT class_name FROM nfc_students WHERE class_name IS NOT NULL AND class_name<>'' "
             "AND COALESCE(active,1)=1" + a + " UNION SELECT DISTINCT class_name FROM nfc_subjects "
             "WHERE class_name IS NOT NULL AND class_name<>''" + a + " ORDER BY 1", **p)
    return jsonify([r["class_name"] for r in rows])


@bp.get("/api/readers")
def readers_list():
    sid = _sid()
    everything = q("SELECT * FROM nfc_readers ORDER BY class_name, label")
    saved = [r for r in everything if sid is None or r.get("school_id") == sid]
    # القارئ المسجّل لمدرسة أخرى لا يظهر لهذه المدرسة بين القرّاء المتصلة
    foreign = {r["reader_key"] for r in everything if sid is not None and r.get("school_id") not in (None, sid)}
    online = [n for n in reader.available() if n not in foreign]
    for r in saved:
        r["online"] = r["reader_key"] in online
    return jsonify(saved=saved, online=online)


@bp.post("/api/readers")
def save_reader():
    d = _json()
    school = _sid(required=True)
    key = (d.get("reader_key") or "").strip()
    cls = (d.get("class_name") or "").strip()
    if not key or not cls:
        return jsonify(error="اسم القارئ والصف مطلوبان"), 400
    old = q("SELECT school_id FROM nfc_readers WHERE reader_key=:k", k=key)
    if old and old[0]["school_id"] not in (None, school) and not _is_global():
        return jsonify(error="هذا القارئ مربوط بمدرسة أخرى"), 409
    q("DELETE FROM nfc_readers WHERE reader_key=:k", k=key)
    q("INSERT INTO nfc_readers (reader_key,class_name,label,school_id) VALUES (:k,:c,:l,:s)",
      k=key, c=cls, l=(d.get("label") or "").strip(), s=school)
    return jsonify(ok=True)


@bp.post("/api/readers/delete")
def delete_reader():
    key = (_json().get("reader_key") or "").strip()
    _owned("nfc_readers", key, _sid())
    q("DELETE FROM nfc_readers WHERE reader_key=:k", k=key)
    return jsonify(ok=True)


# ----------------------------------------------------------------- schedule
@bp.get("/api/schedule")
def schedule_list():
    p = {}
    rows = q("SELECT sc.*, t.name AS teacher_name, s.name AS subject_name, s.class_name "
             "FROM nfc_schedule sc JOIN nfc_teachers t ON t.id=sc.teacher_id "
             "JOIN nfc_subjects s ON s.id=sc.subject_id WHERE 1=1" + _and("t.school_id", _sid(), p)
             + " ORDER BY sc.day, sc.start_time", **p)
    return jsonify(rows)


@bp.post("/api/schedule")
def add_schedule():
    d = _json()
    try:
        tid, sid, day = int(d.get("teacher_id")), int(d.get("subject_id")), int(d.get("day"))
        st, en = (d.get("start_time") or "").strip(), (d.get("end_time") or "").strip()
        st = datetime.strptime(st, "%H:%M").strftime("%H:%M")
        en = datetime.strptime(en, "%H:%M").strftime("%H:%M")
    except (TypeError, ValueError):
        return jsonify(error="اختر المعلم والمادة واليوم وأدخل وقتاً صحيحاً HH:MM"), 400
    if not 0 <= day <= 6:
        return jsonify(error="اليوم غير صحيح"), 400
    if st >= en:
        return jsonify(error="وقت البداية يجب أن يسبق وقت النهاية"), 400
    scope = _sid()
    teacher = _owned("nfc_teachers", tid, scope)
    subject = _owned("nfc_subjects", sid, scope)
    if teacher.get("school_id") != subject.get("school_id"):
        return jsonify(error="المعلم والمادة من مدرستين مختلفتين"), 400
    if not q("SELECT 1 AS x FROM nfc_teacher_subjects WHERE teacher_id=:t AND subject_id=:s", t=tid, s=sid):
        return jsonify(error="هذه المادة ليست ضمن مواد المعلم"), 400
    q("INSERT INTO nfc_schedule (teacher_id,subject_id,day,start_time,end_time) VALUES (:t,:s,:d,:a,:b)",
      t=tid, s=sid, d=day, a=st, b=en)
    return jsonify(ok=True)


@bp.delete("/api/schedule/<int:sid>")
def delete_schedule(sid):
    p = {"i": sid}
    if not q("SELECT sc.id FROM nfc_schedule sc JOIN nfc_teachers t ON t.id=sc.teacher_id WHERE sc.id=:i"
             + _and("t.school_id", _sid(), p), **p):
        abort(404, "السجل غير موجود")
    q("DELETE FROM nfc_schedule WHERE id=:i", i=sid)
    return jsonify(ok=True)


# ---------------------------------------------------------------- teachers
@bp.get("/api/teachers")
def teachers():
    p = {}
    rows = q("SELECT id,name,info,external_ref,school_id FROM nfc_teachers WHERE 1=1"
             + _and("school_id", _sid(), p) + " ORDER BY name", **p)
    for t in rows:
        t["subjects"] = _teacher_subjects(t["id"])
        card = q("SELECT uid FROM nfc_teacher_cards WHERE teacher_id=:t", t=t["id"])
        t["uid"] = card[0]["uid"] if card else None
        t["homerooms"] = [r["class_name"] for r in q(
            "SELECT class_name FROM nfc_teacher_homerooms WHERE teacher_id=:t ORDER BY class_name", t=t["id"])]
    return jsonify(rows)


@bp.post("/api/teachers/<int:tid>/homerooms")
def set_teacher_homerooms(tid):
    """صفوف الإرشاد التي يشرف عليها المعلم (صف واحد أو صفان)."""
    teacher = _owned("nfc_teachers", tid, _sid())
    d = _json()
    raw = d.get("classes") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    classes = []
    for c in raw:
        c = str(c or "").strip()
        if c and c not in classes:
            classes.append(c)
    if len(classes) > 2:
        return jsonify(error="يمكن تعيين صف واحد أو صفين كحد أقصى للمرشد"), 400
    known = {r["class_name"] for r in q(
        "SELECT DISTINCT class_name FROM nfc_students WHERE class_name IS NOT NULL AND class_name<>'' AND (school_id=:s OR (school_id IS NULL AND :s IS NULL)) "
        "UNION SELECT DISTINCT class_name FROM nfc_subjects WHERE class_name IS NOT NULL AND class_name<>'' "
        "AND (school_id=:s OR (school_id IS NULL AND :s IS NULL))", s=teacher.get("school_id"))}
    unknown = [c for c in classes if c not in known]
    if unknown:
        return jsonify(error="صف غير معروف: " + "، ".join(unknown)), 400
    q("DELETE FROM nfc_teacher_homerooms WHERE teacher_id=:t", t=tid)
    for c in classes:
        q("INSERT INTO nfc_teacher_homerooms (teacher_id,class_name) VALUES (:t,:c)", t=tid, c=c)
    return jsonify(ok=True, classes=classes)


@bp.post("/api/teachers")
def add_teacher():
    d = _json()
    school = _sid(required=True)
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify(error="اسم المعلم مطلوب"), 400
    tid = q("INSERT INTO nfc_teachers (name,info,created_at,school_id) VALUES (:n,:i,:t,:s) RETURNING id",
            n=name, i=(d.get("info") or "").strip(), t=_now(), s=school)[0]["id"]
    _set_teacher_subjects(tid, d.get("subject_ids"))
    if (d.get("uid") or "").strip():
        _link_teacher(tid, d["uid"])
    return jsonify(id=tid)


@bp.put("/api/teachers/<int:tid>")
def edit_teacher(tid):
    _owned("nfc_teachers", tid, _sid())
    d = _json()
    q("UPDATE nfc_teachers SET name=:n, info=:i WHERE id=:id",
      n=(d.get("name") or "").strip(), i=(d.get("info") or "").strip(), id=tid)
    if "subject_ids" in d:
        _set_teacher_subjects(tid, d.get("subject_ids"))
    return jsonify(ok=True)


@bp.delete("/api/teachers/<int:tid>")
def del_teacher(tid):
    _owned("nfc_teachers", tid, _sid())
    q("DELETE FROM nfc_teacher_cards WHERE teacher_id=:t", t=tid)
    q("DELETE FROM nfc_teacher_subjects WHERE teacher_id=:t", t=tid)
    q("DELETE FROM nfc_teacher_homerooms WHERE teacher_id=:t", t=tid)
    q("DELETE FROM nfc_sessions WHERE teacher_id=:t", t=tid)
    q("DELETE FROM nfc_teachers WHERE id=:t", t=tid)
    return jsonify(ok=True)


@bp.post("/api/teachers/link")
def link_teacher_card():
    d = _json()
    if not (d.get("uid") or "").strip():
        return jsonify(error="امسح بطاقة أولاً"), 400
    tid = _int(d.get("teacher_id"))
    _owned("nfc_teachers", tid, _sid())
    _link_teacher(tid, d["uid"])
    return jsonify(ok=True)


@bp.delete("/api/teachers/cards/<uid>")
def unlink_teacher_card(uid):
    sc = _sid()
    if sc is not None:
        r = q("SELECT t.school_id FROM nfc_teacher_cards c JOIN nfc_teachers t ON t.id=c.teacher_id WHERE c.uid=:u",
              u=uid.upper())
        if not r or r[0]["school_id"] != sc:
            abort(404, "البطاقة غير موجودة")
    q("DELETE FROM nfc_teacher_cards WHERE uid=:u", u=uid.upper())
    return jsonify(ok=True)


def _debounce():
    try:
        return float(os.getenv("NFC_DEBOUNCE_SECONDS", "10"))
    except ValueError:
        return 10.0


def _age(stamp):
    try:
        return (datetime.now() - datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")).total_seconds()
    except (TypeError, ValueError):
        return 1e9


def _teacher_scan(teacher, subject_id=None, room_class=None):
    n = datetime.now()
    day, now = n.date().isoformat(), _now()
    open_s = _open_session(teacher["id"], day)
    if open_s:
        if room_class and _ckey(open_s["class_name"]) != _ckey(room_class):
            return jsonify(error="لديك حصة مفتوحة لصف %s — سجّل الخروج من قارئ قاعة ذلك الصف"
                           % open_s["class_name"]), 400
        end = _session_end(open_s)
        sub = _session_subject(open_s) or {"name": "", "class_name": open_s["class_name"]}
        if n < end:
            return jsonify(status="too_early", teacher=teacher, subject=sub,
                           class_name=open_s["class_name"], remaining=int((end - n).total_seconds()),
                           ends_at=end.strftime("%Y-%m-%d %H:%M:%S"), time=now)
        # مرّت مدة الدرس: المسح يعني تسجيل الخروج
        auto_exited = q("SELECT COUNT(*) AS n FROM nfc_attendance WHERE session_id=:x AND exit_time IS NULL",
                        x=open_s["id"])[0]["n"]
        _close_session(open_s, n)
        return jsonify(status="teacher_out", teacher=teacher, subject=sub,
                       class_name=open_s["class_name"], time=now, auto_exited=auto_exited)
    subs = _teacher_subjects(teacher["id"])
    if room_class:
        # القارئ مربوط بقاعة: تُختار مادة المعلم الخاصة بصف هذه القاعة تلقائياً
        subs = [s for s in subs if _ckey(s.get("class_name")) == _ckey(room_class)]
        if not subs:
            return jsonify(error="هذا المعلم لا يدرّس أي مادة لقاعة %s" % room_class), 400
    if not subs:
        return jsonify(error="لا توجد مواد مرتبطة بهذا المعلم — أضِف موادّه من صفحة المعلمين"), 400
    chosen, ends = None, None
    if q("SELECT 1 AS x FROM nfc_schedule WHERE teacher_id=:t LIMIT 1", t=teacher["id"]):
        # يُسمح بالبدء قبل موعد الحصة بعشر دقائق
        slots = q("SELECT subject_id, end_time FROM nfc_schedule WHERE teacher_id=:t AND day=:d "
                  "AND start_time<=:a AND end_time>:h ORDER BY start_time DESC", t=teacher["id"], d=n.weekday(),
                  a=(n + timedelta(minutes=10)).strftime("%H:%M"), h=n.strftime("%H:%M"))
        for slot in slots:
            chosen = next((s for s in subs if s["id"] == slot["subject_id"]), None)
            if chosen:
                h, m = slot["end_time"].split(":")[:2]
                ends = n.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
                break
        if not chosen:
            return jsonify(error="لا توجد حصة لك في الجدول بهذا الوقت"), 400
    elif subject_id:
        chosen = next((s for s in subs if s["id"] == _int(subject_id)), None)
        if not chosen:
            return jsonify(error="هذه المادة ليست ضمن مواد هذا المعلم لهذه القاعة"), 400
    elif len(subs) == 1:
        chosen = subs[0]
    else:
        # أكثر من مادة لنفس الصف: الجدول الأسبوعي يحدد مادة هذه الحصة تلقائياً
        scheduled = _scheduled_for(subs)
        if len(scheduled) == 1:
            chosen = scheduled[0]
        else:
            return jsonify(status="need_subject", teacher=teacher, subjects=scheduled or subs)
    cls = room_class or (chosen.get("class_name") or "").strip()
    if not cls:
        return jsonify(error="المادة «%s» غير مرتبطة بصف" % chosen["name"]), 400
    # حصة الصف المفتوحة داخل مدرسة المعلم فقط (أسماء الصفوف تتكرر بين المدارس)
    busy = [r for r in q("SELECT x.*, t.name AS teacher_name FROM nfc_sessions x JOIN nfc_teachers t ON t.id=x.teacher_id "
                         "WHERE x.att_date=:d AND x.checkout_time IS NULL AND (x.school_id=:sc OR (x.school_id IS NULL AND :sc IS NULL)) ORDER BY x.id DESC",
                         d=day, sc=teacher.get("school_id")) if _ckey(r["class_name"]) == _ckey(cls)][:1]
    if busy:
        return jsonify(status="class_busy", teacher=teacher, subject=chosen, class_name=cls,
                       busy_teacher=busy[0]["teacher_name"])
    ends = ends or n + timedelta(minutes=_duration_minutes())
    q("INSERT INTO nfc_sessions (teacher_id,subject_id,class_name,att_date,checkin_time,ends_at,school_id) "
      "VALUES (:t,:s,:c,:d,:n,:e,:sc)", t=teacher["id"], s=chosen["id"], c=cls, d=day, n=now,
      e=ends.strftime("%Y-%m-%d %H:%M:%S"), sc=teacher.get("school_id"))
    return jsonify(status="teacher_in", teacher=teacher, subject=chosen, class_name=cls, time=now,
                   duration=max(1, round((ends - n).total_seconds() / 60)), ends_at=ends.strftime("%Y-%m-%d %H:%M:%S"))


def _student_scan(student, uid, room_class=None):
    st_cls = (student.get("class_name") or "").strip()
    if room_class:
        # القارئ موجود في قاعة صف معين: طالب صف آخر لا يُسجَّل هنا
        if _ckey(st_cls) != _ckey(room_class):
            return jsonify(status="wrong_class", student=student, class_name=room_class)
        cls = room_class
    else:
        cls = st_cls
    if not cls:
        return jsonify(status="no_class", student=student)
    sess = [r for r in q("SELECT x.*, t.name AS teacher_name, sb.name AS subject_name FROM nfc_sessions x "
                         "JOIN nfc_teachers t ON t.id=x.teacher_id JOIN nfc_subjects sb ON sb.id=x.subject_id "
                         "WHERE x.att_date=:d AND x.checkout_time IS NULL AND (x.school_id=:sc OR (x.school_id IS NULL AND :sc IS NULL)) ORDER BY x.id DESC",
                         d=date.today().isoformat(), sc=student.get("school_id")) if _ckey(r["class_name"]) == _ckey(cls)
            and datetime.now() <= _session_end(r) + timedelta(minutes=15)][:1]
    if not sess:
        # المعلم لم يدخل بعد — لا يُسجَّل حضور الطالب
        return jsonify(status="no_session", student=student)
    s = sess[0]
    sub = {"id": s["subject_id"], "name": s["subject_name"]}
    tinfo = {"id": s["teacher_id"], "name": s["teacher_name"]}
    now = _now()
    row = q("SELECT * FROM nfc_attendance WHERE student_id=:s AND subject_id=:b AND att_date=:d",
            s=student["id"], b=s["subject_id"], d=date.today().isoformat())
    if row:
        a = row[0]
        if a["exit_time"]:
            return jsonify(status="done", student=student, teacher=tinfo, subject=sub,
                           att_time=a["att_time"], exit_time=a["exit_time"], time=now)
        if _age(a["att_time"]) < _debounce():  # مسح مكرر فوري: ليس خروجاً
            return jsonify(status="dup", student=student, teacher=tinfo, subject=sub,
                           class_name=cls, att_time=a["att_time"], time=now)
        # مسح ثانٍ للطالب = تسجيل الخروج
        q("UPDATE nfc_attendance SET exit_time=:t, exit_auto=0 WHERE id=:i", t=now, i=a["id"])
        return jsonify(status="exit_ok", student=student, teacher=tinfo, subject=sub,
                       att_time=a["att_time"], exit_time=now, time=now)
    try:
        q("INSERT INTO nfc_attendance (student_id,subject_id,att_date,att_time,uid,session_id) "
          "VALUES (:s,:b,:d,:t,:u,:x)", s=student["id"], b=s["subject_id"], d=date.today().isoformat(),
          t=now, u=uid, x=s["id"])
        status = "ok"
    except IntegrityError:
        status = "dup"
    return jsonify(status=status, student=student, teacher=tinfo, subject=sub, class_name=cls,
                   att_time=now, time=now)


def _manual(student_id, session_id=None, subject_id=None, note=""):
    st = _owned("nfc_students", student_id, _sid())
    if st.get("active") == 0:
        return jsonify(error="الطالب مؤرشف"), 400
    if not school_nfc_enabled(st.get("school_id")):
        return jsonify(error="ميزة بطاقات NFC غير مفعّلة لهذه المدرسة"), 403
    if session_id:
        s = q("SELECT * FROM nfc_sessions WHERE id=:i AND checkout_time IS NULL", i=session_id)
        if not s or s[0].get("school_id") != st.get("school_id"):
            return jsonify(error="الحصة مغلقة أو غير موجودة"), 400
        s = s[0]
        if _ckey(st.get("class_name")) != _ckey(s["class_name"]):
            return jsonify(error="الطالب ليس من صف هذه الحصة"), 400
        subj, day = s["subject_id"], s["att_date"]
    elif subject_id:
        subj, day = _int(subject_id), date.today().isoformat()
        sub = q("SELECT school_id FROM nfc_subjects WHERE id=:i", i=subj)
        if not sub or sub[0]["school_id"] != st.get("school_id"):
            return jsonify(error="المادة غير موجودة"), 400
    else:
        return jsonify(error="الحصة مطلوبة"), 400
    try:
        q("INSERT INTO nfc_attendance (student_id,subject_id,att_date,att_time,uid,session_id,manual,manual_by,manual_note) "
          "VALUES (:s,:b,:d,:t,NULL,:x,1,:u,:n)", s=st["id"], b=subj, d=day, t=_now(), x=session_id,
          u=session.get("nfc_username") or (getattr(g, "nfc_row", None) or {}).get("username") or "",
          n=(note or "").strip()[:200])
        res = "ok"
    except IntegrityError:
        res = "dup"
    return jsonify(status=res, student=st)


def _unwrap(rv):
    resp, code = rv if isinstance(rv, tuple) else (rv, 200)
    return resp.get_json(), code


def _clone_window():
    try:
        return float(os.getenv("NFC_CLONE_WINDOW", "20"))
    except ValueError:
        return 20.0


def _check_clone(uid, rk, who, school_id=None):
    """نفس البطاقة في قارئين مختلفين خلال ثوانٍ = اشتباه استنساخ/تمرير بطاقة."""
    if not rk:
        return None
    now, win = time.time(), _clone_window()
    prev = _last_seen.get(uid)
    _last_seen[uid] = (rk, now)
    if len(_last_seen) > 5000:
        for k in [k for k, v in _last_seen.items() if now - v[1] > win]:
            _last_seen.pop(k, None)
    if prev and prev[0] != rk and now - prev[1] <= win:
        secs = int(now - prev[1])
        q("INSERT INTO nfc_alerts (ts,uid,who,reader_a,reader_b,seconds,school_id) VALUES (:t,:u,:w,:a,:b,:s,:sc)",
          t=_now(), u=uid, w=who or "", a=prev[0], b=rk, s=secs, sc=school_id)
        return {"type": "clone", "seconds": secs, "other_reader": prev[0]}
    return None


def _close_stale_sessions():
    """حصص يوم سابق بقيت مفتوحة (لم يمسح المعلم) تُغلق عند نهاية مدتها."""
    for s in q("SELECT * FROM nfc_sessions WHERE checkout_time IS NULL AND att_date<:d",
               d=date.today().isoformat()):
        try:
            _close_session(s, _session_end(s))
        except (ValueError, TypeError):
            _close_session(s, datetime.now())


def _log_scan(uid, rk, status="received"):
    """سجل خاص بكل قارئ: تُحفظ المسحة قبل معالجتها ثم تُحدَّث نتيجتها."""
    room = _room(rk) if rk else None
    return q("INSERT INTO nfc_scans (ts,uid,reader_key,class_name,status,school_id) VALUES (:t,:u,:k,:c,:s,:sc) RETURNING id",
             t=_now(), u=uid, k=rk or "", c=room["class_name"] if room else "", s=status,
             sc=room.get("school_id") if room else None)[0]["id"]


def _log_done(sid, data):
    if not sid:
        return
    data = data or {}
    who = (data.get("student") or data.get("teacher") or {}).get("name") or ""
    kind = "teacher" if data.get("teacher") and not data.get("student") else ("student" if data.get("student") else "")
    person = data.get("student") or data.get("teacher") or {}
    q("UPDATE nfc_scans SET kind=:k, who=:w, status=:s, error=:e, school_id=COALESCE(school_id,:sc) WHERE id=:i",
      k=kind, w=who, s=data.get("status") or ("error" if data.get("error") else ""), e=data.get("error"),
      sc=person.get("school_id"), i=sid)


def _process_scan(uid, rk, subject_id=None):
    uid = (uid or "").strip().upper()
    sid = _log_scan(uid, rk) if uid else None
    try:
        data, code = _process_scan_inner(uid, rk, subject_id)
    except Exception:
        q("UPDATE nfc_scans SET status='exception' WHERE id=:i", i=sid) if sid else None
        raise
    _log_done(sid, data)
    return data, code


def _process_scan_inner(uid, rk, subject_id=None):
    """منطق المسحة الكامل. يُستدعى تحت _scan_lock ويعيد (dict, http_code)."""
    uid = (uid or "").strip().upper()
    if not uid:
        return {"error": "امسح بطاقة أو اختر طالباً"}, 400
    _close_stale_sessions()
    room = _room(rk) if rk else None
    if room and room.get("school_id") is None and not _auth_enabled:
        return {"error": "هذا القارئ غير مربوط بمدرسة — عيّنه لمدرسة من صفحة القاعات والقرّاء"}, 400
    room_class = (room["class_name"] or None) if room else None
    teacher = _lookup_teacher(uid)
    student = None if teacher else _lookup(uid)
    person = teacher or student
    if not person:
        return {"status": "unknown", "uid": uid}, 200
    school = person.get("school_id")
    if school is None and not _auth_enabled:
        return {"error": "هذه البطاقة غير مرتبطة بمدرسة — أعد ربطها من صفحة البطاقات"}, 400
    if room and room.get("school_id") != school:
        # بطاقة مدرسة أخرى على قارئ هذه المدرسة: لا يُسجَّل شيء ولا تُكشف بيانات صاحبها
        return {"error": "هذه البطاقة تابعة لمدرسة أخرى"}, 403
    if not school_nfc_enabled(school):
        return {"error": "ميزة بطاقات NFC غير مفعّلة لهذه المدرسة"}, 403
    if teacher:
        data, code = _unwrap(_teacher_scan(teacher, subject_id, room_class))
        who = teacher["name"]
    else:
        data, code = _unwrap(_student_scan(student, uid, room_class))
        who = student["name"]
    if code == 200:
        alert = _check_clone(uid, rk, who, school)
        if alert:
            data["alert"] = alert
    return data, code


def _result_school(data, rk):
    """مدرسة نتيجة المسح (لتوجيه الحدث إلى شاشة مدرسته فقط)."""
    person = (data or {}).get("student") or (data or {}).get("teacher") or {}
    if person.get("school_id") is not None:
        return person["school_id"]
    room = _room(rk) if rk else None
    if room:
        return room.get("school_id")
    # قارئ عام وبطاقة غير معروفة: تُوجَّه للمدرسة إن كانت واحدة فقط مفعّلة
    on = [i for i in _schools_info() if school_nfc_enabled(i)]
    return on[0] if len(on) == 1 else None


@bp.post("/api/attend")
def attend():
    d = _json()
    with _scan_lock:
        if d.get("student_id"):
            return _manual(_int(d["student_id"]), d.get("session_id"), d.get("subject_id"), d.get("note"))
        data, code = _process_scan(d.get("uid"), (d.get("reader_key") or "").strip(), d.get("subject_id"))
    return jsonify(data), code


# ------------------------------------------------ مدخل أجهزة القرّاء البعيدة
# يرسل برنامج reader_agent.py (على الحاسوب المتصل بالقارئ) كل مسحة إلى هنا عبر الإنترنت.
# المصادقة بمفتاح سري مشترك في متغير البيئة NFC_DEVICE_KEY (يُرسل في ترويسة X-Device-Key).
_DEVICE_MIN_KEY = 16
_dev_lock = threading.Lock()
_dev_fail = {}   # ip -> أوقات المحاولات الفاشلة (حماية من تخمين المفتاح)
_dev_seen = {}   # scan_id -> وقت المعالجة (يمنع تسجيل المسحة مرتين عند إعادة الإرسال)
_remote_seen = {}   # reader_key -> وقت آخر اتصال لقارئ بعيد (هاتف/وكيل)
_REMOTE_TTL = 90


def _touch_remote(rk):
    now = time.time()
    with _dev_lock:
        for k in [k for k, t in _remote_seen.items() if now - t > 3600]:
            _remote_seen.pop(k, None)
        _remote_seen[rk[:100]] = now


def _remote_online():
    now = time.time()
    with _dev_lock:
        return sum(1 for t in _remote_seen.values() if now - t < _REMOTE_TTL)


def _device_guard():
    """يعيد Response عند الرفض أو None إذا كان المفتاح صحيحاً."""
    key = (os.getenv("NFC_DEVICE_KEY") or "").strip()
    if len(key) < _DEVICE_MIN_KEY:
        return jsonify(error="مدخل الأجهزة غير مفعّل: اضبط NFC_DEVICE_KEY (16 حرفاً فأكثر)"), 503
    ip = request.remote_addr or ""
    now = time.time()
    with _dev_lock:
        tries = [t for t in _dev_fail.get(ip, []) if now - t < 300]
        _dev_fail[ip] = tries
        blocked = len(tries) >= 10
    if blocked:
        return jsonify(error="محاولات خاطئة كثيرة، انتظر قليلاً"), 429
    given = (request.headers.get("X-Device-Key") or "").strip()
    if not hmac.compare_digest(given.encode("utf-8"), key.encode("utf-8")):
        with _dev_lock:
            _dev_fail[ip].append(now)
        log.warning("مفتاح جهاز خاطئ من %s", ip)
        return jsonify(error="مفتاح الجهاز غير صحيح"), 401
    return None


@bp.get("/api/device/ping")
def device_ping():
    """فحص سريع للمفتاح ولربط القارئ بقاعة (يستعمله البرنامج عند بدئه)."""
    denied = _device_guard()
    if denied:
        return denied
    rk = (request.args.get("reader_key") or "").strip()
    room = _room(rk) if rk else None
    if rk:
        _touch_remote(rk)
    return jsonify(ok=True, reader_key=rk, linked=bool(room),
                   class_name=(room or {}).get("class_name"), school_id=(room or {}).get("school_id"),
                   nfc_enabled=school_nfc_enabled((room or {}).get("school_id")))


@bp.post("/api/device/scan")
def device_scan():
    denied = _device_guard()
    if denied:
        return denied
    d = _json()
    uid = str(d.get("uid") or "").strip().upper()
    rk = str(d.get("reader_key") or "").strip()
    sid = str(d.get("scan_id") or "").strip()[:64]
    if not _valid_code(uid):
        return jsonify(error="UID غير صالح"), 400
    if not rk or len(rk) > 100:
        return jsonify(error="اسم القارئ مطلوب"), 400
    _touch_remote(rk)
    now = time.time()
    try:
        with _scan_lock:
            with _dev_lock:
                for k in [k for k, t in _dev_seen.items() if now - t > 172800]:
                    _dev_seen.pop(k, None)
                if sid and sid in _dev_seen:
                    return jsonify(ok=True, duplicate=True)
            if time.time() < _enroll_until:   # صفحة ربط البطاقات مفتوحة: لا تُسجَّل مسحات الحضور
                _log_scan(uid, rk, status="held")
                reader.publish(uid, rk, None, held=True, school_id=_result_school(None, rk))
                data, code = {"status": "held"}, 200
            else:
                data, code = _process_scan(uid, rk)
                reader.publish(uid, rk, data, school_id=_result_school(data, rk))
            if sid:
                with _dev_lock:
                    _dev_seen[sid] = now
    except Exception:
        log.exception("فشل معالجة مسحة جهاز")
        return jsonify(error="خطأ داخلي أثناء تسجيل المسحة"), 500
    return jsonify(ok=True, code=code, result=data)


# ------------------------------------------------ معالجة المسحات في الخادم
def _handle_scan(app, e):
    if time.time() < _enroll_until:
        try:
            with app.app_context():
                _log_scan(e["uid"], e["reader"], status="held")
        except Exception:
            log.exception("تعذّر تسجيل مسحة معلّقة")
        reader.publish(e["uid"], e["reader"], None, held=True, school_id=_result_school(None, e["reader"]))
        return
    try:
        with app.app_context(), _scan_lock:
            data, code = _process_scan(e["uid"], e["reader"])
    except Exception:
        log.exception("فشل تسجيل مسحة")
        data = {"error": "خطأ داخلي أثناء تسجيل المسحة"}
    reader.publish(e["uid"], e["reader"], data, school_id=_result_school(data, e["reader"]))


def _dispatch_once(app, n):
    for e in reader.after(n, "scan"):
        n = e["seq"]
        try:
            _handle_scan(app, e)
        except Exception:
            log.exception("فشل نشر نتيجة المسحة")
    return n


def _dispatch_loop(app):
    n = reader.seq()
    while True:
        try:
            n = _dispatch_once(app, n)
        except Exception:
            log.exception("dispatcher")
        time.sleep(0.1)


def _start_dispatcher(app):
    global _dispatcher_started
    if not _dispatcher_started:
        _dispatcher_started = True
        threading.Thread(target=_dispatch_loop, args=(app,), daemon=True).start()


@bp.get("/api/session/current")
def session_current():
    scope = _sid()
    rk = (request.args.get("reader_key") or "").strip()
    room = _room(rk) if rk else None
    if rk and not room:
        return jsonify(error="هذا القارئ غير مربوط بقاعة"), 400
    if room and scope is not None and room.get("school_id") != scope:
        return jsonify(error="هذا القارئ غير مربوط بقاعة"), 400
    _close_stale_sessions()
    day = date.today().isoformat()
    sql = ("SELECT x.*, t.name AS teacher_name, sb.name AS subject_name FROM nfc_sessions x "
           "JOIN nfc_teachers t ON t.id=x.teacher_id JOIN nfc_subjects sb ON sb.id=x.subject_id "
           "WHERE x.att_date=:d AND x.checkout_time IS NULL")
    p = {"d": day}
    if room:
        sql += " AND x.class_name=:c AND (x.school_id=:rs OR (x.school_id IS NULL AND :rs IS NULL))"
        p["c"], p["rs"] = room["class_name"], room["school_id"]
    sql += _and("x.school_id", scope, p)
    ss = q(sql + " ORDER BY x.checkin_time DESC", **p)
    now = datetime.now()
    for s in ss:
        end = _session_end(s)
        s["ends_at"] = end.strftime("%Y-%m-%d %H:%M:%S")
        s["remaining"] = max(0, int((end - now).total_seconds()))
        s["present"] = q("SELECT st.id, st.name, a.att_time, a.exit_time, a.manual FROM nfc_attendance a "
                         "JOIN nfc_students st ON st.id=a.student_id WHERE a.session_id=:x ORDER BY a.att_time",
                         x=s["id"])
        ids = {p["id"] for p in s["present"]}
        allst = q("SELECT id, name FROM nfc_students WHERE class_name=:c AND (school_id=:s OR (school_id IS NULL AND :s IS NULL)) "
                  "AND COALESCE(active,1)=1 ORDER BY name", c=s["class_name"], s=s["school_id"])
        s["absent"] = [x for x in allst if x["id"] not in ids]
    return jsonify(ss)


@bp.get("/api/attendance")
def attendance():
    sid = request.args.get("subject_id", type=int)
    d = request.args.get("date") or date.today().isoformat()
    sub = _owned("nfc_subjects", sid, _sid())
    present = q("SELECT s.id,s.name,s.class_name,a.att_time FROM nfc_attendance a JOIN nfc_students s ON s.id=a.student_id "
                "WHERE a.subject_id=:b AND a.att_date=:d ORDER BY a.att_time DESC", b=sid, d=d)
    cls = sub["class_name"]
    p = {"sc": sub["school_id"]}
    if cls:
        p["c"] = cls
    allst = q("SELECT id,name,class_name FROM nfc_students WHERE COALESCE(active,1)=1 AND (school_id=:sc OR (school_id IS NULL AND :sc IS NULL))"
              + (" AND class_name=:c" if cls else "") + " ORDER BY name", **p)
    ids = {p["id"] for p in present}
    return jsonify(present=present, absent=[s for s in allst if s["id"] not in ids])


def _report(sid, f, t, scope=None):
    sub = q("SELECT * FROM nfc_subjects WHERE id=:i", i=sid)
    if not sub or (scope is not None and sub[0].get("school_id") != scope):
        return None
    cls = sub[0]["class_name"]
    total = q("SELECT COUNT(DISTINCT att_date) AS n FROM nfc_attendance WHERE subject_id=:b AND att_date BETWEEN :f AND :t",
              b=sid, f=f, t=t)[0]["n"]
    p = {"b": sid, "f": f, "t": t, "sc": sub[0]["school_id"]}
    if cls:
        p["c"] = cls
    conds = ["(COALESCE(s.active,1)=1 OR a.id IS NOT NULL)", "(s.school_id=:sc OR (s.school_id IS NULL AND :sc IS NULL))"] + (["s.class_name=:c"] if cls else [])
    rows = q("SELECT s.name, s.class_name, COUNT(a.id) AS present, COUNT(CASE WHEN a.manual=1 THEN 1 END) AS manual "
             "FROM nfc_students s "
             "LEFT JOIN nfc_attendance a ON a.student_id=s.id AND a.subject_id=:b AND a.att_date BETWEEN :f AND :t "
             "WHERE " + " AND ".join(conds) + " GROUP BY s.id, s.name, s.class_name ORDER BY s.class_name, s.name", **p)
    for r in rows:
        r["total"] = total
        r["pct"] = round(100 * r["present"] / total) if total else 0
    return rows


def _range():
    t = request.args.get("to") or date.today().isoformat()
    f = request.args.get("from") or (date.today() - timedelta(days=30)).isoformat()
    return f, t


@bp.get("/api/report")
def report():
    rows = _report(request.args.get("subject_id", type=int), *_range(), scope=_sid())
    if rows is None:
        return jsonify(error="مادة غير موجودة"), 404
    return jsonify(rows)


@bp.get("/api/report.csv")
def report_csv():
    rows = _report(request.args.get("subject_id", type=int), *_range(), scope=_sid())
    if rows is None:
        return jsonify(error="مادة غير موجودة"), 404
    o = io.StringIO()
    w = csv.writer(o)
    w.writerow(["الاسم", "الصف", "الحضور", "إجمالي الحصص", "النسبة %", "حضور يدوي"])
    for r in rows:
        w.writerow([r["name"], r["class_name"], r["present"], r["total"], r["pct"], r["manual"]])
    return Response("\ufeff" + o.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=attendance.csv"})


# ---------------------------------------------------------- teacher reports
def _session_report(f, t, scope=None):
    p = {"f": f, "t": t}
    rows = q("SELECT x.*, t.name AS teacher_name, sb.name AS subject_name, "
             "(SELECT COUNT(*) FROM nfc_attendance a WHERE a.session_id=x.id) AS present, "
             "(SELECT COUNT(*) FROM nfc_attendance a WHERE a.session_id=x.id AND a.exit_auto=1) AS auto_exited, "
             "(SELECT COUNT(*) FROM nfc_attendance a WHERE a.session_id=x.id AND a.manual=1) AS manual "
             "FROM nfc_sessions x JOIN nfc_teachers t ON t.id=x.teacher_id "
             "JOIN nfc_subjects sb ON sb.id=x.subject_id "
             "WHERE x.att_date BETWEEN :f AND :t" + _and("x.school_id", scope, p)
             + " ORDER BY x.att_date DESC, x.checkin_time DESC", **p)
    for r in rows:
        r["duration"] = None
        if r.get("checkout_time"):
            try:
                start = datetime.strptime(r["checkin_time"], "%Y-%m-%d %H:%M:%S")
                end = datetime.strptime(r["checkout_time"], "%Y-%m-%d %H:%M:%S")
                r["duration"] = int((end - start).total_seconds() // 60)
            except ValueError:
                pass
    return rows


@bp.get("/api/report/sessions")
def report_sessions():
    return jsonify(_session_report(*_range(), scope=_sid()))


def _reader_log():
    k = (request.args.get("reader_key") or "").strip()
    f, t = _range()
    p = {"f": f + " 00:00:00", "t": t + " 23:59:59"}
    sql = ("SELECT s.*, COALESCE(r.label,'') AS label FROM nfc_scans s LEFT JOIN nfc_readers r "
           "ON r.reader_key=s.reader_key WHERE s.ts>=:f AND s.ts<=:t" + _and("s.school_id", _sid(), p))
    if k:
        sql += " AND s.reader_key=:k"
        p["k"] = k
    return q(sql + " ORDER BY s.id DESC LIMIT 2000", **p)


@bp.get("/api/report/reader")
def report_reader():
    return jsonify(_reader_log())


@bp.get("/api/report/reader.csv")
def report_reader_csv():
    o = io.StringIO()
    w = csv.writer(o)
    w.writerow(["الوقت", "القارئ", "القاعة", "الصف", "البطاقة", "الاسم", "النوع", "النتيجة", "خطأ"])
    for r in _reader_log():
        w.writerow([r["ts"], r["reader_key"], r["label"], r["class_name"], r["uid"], r["who"],
                    r["kind"], r["status"], r["error"] or ""])
    return Response("\ufeff" + o.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=reader_log.csv"})


@bp.get("/api/report/sessions.csv")
def report_sessions_csv():
    rows = _session_report(*_range(), scope=_sid())
    o = io.StringIO()
    w = csv.writer(o)
    w.writerow(["التاريخ", "المعلم", "المادة", "الصف", "الدخول", "الخروج", "المدة (دقيقة)",
                "الحاضرون", "خروج تلقائي", "حضور يدوي"])
    for r in rows:
        w.writerow([r["att_date"], r["teacher_name"], r["subject_name"], r["class_name"],
                    r["checkin_time"], r["checkout_time"] or "", r["duration"] if r["duration"] is not None else "",
                    r["present"], r["auto_exited"], r["manual"]])
    return Response("\ufeff" + o.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=teacher_sessions.csv"})


def _absence_day():
    return (request.args.get("date") or date.today().isoformat()).strip()


def _absence_data(day, scope=None):
    p = {"d": day}
    sessions = q("SELECT x.id, x.att_date, x.class_name, x.checkin_time, x.checkout_time, x.school_id, "
                 "t.name AS teacher_name, sb.name AS subject_name "
                 "FROM nfc_sessions x JOIN nfc_teachers t ON t.id=x.teacher_id "
                 "JOIN nfc_subjects sb ON sb.id=x.subject_id "
                 "WHERE x.att_date=:d" + _and("x.school_id", scope, p)
                 + " ORDER BY x.checkin_time, x.class_name", **p)
    for s in sessions:
        students = q("SELECT id, name FROM nfc_students WHERE COALESCE(active,1)=1 "
                     "AND class_name=:c AND (school_id=:s OR (school_id IS NULL AND :s IS NULL)) ORDER BY name", c=s["class_name"], s=s["school_id"])
        present = {r["student_id"] for r in q(
            "SELECT student_id FROM nfc_attendance WHERE session_id=:i", i=s["id"])}
        s["absent"] = [{"id": st["id"], "name": st["name"]} for st in students if st["id"] not in present]
        s["absent_count"] = len(s["absent"])
        s["present"] = len(students) - s["absent_count"]
        s["total"] = len(students)
    return sessions


@bp.get("/api/report/absence")
def report_absence():
    day = _absence_day()
    return jsonify(sessions=_absence_data(day, _sid()), date=day)


@bp.get("/api/report/absence.csv")
def report_absence_csv():
    day = _absence_day()
    o = io.StringIO()
    w = csv.writer(o)
    w.writerow(["التاريخ", "وقت الحصة", "المعلم", "المادة", "الصف", "الطالب الغائب"])
    for s in _absence_data(day, _sid()):
        for absent in s["absent"]:
            w.writerow([s["att_date"], s["checkin_time"], s["teacher_name"],
                        s["subject_name"], s["class_name"], absent["name"]])
    return Response("\ufeff" + o.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=absence_{day}.csv"})


# ---------------------------------------------------------- database backups
def _prune_backups(folder):
    try:
        keep = int(os.getenv("NFC_BACKUP_KEEP") or "7")
    except ValueError:
        keep = 7
    files = sorted(glob.glob(os.path.join(folder, "nfc_*.db")))
    for old in (files[:-keep] if keep > 0 else []):
        try:
            os.remove(old)
        except OSError:
            pass


def _backup_folder():
    if _engine is None or _engine.dialect.name != "sqlite":
        return None
    src = _engine.url.database
    if not src or src == ":memory:":
        return None
    src = os.path.abspath(src)
    folder = os.getenv("NFC_BACKUP_DIR") or os.path.join(os.path.dirname(src), "nfc_backups")
    return folder, src


def _mirror_dirs():
    dirs = []
    for raw in (os.getenv("NFC_BACKUP_MIRROR_DIR") or "",
                os.getenv("NFC_BACKUP_MIRROR_DIRS") or ""):
        for part in raw.split(os.pathsep):
            p = part.strip()
            if p and p not in dirs:
                dirs.append(p)
    return dirs


def _mirror_info(folder, src):
    info = {"dir": folder, "file": None, "error": None,
            "network": folder.startswith("\\\\") or folder.startswith("//"),
            "same_drive": False, "size_ok": None}
    try:
        info["same_drive"] = bool(
            os.path.splitdrive(os.path.abspath(folder))[0].lower()
            and os.path.splitdrive(os.path.abspath(folder))[0].lower()
            == os.path.splitdrive(os.path.abspath(src))[0].lower())
    except Exception:
        pass
    return info


def _public_mirror(m):
    return {"dir": m.get("dir"),
            "file": os.path.basename(m["file"]) if m.get("file") else None,
            "error": m.get("error"), "network": bool(m.get("network")),
            "same_drive": bool(m.get("same_drive")), "size_ok": m.get("size_ok")}


def _verify_backup(path):
    if not path or not os.path.isfile(path):
        return {"ok": False, "error": "الملف غير موجود"}
    con = None
    try:
        con = sqlite3.connect(path)
        con.execute("PRAGMA query_only=ON")
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            return {"ok": False, "error": "integrity_check: %s" % integrity}
        counts = {}
        for table in ("nfc_students", "nfc_attendance", "nfc_sessions",
                      "nfc_users", "nfc_scans"):
            try:
                counts[table] = con.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
            except sqlite3.Error:
                counts[table] = None
        return {"ok": True, "integrity": integrity, "counts": counts,
                "size": os.path.getsize(path)}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


def _backup_once():
    global _last_backup
    ctx = _backup_folder()
    if not ctx:
        _last_backup = {"at": _now(), "file": None, "mirrors": [], "verify": None,
                        "error": "النسخ التلقائي مدعوم لقاعدة SQLite فقط"}
        return None
    folder, src = ctx
    if not os.path.exists(src):
        return None
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, "nfc_%s.db" % datetime.now().strftime("%Y%m%d_%H%M%S"))
    s = sqlite3.connect(src)
    try:
        d = sqlite3.connect(dest)
        try:
            s.backup(d)
            if d.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("فشل فحص سلامة النسخة الاحتياطية")
        except Exception:
            d.close()
            try:
                os.remove(dest)
            except OSError:
                pass
            raise
        finally:
            try:
                d.close()
            except Exception:
                pass
    finally:
        s.close()
    try:
        os.chmod(dest, 0o600)  # النسخة تحوي هاشات كلمات المرور ومفتاح الجلسات
    except OSError:
        pass
    _prune_backups(folder)
    mirrors = []
    for mdir in _mirror_dirs():
        info = _mirror_info(mdir, src)
        try:
            os.makedirs(mdir, exist_ok=True)
            mfile = os.path.join(mdir, os.path.basename(dest))
            shutil.copy2(dest, mfile)
            _prune_backups(mdir)
            info["file"] = mfile
            info["size_ok"] = os.path.getsize(mfile) == os.path.getsize(dest)
            if not info["size_ok"]:
                info["error"] = "حجم النسخة لا يطابق الأصل"
        except OSError as e:
            info["error"] = "تعذّر النسخ: %s" % str(e)[:150]
            log.warning("mirror %s: %s", mdir, info["error"])
        mirrors.append(info)
    verify = _verify_backup(dest)
    first = next((m for m in mirrors if m.get("file") and not m.get("error")), None)
    _last_backup = {"at": _now(), "file": dest,
                    "error": None if verify.get("ok") else verify.get("error"),
                    "mirror": first.get("file") if first else None,
                    "mirror_dir": first.get("dir") if first else None,
                    "mirrors": mirrors, "verify": verify}
    return dest


def _maintenance():
    """حذف المسحات القديمة، تحسين الفهارس، وضغط القاعدة (SQLite) أسبوعياً."""
    try:
        days = int(os.getenv("NFC_SCAN_KEEP_DAYS", "365"))
    except ValueError:
        days = 365
    if days > 0:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        try:
            n = q("DELETE FROM nfc_scans WHERE ts < :t", t=cutoff)
            if n:
                log.info("حُذفت %s مسحة أقدم من %s يوماً", n, days)
        except Exception as e:
            log.warning("prune scans: %s", e)
    if _engine is None or _engine.dialect.name != "sqlite":
        return
    try:
        with _engine.connect() as c:
            c.execute(text("PRAGMA optimize"))
    except Exception as e:
        log.warning("PRAGMA optimize: %s", e)
    try:
        last = q("SELECT v FROM nfc_meta WHERE k='last_vacuum'")
        last = last[0]["v"] if last else None
        if last and (date.today() - datetime.strptime(last, "%Y-%m-%d").date()).days < 7:
            return
        con = sqlite3.connect(_engine.url.database, timeout=10)
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            con.execute("VACUUM")
        finally:
            con.close()
        q("INSERT OR REPLACE INTO nfc_meta (k,v) VALUES ('last_vacuum',:v)", v=date.today().isoformat())
        log.info("VACUUM completed")
    except (sqlite3.Error, ValueError) as e:
        log.warning("vacuum: %s", e)


def _backup_loop():
    global _last_backup
    try:
        hours = float(os.getenv("NFC_BACKUP_HOURS", "24"))
    except ValueError:
        hours = 24.0
    interval = max(60.0, hours * 3600)
    while True:
        try:
            _maintenance()
        except Exception as e:
            log.warning("maintenance: %s", e)
        try:
            _backup_once()
        except Exception as e:
            _last_backup = {"at": _now(), "file": None, "error": str(e)[:200]}
        time.sleep(interval)


def _start_backup():
    global _backup_started
    if not _backup_started:
        _backup_started = True
        threading.Thread(target=_backup_loop, daemon=True).start()


@bp.get("/api/backup")
def backup_status():
    b = _last_backup
    return jsonify(at=b.get("at"), file=os.path.basename(b["file"]) if b.get("file") else None,
                   error=b.get("error"),
                   mirror=os.path.basename(b["mirror"]) if b.get("mirror") else None,
                   mirror_dir=b.get("mirror_dir"),
                   mirrors=[_public_mirror(m) for m in b.get("mirrors", [])],
                   verify=b.get("verify"))


@bp.post("/api/backup")
def backup_now():
    try:
        dest = _backup_once()
    except Exception as e:
        return jsonify(error=str(e)[:200]), 500
    if not dest:
        return jsonify(error=_last_backup.get("error") or "تعذّر إنشاء النسخة الاحتياطية"), 400
    b = _last_backup
    mirror_errors = [m["error"] for m in b.get("mirrors", []) if m.get("error")]
    return jsonify(ok=True, file=os.path.basename(dest), dir=os.path.dirname(dest),
                   at=b["at"],
                   mirror=os.path.basename(b["mirror"]) if b.get("mirror") else None,
                   mirror_dir=b.get("mirror_dir"),
                   mirrors=[_public_mirror(m) for m in b.get("mirrors", [])],
                   verify=b.get("verify"),
                   mirror_error="؛ ".join(mirror_errors) or None)


@bp.post("/api/backup/verify")
def backup_verify():
    ctx = _backup_folder()
    if not ctx:
        return jsonify(error="النسخ الاحتياطي مدعوم لقاعدة SQLite فقط"), 400
    folder, _src = ctx
    name = os.path.basename((_json().get("file") or "").strip())
    if name:
        if not (name.startswith("nfc_") and name.endswith(".db")):
            return jsonify(error="ملف نسخة احتياطية غير صالح"), 400
        path = os.path.join(folder, name)
    else:
        path = _last_backup.get("file")
        if not path:
            files = sorted(glob.glob(os.path.join(folder, "nfc_*.db")))
            path = files[-1] if files else None
    if not path or not os.path.isfile(path):
        return jsonify(error="لا توجد نسخة احتياطية لفحصها"), 404
    result = _verify_backup(path)
    return jsonify(file=os.path.basename(path), dir=folder, **result)
