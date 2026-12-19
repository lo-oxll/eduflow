#!/usr/bin/env python3
"""محرك توليد الجدول الأسبوعي للمدارس (بدون أي اعتماد خارجي، يصدّر xlsx عند الطلب).

القواعد المطبّقة:
  1) كل صف/شعبة يداوم كل يوم 5 حصص كحدّ أدنى (6 كحدّ أقصى).
     لا فراغ في البداية ولا في الوسط؛ الحصة الشاغرة (إن وُجدت) تكون دائماً الأخيرة (السادسة)
     ويخرج الطلاب للبيت.
  2) التربية الفنية والتربية الرياضية: حصة واحدة بالأسبوع.
  3) العلوم / اللغة العربية / الرياضيات / اللغة الإنكليزية: 4 حصص بالأسبوع.
  4) باقي المواد: 4 أو 3 أو 2 أو 1 حصة بالأسبوع (حسب أهمية المادة).
  5) المعلم لا يتجاوز 4 حصص باليوم (وقد يكون له صفر حصص في يوم ما).
  6) المعلم الواحد (خصوصاً الابتدائية) يمكن أن يدرّس أكثر من مادة.
  7) توقيت اليوم: حصة 40د، حصة 40د، فرصة 10د، حصة 40د، حصة 40د، فرصة 5د، حصة 40د، حصة 40د.
  8) لا تعارض: المعلم لا يكون في شعبتين بنفس الحصة، والمادة لا تتكرر أكثر من مرة باليوم للشعبة.
"""
import random
from collections import defaultdict

DAYS = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس"]
ND = len(DAYS)
MIN_PERIODS = 5          # أقل عدد حصص باليوم
MAX_PERIODS = 6          # أكثر عدد حصص باليوم
MAX_TEACHER_DAY = 4      # أقصى حصص للمعلم باليوم
LESSON_MIN = 40
BREAKS = {2: 10, 4: 5}   # فرصة بعد الحصة 2 (10 د) وبعد الحصة 4 (5 د)
DEFAULT_START = "08:00"

CORE_4 = {"اللغة العربية", "الرياضيات", "اللغة الإنكليزية", "العلوم"}
ONE_PER_WEEK = {"التربية الفنية", "التربية الرياضية"}


# ------------------------------------------------------------------ التوقيت
def _fmt(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def bell_schedule(start=DEFAULT_START):
    """[(رقم الحصة, من, إلى, فرصة_بعدها_بالدقائق)]"""
    h, m = map(int, start.split(":"))
    t = h * 60 + m
    out = []
    for p in range(1, MAX_PERIODS + 1):
        out.append((p, _fmt(t), _fmt(t + LESSON_MIN), BREAKS.get(p, 0)))
        t += LESSON_MIN + BREAKS.get(p, 0)
    return out


# ------------------------------------------------------------------ تحقق المدخلات
def check_quotas(sections):
    """sections: [(grade, section, {subject: weekly_periods})] — يرفع ValueError عند مخالفة القواعد."""
    seen = set()
    for g, _s, q in sections:
        if g in seen:
            continue
        seen.add(g)
        total = sum(q.values())
        lo, hi = MIN_PERIODS * ND, MAX_PERIODS * ND
        if not lo <= total <= hi:
            raise ValueError(f"{g}: مجموع الحصص الأسبوعية {total} يجب أن يكون بين {lo} و{hi}")
        for sub, n in q.items():
            if n not in (1, 2, 3, 4):
                raise ValueError(f"{g} / {sub}: عدد الحصص {n} غير مسموح (1–4)")
            if sub in ONE_PER_WEEK and n != 1:
                raise ValueError(f"{g} / {sub}: يجب أن تكون حصة واحدة بالأسبوع")
            if sub in CORE_4 and n != 4:
                raise ValueError(f"{g} / {sub}: يجب أن تكون 4 حصص بالأسبوع")


# ------------------------------------------------------------------ المرحلة 1: توزيع المواد على الأيام
def _plan_days(rng, sections, teacher_of):
    keys = [(g, s) for g, s, _ in sections]
    cap, plan = {}, {}
    for g, s, q in sections:
        extra = sum(q.values()) - MIN_PERIODS * ND          # عدد الأيام ذات 6 حصص
        six = set(rng.sample(range(ND), extra))
        cap[(g, s)] = [MAX_PERIODS if d in six else MIN_PERIODS for d in range(ND)]
        plan[(g, s)] = [[] for _ in range(ND)]
    day_len = {k: list(v) for k, v in cap.items()}
    tl = defaultdict(lambda: [0] * ND)                      # حصص المعلم لكل يوم

    items = [((g, s), sub, n) for g, s, q in sections for sub, n in q.items()]
    rng.shuffle(items)
    items.sort(key=lambda it: -it[2])
    for k, sub, n in items:
        t = teacher_of[(k[0], sub)]
        cands = [d for d in range(ND) if cap[k][d] > 0 and tl[t][d] < MAX_TEACHER_DAY]
        if len(cands) < n:
            return None, None
        rng.shuffle(cands)
        cands.sort(key=lambda d: (-cap[k][d], tl[t][d]))
        for d in cands[:n]:
            plan[k][d].append(sub)
            cap[k][d] -= 1
            tl[t][d] += 1
    return plan, day_len


# ------------------------------------------------------------------ المرحلة 2: ترتيب حصص اليوم بلا تعارض معلمين
def _arrange_day(rng, d, keys, plan, day_len, teacher_of, tries=80):
    for _ in range(tries):
        left = {k: list(plan[k][d]) for k in keys}
        rem_t = defaultdict(int)
        for k in keys:
            for x in left[k]:
                rem_t[teacher_of[(k[0], x)]] += 1
        rows = {k: [None] * MAX_PERIODS for k in keys}
        ok = True
        for p in range(MAX_PERIODS):
            act = [k for k in keys if day_len[k][d] > p]
            if not act:
                break
            match = {}

            def options(k):
                c = list(left[k])
                rng.shuffle(c)
                c.sort(key=lambda x: rem_t[teacher_of[(k[0], x)]], reverse=True)
                return c

            def try_assign(k, seen):
                for x in options(k):
                    t = teacher_of[(k[0], x)]
                    if t in seen:
                        continue
                    seen.add(t)
                    if t not in match or try_assign(match[t][0], seen):
                        match[t] = (k, x)
                        return True
                return False

            order = act[:]
            rng.shuffle(order)
            if not all(try_assign(k, set()) for k in order):
                ok = False
                break
            for t, (k, x) in match.items():
                left[k].remove(x)
                rem_t[t] -= 1
                rows[k][p] = (x, t)
        if ok:
            return rows
    return None


def build_timetable(rng, sections, teacher_of, max_attempts=4000):
    """يرجع table[(grade, section)][day][period] = (subject, teacher) أو None (الحصة الشاغرة/الانصراف)."""
    check_quotas(sections)
    keys = [(g, s) for g, s, _ in sections]
    for _ in range(max_attempts):
        plan, day_len = _plan_days(rng, sections, teacher_of)
        if plan is None:
            continue
        table = {k: [None] * ND for k in keys}
        ok = True
        for d in range(ND):
            rows = _arrange_day(rng, d, keys, plan, day_len, teacher_of)
            if rows is None:
                ok = False
                break
            for k in keys:
                table[k][d] = rows[k]
        if ok:
            return table
    return None


# ------------------------------------------------------------------ التحقق من النتيجة
def validate_timetable(table, sections, teacher_of):
    """يرجع قائمة مشاكل (فارغة = الجدول سليم) + إحصاءات."""
    issues = []
    quota = {(g, s): q for g, s, q in sections}
    busy = defaultdict(lambda: defaultdict(list))   # (teacher, day) -> {period: [sections]}
    tday = defaultdict(int)
    for k, grid in table.items():
        got = defaultdict(int)
        for d in range(ND):
            row = grid[d]
            n = sum(1 for c in row if c)
            if n < MIN_PERIODS:
                issues.append(f"{k} يوم {DAYS[d]}: {n} حصص فقط")
            for p, c in enumerate(row):
                if c is None and any(row[p + 1:]):
                    issues.append(f"{k} يوم {DAYS[d]}: فراغ قبل الحصة {p + 2}")
            subs_today = [c[0] for c in row if c]
            if len(subs_today) != len(set(subs_today)):
                issues.append(f"{k} يوم {DAYS[d]}: مادة مكررة")
            for p, c in enumerate(row):
                if c:
                    got[c[0]] += 1
                    busy[(c[1], d)][p].append(k)
                    tday[(c[1], d)] += 1
        if dict(got) != quota[k]:
            issues.append(f"{k}: الحصص الأسبوعية لا تطابق المطلوب")
    for (t, d), per in busy.items():
        for p, ks in per.items():
            if len(ks) > 1:
                issues.append(f"تعارض: {t} يوم {DAYS[d]} حصة {p + 1} في {ks}")
    mx = max(tday.values()) if tday else 0
    if mx > MAX_TEACHER_DAY:
        issues.append(f"معلم تجاوز {MAX_TEACHER_DAY} حصص باليوم: {mx}")
    return issues, {"max_teacher_day": mx, "teachers": len({t for t, _ in tday})}


# ------------------------------------------------------------------ تصدير xlsx
def _grid_rows(start):
    """ترتيب الصفوف في الجدول: الحصص + صفوف الفرص."""
    rows = []
    for p, a, b, brk in bell_schedule(start):
        rows.append(("lesson", p, f"{a} – {b}"))
        if brk:
            rows.append(("break", p, f"فرصة {brk} دقائق"))
    return rows


def write_workbook_sheets(wb, sheet_name, title, table, sections, teacher_of, start=DEFAULT_START):
    """ينشئ ورقتين: جداول الشعب + جداول المعلمين."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    thin = Side(style="thin", color="999999")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr = PatternFill("solid", fgColor="DDE6F3")
    brk_fill = PatternFill("solid", fgColor="FFF2CC")
    home_fill = PatternFill("solid", fgColor="EEEEEE")
    center = Alignment(wrap_text=True, horizontal="center", vertical="center")
    layout = _grid_rows(start)

    def draw(ws, row, heading, cell_of):
        ws.cell(row, 1, heading).font = Font(bold=True, size=12)
        row += 1
        for c, text in enumerate(["الحصة", "الوقت"] + DAYS, start=1):
            x = ws.cell(row, c, text)
            x.fill, x.font, x.alignment, x.border = hdr, Font(bold=True), center, box
        for kind, p, label in layout:
            row += 1
            if kind == "break":
                ws.cell(row, 1, "").border = box
                x = ws.cell(row, 2, label)
                x.fill, x.alignment, x.border = brk_fill, center, box
                for d in range(ND):
                    y = ws.cell(row, d + 3, "")
                    y.fill, y.border = brk_fill, box
                ws.row_dimensions[row].height = 16
                continue
            ws.cell(row, 1, f"الحصة {p}").alignment = center
            ws.cell(row, 1).border = box
            x = ws.cell(row, 2, label)
            x.alignment, x.border = center, box
            for d in range(ND):
                txt = cell_of(d, p - 1)
                y = ws.cell(row, d + 3, txt if txt else ("انصراف" if p == MAX_PERIODS else "—"))
                y.alignment, y.border = center, box
                if not txt:
                    y.fill = home_fill
            ws.row_dimensions[row].height = 34
        return row + 3

    ws = wb.create_sheet(sheet_name[:31])
    ws.sheet_view.rightToLeft = True
    ws.cell(1, 1, f"{title} — الجدول الأسبوعي (الأحد–الخميس)").font = Font(bold=True, size=14)
    row = 3
    for (g, s), grid in table.items():
        row = draw(ws, row, f"{g} / شعبة {s}",
                   lambda d, p, grid=grid: (f"{grid[d][p][0]}\n{grid[d][p][1]}" if grid[d][p] else ""))
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 16
    for col in "CDEFG":
        ws.column_dimensions[col].width = 26

    # جداول المعلمين
    tcell = defaultdict(dict)   # teacher -> {(d,p): text}
    tsubs = defaultdict(set)
    for (g, s), grid in table.items():
        for d in range(ND):
            for p, c in enumerate(grid[d]):
                if c:
                    tcell[c[1]][(d, p)] = f"{g} / {s}\n{c[0]}"
                    tsubs[c[1]].add(c[0])
    wt = wb.create_sheet(("معلمو " + sheet_name)[:31])
    wt.sheet_view.rightToLeft = True
    wt.cell(1, 1, f"{title} — جداول المعلمين").font = Font(bold=True, size=14)
    row = 3
    for t in sorted(tcell):
        row = draw(wt, row, f"{t} — {'، '.join(sorted(tsubs[t]))}",
                   lambda d, p, t=t: tcell[t].get((d, p), ""))
    wt.column_dimensions["A"].width = 12
    wt.column_dimensions["B"].width = 16
    for col in "CDEFG":
        wt.column_dimensions[col].width = 26
    return ws, wt


if __name__ == "__main__":
    r = random.Random(1)
    print(bell_schedule())
