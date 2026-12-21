// نقل الطلاب وسجلاتهم بين المدارس — صفحة المدرسة
(function () {
  'use strict';
  const token = localStorage.getItem('token');
  let school = null;
  try { school = JSON.parse(localStorage.getItem('school') || 'null'); } catch (e) { /* ignore */ }
  if (!token || !school || !school.id) { location.href = 'index.html'; return; }

  const $ = id => document.getElementById(id);
  const KIND = { transfer: 'نقل بنفس السنة', promotion: 'انتقال للمرحلة التالية', external: 'إلى مدرسة خارج النظام' };
  const STATUS = { pending: 'معلّق', accepted: 'مقبول', rejected: 'مرفوض', cancelled: 'ملغى',
                   completed_external: 'نُقل خارج النظام', purged: 'حُذفت البيانات' };
  let students = [];
  let gradeLevels = [];

  async function api(path, opts) {
    const o = Object.assign({ headers: {} }, opts || {});
    o.headers = Object.assign({ 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' }, o.headers);
    if (o.body && typeof o.body !== 'string') o.body = JSON.stringify(o.body);
    const r = await fetch(path, o);
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error_ar || j.error || 'تعذّر تنفيذ الطلب');
    return j;
  }
  function toast(msg) {
    const t = $('toast'); t.textContent = msg; t.style.display = 'block';
    clearTimeout(toast._t); toast._t = setTimeout(() => { t.style.display = 'none'; }, 3500);
  }
  function el(tag, props, ...kids) {
    const e = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
    });
    kids.flat().forEach(k => k != null && e.appendChild(typeof k === 'string' ? document.createTextNode(k) : k));
    return e;
  }
  const fmt = d => (d ? String(d).replace('T', ' ').slice(0, 16) : '');
  const norm = t => (t || '').replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي');
  function terminalKind(grade) {
    const n = norm((grade || '').split(' - ').pop());
    if (n.includes('سادس') && n.includes('ابتدائي')) return 'primary_end';
    if (n.includes('ثالث') && n.includes('متوسط')) return 'intermediate_end';
    if (n.includes('سادس') && (n.includes('علمي') || n.includes('ادبي'))) return 'school_end';
    return null;
  }

  // ---------- التبويبات
  const tabs = document.querySelectorAll('.tabs button');
  function showTab(name) {
    tabs.forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === name)));
    ['new', 'out', 'in', 'final'].forEach(t => { $('tab-' + t).hidden = t !== name; });
    if (name === 'out') loadOut(); if (name === 'in') loadIn(); if (name === 'final') renderFinal();
  }
  tabs.forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));

  // ---------- طلب جديد
  const kind = () => document.querySelector('input[name="kind"]:checked').value;

  async function refreshTargets() {
    const k = kind();
    $('targetBox').hidden = k === 'external';
    $('externalBox').hidden = k !== 'external';
    $('send').disabled = false;
    if (k === 'external') return;
    const sel = $('target');
    sel.innerHTML = '';
    const sid = $('student').value;
    if (!sid) return;
    const st = students.find(s => String(s.id) === sid);
    if (k === 'promotion' && ['school_end', null].includes(terminalKind(st && st.grade))) {
      sel.appendChild(el('option', { value: '', text: 'يخص طلاب السادس الابتدائي والثالث المتوسط فقط' }));
      $('send').disabled = true; return;
    }
    try {
      const j = await api('/api/transfers/targets?kind=' + k + '&student_id=' + encodeURIComponent(sid));
      if (!j.schools.length) {
        sel.appendChild(el('option', { value: '', text: 'لا توجد مدارس مناسبة في النظام' }));
        $('send').disabled = true; return;
      }
      j.schools.forEach(s => sel.appendChild(el('option', { value: s.id, text: s.name + ' — ' + s.level + ' (' + s.gender_type + ')' })));
    } catch (e) { toast(e.message); }
  }

  async function loadStudents() {
    const j = await api('/api/school/' + school.id + '/students');
    students = (j.students || []).filter(s => s.status !== 'transferred_out');
    const sel = $('student'); sel.innerHTML = '';
    students.sort((a, b) => (a.grade + a.room + a.full_name).localeCompare(b.grade + b.room + b.full_name, 'ar'));
    students.forEach(s => sel.appendChild(el('option', { value: s.id, text: s.full_name + ' — ' + (s.grade || '').split(' - ').pop() + ' / ' + s.room + (s.status === 'completed' ? ' (أنهى المرحلة)' : '') })));
    refreshTargets();
  }

  $('student').addEventListener('change', refreshTargets);
  document.querySelectorAll('input[name="kind"]').forEach(r => r.addEventListener('change', refreshTargets));

  $('send').addEventListener('click', async () => {
    const k = kind();
    const body = { kind: k, student_id: Number($('student').value), note: $('note').value };
    if (k === 'external') {
      body.external_school_name = $('extName').value.trim();
      if (!body.external_school_name) return toast('اكتب اسم المدرسة خارج النظام');
      if (!confirm('سيخرج الطالب من قوائم مدرستك ولن يستطيع الدخول. تُحذف بياناته نهائياً بعد سنة من تنزيل سجله. متابعة؟')) return;
    } else {
      body.to_school_id = Number($('target').value);
      if (!body.to_school_id) return toast('اختر المدرسة المستقبِلة');
    }
    $('send').disabled = true;
    try {
      await api('/api/transfers', { method: 'POST', body });
      toast(k === 'external' ? 'تم النقل — نزّل السجل من تبويب «الصادر»' : 'تم إرسال الطلب');
      $('note').value = ''; $('extName').value = '';
      await loadStudents(); showTab('out');
    } catch (e) { toast(e.message); } finally { $('send').disabled = false; }
  });

  // ---------- الصادر
  function recordLink(id, label) {
    return el('a', { class: 'act sec', href: 'student-record.html?transfer=' + id, target: '_blank', rel: 'noopener', style: 'text-decoration:none;display:inline-flex;align-items:center' }, label);
  }
  function card(t, actions) {
    const meta = [KIND[t.kind], t.kind === 'external' ? 'إلى: ' + t.to_school_name : (t.to_school_name ? 'إلى: ' + t.to_school_name : ''),
                  t.from_grade ? (t.from_grade.split(' - ').pop()) : '', fmt(t.created_at)].filter(Boolean).join(' • ');
    const box = el('div', { class: 'item' },
      el('div', { class: 'top' }, el('span', { class: 'name', text: t.student_name }),
        el('span', { class: 'badge ' + t.status, text: STATUS[t.status] || t.status })),
      el('div', { class: 'meta', text: meta }));
    if (t.note) box.appendChild(el('div', { class: 'meta', text: 'ملاحظة: ' + t.note }));
    if (t.reject_reason) box.appendChild(el('div', { class: 'meta', text: 'سبب الرفض: ' + t.reject_reason }));
    if (t.new_grade) box.appendChild(el('div', { class: 'meta', text: 'سُجّل في: ' + t.new_grade + ' / ' + t.new_room }));
    if (t.kind === 'external' && t.status === 'completed_external') {
      box.appendChild(el('div', { class: 'meta', text: t.exported_at
        ? 'تنزيل السجل: ' + fmt(t.exported_at) + ' • الحذف النهائي لبياناته بعد: ' + fmt(t.purge_after)
        : 'لم يُنزَّل السجل بعد — لن تُحذف بياناته قبل تنزيله ومرور سنة عليه.' }));
    }
    box.appendChild(el('div', { class: 'actions' }, actions));
    return box;
  }
  async function loadOut() {
    const list = $('outList'); list.textContent = '';
    try {
      const j = await api('/api/transfers?box=outgoing');
      if (!j.transfers.length) return list.appendChild(el('div', { class: 'empty', text: 'لا توجد طلبات صادرة' }));
      j.transfers.forEach(t => {
        const acts = [];
        if (t.snapshot !== null && t.status !== 'purged') acts.push(recordLink(t.id, t.kind === 'external' ? 'تنزيل السجل (PDF)' : 'عرض السجل المرسَل'));
        if (t.status === 'pending') acts.push(el('button', { class: 'act bad', text: 'إلغاء الطلب', onclick: () => act('/api/transfers/' + t.id + '/cancel', 'تم إلغاء الطلب', loadOut) }));
        if (t.kind === 'external' && t.status === 'completed_external') acts.push(el('button', { class: 'act sec', text: 'إرجاع الطالب', onclick: () => { if (confirm('إرجاع الطالب إلى مدرستك؟')) act('/api/transfers/' + t.id + '/restore', 'تم إرجاع الطالب', async () => { await loadStudents(); loadOut(); }); } }));
        list.appendChild(card(t, acts));
      });
    } catch (e) { toast(e.message); }
  }
  async function act(path, okMsg, after, body) {
    try { await api(path, { method: 'POST', body: body || {} }); toast(okMsg); if (after) await after(); }
    catch (e) { toast(e.message); }
  }

  // ---------- الوارد
  async function loadIn() {
    const list = $('inList'); list.textContent = '';
    try {
      if (!gradeLevels.length) {
        const g = await api('/api/school/' + school.id + '/grade-levels');
        gradeLevels = (g.grade_levels || []).map(x => x.name);
      }
      const j = await api('/api/transfers?box=incoming');
      const pending = j.transfers.filter(t => t.status === 'pending').length;
      $('inCount').textContent = pending ? '(' + pending + ')' : '';
      if (!j.transfers.length) return list.appendChild(el('div', { class: 'empty', text: 'لا توجد طلبات واردة' }));
      j.transfers.forEach(t => {
        const acts = [recordLink(t.id, 'مراجعة السجل الأكاديمي')];
        const box = card(t, acts);
        if (t.status === 'pending') {
          const grade = el('select', { 'aria-label': 'الصف' }, gradeLevels.map(n => el('option', { value: n, text: n })));
          if (!gradeLevels.length) grade.appendChild(el('option', { value: '', text: 'عرّف مستويات مدرستك أولاً' }));
          const room = el('input', { placeholder: 'الشعبة (مثال: أ)', maxlength: '30', 'aria-label': 'الشعبة' });
          const panel = el('div', { class: 'panel' }, el('div', { class: 'row2' }, grade, room),
            el('div', { class: 'actions' },
              el('button', { class: 'act ok', text: 'قبول وتسجيل الطالب', onclick: () => {
                if (!grade.value || !room.value.trim()) return toast('اختر الصف واكتب الشعبة');
                act('/api/transfers/' + t.id + '/accept', 'تم تسجيل الطالب في مدرستك', async () => { await loadIn(); await loadStudents(); }, { grade_name: grade.value, room: room.value.trim() });
              } }),
              el('button', { class: 'act bad', text: 'رفض', onclick: () => {
                const reason = prompt('سبب الرفض (اختياري)') || '';
                act('/api/transfers/' + t.id + '/reject', 'تم رفض الطلب', loadIn, { reason });
              } })));
          box.appendChild(panel);
        }
        list.appendChild(box);
      });
    } catch (e) { toast(e.message); }
  }

  // ---------- طلاب آخر صف
  function renderFinal() {
    const list = $('finalList'); list.textContent = '';
    const rows = students.filter(s => terminalKind(s.grade));
    if (!rows.length) return list.appendChild(el('div', { class: 'empty', text: 'لا يوجد طلاب في آخر صف من مرحلة' }));
    rows.forEach(s => {
      const done = s.status === 'completed';
      const open = el('a', { class: 'act sec', href: 'student-record.html?student=' + s.id + '&mode=achievement', target: '_blank', rel: 'noopener', style: 'text-decoration:none;display:inline-flex;align-items:center' }, 'ملف الإنجاز');
      const acts = [open];
      if (!done) {
        acts.push(el('button', { class: 'act ok', text: 'نجح في الامتحان الوزاري — إنهاء المرحلة', onclick: () => {
          if (confirm('تأكيد: نجح الطالب في الامتحان الوزاري وتنتهي مسؤولية المدرسة عنه؟')) act('/api/student/' + s.id + '/complete-stage', 'تم إنهاء مرحلة الطالب', async () => { await loadStudents(); renderFinal(); }, { result: 'passed' });
        } }));
        acts.push(el('button', { class: 'act sec', text: 'لم ينجح وزارياً', onclick: () => {
          if (confirm('تسجيل أن الطالب لم ينجح في الامتحان الوزاري (يبقى في صفه)؟')) act('/api/student/' + s.id + '/complete-stage', 'تم تسجيل النتيجة', renderFinal, { result: 'failed' });
        } }));
      } else {
        acts.push(el('span', { class: 'badge accepted', text: 'أنهى المرحلة — يمكنك إرسال سجله للمدرسة التالية من «طلب جديد»' }));
      }
      list.appendChild(el('div', { class: 'item' }, el('div', { class: 'top' }, el('span', { class: 'name', text: s.full_name }),
        el('span', { class: 'badge', text: (s.grade || '').split(' - ').pop() + ' / ' + s.room })), el('div', { class: 'actions' }, acts)));
    });
  }

  loadStudents().catch(e => toast(e.message));
  api('/api/transfers?box=incoming').then(j => {
    const n = j.transfers.filter(t => t.status === 'pending').length;
    $('inCount').textContent = n ? '(' + n + ')' : '';
  }).catch(() => {});
})();
