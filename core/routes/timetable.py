"""جدول الحصص التلقائي + ربطه بالحضور.

* يُنشأ الجدول لكل مدرسة حسب الصفوف/الشعب والمواد والمعلمين.
* لا يسمح بتداخل: شعبة واحدة لها مادة واحدة في الوقت الواحد، ولا معلم في شعبتين معاً.
  (يُفرض في الخوارزمية، وفي التعديل اليدوي، وكذلك بقيد UNIQUE في قاعدة البيانات).
* أيام الأسبوع بنفس ترقيم وحدة NFC: 0=الاثنين ... 6=الأحد (datetime.weekday()).
* حضور الحصة: المعلم يفتح حصته من الجدول ويسجّل حضور طلاب تلك الشعبة، ويُحدَّث الحضور
  اليومي (student_attendance) تلقائياً من حضور الحصص.
"""
from __future__ import annotations

import datetime
import json
import random
import time

from flask import Blueprint, g, jsonify, request

from database import get_mysql_pool
from core.routes.commercial import _roles_required

timetable_bp = Blueprint('timetable', __name__, url_prefix='/api/timetable')

DAY_NAMES = {0: 'الاثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس', 4: 'الجمعة', 5: 'السبت', 6: 'الأحد'}
# الأسبوع الدراسي في العراق: الأحد - الخميس
DEFAULT_DAYS = [6, 0, 1, 2, 3]
# الأوقات حسب الصورة المرفقة: 45 دقيقة + فرصة 5 د، ثم فرصة 10 د بعد الحصة الثانية
DEFAULT_PERIODS = [
    {'n': 1, 'start': '08:00', 'end': '08:45'},
    {'n': 2, 'start': '08:50', 'end': '09:35'},
    {'n': 3, 'start': '09:45', 'end': '10:30'},
    {'n': 4, 'start': '10:35', 'end': '11:20'},
    {'n': 5, 'start': '11:25', 'end': '12:10'},
    {'n': 6, 'start': '12:15', 'end': '13:00'},
]
STATUSES = ('present', 'absent', 'late', 'excused')

_tables_ready = False


# ------------------------------------------------------------------ db utils
def _conn():
    pool = get_mysql_pool()
    if not pool:
        raise RuntimeError('db')
    return pool.get_connection()


def _all(cur, sql, params=()):
    cur.execute(sql, params)
    return [dict(r) for r in cur.fetchall()]


def _one(cur, sql, params=()):
    cur.execute(sql, params)
    r = cur.fetchone()
    return dict(r) if r else None


def _ensure_tables():
    global _tables_ready
    if _tables_ready:
        return
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        stmts = [
            '''CREATE TABLE IF NOT EXISTS tt_settings (
                 school_id INT PRIMARY KEY,
                 days TEXT NOT NULL,
                 periods TEXT NOT NULL,
                 max_same_subject_per_day INT DEFAULT 2,
                 max_teacher_per_day INT DEFAULT 6,
                 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''',
            '''CREATE TABLE IF NOT EXISTS tt_classes (
                 id SERIAL PRIMARY KEY,
                 school_id INT NOT NULL,
                 grade_level VARCHAR(100) NOT NULL,
                 section VARCHAR(100) NOT NULL,
                 UNIQUE(school_id, grade_level, section))''',
            '''CREATE TABLE IF NOT EXISTS tt_requirements (
                 id SERIAL PRIMARY KEY,
                 school_id INT NOT NULL,
                 class_id INT NOT NULL,
                 subject_id INT NOT NULL,
                 teacher_id INT,
                 weekly_periods INT NOT NULL DEFAULT 3,
                 UNIQUE(class_id, subject_id))''',
            '''CREATE TABLE IF NOT EXISTS tt_slots (
                 id SERIAL PRIMARY KEY,
                 school_id INT NOT NULL,
                 class_id INT NOT NULL,
                 subject_id INT NOT NULL,
                 teacher_id INT NOT NULL,
                 day INT NOT NULL,
                 period INT NOT NULL,
                 locked INT DEFAULT 0,
                 UNIQUE(class_id, day, period),
                 UNIQUE(teacher_id, day, period))''',
            '''CREATE TABLE IF NOT EXISTS tt_period_attendance (
                 id SERIAL PRIMARY KEY,
                 school_id INT NOT NULL,
                 class_id INT NOT NULL,
                 period INT NOT NULL,
                 att_date DATE NOT NULL,
                 student_id INT NOT NULL,
                 subject_id INT,
                 teacher_id INT,
                 status VARCHAR(20) NOT NULL DEFAULT 'present',
                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                 UNIQUE(class_id, period, att_date, student_id))''',
            'CREATE INDEX idx_tt_slots_school ON tt_slots(school_id)',
            'CREATE INDEX idx_tt_pa_date ON tt_period_attendance(school_id, att_date)',
        ]
        for s in stmts:
            try:
                cur.execute(s)
            except Exception as exc:  # الفهارس قد تكون موجودة مسبقاً
                if 'already exists' not in str(exc).lower():
                    print(f'[WARN] timetable ddl: {exc}')
        conn.commit()
        _tables_ready = True
    finally:
        conn.close()


# ------------------------------------------------------------------- helpers
def _grade_label(grade):
    """«ابتدائي - الأول الابتدائي» -> «الأول الابتدائي» (نفس صيغة subjects.grade_level)."""
    g_ = (grade or '').strip()
    return g_.split(' - ', 1)[-1].strip() if ' - ' in g_ else g_


def _norm(s):
    return ''.join((s or '').split()).replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')


def _school_id():
    u = g.current_user
    role = u.get('role')
    if role == 'school':
        return int(u['id'])
    if role == 'teacher':
        if u.get('school_id') is not None:
            return int(u['school_id'])
        # توكن قديم بلا school_id: نقرأ المدرسة من قاعدة البيانات
        conn = get_mysql_pool().get_connection()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute('SELECT school_id FROM teachers WHERE id=%s', (u.get('id'),))
            row = cur.fetchone()
        finally:
            conn.close()
        return int(row['school_id']) if row else None
    sid = request.args.get('school_id') or (request.get_json(silent=True) or {}).get('school_id')
    return int(sid) if sid else None


def _need_school():
    sid = _school_id()
    if not sid:
        return None, (jsonify({'error': 'school_id required', 'error_ar': 'معرّف المدرسة مطلوب'}), 400)
    return sid, None


def _err(msg, code=400):
    return jsonify({'error': msg, 'error_ar': msg}), code


def _load_settings(cur, school_id):
    row = _one(cur, 'SELECT * FROM tt_settings WHERE school_id=%s', (school_id,))
    if not row:
        return {'school_id': school_id, 'days': DEFAULT_DAYS, 'periods': DEFAULT_PERIODS,
                'max_same_subject_per_day': 2, 'max_teacher_per_day': len(DEFAULT_PERIODS)}
    return {'school_id': school_id, 'days': json.loads(row['days']), 'periods': json.loads(row['periods']),
            'max_same_subject_per_day': row['max_same_subject_per_day'] or 2,
            'max_teacher_per_day': row['max_teacher_per_day'] or len(json.loads(row['periods']))}


def _valid_hhmm(s):
    try:
        datetime.datetime.strptime(s, '%H:%M')
        return True
    except (TypeError, ValueError):
        return False


# ------------------------------------------------------------------ solver
def solve(sessions, days, periods, locked, max_same_day, max_teacher_day, time_limit=5.0, seed=None):
    """sessions: [(class_id, subject_id, teacher_id)] تتكرر بعدد الحصص الأسبوعية.
    locked: [(class_id, subject_id, teacher_id, day, period)] ثابتة لا تتغير.
    يرجع (slots, unplaced) حيث slots = [(class_id, subject_id, teacher_id, day, period)]."""
    rng = random.Random(seed)
    best = None
    deadline = time.time() + time_limit
    attempt = 0
    while True:
        attempt += 1
        placed, unplaced = _attempt(sessions, days, periods, locked, max_same_day, max_teacher_day, rng, attempt > 1)
        if best is None or len(unplaced) < len(best[1]):
            best = (placed, unplaced)
        if not best[1] or time.time() > deadline or attempt >= 400:
            break
    return best


def _attempt(sessions, days, periods, locked, max_same_day, max_teacher_day, rng, shuffle):
    cls_busy, tch_busy = set(), set()          # (id, day, period)
    cls_day_subj, tch_day = {}, {}             # (class, day, subject)->n ; (teacher, day)->n
    cls_day_load = {}
    placed = []

    def put(c, s, t, d, p):
        cls_busy.add((c, d, p))
        tch_busy.add((t, d, p))
        cls_day_subj[(c, d, s)] = cls_day_subj.get((c, d, s), 0) + 1
        tch_day[(t, d)] = tch_day.get((t, d), 0) + 1
        cls_day_load[(c, d)] = cls_day_load.get((c, d), 0) + 1
        placed.append((c, s, t, d, p))

    def pull(c, s, t, d, p):
        cls_busy.discard((c, d, p))
        tch_busy.discard((t, d, p))
        cls_day_subj[(c, d, s)] -= 1
        tch_day[(t, d)] -= 1
        cls_day_load[(c, d)] -= 1
        placed.remove((c, s, t, d, p))

    for l in locked:
        put(*l)

    # الأصعب أولاً: معلمون عليهم حصص كثيرة
    t_load = {}
    for c, s, t in sessions:
        t_load[t] = t_load.get(t, 0) + 1
    order = list(sessions)
    if shuffle:
        rng.shuffle(order)
    order.sort(key=lambda x: -t_load[x[2]] + (rng.random() * 3 if shuffle else 0))

    def candidates(c, s, t):
        out = []
        for d in days:
            n_same = cls_day_subj.get((c, d, s), 0)
            if n_same >= max_same_day or tch_day.get((t, d), 0) >= max_teacher_day:
                continue
            for p in periods:
                if (c, d, p) in cls_busy or (t, d, p) in tch_busy:
                    continue
                cost = n_same * 100 + cls_day_load.get((c, d), 0) * 3 + tch_day.get((t, d), 0) * 2
                # تفضيل عدم ترك فراغات: القرب من الحصص الموجودة
                cost += abs(p - (periods[0] + periods[-1]) / 2) * 0.2
                cost += rng.random() * (2.5 if shuffle else 0.5)
                out.append((cost, d, p))
        out.sort()
        return out

    unplaced = []
    for c, s, t in order:
        cand = candidates(c, s, t)
        if cand:
            _, d, p = cand[0]
            put(c, s, t, d, p)
            continue
        # إصلاح: انقل حصة مانعة (لنفس المعلم أو الشعبة) إلى مكان آخر
        if not _repair(c, s, t, days, periods, put, pull, placed, cls_busy, tch_busy, candidates, locked, max_same_day, max_teacher_day, cls_day_subj, tch_day):
            unplaced.append((c, s, t))
    return placed, unplaced


def _repair(c, s, t, days, periods, put, pull, placed, cls_busy, tch_busy, candidates, locked, max_same_day, max_teacher_day, cls_day_subj, tch_day):
    locked_set = set(locked)
    for d in days:
        if cls_day_subj.get((c, d, s), 0) >= max_same_day or tch_day.get((t, d), 0) >= max_teacher_day:
            continue
        for p in periods:
            blockers = [x for x in placed if x not in locked_set and x[3] == d and x[4] == p and (x[0] == c or x[2] == t)]
            if len(blockers) != 1:
                continue
            b = blockers[0]
            pull(*b)
            if (c, d, p) in cls_busy or (t, d, p) in tch_busy:
                put(*b)
                continue
            put(c, s, t, d, p)
            alt = [x for x in candidates(b[0], b[1], b[2]) if not (x[1] == d and x[2] == p)]
            if alt:
                _, d2, p2 = alt[0]
                put(b[0], b[1], b[2], d2, p2)
                return True
            pull(c, s, t, d, p)
            put(*b)
    return False


# ---------------------------------------------------------------- settings
@timetable_bp.get('/settings')
@_roles_required('admin', 'school', 'teacher')
def get_settings():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        s = _load_settings(cur, sid)
    finally:
        conn.close()
    s['day_names'] = {str(k): v for k, v in DAY_NAMES.items()}
    return jsonify({'success': True, 'settings': s})


@timetable_bp.put('/settings')
@_roles_required('admin', 'school')
def put_settings():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    d = request.get_json(silent=True) or {}
    days = sorted({int(x) for x in d.get('days', DEFAULT_DAYS) if 0 <= int(x) <= 6})
    periods = d.get('periods') or DEFAULT_PERIODS
    if not days or not periods or len(periods) > 12:
        return _err('حدّد يوماً واحداً على الأقل وحصة واحدة (حتى 12 حصة)')
    clean, prev_end = [], '00:00'
    for i, p in enumerate(periods, 1):
        if not (_valid_hhmm(p.get('start')) and _valid_hhmm(p.get('end'))) or p['start'] >= p['end']:
            return _err(f'وقت الحصة {i} غير صحيح')
        if p['start'] < prev_end:
            return _err(f'الحصة {i} تبدأ قبل نهاية التي قبلها')
        clean.append({'n': i, 'start': p['start'], 'end': p['end']})
        prev_end = p['end']
    max_same = max(1, int(d.get('max_same_subject_per_day') or 2))
    max_t = max(1, int(d.get('max_teacher_per_day') or len(clean)))
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('DELETE FROM tt_settings WHERE school_id=%s', (sid,))
        cur.execute('INSERT INTO tt_settings (school_id,days,periods,max_same_subject_per_day,max_teacher_per_day) '
                    'VALUES (%s,%s,%s,%s,%s)', (sid, json.dumps(days), json.dumps(clean), max_same, max_t))
        # حذف الحصص الخارجة عن الإعدادات الجديدة
        cur.execute('DELETE FROM tt_slots WHERE school_id=%s AND period>%s', (sid, len(clean)))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


# ----------------------------------------------------------------- classes
@timetable_bp.get('/classes')
@_roles_required('admin', 'school', 'teacher')
def list_classes():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        rows = _all(cur, 'SELECT * FROM tt_classes WHERE school_id=%s ORDER BY grade_level, section', (sid,))
    finally:
        conn.close()
    return jsonify({'success': True, 'classes': rows})


@timetable_bp.post('/classes')
@_roles_required('admin', 'school')
def add_class():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    d = request.get_json(silent=True) or {}
    grade, section = (d.get('grade_level') or '').strip(), (d.get('section') or '').strip()
    if not grade or not section:
        return _err('المرحلة والشعبة مطلوبتان')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        if _one(cur, 'SELECT id FROM tt_classes WHERE school_id=%s AND grade_level=%s AND section=%s', (sid, grade, section)):
            return _err('الشعبة موجودة مسبقاً', 409)
        cur.execute('INSERT INTO tt_classes (school_id,grade_level,section) VALUES (%s,%s,%s)', (sid, grade, section))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True}), 201


@timetable_bp.post('/classes/import')
@_roles_required('admin', 'school')
def import_classes():
    """يستورد الشعب من الطلاب المسجلين فعلاً (المرحلة + الشعبة)."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    added = 0
    try:
        cur = conn.cursor(dictionary=True)
        rows = _all(cur, "SELECT DISTINCT grade, room FROM students WHERE school_id=%s AND COALESCE(status,'active')='active'", (sid,))
        for r in rows:
            grade, room = _grade_label(r['grade']), (r['room'] or '').strip()
            if not grade or not room:
                continue
            if _one(cur, 'SELECT id FROM tt_classes WHERE school_id=%s AND grade_level=%s AND section=%s', (sid, grade, room)):
                continue
            cur.execute('INSERT INTO tt_classes (school_id,grade_level,section) VALUES (%s,%s,%s)', (sid, grade, room))
            added += 1
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True, 'added': added})


@timetable_bp.delete('/classes/<int:cid>')
@_roles_required('admin', 'school')
def del_class(cid):
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        for t in ('tt_slots', 'tt_requirements'):
            cur.execute(f'DELETE FROM {t} WHERE class_id=%s AND school_id=%s', (cid, sid))
        cur.execute('DELETE FROM tt_classes WHERE id=%s AND school_id=%s', (cid, sid))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


# ------------------------------------------------------------ requirements
def _teacher_options(cur, sid):
    """subject_id -> [teacher ids] من teacher_subjects و teacher_class_assignments."""
    opts = {}
    for r in _all(cur, 'SELECT ts.subject_id, ts.teacher_id FROM teacher_subjects ts '
                       'JOIN teachers t ON t.id=ts.teacher_id WHERE t.school_id=%s', (sid,)):
        opts.setdefault(r['subject_id'], set()).add(r['teacher_id'])
    for r in _all(cur, 'SELECT a.subject_id, a.teacher_id FROM teacher_class_assignments a '
                       'JOIN teachers t ON t.id=a.teacher_id WHERE t.school_id=%s', (sid,)):
        opts.setdefault(r['subject_id'], set()).add(r['teacher_id'])
    return opts


@timetable_bp.get('/requirements')
@_roles_required('admin', 'school')
def list_requirements():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        reqs = _all(cur, '''SELECT r.id, r.class_id, r.subject_id, r.teacher_id, r.weekly_periods,
                                   s.name AS subject_name, t.full_name AS teacher_name
                            FROM tt_requirements r
                            JOIN subjects s ON s.id=r.subject_id
                            LEFT JOIN teachers t ON t.id=r.teacher_id
                            WHERE r.school_id=%s ORDER BY r.class_id, s.name''', (sid,))
        teachers = {t['id']: t['full_name'] for t in _all(cur, 'SELECT id, full_name FROM teachers WHERE school_id=%s', (sid,))}
        opts = _teacher_options(cur, sid)
        subjects = _all(cur, 'SELECT id, name, grade_level FROM subjects WHERE school_id=%s ORDER BY grade_level, name', (sid,))
    finally:
        conn.close()
    for r in reqs:
        r['teacher_options'] = [{'id': i, 'name': teachers.get(i, '?')} for i in sorted(opts.get(r['subject_id'], []))]
    return jsonify({'success': True, 'requirements': reqs, 'subjects': subjects,
                    'teachers': [{'id': k, 'name': v} for k, v in teachers.items()]})


@timetable_bp.post('/requirements/auto')
@_roles_required('admin', 'school')
def auto_requirements():
    """لكل شعبة: كل مواد مرحلتها، والمعلم من ربط المعلمين بالمواد (توزيع متوازن)، 3 حصص افتراضياً."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    default_n = max(1, min(10, int((request.get_json(silent=True) or {}).get('weekly_periods') or 3)))
    conn = _conn()
    added, no_teacher = 0, []
    try:
        cur = conn.cursor(dictionary=True)
        classes = _all(cur, 'SELECT * FROM tt_classes WHERE school_id=%s', (sid,))
        subjects = _all(cur, 'SELECT id, name, grade_level FROM subjects WHERE school_id=%s', (sid,))
        opts = _teacher_options(cur, sid)
        load = {}
        for r in _all(cur, 'SELECT teacher_id, SUM(weekly_periods) AS n FROM tt_requirements WHERE school_id=%s AND teacher_id IS NOT NULL GROUP BY teacher_id', (sid,)):
            load[r['teacher_id']] = int(r['n'] or 0)
        for c in classes:
            for s in subjects:
                if _norm(s['grade_level']) != _norm(c['grade_level']):
                    continue
                if _one(cur, 'SELECT id FROM tt_requirements WHERE class_id=%s AND subject_id=%s', (c['id'], s['id'])):
                    continue
                cands = sorted(opts.get(s['id'], []), key=lambda t: load.get(t, 0))
                tid = cands[0] if cands else None
                if tid:
                    load[tid] = load.get(tid, 0) + default_n
                else:
                    no_teacher.append(f"{s['name']} ({c['grade_level']} {c['section']})")
                cur.execute('INSERT INTO tt_requirements (school_id,class_id,subject_id,teacher_id,weekly_periods) VALUES (%s,%s,%s,%s,%s)',
                            (sid, c['id'], s['id'], tid, default_n))
                added += 1
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True, 'added': added, 'without_teacher': no_teacher})


@timetable_bp.put('/requirements/<int:rid>')
@_roles_required('admin', 'school')
def update_requirement(rid):
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    d = request.get_json(silent=True) or {}
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        row = _one(cur, 'SELECT * FROM tt_requirements WHERE id=%s AND school_id=%s', (rid, sid))
        if not row:
            return _err('غير موجود', 404)
        n = max(0, min(12, int(d.get('weekly_periods', row['weekly_periods']))))
        tid = d.get('teacher_id', row['teacher_id'])
        tid = int(tid) if tid else None
        if tid and not _one(cur, 'SELECT id FROM teachers WHERE id=%s AND school_id=%s', (tid, sid)):
            return _err('المعلم غير تابع لهذه المدرسة', 403)
        cur.execute('UPDATE tt_requirements SET weekly_periods=%s, teacher_id=%s WHERE id=%s', (n, tid, rid))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


@timetable_bp.delete('/requirements/<int:rid>')
@_roles_required('admin', 'school')
def delete_requirement(rid):
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('DELETE FROM tt_requirements WHERE id=%s AND school_id=%s', (rid, sid))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


# ---------------------------------------------------------------- generate
@timetable_bp.post('/generate')
@_roles_required('admin', 'school')
def generate():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    body = request.get_json(silent=True) or {}
    keep_locked = body.get('keep_locked', True)
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        st = _load_settings(cur, sid)
        days, periods = st['days'], [p['n'] for p in st['periods']]
        reqs = _all(cur, 'SELECT * FROM tt_requirements WHERE school_id=%s AND weekly_periods>0', (sid,))
        names = {r['id']: r['name'] for r in _all(cur, 'SELECT id,name FROM subjects WHERE school_id=%s', (sid,))}
        cls = {c['id']: f"{c['grade_level']} {c['section']}" for c in _all(cur, 'SELECT * FROM tt_classes WHERE school_id=%s', (sid,))}
        tch = {t['id']: t['full_name'] for t in _all(cur, 'SELECT id, full_name FROM teachers WHERE school_id=%s', (sid,))}

        problems = []
        sessions = []
        for r in reqs:
            if not r['teacher_id']:
                problems.append(f"لا يوجد معلم لمادة «{names.get(r['subject_id'])}» في {cls.get(r['class_id'])}")
                continue
            sessions += [(r['class_id'], r['subject_id'], r['teacher_id'])] * int(r['weekly_periods'])

        locked = []
        if keep_locked:
            locked = [(x['class_id'], x['subject_id'], x['teacher_id'], x['day'], x['period'])
                      for x in _all(cur, 'SELECT * FROM tt_slots WHERE school_id=%s AND locked=1', (sid,))]
            # الحصص الثابتة تُخصم من المطلوب
            need = {}
            for c, s, t, _, _ in locked:
                need[(c, s)] = need.get((c, s), 0) + 1
            kept = []
            for c, s, t in sessions:
                if need.get((c, s), 0) > 0:
                    need[(c, s)] -= 1
                else:
                    kept.append((c, s, t))
            sessions = kept

        capacity = len(days) * len(periods)
        per_class, per_teacher = {}, {}
        for c, s, t in sessions:
            per_class[c] = per_class.get(c, 0) + 1
            per_teacher[t] = per_teacher.get(t, 0) + 1
        for c, n in per_class.items():
            if n > capacity:
                problems.append(f'{cls.get(c)}: المطلوب {n} حصة والمتاح {capacity} فقط')
        for t, n in per_teacher.items():
            if n > min(capacity, len(days) * st['max_teacher_per_day']):
                problems.append(f'المعلم {tch.get(t)}: عليه {n} حصة وهو أكثر مما يتسع له الأسبوع')

        placed, unplaced = solve(sessions, days, periods, locked, st['max_same_subject_per_day'],
                                 st['max_teacher_per_day'], time_limit=float(body.get('seconds') or 5), seed=body.get('seed'))

        cur.execute('DELETE FROM tt_slots WHERE school_id=%s' + (' AND locked=0' if keep_locked else ''), (sid,))
        locked_set = set(locked)
        for (c, s, t, d, p) in placed:
            if (c, s, t, d, p) in locked_set:
                continue
            cur.execute('INSERT INTO tt_slots (school_id,class_id,subject_id,teacher_id,day,period,locked) VALUES (%s,%s,%s,%s,%s,%s,0)',
                        (sid, c, s, t, d, p))
        conn.commit()
    finally:
        conn.close()

    un = {}
    for c, s, t in unplaced:
        k = (c, s, t)
        un[k] = un.get(k, 0) + 1
    unplaced_out = [{'class': cls.get(c), 'subject': names.get(s), 'teacher': tch.get(t), 'missing': n}
                    for (c, s, t), n in un.items()]
    return jsonify({'success': True, 'placed': len(placed), 'requested': len(sessions) + len(locked),
                    'unplaced': unplaced_out, 'problems': problems})


@timetable_bp.post('/clear')
@_roles_required('admin', 'school')
def clear_all():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    only_unlocked = bool((request.get_json(silent=True) or {}).get('only_unlocked'))
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('DELETE FROM tt_slots WHERE school_id=%s' + (' AND locked=0' if only_unlocked else ''), (sid,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


# ------------------------------------------------------------------- slots
_SLOT_SQL = '''SELECT sl.id, sl.class_id, sl.subject_id, sl.teacher_id, sl.day, sl.period, sl.locked,
                      s.name AS subject_name, t.full_name AS teacher_name,
                      c.grade_level, c.section
               FROM tt_slots sl
               JOIN subjects s ON s.id=sl.subject_id
               JOIN teachers t ON t.id=sl.teacher_id
               JOIN tt_classes c ON c.id=sl.class_id
               WHERE sl.school_id=%s'''


@timetable_bp.get('/slots')
@_roles_required('admin', 'school', 'teacher')
def get_slots():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    sql, params = _SLOT_SQL, [sid]
    if g.current_user.get('role') == 'teacher' and request.args.get('mine'):
        sql += ' AND sl.teacher_id=%s'
        params.append(g.current_user['id'])
    elif request.args.get('teacher_id'):
        sql += ' AND sl.teacher_id=%s'
        params.append(int(request.args['teacher_id']))
    if request.args.get('class_id'):
        sql += ' AND sl.class_id=%s'
        params.append(int(request.args['class_id']))
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        rows = _all(cur, sql + ' ORDER BY sl.day, sl.period', tuple(params))
        st = _load_settings(cur, sid)
    finally:
        conn.close()
    return jsonify({'success': True, 'slots': rows, 'settings': st})


@timetable_bp.post('/slot')
@_roles_required('admin', 'school')
def set_slot():
    """تعيين/نقل حصة يدوياً مع منع التداخل. يمكن تثبيتها (locked) لتبقى عند إعادة التوليد."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    d = request.get_json(silent=True) or {}
    try:
        cid, subj, day, period = int(d['class_id']), int(d['subject_id']), int(d['day']), int(d['period'])
    except (KeyError, TypeError, ValueError):
        return _err('بيانات الحصة ناقصة')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        st = _load_settings(cur, sid)
        if day not in st['days'] or period not in [p['n'] for p in st['periods']]:
            return _err('اليوم أو الحصة خارج إعدادات الجدول')
        if not _one(cur, 'SELECT id FROM tt_classes WHERE id=%s AND school_id=%s', (cid, sid)):
            return _err('الشعبة غير موجودة', 404)
        req = _one(cur, 'SELECT teacher_id FROM tt_requirements WHERE class_id=%s AND subject_id=%s', (cid, subj))
        tid = d.get('teacher_id') or (req and req['teacher_id'])
        if not tid:
            return _err('اختر معلماً لهذه المادة')
        tid = int(tid)
        if not _one(cur, 'SELECT id FROM teachers WHERE id=%s AND school_id=%s', (tid, sid)):
            return _err('المعلم غير تابع لهذه المدرسة', 403)
        # لا تداخل: المعلم مشغول في نفس الوقت؟
        busy = _one(cur, '''SELECT c.grade_level, c.section FROM tt_slots sl JOIN tt_classes c ON c.id=sl.class_id
                            WHERE sl.teacher_id=%s AND sl.day=%s AND sl.period=%s AND sl.class_id<>%s''', (tid, day, period, cid))
        if busy:
            return _err(f"تداخل: المعلم لديه حصة في هذا الوقت مع {busy['grade_level']} {busy['section']}", 409)
        cur.execute('DELETE FROM tt_slots WHERE class_id=%s AND day=%s AND period=%s', (cid, day, period))
        cur.execute('INSERT INTO tt_slots (school_id,class_id,subject_id,teacher_id,day,period,locked) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                    (sid, cid, subj, tid, day, period, 1 if d.get('locked', True) else 0))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


@timetable_bp.delete('/slot/<int:slot_id>')
@_roles_required('admin', 'school')
def del_slot(slot_id):
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('DELETE FROM tt_slots WHERE id=%s AND school_id=%s', (slot_id, sid))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


@timetable_bp.post('/slot/<int:slot_id>/lock')
@_roles_required('admin', 'school')
def lock_slot(slot_id):
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    lock = 1 if (request.get_json(silent=True) or {}).get('locked', True) else 0
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('UPDATE tt_slots SET locked=%s WHERE id=%s AND school_id=%s', (lock, slot_id, sid))
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True})


# ------------------------------------------------------- attendance linkage
def _class_students(cur, sid, klass):
    rows = _all(cur, "SELECT id, full_name, student_code, grade, room FROM students WHERE school_id=%s AND COALESCE(status,'active')='active'", (sid,))
    g_, s_ = _norm(klass['grade_level']), _norm(klass['section'])
    return sorted([r for r in rows if _norm(_grade_label(r['grade'])) == g_ and _norm(r['room']) == s_],
                  key=lambda r: r['full_name'])


def _current_academic_year_id(cur):
    row = _one(cur, 'SELECT id FROM system_academic_years WHERE is_current=1 ORDER BY id DESC LIMIT 1')
    return row['id'] if row else None


def _slot_for(cur, sid, class_id, period, att_date):
    day = datetime.date.fromisoformat(att_date).weekday()
    return _one(cur, '''SELECT sl.*, s.name AS subject_name, t.full_name AS teacher_name
                        FROM tt_slots sl JOIN subjects s ON s.id=sl.subject_id JOIN teachers t ON t.id=sl.teacher_id
                        WHERE sl.school_id=%s AND sl.class_id=%s AND sl.day=%s AND sl.period=%s''',
                (sid, class_id, day, period))


@timetable_bp.get('/my/today')
@_roles_required('teacher')
def my_today():
    """حصص المعلم اليوم مع حالة تسجيل الحضور لكل حصة."""
    _ensure_tables()
    sid, tid = int(g.current_user['school_id']), int(g.current_user['id'])
    today = datetime.date.today()
    date_s = request.args.get('date') or today.isoformat()
    try:
        day = datetime.date.fromisoformat(date_s).weekday()
    except ValueError:
        return _err('تاريخ غير صحيح')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        st = _load_settings(cur, sid)
        times = {p['n']: p for p in st['periods']}
        rows = _all(cur, _SLOT_SQL + ' AND sl.teacher_id=%s AND sl.day=%s ORDER BY sl.period', (sid, tid, day))
        for r in rows:
            p = times.get(r['period'], {})
            r['start'], r['end'] = p.get('start'), p.get('end')
            cnt = _all(cur, 'SELECT status, COUNT(*) AS n FROM tt_period_attendance WHERE class_id=%s AND period=%s AND att_date=%s GROUP BY status',
                       (r['class_id'], r['period'], date_s))
            r['attendance'] = {x['status']: x['n'] for x in cnt}
            r['taken'] = bool(cnt)
    finally:
        conn.close()
    return jsonify({'success': True, 'date': date_s, 'day': day, 'day_name': DAY_NAMES[day], 'slots': rows})


@timetable_bp.get('/period/roster')
@_roles_required('admin', 'school', 'teacher')
def period_roster():
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    try:
        cid, period = int(request.args['class_id']), int(request.args['period'])
    except (KeyError, ValueError):
        return _err('class_id و period مطلوبان')
    att_date = request.args.get('date') or datetime.date.today().isoformat()
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        klass = _one(cur, 'SELECT * FROM tt_classes WHERE id=%s AND school_id=%s', (cid, sid))
        if not klass:
            return _err('الشعبة غير موجودة', 404)
        slot = _slot_for(cur, sid, cid, period, att_date)
        if not slot:
            return _err('لا توجد حصة في الجدول لهذه الشعبة في هذا الوقت', 404)
        if g.current_user.get('role') == 'teacher' and slot['teacher_id'] != g.current_user['id']:
            return _err('هذه الحصة ليست لك', 403)
        students = _class_students(cur, sid, klass)
        existing = {r['student_id']: r['status'] for r in _all(
            cur, 'SELECT student_id, status FROM tt_period_attendance WHERE class_id=%s AND period=%s AND att_date=%s',
            (cid, period, att_date))}
        # إن لم تُسجَّل الحصة بعد، اعرض الحضور اليومي المسجّل كقيمة مبدئية
        for s in students:
            s['status'] = existing.get(s['id'])
    finally:
        conn.close()
    return jsonify({'success': True, 'class': klass, 'slot': slot, 'date': att_date, 'students': students,
                    'taken': bool(existing)})


@timetable_bp.post('/period/attendance')
@_roles_required('admin', 'school', 'teacher')
def save_period_attendance():
    """يسجّل حضور حصة محددة، ويحدّث الحضور اليومي للطلاب تلقائياً."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    d = request.get_json(silent=True) or {}
    try:
        cid, period = int(d['class_id']), int(d['period'])
        att_date = d.get('date') or datetime.date.today().isoformat()
        datetime.date.fromisoformat(att_date)
    except (KeyError, TypeError, ValueError):
        return _err('بيانات غير صحيحة')
    records = d.get('records') or []
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        klass = _one(cur, 'SELECT * FROM tt_classes WHERE id=%s AND school_id=%s', (cid, sid))
        slot = klass and _slot_for(cur, sid, cid, period, att_date)
        if not slot:
            return _err('لا توجد حصة في الجدول لهذه الشعبة في هذا الوقت', 404)
        if g.current_user.get('role') == 'teacher' and slot['teacher_id'] != g.current_user['id']:
            return _err('هذه الحصة ليست لك', 403)
        valid_ids = {s['id'] for s in _class_students(cur, sid, klass)}
        year_id = _current_academic_year_id(cur)
        saved = 0
        touched = set()
        for r in records:
            stid, status = int(r.get('student_id', 0)), r.get('status')
            if stid not in valid_ids or status not in STATUSES:
                continue
            cur.execute('''INSERT INTO tt_period_attendance (school_id,class_id,period,att_date,student_id,subject_id,teacher_id,status)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                           ON CONFLICT (class_id, period, att_date, student_id)
                           DO UPDATE SET status=EXCLUDED.status, subject_id=EXCLUDED.subject_id, teacher_id=EXCLUDED.teacher_id''',
                        (sid, cid, period, att_date, stid, slot['subject_id'], slot['teacher_id'], status))
            saved += 1
            touched.add(stid)
        # تجميع الحضور اليومي من حصص اليوم
        if year_id:
            for stid in touched:
                _rollup_daily(cur, stid, year_id, att_date)
        conn.commit()
    finally:
        conn.close()
    return jsonify({'success': True, 'saved': saved})


def _rollup_daily(cur, student_id, year_id, att_date):
    """الحضور اليومي: حاضر إن حضر أي حصة؛ غائب إن غاب عن كل الحصص المسجلة؛ متأخر إن تأخر في أول حصة مسجلة."""
    rows = _all(cur, 'SELECT period, status FROM tt_period_attendance WHERE student_id=%s AND att_date=%s ORDER BY period',
                (student_id, att_date))
    if not rows:
        return
    statuses = [r['status'] for r in rows]
    if all(s == 'absent' for s in statuses):
        daily = 'absent'
    elif all(s == 'excused' for s in statuses):
        daily = 'excused'
    elif rows[0]['status'] == 'late':
        daily = 'late'
    else:
        daily = 'present'
    note = 'من حضور الحصص'
    cur.execute('''INSERT INTO student_attendance (student_id, academic_year_id, attendance_date, status, notes)
                   VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (student_id, academic_year_id, attendance_date)
                   DO UPDATE SET status=EXCLUDED.status, notes=EXCLUDED.notes''',
                (student_id, year_id, att_date, daily, note))


@timetable_bp.get('/attendance/report')
@_roles_required('admin', 'school')
def attendance_report():
    """تقرير يوم لشعبة: صف لكل طالب وعمود لكل حصة."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    try:
        cid = int(request.args['class_id'])
    except (KeyError, ValueError):
        return _err('class_id مطلوب')
    att_date = request.args.get('date') or datetime.date.today().isoformat()
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        klass = _one(cur, 'SELECT * FROM tt_classes WHERE id=%s AND school_id=%s', (cid, sid))
        if not klass:
            return _err('الشعبة غير موجودة', 404)
        st = _load_settings(cur, sid)
        students = _class_students(cur, sid, klass)
        recs = _all(cur, 'SELECT student_id, period, status FROM tt_period_attendance WHERE class_id=%s AND att_date=%s', (cid, att_date))
        by = {}
        for r in recs:
            by.setdefault(r['student_id'], {})[r['period']] = r['status']
        slots = _all(cur, _SLOT_SQL + ' AND sl.class_id=%s AND sl.day=%s ORDER BY sl.period', (sid, cid, datetime.date.fromisoformat(att_date).weekday()))
        for s in students:
            s['periods'] = by.get(s['id'], {})
    finally:
        conn.close()
    return jsonify({'success': True, 'date': att_date, 'class': klass, 'periods': st['periods'], 'slots': slots, 'students': students})


# --------------------------------------------------------------- nfc sync
@timetable_bp.post('/sync-nfc')
@_roles_required('admin', 'school')
def sync_nfc():
    """ينسخ الجدول إلى nfc_schedule ليعرف قارئ البطاقات أي مادة تُدرَّس الآن."""
    _ensure_tables()
    sid, e = _need_school()
    if e:
        return e
    try:
        from nfc_attendance import q as nq
    except Exception as exc:  # noqa: BLE001
        return _err(f'وحدة حضور البطاقات غير مفعّلة: {exc}', 503)
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute('SELECT nfc_enabled FROM schools WHERE id=%s', (sid,))
        flag = cur.fetchone()
        if not flag or not flag.get('nfc_enabled'):
            return _err('ميزة بطاقات NFC غير مفعّلة لهذه المدرسة', 403)
        st = _load_settings(cur, sid)
        times = {p['n']: p for p in st['periods']}
        slots = _all(cur, _SLOT_SQL, (sid,))
        subj = {r['id']: r for r in _all(cur, 'SELECT id, name, grade_level FROM subjects WHERE school_id=%s', (sid,))}
    finally:
        conn.close()
    pairs = set()
    count = 0
    for sl in slots:
        sub = subj.get(sl['subject_id'])
        t = nq('SELECT id FROM nfc_teachers WHERE external_ref=:r LIMIT 1', r=f"eduflow:t:{sid}:{sl['teacher_id']}")
        s = sub and nq("SELECT id FROM nfc_subjects WHERE name=:n AND COALESCE(class_name,'')=:c "
                       "AND school_id=:sc LIMIT 1",
                       n=(sub['name'] or '').strip(), c=(sub['grade_level'] or '').strip(), sc=sid)
        if not t or not s:
            continue
        pairs.add((t[0]['id'], s[0]['id']))
        p = times[sl['period']]
        if not nq('SELECT 1 AS x FROM nfc_schedule WHERE teacher_id=:t AND subject_id=:s AND day=:d AND start_time=:a',
                  t=t[0]['id'], s=s[0]['id'], d=sl['day'], a=p['start']):
            nq('INSERT INTO nfc_schedule (teacher_id,subject_id,day,start_time,end_time) VALUES (:t,:s,:d,:a,:b)',
               t=t[0]['id'], s=s[0]['id'], d=sl['day'], a=p['start'], b=p['end'])
            count += 1
    return jsonify({'success': True, 'added': count,
                    'note': 'شغّل «مزامنة EduFlow» في وحدة البطاقات أولاً إن كان عدد المضاف أقل من المتوقع'})
