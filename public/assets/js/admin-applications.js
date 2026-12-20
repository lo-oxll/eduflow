/* مراجعة طلبات انضمام المدارس (لوحة مدير النظام) */
(function () {
  'use strict';
  var box = document.getElementById('applicationsList');
  if (!box) return;
  var filterEl = document.getElementById('applicationsFilter');

  function api(path, opts) {
    opts = opts || {};
    opts.credentials = 'same-origin';
    var h = { 'Content-Type': 'application/json' };
    var t = localStorage.getItem('token'); if (t) h.Authorization = 'Bearer ' + t;
    opts.headers = h;
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error(j.error_ar || j.error || ('HTTP ' + r.status));
        return j;
      });
    });
  }
  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt !== undefined && txt !== null) e.textContent = txt;
    return e;
  }
  function line(label, value) {
    if (!value) return null;
    var d = el('div');
    d.style.cssText = 'font-size:.9rem;margin:2px 0';
    var b = el('b', '', label + ': ');
    d.appendChild(b); d.appendChild(document.createTextNode(value));
    return d;
  }
  var STATUS = { pending: ['قيد المراجعة', '#b45309'], approved: ['مقبول', '#15803d'], rejected: ['مرفوض', '#c62828'] };

  function card(a) {
    var c = el('div');
    c.style.cssText = 'border:1px solid #d9dee9;border-radius:12px;padding:12px 14px;margin-bottom:10px;background:var(--background-secondary,#fafbff)';
    var top = el('div'); top.style.cssText = 'display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center';
    var title = el('b', '', '#' + a.id + ' — ' + a.school_name); title.style.fontSize = '1.02rem';
    var st = STATUS[a.status] || [a.status, '#555'];
    var badge = el('span', '', st[0]); badge.style.cssText = 'color:#fff;background:' + st[1] + ';border-radius:20px;padding:2px 12px;font-size:.8rem';
    top.appendChild(title); top.appendChild(badge); c.appendChild(top);

    var addr = [a.governorate, a.district, a.subdistrict, a.village].filter(Boolean).join(' - ');
    [
      line('نوع المدرسة', [a.school_type, a.level, a.study_type, a.gender_type].filter(Boolean).join(' / ')),
      line('عدد الطلاب التقريبي', a.approx_students ? String(a.approx_students) : ''),
      line('المدير', a.contact_name), line('هاتف المدير', a.contact_phone),
      line('المخوّل', [a.authorized_name, a.authorized_phone].filter(Boolean).join(' - ')),
      line('البريد', a.contact_email), line('الاشتراك', a.subscription_type),
      line('العنوان', addr), line('أقرب نقطة دالة', a.landmark),
      line('تاريخ الطلب', a.created_at ? String(a.created_at).slice(0, 16) : ''),
      line('ملاحظات', a.review_notes)
    ].forEach(function (n) { if (n) c.appendChild(n); });

    var out = el('div'); out.style.cssText = 'margin-top:8px;font-weight:600';
    if (a.status === 'pending') {
      var row = el('div'); row.style.cssText = 'display:flex;gap:8px;margin-top:8px;flex-wrap:wrap';
      var ok = el('button', 'btn btn-primary', 'قبول وإنشاء المدرسة'); ok.type = 'button';
      var no = el('button', 'btn btn-outline', 'رفض'); no.type = 'button';
      ok.onclick = function () {
        if (!confirm('قبول طلب "' + a.school_name + '" وإنشاء حساب المدرسة؟')) return;
        ok.disabled = true;
        api('/api/admin/school-applications/' + a.id + '/approve', { method: 'POST', body: '{}' })
          .then(function (j) {
            out.textContent = 'تم الإنشاء — رمز المدرسة: ' + j.school_code + ' | كلمة المرور المؤقتة: ' + j.temporary_password;
            out.style.color = '#15803d'; out.dir = 'rtl'; row.remove();
            if (typeof loadSchools === 'function') { try { loadSchools(); } catch (e) {} }
          })
          .catch(function (e) { out.textContent = e.message; out.style.color = '#c62828'; ok.disabled = false; });
      };
      no.onclick = function () {
        var reason = prompt('سبب الرفض (اختياري):', '');
        if (reason === null) return;
        api('/api/admin/school-applications/' + a.id + '/reject', { method: 'POST', body: JSON.stringify({ reason: reason || 'مرفوض' }) })
          .then(function () { load(); })
          .catch(function (e) { out.textContent = e.message; out.style.color = '#c62828'; });
      };
      row.appendChild(ok); row.appendChild(no); c.appendChild(row);
    }
    c.appendChild(out);
    return c;
  }

  function load() {
    var st = filterEl ? filterEl.value : 'pending';
    box.textContent = 'جارٍ التحميل…';
    api('/api/admin/school-applications' + (st ? '?status=' + encodeURIComponent(st) : '')).then(function (j) {
      var list = j.applications || [];
      box.textContent = '';
      var cnt = document.getElementById('applicationsCount');
      if (cnt && st === 'pending') cnt.textContent = list.length ? '(' + list.length + ')' : '';
      if (!list.length) { box.textContent = 'لا توجد طلبات.'; return; }
      list.forEach(function (a) { box.appendChild(card(a)); });
    }).catch(function (e) { box.textContent = e.message; });
  }
  if (filterEl) filterEl.addEventListener('change', load);
  load();
})();
