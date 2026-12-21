// السجل الأكاديمي وملف الإنجاز — صفحة قابلة للطباعة/الحفظ PDF (المتصفح: طباعة ← حفظ كملف PDF)
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const page = $('page');
  const PERIOD = { month1: 'شهر 1', month2: 'شهر 2', midterm: 'نصف السنة', month3: 'شهر 3', month4: 'شهر 4', final: 'النهائي' };
  const RESULT = { promoted: 'رُقّي للصف التالي', transferred: 'نُقل إلى مدرسة أخرى', promoted_next_stage: 'انتقل للمرحلة التالية',
                   transferred_external: 'نُقل خارج النظام', completed_stage: 'أنهى المرحلة (ناجح وزارياً)', failed_ministerial: 'لم ينجح وزارياً' };

  function el(tag, props, ...kids) {
    const e = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => { if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v); });
    kids.flat().forEach(k => k != null && e.appendChild(typeof k === 'string' ? document.createTextNode(k) : k));
    return e;
  }
  function fail(msg) { page.textContent = ''; page.appendChild(el('p', { style: 'text-align:center;color:#b91c1c;font-weight:700', text: msg })); }

  // الدخول: طالب (رمزه) أو مدرسة
  const studentToken = localStorage.getItem('student_token');
  const schoolToken = localStorage.getItem('token');
  let student = null;
  try { student = JSON.parse(localStorage.getItem('student') || 'null'); } catch (e) { /* ignore */ }
  const asSchool = !!(params.get('student') || params.get('transfer'));
  const token = asSchool ? schoolToken : (studentToken || schoolToken);
  if (!token) return fail('سجّل الدخول أولاً.');

  async function get(path) {
    const r = await fetch(path, { headers: { 'Authorization': 'Bearer ' + token } });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error_ar || j.error || 'تعذّر تحميل البيانات');
    return j;
  }

  function stat(label, value) { return el('div', { class: 'stat' }, el('b', { text: value }), el('small', { text: label })); }
  function pct(v) { return v == null ? '—' : v + '%'; }

  function yearBlock(y) {
    const rows = y.subjects.map(s => el('tr', null, el('td', { text: s.name }),
      ...Object.keys(PERIOD).map(k => el('td', { text: s[k] || '—' })), el('td', { text: s.avg == null ? '—' : s.avg })));
    const head = [(y.year || ''), y.school_name ? '• ' + y.school_name : '', y.grade ? '• ' + y.grade.split(' - ').pop() + (y.room ? ' / ' + y.room : '') : ''].filter(Boolean).join(' ');
    const att = y.attendance || {};
    return el('div', { class: 'year' },
      el('div', { class: 'head' }, el('span', { text: head }), el('span', { text: 'المعدل: ' + pct(y.percent) })),
      y.subjects.length ? el('table', null, el('thead', null, el('tr', null, el('th', { text: 'المادة' }), ...Object.values(PERIOD).map(t => el('th', { text: t })), el('th', { text: 'المعدل' }))), el('tbody', null, rows)) : null,
      att.total ? el('div', { style: 'font-size:.86rem;color:#475569', text: `الحضور: حاضر ${att.present} • غائب ${att.absent} • متأخر ${att.late} • معذور ${att.excused} — نسبة الحضور ${pct(att.rate)}` }) : null,
      y.result ? el('div', { style: 'font-size:.86rem;color:#475569', text: 'النتيجة: ' + (RESULT[y.result] || y.result) }) : null);
  }

  function recordSections(rec) {
    const s = rec.student;
    const out = [
      el('div', { class: 'who' },
        el('div', null, el('small', { text: 'الطالب' }), el('b', { text: s.full_name })),
        el('div', null, el('small', { text: 'رمز الطالب' }), el('b', { text: s.student_code })),
        el('div', null, el('small', { text: 'المدرسة' }), el('b', { text: (rec.school && rec.school.name) || '' })),
        el('div', null, el('small', { text: 'الصف الحالي' }), el('b', { text: (s.grade || '').split(' - ').pop() + (s.room ? ' / ' + s.room : '') }))),
      el('h2', { text: 'السجل الأكاديمي' }),
    ];
    if (!rec.years.length) out.push(el('p', { style: 'color:#64748b', text: 'لا توجد درجات مسجلة بعد.' }));
    rec.years.forEach(y => out.push(yearBlock(y)));
    if (rec.placements && rec.placements.length) {
      out.push(el('h2', { text: 'مسار الطالب بين الصفوف والمدارس' }));
      out.push(el('ul', { class: 'timeline' }, rec.placements.map(p => el('li', { text: [p.school_name, p.grade && p.grade.split(' - ').pop(), RESULT[p.result] || p.result, p.note].filter(Boolean).join(' • ') }))));
    }
    return out;
  }

  function renderRecord(rec, title, sub) {
    page.textContent = '';
    page.appendChild(el('div', { class: 'hero' }, el('h1', { text: title }), el('p', { text: sub })));
    recordSections(rec).forEach(n => page.appendChild(n));
    page.appendChild(el('div', { class: 'foot', text: 'صدر بتاريخ ' + String(rec.generated_at || '').slice(0, 10) + ' من نظام EduFlow' }));
  }

  function renderAchievement(a, isSchool) {
    const rec = a.record, s = rec.student;
    page.textContent = '';
    if (!a.terminal_kind) return fail('ملف الإنجاز متاح لطلاب السادس الابتدائي والثالث المتوسط والسادس العلمي/الأدبي.');
    if (!a.eligible) {
      const box = el('div', { class: 'lock' }, el('b', { text: 'ملف الإنجاز يُفتح بعد النجاح في جميع مواد المدرسة.' }));
      const ul = el('ul', null, a.unmet.length ? a.unmet.map(u => el('li', { text: u.subject + ' — ' + u.reason })) : el('li', { text: 'لم تُسجَّل درجات هذه السنة بعد.' }));
      box.appendChild(ul);
      page.appendChild(box);
      if (!isSchool) return;
      page.appendChild(el('div', { class: 'note', text: 'معاينة للمدرسة: الطالب غير مؤهل بعد، وما يلي لا يظهر له.' }));
    }
    page.appendChild(el('div', { class: 'hero' },
      el('p', { text: a.terminal_label }),
      el('h1', { text: 'ملف إنجازات ' + s.full_name }),
      el('p', { text: (rec.school && rec.school.name) + ' • ' + (rec.current_year || '') })));
    if (a.message) page.appendChild(el('div', { class: 'msg', text: a.message }));
    if (a.note) page.appendChild(el('div', { class: 'note', text: a.note }));
    const st = a.stats;
    page.appendChild(el('div', { class: 'stats' },
      stat('المعدل العام', pct(st.overall_percent)), stat('مواد بتقدير ممتاز (90%+)', String(st.subjects_90)),
      stat('نسبة الحضور', pct(st.attendance_rate)), stat('سنوات مسجلة', String(st.years)),
      st.growth != null ? stat('التطور خلال السنة', (st.growth > 0 ? '+' : '') + st.growth) : null));
    if (st.best_subjects.length) {
      page.appendChild(el('h2', { text: 'أفضل موادك' }));
      page.appendChild(el('table', null, el('tbody', null, st.best_subjects.map(b => el('tr', null, el('td', { text: b.name }), el('td', { text: b.percent + '%' }))))));
    }
    if (a.badges.length) {
      page.appendChild(el('h2', { text: 'إنجازاتك' }));
      page.appendChild(el('div', { class: 'badges' }, a.badges.map(b => el('div', { class: 'badge' }, el('span', { class: 'i', text: b.icon }), el('div', null, el('b', { text: b.title }), el('small', { text: b.detail }))))));
    }
    recordSections(rec).slice(1).forEach(n => page.appendChild(n));
    page.appendChild(el('div', { class: 'foot', text: 'صدر بتاريخ ' + String(rec.generated_at || '').slice(0, 10) + ' من نظام EduFlow' }));
  }

  async function init() {
    try {
      if (params.get('transfer')) {
        const j = await get('/api/transfers/' + encodeURIComponent(params.get('transfer')) + '/record');
        const t = j.transfer;
        renderRecord(j.record, 'السجل الأكاديمي للطالب', (t.kind === 'external' ? 'نُقل إلى: ' + t.to_school_name : 'مرسَل إلى: ' + (t.to_school_name || '')) + ' • من: ' + t.from_school_name);
        if (t.kind === 'external' && t.purge_after) page.appendChild(el('div', { class: 'note', text: 'تُحذف بيانات الطالب من النظام نهائياً بعد ' + String(t.purge_after).slice(0, 10) + ' — احتفظ بنسخة من هذا الملف.' }));
        return;
      }
      const id = params.get('student') || (student && student.id);
      if (!id) return fail('تعذّر تحديد الطالب.');
      const isSchool = !!params.get('student');
      if (params.get('mode') === 'record') {
        const j = await get('/api/student/' + encodeURIComponent(id) + '/record');
        return renderRecord(j.record, 'السجل الأكاديمي', 'جميع السنوات الدراسية');
      }
      renderAchievement(await get('/api/student/' + encodeURIComponent(id) + '/achievement'), isSchool);
    } catch (e) { fail(e.message); }
  }
  $('printBtn').addEventListener('click', () => window.print());
  init();
})();
