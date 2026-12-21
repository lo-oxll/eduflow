#!/usr/bin/env python3
"""تعبئة بيانات تجريبية: إعدادية + ابتدائية + متوسطة (طلاب، معلمون، مواد، درجات، حضور، جداول).

التشغيل (من جذر المشروع، يستخدم نفس قاعدة البيانات التي يستخدمها server.py):
    python seed_demo.py --dry-run                # يعرض الأعداد دون كتابة
    python seed_demo.py                          # يكتب في القاعدة (DATABASE_URL أو school.db)
    python seed_demo.py --days 60 --seed 7 --out demo_timetables.xlsx

يرفض التشغيل إذا وُجدت مدرسة بنفس الاسم، فلا يكرر البيانات.
"""
import argparse
import datetime
import json
import os
import random
import secrets
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
for p in (BASE_DIR, os.path.join(BASE_DIR, 'core')):
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from database import get_mysql_pool, get_unique_school_code, generate_teacher_code  # noqa: E402
from timetable_engine import DAYS, build_timetable, validate_timetable, write_workbook_sheets  # noqa: E402

# ------------------------------------------------------------------ أسماء
MALE = ["محمد", "أحمد", "علي", "حسين", "حسن", "مصطفى", "عمر", "يوسف", "إبراهيم", "عبدالله",
        "كرار", "حيدر", "مرتضى", "زيد", "ياسر", "سجاد", "أمير", "باقر", "جعفر", "قاسم",
        "عباس", "مهدي", "رضا", "صالح", "خالد", "سعد", "طارق", "ماجد", "نبيل", "فارس",
        "ليث", "أنس", "بلال", "حمزة", "إياد", "ثامر", "جاسم", "رعد", "سلمان", "عدنان",
        "كاظم", "منتظر", "هادي", "وسام", "ياسين", "زين العابدين", "عبد الرحمن", "عبد الله",
        "علاء", "غيث", "فاضل", "مازن", "نور الدين", "هاشم", "وليد", "ضرغام", "أيمن", "ميثم"]
FEMALE = ["فاطمة", "زينب", "مريم", "نور", "سارة", "آية", "هدى", "رقية", "زهراء", "ريم",
          "ليلى", "شهد", "بتول", "هبة", "نبأ", "رغد", "أسيل", "تبارك", "حوراء", "دعاء",
          "سجى", "عائشة", "غدير", "لينا", "ملك", "نرجس", "هديل", "يقين", "أمل", "إسراء",
          "بشرى", "جنى", "ديما", "رنا", "سمر", "شيماء", "علياء", "منار", "نادية", "وفاء"]
FATHER_GRAND = MALE + ["عبد الزهراء", "عبد الحسين", "عبد الرزاق", "عبد الكريم", "عبد الأمير", "محسن",
                       "ناصر", "رحيم", "كريم", "جبار", "حميد", "شاكر", "فالح", "صباح", "ستار"]

# ------------------------------------------------------------------ المنهج (الحصص الأسبوعية لكل مادة)
# القواعد: العربي/الرياضيات/الإنكليزي/العلوم = 4، الفنية والرياضية = 1، الباقي بين 1 و4،
# ومجموع الحصص الأسبوعية للصف بين 25 و30 (5 إلى 6 حصص باليوم).
PRIMARY_12 = {"التربية الإسلامية": 3, "القرآن الكريم": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4,
              "الرياضيات": 4, "العلوم": 4, "الاجتماعيات": 2, "التربية الفنية": 1, "التربية الرياضية": 1}          # 25
PRIMARY_34 = {"التربية الإسلامية": 3, "القرآن الكريم": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4,
              "الرياضيات": 4, "العلوم": 4, "الاجتماعيات": 3, "التربية الفنية": 1, "التربية الرياضية": 1}          # 26
PRIMARY_56 = {"التربية الإسلامية": 3, "القرآن الكريم": 1, "اللغة العربية": 4, "اللغة الإنكليزية": 4,
              "الرياضيات": 4, "العلوم": 4, "الاجتماعيات": 3, "الحاسوب": 2, "التربية الفنية": 1,
              "التربية الرياضية": 1}                                                                          # 27
MID_12 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "العلوم": 4,
          "التاريخ": 2, "الجغرافية": 2, "التربية الوطنية": 1, "الحاسوب": 2, "التربية الفنية": 1,
          "التربية الرياضية": 1}                                                                              # 27
MID_3 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "الفيزياء": 3,
         "الكيمياء": 3, "الأحياء": 2, "التاريخ": 2, "الجغرافية": 1, "التربية الوطنية": 1, "الحاسوب": 1,
         "التربية الرياضية": 1}                                                                              # 28
SCI_4 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "الفيزياء": 4,
         "الكيمياء": 3, "الأحياء": 3, "الحاسوب": 1, "التربية الرياضية": 1}                                  # 26
LIT_4 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "التاريخ": 3,
         "الجغرافية": 3, "الاقتصاد": 3, "الحاسوب": 1, "التربية الرياضية": 1}                                 # 25
SCI = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "الفيزياء": 4,
       "الكيمياء": 3, "الأحياء": 3, "الحاسوب": 1, "التربية الرياضية": 1}                                     # 26
LIT_5 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "الرياضيات": 4, "التاريخ": 3,
         "الجغرافية": 3, "الاقتصاد": 3, "الحاسوب": 1, "التربية الرياضية": 1}                                  # 25
LIT_6 = {"التربية الإسلامية": 2, "اللغة العربية": 4, "اللغة الإنكليزية": 4, "التاريخ": 3, "الجغرافية": 3,
         "الاقتصاد": 3, "علم النفس": 3, "الفلسفة": 3}                                                         # 25

# معلم الابتدائية الواحد يمكن أن يدرّس أكثر من مادة (مجموعات المواد التي يجمعها معلم واحد)
PRIMARY_TEACHER_CLUSTERS = [
    ["التربية الإسلامية", "القرآن الكريم"],
    ["اللغة العربية"],
    ["اللغة الإنكليزية"],
    ["الرياضيات"],
    ["العلوم", "الاجتماعيات"],
    ["التربية الفنية", "التربية الرياضية", "الحاسوب"],
]

# (اسم الصف، الفرع، الشعب)
SCHOOLS = [
    {"name": "إعدادية النور النموذجية (تجريبية)", "level": "إعدادية", "gender": "بنين", "names": "M",
     "grades": [("الرابع العلمي", "علمي", "أب", SCI_4), ("الرابع الأدبي", "أدبي", "أب", LIT_4),
                ("الخامس العلمي", "علمي", "أب", SCI), ("الخامس الأدبي", "أدبي", "أب", LIT_5),
                ("السادس العلمي", "علمي", "أب", SCI), ("السادس الأدبي", "أدبي", "أب", LIT_6)]},
    {"name": "ابتدائية الفجر النموذجية (تجريبية)", "level": "ابتدائي", "gender": "مختلطة", "names": "MF",
     "grades": [("الأول الابتدائي", None, "أب", PRIMARY_12), ("الثاني الابتدائي", None, "أب", PRIMARY_12),
                ("الثالث الابتدائي", None, "أب", PRIMARY_34), ("الرابع الابتدائي", None, "أب", PRIMARY_34),
                ("الخامس الابتدائي", None, "أب", PRIMARY_56), ("السادس الابتدائي", None, "أب", PRIMARY_56)]},
    {"name": "متوسطة الرواد النموذجية (تجريبية)", "level": "متوسطة", "gender": "بنات", "names": "F",
     "grades": [("الأول المتوسط", None, "أبج", MID_12), ("الثاني المتوسط", None, "أب", MID_12),
                ("الثالث المتوسط", None, "أب", MID_3)]},
]
STUDENTS_PER_SECTION = 40
BLOOD = ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-']
BLOOD_W = [38, 4, 30, 5, 12, 2, 8, 1]
MAX_TEACHER_LOAD = 16  # حصة/أسبوع (والمحرك يمنع أكثر من 4 حصص للمعلم باليوم)


def sort_key(name):
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        name = name.replace(a, b)
    return name


def phone(rng):
    return rng.choice(["077", "078", "075", "079"]) + "".join(rng.choice("0123456789") for _ in range(8))


def make_names(rng, count, kind, used):
    out = []
    while len(out) < count:
        k = kind if kind in ("M", "F") else rng.choice("MF")
        first = rng.choice(MALE if k == "M" else FEMALE)
        n = f"{first} {rng.choice(FATHER_GRAND)} {rng.choice(FATHER_GRAND)}"
        if n not in used:
            used.add(n)
            out.append(n)
    return out


def bulk(cur, table, cols, rows, chunk=400):
    ph = "(" + ",".join(["%s"] * len(cols)) + ")"
    for i in range(0, len(rows), chunk):
        part = rows[i:i + chunk]
        flat = [v for r in part for v in r]
        cur.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES " + ",".join([ph] * len(part)), flat)


def school_days(today, ay_start_year, ay_end_year, n):
    start = datetime.date(ay_start_year, 9, 20)
    end = min(today - datetime.timedelta(days=1), datetime.date(ay_end_year, 5, 31))
    days, d = [], end
    while d >= start and len(days) < n:
        if d.weekday() not in (4, 5):  # الجمعة والسبت عطلة
            days.append(d)
        d -= datetime.timedelta(days=1)
    return sorted(days)


def group_teachers(sc):
    """يرجع [(مواد المعلم، [الصفوف])] بحمل أقصاه MAX_TEACHER_LOAD حصة/أسبوع."""
    clusters = PRIMARY_TEACHER_CLUSTERS if sc["level"] == "ابتدائي" else None
    by_cluster = {}   # tuple(مواد) -> [(صف, حمل)]
    for gname, _b, secs, subs in sc["grades"]:
        if clusters:
            cl = [tuple(x for x in c if x in subs) for c in clusters]
            cl = [c for c in cl if c]
        else:
            cl = [(x,) for x in subs]
        for c in cl:
            by_cluster.setdefault(c, []).append((gname, sum(subs[x] for x in c) * len(secs)))
    groups = []  # (مواد المعلم, [الصفوف])
    for c, items in by_cluster.items():
        bins = []
        for gname, load in sorted(items, key=lambda x: -x[1]):
            for b in bins:
                if b["load"] + load <= MAX_TEACHER_LOAD:
                    b["grades"].append(gname)
                    b["load"] += load
                    break
            else:
                bins.append({"grades": [gname], "load": load})
        groups += [(c, b["grades"]) for b in bins]
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--days", type=int, default=60, help="عدد أيام الدوام لسجل الحضور")
    ap.add_argument("--academic-year", default=None, help="اسم السنة مثل 2026/2027 (الافتراضي: الحالية)")
    ap.add_argument("--out", default="demo_timetables.xlsx")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    today = datetime.date.today()

    pool = get_mysql_pool()
    if not pool:
        sys.exit("تعذر الاتصال بقاعدة البيانات")
    conn = pool.get_connection()
    cur = conn.cursor(dictionary=True)

    if a.academic_year:
        cur.execute("SELECT id,name,start_year,end_year FROM system_academic_years WHERE name=%s", (a.academic_year,))
    else:
        cur.execute("SELECT id,name,start_year,end_year FROM system_academic_years WHERE is_current=1 ORDER BY start_year DESC LIMIT 1")
    ay = cur.fetchone()
    if not ay:
        sys.exit("لا توجد سنة دراسية حالية في system_academic_years")
    ay_id, ay_start, ay_end = ay["id"], ay["start_year"], ay["end_year"]
    dates = school_days(today, ay_start, ay_end, a.days)
    enroll = datetime.date(ay_start, 9, 20).isoformat()

    for s in SCHOOLS:
        cur.execute("SELECT id FROM schools WHERE name=%s", (s["name"],))
        if cur.fetchone():
            sys.exit(f"المدرسة موجودة مسبقاً: {s['name']} — لن أكرر الإدخال.")

    if a.dry_run:
        n = sum(len(sec) * STUDENTS_PER_SECTION for s in SCHOOLS for _, _, sec, _ in s["grades"])
        print(f"السنة: {ay['name']} | طلاب: {n} | أيام حضور: {len(dates)} | سجلات حضور: {n * len(dates)}")
        conn.close()
        return

    codes = []
    while len(codes) < len(SCHOOLS):  # قبل أي كتابة: الدالة تفتح اتصالاً آخر
        c = get_unique_school_code()
        if c not in codes:
            codes.append(c)

    import openpyxl
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    report = []
    try:
        for sc, code in zip(SCHOOLS, codes):
            cur.execute("INSERT INTO schools (name, code, study_type, level, gender_type) VALUES (%s,%s,%s,%s,%s)",
                        (sc["name"], code, "صباحي", sc["level"], sc["gender"]))
            cur.execute("SELECT id FROM schools WHERE code=%s", (code,))
            school_id = cur.fetchone()["id"]

            # --- الصفوف والشعب
            gl_ids = {}
            for order, (gname, _br, secs, _subs) in enumerate(sc["grades"]):
                cur.execute("INSERT INTO grade_levels (school_id, name, display_order) VALUES (%s,%s,%s)", (school_id, gname, order))
                cur.execute("SELECT id FROM grade_levels WHERE school_id=%s AND name=%s", (school_id, gname))
                gl_ids[gname] = cur.fetchone()["id"]
                bulk(cur, "class_sections", ["school_id", "grade_level_id", "name"], [(school_id, gl_ids[gname], x) for x in secs])

            # --- المواد (صف لكل مادة × صف دراسي)
            subj_rows = [(school_id, sub, gname) for gname, _b, _s, subs in sc["grades"] for sub in subs]
            bulk(cur, "subjects", ["school_id", "name", "grade_level"], subj_rows)
            cur.execute("SELECT id,name,grade_level FROM subjects WHERE school_id=%s", (school_id,))
            subj_id = {(r["grade_level"], r["name"]): r["id"] for r in cur.fetchall()}

            # --- المعلمون: تجميع (مادة، صف) على معلمين بحمل أقصاه MAX_TEACHER_LOAD حصة
            groups = group_teachers(sc)
            used = set()
            tnames = make_names(rng, len(groups), "F" if sc["names"] == "F" else ("M" if sc["names"] == "M" else "MF"), used)
            teacher_of, teacher_rows, tcodes = {}, [], []
            for (csubs, grades), tname in zip(groups, tnames):
                tc = generate_teacher_code()
                while tc in tcodes:
                    tc = generate_teacher_code() + secrets.token_hex(1).upper()
                tcodes.append(tc)
                teacher_rows.append((school_id, tname, tc, phone(rng), None, None, "، ".join(grades), "، ".join(csubs), ""))
                for g in grades:
                    for sub in csubs:
                        teacher_of[(g, sub)] = tname
            bulk(cur, "teachers", ["school_id", "full_name", "teacher_code", "phone", "email", "password_hash",
                                   "grade_level", "specialization", "free_text_subjects"], teacher_rows)
            cur.execute("SELECT id,full_name FROM teachers WHERE school_id=%s", (school_id,))
            tid = {r["full_name"]: r["id"] for r in cur.fetchall()}
            ts_rows, tca_rows = set(), set()
            for (g, sub), tname in teacher_of.items():
                ts_rows.add((tid[tname], subj_id[(g, sub)]))
                tca_rows.add((tid[tname], g, subj_id[(g, sub)], ay_id))
            bulk(cur, "teacher_subjects", ["teacher_id", "subject_id"], sorted(ts_rows))
            bulk(cur, "teacher_class_assignments", ["teacher_id", "class_name", "subject_id", "academic_year_id"], sorted(tca_rows))

            # --- الطلاب: ترتيب أبجدي للصف كله ثم توزيع 40 لكل شعبة
            student_rows, meta = [], {}
            sused = set()
            for gname, br, secs, subs in sc["grades"]:
                names = sorted(make_names(rng, STUDENTS_PER_SECTION * len(secs), sc["names"], sused), key=sort_key)
                for i, nm in enumerate(names):
                    room = secs[i // STUDENTS_PER_SECTION]
                    scode = f"STD-{secrets.token_hex(5).upper()}"
                    student_rows.append((school_id, nm, scode, f"{sc['level']} - {gname}", br, room, enroll, phone(rng),
                                         rng.choices(BLOOD, BLOOD_W)[0], None, "{}", "{}"))
            bulk(cur, "students", ["school_id", "full_name", "student_code", "grade", "branch", "room", "enrollment_date",
                                   "parent_contact", "blood_type", "chronic_disease", "detailed_scores", "daily_attendance"],
                 student_rows)
            cur.execute("SELECT id,grade,room FROM students WHERE school_id=%s", (school_id,))
            studs = cur.fetchall()

            # --- درجات (الشهر1، الشهر2، نصف السنة، الشهر3، الشهر4؛ النهائي يُترك 0) وحضور
            sg_rows, sa_rows = [], []
            for st in studs:
                gname = st["grade"].split(" - ", 1)[1]
                subs = next(g[3] for g in sc["grades"] if g[0] == gname)
                ability = rng.gauss(72, 13)
                absent_rate = min(0.18, max(0.0, rng.gauss(0.05, 0.035)))
                for sub in subs:
                    base = ability + rng.gauss(0, 6)
                    v = [max(0, min(100, int(round(base + rng.gauss(0, 7))))) for _ in range(5)]
                    sg_rows.append((st["id"], ay_id, sub, v[0], v[1], v[2], v[3], v[4], 0))
                for d in dates:
                    r = rng.random()
                    status = "absent" if r < absent_rate else ("late" if r < absent_rate + 0.03 else "present")
                    sa_rows.append((st["id"], ay_id, d.isoformat(), status))
            bulk(cur, "student_grades", ["student_id", "academic_year_id", "subject_name", "month1", "month2", "midterm",
                                         "month3", "month4", "final"], sg_rows, chunk=500)
            bulk(cur, "student_attendance", ["student_id", "academic_year_id", "attendance_date", "status"], sa_rows, chunk=1000)

            # --- الجدول الأسبوعي (ملف xlsx): 5–6 حصص يومياً، بلا فراغ، الشاغر في النهاية
            sections = [(g, x, subs) for g, _b, secs, subs in sc["grades"] for x in secs]
            tt = build_timetable(rng, sections, teacher_of)
            if tt:
                issues, _stats = validate_timetable(tt, sections, teacher_of)
                if issues:
                    raise RuntimeError("الجدول مخالف للقواعد: " + " | ".join(issues[:5]))
                write_workbook_sheets(wb, sc["level"], sc["name"], tt, sections, teacher_of)
            report.append((sc["name"], code, len(studs), len(teacher_rows), len(subj_rows), len(sg_rows), len(sa_rows), tt is not None))
        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        raise
    conn.close()
    wb.save(a.out)
    print(f"السنة الدراسية: {ay['name']} | أيام الحضور: {len(dates)} ({dates[0]} → {dates[-1]})")
    for r in report:
        print(f"{r[0]} | كود المدرسة {r[1]} | طلاب {r[2]} | معلمون {r[3]} | مواد {r[4]} | درجات {r[5]} | حضور {r[6]} | جدول {'تم' if r[7] else 'فشل'}")
    print("الجداول:", a.out)


if __name__ == "__main__":
    main()
