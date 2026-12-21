"""نقل الطلاب وسجلاتهم الأكاديمية بين المدارس + ملف إنجاز الطالب.

* الترقية داخل المدرسة: لا تُحذف أو تُنقل أي درجات؛ الدرجات مربوطة بالطالب والسنة، ويُحفظ في
  student_placements أين كان الطالب (مدرسة/صف/شعبة) في كل سنة.
* النقل بنفس السنة (kind=transfer): تطلب المدرسة المرسِلة، وتقبل المدرسة المستقبِلة وتحدد الصف والشعبة،
  فينتقل الطالب بكل سجله (الدرجات والحضور مربوطان بالطالب) وتبقى للمرسِلة نسخة مرجعية (snapshot).
* الانتقال للمرحلة التالية (kind=promotion): السادس الابتدائي → متوسطة، الثالث المتوسط → إعدادية/ثانوية.
  تصل المدرسة التالية السجل الأكاديمي للمراجعة، وعند قبولها يُسجَّل الطالب عندها بالسجل نفسه.
* مدرسة خارج النظام (kind=external): يخرج الطالب من قوائم المدرسة، ويُنزَّل سجله، وتُحذف بياناته
  بعد سنة من تنزيل السجل (purge_expired_transfers).
* السادس العلمي/الأدبي نهاية المدارس، والسادس الابتدائي والثالث المتوسط نهايتهما امتحان وزاري
  (خارج مسؤولية المدرسة): يحصل الطالب على «ملف إنجاز» بعد نجاحه في كل مواد مدرسته.
"""
from __future__ import annotations

import datetime
import json

from flask import Blueprint, g, jsonify, request

from database import get_mysql_pool
from core.routes.commercial import _roles_required

transfers_bp = Blueprint('transfers', __name__, url_prefix='/api')

PERIODS = ('month1', 'month2', 'midterm', 'month3', 'month4', 'final')
PASS_RATIO = 0.5
PURGE_DAYS = 365
LEVEL_NEXT = {'ابتدائي': ['متوسطة'], 'متوسطة': ['إعدادية', 'ثانوية'], 'إعدادية': [], 'ثانوية': []}
TERMINAL_LABELS = {
    'primary_end': 'السادس الابتدائي',
    'intermediate_end': 'الثالث المتوسط',
    'school_end': 'السادس الإعدادي (علمي/أدبي)',
}


# ------------------------------------------------------------------ helpers
def _now():
    return datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')


def _err(msg, code=400):
    return jsonify({'error': msg, 'error_ar': msg}), code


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


def _norm(text):
    return (text or '').replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ة', 'ه').replace('ى', 'ي')


def grade_name(grade):
    return (grade or '').split(' - ')[-1].strip()


def terminal_kind(grade):
    """primary_end | intermediate_end | school_end | None — آخر صف في مرحلة تنتهي بامتحان وزاري."""
    n = _norm(grade_name(grade))
    if 'سادس' in n and 'ابتدائي' in n:
        return 'primary_end'
    if 'ثالث' in n and 'متوسط' in n:
        return 'intermediate_end'
    if 'سادس' in n and ('علمي' in n or 'ادبي' in n):
        return 'school_end'
    return None


def max_score(grade):
    """الابتدائي من الأول إلى الرابع بسلّم 10، وغيره بسلّم 100 (كما في الواجهة)."""
    n = _norm(grade_name(grade))
    if 'ابتدائي' in n and 'خامس' not in n and 'سادس' not in n:
        return 10
    return 100


_MIXED = ('مختلطة', 'mixed')


def _gender_ok(a, b):
    return a == b or a in _MIXED or b in _MIXED


def _school_scope():
    """(school_id | None, role). للمدير: school_id اختياري من الطلب."""
    u = g.current_user
    if u.get('role') == 'school':
        return int(u['id'])
    raw = request.args.get('school_id') or (request.get_json(silent=True) or {}).get('school_id')
    return int(raw) if str(raw or '').isdigit() else None


def _current_year(cur):
    y = _one(cur, 'SELECT id, name FROM system_academic_years WHERE is_current = 1 ORDER BY start_year DESC LIMIT 1')
    if not y:
        y = _one(cur, 'SELECT id, name FROM system_academic_years ORDER BY start_year DESC LIMIT 1')
    return y


def record_placement(cur, student, result, year_id=None, note=None):
    """يحفظ في سجل المراحل أين كان الطالب (قبل الترقية/النقل). student = صف من جدول students."""
    school = _one(cur, 'SELECT name FROM schools WHERE id = %s', (student['school_id'],)) or {}
    if year_id is None:
        year = _current_year(cur)
        year_id = year['id'] if year else None
    cur.execute('''INSERT INTO student_placements (student_id, academic_year_id, school_id, school_name, grade, room, result, note)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)''',
                (student['id'], year_id, student['school_id'], school.get('name'), student.get('grade'),
                 student.get('room'), result, note))


# ------------------------------------------------------------------ academic record
def _subject_avg(row):
    vals = [row[k] for k in PERIODS if row.get(k)]
    return round(sum(vals) / len(vals), 2) if vals else None


def build_record(cur, student_id):
    st = _one(cur, '''SELECT id, school_id, full_name, student_code, grade, branch, room, enrollment_date, status
                      FROM students WHERE id = %s''', (student_id,))
    if not st:
        return None
    school = _one(cur, 'SELECT id, name, level FROM schools WHERE id = %s', (st['school_id'],)) or {}
    current = _current_year(cur)
    placements = _all(cur, '''SELECT academic_year_id, school_id, school_name, grade, room, result, note, created_at
                              FROM student_placements WHERE student_id = %s ORDER BY id''', (student_id,))

    grades = _all(cur, '''SELECT sg.academic_year_id, say.name AS year_name, say.start_year, sg.subject_name,
                                 sg.month1, sg.month2, sg.midterm, sg.month3, sg.month4, sg.final
                          FROM student_grades sg JOIN system_academic_years say ON say.id = sg.academic_year_id
                          WHERE sg.student_id = %s ORDER BY say.start_year, sg.subject_name''', (student_id,))
    attendance = _all(cur, '''SELECT academic_year_id, status, COUNT(*) AS n FROM student_attendance
                              WHERE student_id = %s GROUP BY academic_year_id, status''', (student_id,))
    names = {r['id']: r for r in _all(cur, 'SELECT id, name, start_year FROM system_academic_years')}

    years = {}
    for r in grades:
        y = years.setdefault(r['academic_year_id'], {'year_id': r['academic_year_id'], 'year': r['year_name'],
                                                    'start_year': r['start_year'], 'subjects': []})
        y['subjects'].append({'name': r['subject_name'], **{k: r[k] or 0 for k in PERIODS}, 'avg': _subject_avg(r)})
    for r in attendance:
        y = years.setdefault(r['academic_year_id'], {
            'year_id': r['academic_year_id'], 'year': (names.get(r['academic_year_id']) or {}).get('name'),
            'start_year': (names.get(r['academic_year_id']) or {}).get('start_year'), 'subjects': []})
        y.setdefault('attendance', {})[r['status']] = int(r['n'])

    out_years = []
    for y in sorted(years.values(), key=lambda v: v.get('start_year') or 0):
        place = None
        for p in placements:
            if p['academic_year_id'] == y['year_id']:
                place = p
        if place is None and current and y['year_id'] == current['id']:
            place = {'school_name': school.get('name'), 'grade': st['grade'], 'room': st['room'], 'result': None}
        grade_for_year = (place or {}).get('grade') or st['grade']
        scale = max_score(grade_for_year)
        avgs = [s['avg'] for s in y['subjects'] if s['avg'] is not None]
        y['school_name'] = (place or {}).get('school_name')
        y['grade'] = (place or {}).get('grade')
        y['room'] = (place or {}).get('room')
        y['result'] = (place or {}).get('result')
        y['max_score'] = scale
        y['percent'] = round(sum(avgs) / len(avgs) / scale * 100, 1) if avgs else None
        att = y.get('attendance') or {}
        total = sum(att.values())
        y['attendance'] = {**{k: att.get(k, 0) for k in ('present', 'absent', 'late', 'excused')},
                           'total': total,
                           'rate': round((att.get('present', 0) + att.get('late', 0)) / total * 100, 1) if total else None}
        out_years.append(y)

    return {
        'generated_at': _now(),
        'student': {'id': st['id'], 'full_name': st['full_name'], 'student_code': st['student_code'],
                    'grade': st['grade'], 'branch': st['branch'], 'room': st['room'], 'status': st['status'],
                    'enrollment_date': str(st['enrollment_date']) if st.get('enrollment_date') else None},
        'school': {'id': school.get('id'), 'name': school.get('name'), 'level': school.get('level')},
        'current_year': current['name'] if current else None,
        'placements': [{**p, 'created_at': str(p['created_at'])} for p in placements],
        'years': out_years,
    }


def build_achievement(cur, student_id):
    rec = build_record(cur, student_id)
    if not rec:
        return None
    st, school = rec['student'], rec['school']
    kind = terminal_kind(st['grade'])
    current = _current_year(cur)
    cur_year = next((y for y in rec['years'] if current and y['year_id'] == current['id']), None)
    scale = max_score(st['grade'])
    gname = grade_name(st['grade'])

    # المواد المطلوبة = مواد مدرسته لهذا الصف (أو العامة)؛ وإن لم تُعرَّف فالمواد التي لها درجات
    required = [r['name'] for r in _all(
        cur, '''SELECT DISTINCT name FROM subjects WHERE school_id = %s
                AND (grade_level = %s OR grade_level IS NULL OR grade_level = '' OR grade_level = 'عامة')
                ORDER BY name''', (school['id'], gname))]
    by_subject = {s['name']: s for s in (cur_year['subjects'] if cur_year else [])}
    if not required:
        required = sorted(by_subject)
    unmet = []
    for name in required:
        s = by_subject.get(name)
        if not s or s['avg'] is None:
            unmet.append({'subject': name, 'reason': 'لم تُسجَّل درجاته بعد'})
        elif s['avg'] < scale * PASS_RATIO:
            unmet.append({'subject': name, 'reason': 'لم يتحقق النجاح فيه'})
    eligible = bool(kind) and bool(required) and not unmet

    results = [(n, by_subject[n]['avg']) for n in required if n in by_subject and by_subject[n]['avg'] is not None]
    percents = [(n, round(a / scale * 100, 1)) for n, a in results]
    overall = round(sum(p for _, p in percents) / len(percents), 1) if percents else None
    best = sorted(percents, key=lambda x: -x[1])[:3]
    att = (cur_year or {}).get('attendance') or {}

    early, late = [], []
    for n in required:
        s = by_subject.get(n)
        if not s:
            continue
        e = [v for v in (s['month1'], s['month2']) if v]
        if e:
            early.append(sum(e) / len(e) / scale * 100)
        if s['final']:
            late.append(s['final'] / scale * 100)
    growth = round(sum(late) / len(late) - sum(early) / len(early), 1) if early and late else None

    badges = []
    if eligible:
        badges.append({'icon': '🏅', 'title': 'نجاح في جميع المواد', 'detail': f'اجتزتَ {len(required)} مادة في مدرستك'})
    if overall is not None and overall >= 90:
        badges.append({'icon': '🌟', 'title': 'متفوق', 'detail': f'معدلك العام {overall}%'})
    for n, p in best:
        if p >= 90:
            badges.append({'icon': '📘', 'title': f'تميّز في {n}', 'detail': f'{p}%'})
    if att.get('rate') is not None and att.get('total', 0) >= 10:
        if att['absent'] == 0:
            badges.append({'icon': '🎯', 'title': 'بلا غياب', 'detail': 'التزام كامل بالحضور هذه السنة'})
        elif att['rate'] >= 95:
            badges.append({'icon': '✅', 'title': 'حضور مثالي', 'detail': f'نسبة حضورك {att["rate"]}%'})
    if growth is not None and growth >= 5:
        badges.append({'icon': '📈', 'title': 'تطوّر ملحوظ', 'detail': f'ارتفع مستواك {growth} نقطة مئوية خلال السنة'})

    partial = kind in ('primary_end', 'intermediate_end')
    if kind == 'school_end':
        message = 'أتممتَ مشوارك في المدارس بنجاح، وأنت اليوم على أعتاب الجامعة. هذا الملف شاهد على جهدك؛ ادخل امتحاناتك الوزارية بثقة.'
        note = None
    elif partial:
        message = 'أنهيتَ مواد مدرستك بنجاح. ادخل امتحانك الوزاري بثقة، فقد أثبتَّ أنك قادر.'
        note = 'الامتحان الوزاري خارج مسؤولية المدرسة، ونتيجته هي النتيجة النهائية للمرحلة.'
    else:
        message, note = None, None

    return {
        'eligible': eligible, 'terminal_kind': kind, 'terminal_label': TERMINAL_LABELS.get(kind),
        'partial': partial, 'unmet': unmet, 'required_subjects': len(required),
        'stats': {'overall_percent': overall, 'best_subjects': [{'name': n, 'percent': p} for n, p in best],
                  'subjects_90': sum(1 for _, p in percents if p >= 90), 'attendance_rate': att.get('rate'),
                  'growth': growth, 'years': len(rec['years'])},
        'badges': badges, 'message': message, 'note': note, 'record': rec,
    }


def _can_view_student(cur, student_id):
    """يُرجع صف الطالب إن كان للمستخدم الحالي حق الاطلاع عليه."""
    st = _one(cur, 'SELECT id, school_id, grade, status FROM students WHERE id = %s', (student_id,))
    if not st:
        return None
    u = g.current_user
    role = u.get('role')
    if role == 'admin' or (role == 'school' and int(u['id']) == int(st['school_id'])) \
            or (role == 'student' and int(u['id']) == int(st['id'])):
        return st
    return None


@transfers_bp.get('/student/<int:student_id>/record')
@_roles_required('admin', 'school', 'student')
def student_record(student_id):
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        if not _can_view_student(cur, student_id):
            return _err('غير مصرح أو الطالب غير موجود', 404)
        return jsonify({'success': True, 'record': build_record(cur, student_id)})
    finally:
        conn.close()


@transfers_bp.get('/student/<int:student_id>/achievement')
@_roles_required('admin', 'school', 'student')
def student_achievement(student_id):
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        if not _can_view_student(cur, student_id):
            return _err('غير مصرح أو الطالب غير موجود', 404)
        return jsonify({'success': True, **build_achievement(cur, student_id)})
    finally:
        conn.close()


@transfers_bp.post('/student/<int:student_id>/complete-stage')
@_roles_required('admin', 'school')
def complete_stage(student_id):
    """إنهاء مسؤولية المدرسة عن طالب في آخر صف (الامتحان الوزاري هو النتيجة النهائية)."""
    d = request.get_json(silent=True) or {}
    result = d.get('result')
    if result not in ('passed', 'failed'):
        return _err('نتيجة الامتحان الوزاري مطلوبة: passed أو failed')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        st = _can_view_student(cur, student_id)
        if not st or g.current_user.get('role') == 'student':
            return _err('الطالب غير موجود', 404)
        full = _one(cur, 'SELECT * FROM students WHERE id = %s', (student_id,))
        if not terminal_kind(full['grade']):
            return _err('هذا ليس آخر صف في مرحلة تنتهي بامتحان وزاري')
        if full.get('status') not in (None, 'active'):
            return _err('تم إنهاء مرحلة الطالب سابقاً')
        note = (d.get('note') or '').strip() or None
        if result == 'passed':
            record_placement(cur, full, 'completed_stage', note=note or 'ناجح في الامتحان الوزاري')
            cur.execute("UPDATE students SET status = 'completed', updated_at = CURRENT_TIMESTAMP WHERE id = %s", (student_id,))
        else:
            record_placement(cur, full, 'failed_ministerial', note=note or 'لم ينجح في الامتحان الوزاري')
        conn.commit()
        return jsonify({'success': True, 'status': 'completed' if result == 'passed' else 'active'})
    finally:
        conn.close()


# ------------------------------------------------------------------ transfers
def _public(t):
    keep = ('id', 'kind', 'status', 'student_id', 'student_name', 'student_code', 'from_school_id', 'from_school_name',
            'from_grade', 'to_school_id', 'to_school_name', 'new_grade', 'new_room', 'note', 'reject_reason',
            'requested_by', 'created_at', 'resolved_at', 'exported_at', 'purge_after', 'purged_at')
    return {k: (str(t[k]) if t.get(k) is not None and k.endswith(('_at', '_after')) else t.get(k)) for k in keep}


@transfers_bp.get('/transfers/targets')
@_roles_required('admin', 'school')
def transfer_targets():
    """المدارس المسموح الإرسال إليها حسب نوع الطلب: نفس المرحلة للنقل، والمرحلة التالية للانتقال."""
    kind = request.args.get('kind')
    student_id = request.args.get('student_id', type=int)
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        st = _can_view_student(cur, student_id) if student_id else None
        if not st:
            return _err('الطالب غير موجود', 404)
        src = _one(cur, 'SELECT id, level, gender_type FROM schools WHERE id = %s', (st['school_id'],))
        if kind == 'transfer':
            levels = [src['level']]
        elif kind == 'promotion':
            levels = LEVEL_NEXT.get(src['level'], [])
        else:
            return _err('النوع غير صحيح')
        rows = _all(cur, 'SELECT id, name, level, gender_type, study_type FROM schools WHERE COALESCE(is_suspended, 0) = 0 AND id <> %s',
                    (src['id'],))
        return jsonify({'schools': [r for r in rows if r['level'] in levels and _gender_ok(src['gender_type'], r['gender_type'])]})
    finally:
        conn.close()


def _nfc_archive(school_id, student_id):
    try:
        from nfc_attendance import archive_eduflow_student
        archive_eduflow_student(school_id, student_id)
    except Exception:  # noqa: BLE001 - وحدة البطاقات اختيارية
        pass


@transfers_bp.post('/transfers')
@_roles_required('admin', 'school')
def create_transfer():
    d = request.get_json(silent=True) or {}
    kind = d.get('kind')
    if kind not in ('transfer', 'promotion', 'external'):
        return _err('نوع الطلب غير صحيح')
    student_id = d.get('student_id')
    if not str(student_id or '').isdigit():
        return _err('الطالب مطلوب')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        if not _can_view_student(cur, int(student_id)):
            return _err('الطالب غير موجود', 404)
        st = _one(cur, 'SELECT * FROM students WHERE id = %s', (int(student_id),))
        src = _one(cur, 'SELECT id, name, level, gender_type FROM schools WHERE id = %s', (st['school_id'],))
        status = st.get('status') or 'active'
        if status == 'transferred_out' or (status == 'completed' and kind == 'transfer'):
            return _err('لا يمكن نقل هذا الطالب في حالته الحالية')
        if _one(cur, "SELECT id FROM student_transfers WHERE student_id = %s AND status = 'pending'", (st['id'],)):
            return _err('يوجد طلب نقل معلّق لهذا الطالب', 409)

        to_id, to_name = None, None
        if kind == 'external':
            to_name = (d.get('external_school_name') or '').strip()
            if not to_name:
                return _err('اسم المدرسة خارج النظام مطلوب')
        else:
            if not str(d.get('to_school_id') or '').isdigit():
                return _err('المدرسة المستقبِلة مطلوبة')
            dst = _one(cur, 'SELECT id, name, level, gender_type, is_suspended FROM schools WHERE id = %s', (int(d['to_school_id']),))
            if not dst or dst.get('is_suspended') or dst['id'] == src['id']:
                return _err('المدرسة المستقبِلة غير صالحة')
            if not _gender_ok(src['gender_type'], dst['gender_type']):
                return _err('نوع المدرسة (بنين/بنات) لا يسمح بهذا النقل')
            if kind == 'transfer' and dst['level'] != src['level']:
                return _err('النقل بنفس السنة يكون بين مدارس المرحلة نفسها')
            if kind == 'promotion':
                if not terminal_kind(st['grade']) or terminal_kind(st['grade']) == 'school_end':
                    return _err('الانتقال للمرحلة التالية للطلاب في السادس الابتدائي أو الثالث المتوسط فقط')
                if dst['level'] not in LEVEL_NEXT.get(src['level'], []):
                    return _err('يجب أن تكون المدرسة المستقبِلة من المرحلة التالية')
            to_id, to_name = dst['id'], dst['name']

        year = _current_year(cur)
        snapshot = json.dumps(build_record(cur, st['id']), ensure_ascii=False, default=str)
        who = g.current_user.get('name') or g.current_user.get('username') or g.current_user.get('role')
        cur.execute('''INSERT INTO student_transfers (kind, status, student_id, student_name, student_code, from_school_id,
                       from_school_name, from_grade, to_school_id, to_school_name, academic_year_id, snapshot, note,
                       requested_by, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (kind, 'completed_external' if kind == 'external' else 'pending', st['id'], st['full_name'],
                     st['student_code'], src['id'], src['name'], st['grade'], to_id, to_name,
                     year['id'] if year else None, snapshot, (d.get('note') or '').strip() or None, who, _now()))
        transfer_id = cur.lastrowid
        if kind == 'external':
            record_placement(cur, st, 'transferred_external', note=f'إلى {to_name}')
            cur.execute("UPDATE students SET status = 'transferred_out', updated_at = CURRENT_TIMESTAMP WHERE id = %s", (st['id'],))
        conn.commit()
    finally:
        conn.close()
    if kind == 'external':
        _nfc_archive(src['id'], st['id'])
    return jsonify({'success': True, 'id': transfer_id}), 201


@transfers_bp.get('/transfers')
@_roles_required('admin', 'school')
def list_transfers():
    box = request.args.get('box', 'outgoing')
    sid = _school_scope()
    col = 'to_school_id' if box == 'incoming' else 'from_school_id'
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        sql, params = 'SELECT * FROM student_transfers WHERE 1=1', []
        if sid is not None:
            sql += f' AND {col} = %s'
            params.append(sid)
        elif box == 'incoming':
            sql += ' AND to_school_id IS NOT NULL'
        rows = _all(cur, sql + ' ORDER BY id DESC LIMIT 300', tuple(params))
        return jsonify({'transfers': [_public(r) for r in rows]})
    finally:
        conn.close()


def _load_for(cur, transfer_id):
    """(transfer, side) — side = sender | receiver | admin | None."""
    t = _one(cur, 'SELECT * FROM student_transfers WHERE id = %s', (transfer_id,))
    if not t:
        return None, None
    u = g.current_user
    if u.get('role') == 'admin':
        return t, 'admin'
    sid = int(u['id'])
    if sid == int(t['from_school_id']):
        return t, 'sender'
    if t.get('to_school_id') is not None and sid == int(t['to_school_id']):
        return t, 'receiver'
    return None, None


@transfers_bp.get('/transfers/<int:transfer_id>')
@_roles_required('admin', 'school')
def get_transfer(transfer_id):
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        t, side = _load_for(cur, transfer_id)
        if not t:
            return _err('الطلب غير موجود', 404)
        out = _public(t)
        out['snapshot'] = json.loads(t['snapshot']) if t.get('snapshot') else None
        out['side'] = side
        return jsonify({'success': True, 'transfer': out})
    finally:
        conn.close()


@transfers_bp.post('/transfers/<int:transfer_id>/accept')
@_roles_required('admin', 'school')
def accept_transfer(transfer_id):
    d = request.get_json(silent=True) or {}
    gname = (d.get('grade_name') or '').strip()
    room = (d.get('room') or '').strip()
    if not gname or not room:
        return _err('الصف والشعبة مطلوبان لتسجيل الطالب')
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        t, side = _load_for(cur, transfer_id)
        if not t or side not in ('receiver', 'admin'):
            return _err('الطلب غير موجود', 404)
        if t['status'] != 'pending' or t.get('to_school_id') is None:
            return _err('الطلب لم يعد معلّقاً', 409)
        st = _one(cur, 'SELECT * FROM students WHERE id = %s', (t['student_id'],))
        if not st or int(st['school_id']) != int(t['from_school_id']) or (st.get('status') or 'active') == 'transferred_out':
            return _err('الطالب لم يعد في المدرسة المرسِلة', 409)
        dst = _one(cur, 'SELECT id, name, level FROM schools WHERE id = %s', (t['to_school_id'],))
        grade = f"{dst['level']} - {gname}"
        if _one(cur, '''SELECT id FROM students WHERE school_id = %s AND full_name = %s AND grade = %s AND room = %s AND id <> %s''',
                (dst['id'], st['full_name'], grade, room, st['id'])):
            return _err('يوجد طالب بالاسم نفسه في هذا الصف والشعبة، غيّر الشعبة', 409)
        record_placement(cur, st, 'transferred' if t['kind'] == 'transfer' else 'promoted_next_stage',
                         year_id=t.get('academic_year_id'), note=f"إلى {dst['name']}")
        cur.execute('''UPDATE students SET school_id = %s, grade = %s, room = %s, status = 'active',
                       updated_at = CURRENT_TIMESTAMP WHERE id = %s''', (dst['id'], grade, room, st['id']))
        cur.execute('''UPDATE student_transfers SET status = 'accepted', new_grade = %s, new_room = %s, resolved_at = %s
                       WHERE id = %s''', (grade, room, _now(), transfer_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    _nfc_archive(t['from_school_id'], t['student_id'])
    return jsonify({'success': True, 'new_grade': grade, 'new_room': room})


@transfers_bp.post('/transfers/<int:transfer_id>/reject')
@_roles_required('admin', 'school')
def reject_transfer(transfer_id):
    return _close_pending(transfer_id, 'rejected', ('receiver', 'admin'))


@transfers_bp.post('/transfers/<int:transfer_id>/cancel')
@_roles_required('admin', 'school')
def cancel_transfer(transfer_id):
    return _close_pending(transfer_id, 'cancelled', ('sender', 'admin'))


def _close_pending(transfer_id, new_status, sides):
    d = request.get_json(silent=True) or {}
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        t, side = _load_for(cur, transfer_id)
        if not t or side not in sides:
            return _err('الطلب غير موجود', 404)
        if t['status'] != 'pending':
            return _err('الطلب لم يعد معلّقاً', 409)
        cur.execute('UPDATE student_transfers SET status = %s, reject_reason = %s, resolved_at = %s WHERE id = %s',
                    (new_status, (d.get('reason') or '').strip() or None, _now(), transfer_id))
        conn.commit()
        return jsonify({'success': True, 'status': new_status})
    finally:
        conn.close()


@transfers_bp.get('/transfers/<int:transfer_id>/record')
@_roles_required('admin', 'school')
def transfer_record(transfer_id):
    """السجل الأكاديمي للطباعة/PDF. عند التنزيل لمدرسة خارج النظام يبدأ عدّ سنة قبل حذف البيانات."""
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        t, side = _load_for(cur, transfer_id)
        if not t or not t.get('snapshot'):
            return _err('السجل غير متاح', 404)
        if t['kind'] == 'external' and side in ('sender', 'admin') and not t.get('exported_at'):
            now = datetime.datetime.utcnow()
            cur.execute('UPDATE student_transfers SET exported_at = %s, purge_after = %s WHERE id = %s',
                        (now.strftime('%Y-%m-%d %H:%M:%S'),
                         (now + datetime.timedelta(days=PURGE_DAYS)).strftime('%Y-%m-%d %H:%M:%S'), transfer_id))
            conn.commit()
            t = _one(cur, 'SELECT * FROM student_transfers WHERE id = %s', (transfer_id,))
        return jsonify({'success': True, 'transfer': _public(t), 'record': json.loads(t['snapshot'])})
    finally:
        conn.close()


@transfers_bp.post('/transfers/<int:transfer_id>/restore')
@_roles_required('admin', 'school')
def restore_external(transfer_id):
    """إرجاع طالب نُقل خارج النظام (قبل حذف بياناته)."""
    conn = _conn()
    try:
        cur = conn.cursor(dictionary=True)
        t, side = _load_for(cur, transfer_id)
        if not t or side not in ('sender', 'admin'):
            return _err('الطلب غير موجود', 404)
        if t['kind'] != 'external' or t['status'] != 'completed_external' or t.get('purged_at'):
            return _err('لا يمكن إرجاع هذا الطالب', 409)
        cur.execute("UPDATE students SET status = 'active', updated_at = CURRENT_TIMESTAMP WHERE id = %s", (t['student_id'],))
        cur.execute("UPDATE student_transfers SET status = 'cancelled', resolved_at = %s, purge_after = NULL WHERE id = %s",
                    (_now(), transfer_id))
        conn.commit()
        return jsonify({'success': True})
    finally:
        conn.close()


# ------------------------------------------------------------------ purge
_STUDENT_TABLES = ('student_grades', 'student_attendance', 'student_enrollments', 'academic_history', 'current_grades',
                   'parent_students', 'student_fees', 'tt_period_attendance', 'student_placements')


def purge_expired_transfers(now=None):
    """يحذف بيانات الطلاب المنقولين خارج النظام بعد سنة من تنزيل سجلهم. يُرجع عدد من حُذفوا.
    لا يُحذف طالب لم يُنزَّل سجله أبداً (exported_at فارغ) حمايةً من ضياع سجله."""
    now = now or datetime.datetime.utcnow()
    stamp = now.strftime('%Y-%m-%d %H:%M:%S')
    conn = _conn()
    purged = 0
    try:
        cur = conn.cursor(dictionary=True)
        due = _all(cur, '''SELECT id, student_id, from_school_id FROM student_transfers
                           WHERE kind = 'external' AND status = 'completed_external' AND purged_at IS NULL
                           AND exported_at IS NOT NULL AND purge_after IS NOT NULL AND purge_after <= %s''', (stamp,))
        for t in due:
            st = _one(cur, 'SELECT id, status FROM students WHERE id = %s', (t['student_id'],))
            if st and st.get('status') == 'transferred_out':
                for table in _STUDENT_TABLES:
                    try:
                        cur.execute(f'DELETE FROM {table} WHERE student_id = %s', (t['student_id'],))
                    except Exception:  # noqa: BLE001 - جدول غير موجود في هذه النسخة
                        pass
                cur.execute('DELETE FROM students WHERE id = %s', (t['student_id'],))
            cur.execute('''UPDATE student_transfers SET status = 'purged', purged_at = %s, snapshot = NULL,
                           student_name = '(محذوف)', student_id = NULL WHERE id = %s''', (stamp, t['id']))
            purged += 1
        conn.commit()
    finally:
        conn.close()
    for t in due:
        try:
            from nfc_attendance import purge_eduflow_student
            purge_eduflow_student(t['from_school_id'], t['student_id'])
        except Exception:  # noqa: BLE001
            pass
    return purged


@transfers_bp.post('/transfers/purge')
@_roles_required('admin')
def purge_now():
    return jsonify({'success': True, 'purged': purge_expired_transfers()})
