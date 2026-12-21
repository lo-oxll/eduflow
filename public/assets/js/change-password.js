/* تغيير كلمة السر (مدير المدرسة / المعلم / الطالب) — الرمز يبقى ثابتاً.
   الاستخدام: <script src="assets/js/change-password.js" data-role="school|teacher|student"></script> */
(function () {
  'use strict';
  var me = document.currentScript;
  var role = (me && me.getAttribute('data-role')) || 'school';
  var tokenKey = role === 'teacher' ? 'teacher_token' : 'token';

  function token() { try { return localStorage.getItem(tokenKey) || ''; } catch (e) { return ''; } }
  function el(tag, css, txt) {
    var e = document.createElement(tag);
    if (css) e.style.cssText = css;
    if (txt !== undefined) e.textContent = txt;
    return e;
  }

  var fab = el('button', 'position:fixed;bottom:16px;left:16px;z-index:9998;padding:10px 16px;border:0;border-radius:24px;background:#2563eb;color:#fff;font:600 14px Cairo,Tahoma,sans-serif;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.25);display:none', '🔑 تغيير كلمة السر');
  fab.type = 'button';

  var overlay = el('div', 'position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:9999;display:none;align-items:center;justify-content:center;padding:16px');
  var box = el('div', 'background:#fff;color:#111;border-radius:14px;padding:22px;width:100%;max-width:380px;font-family:Cairo,Tahoma,sans-serif;direction:rtl');
  box.appendChild(el('h3', 'margin:0 0 4px;font-size:1.1rem', 'تغيير كلمة السر'));
  box.appendChild(el('p', 'margin:0 0 12px;color:#666;font-size:.85rem', 'الرمز الخاص بك ثابت ولا يتغير، تتغير كلمة السر فقط.'));

  var mine = el('div', 'display:none;background:#eff6ff;border-radius:8px;padding:10px;margin-bottom:12px');
  var mineText = el('span', 'font-weight:700;direction:ltr;unicode-bidi:embed');
  var mineBtn = el('button', 'float:left;border:0;background:none;color:#2563eb;font:inherit;cursor:pointer', 'إظهار');
  mineBtn.type = 'button';
  var myPw = '';
  function paint(visible) { mineText.textContent = visible ? myPw : '••••••'; mineBtn.textContent = visible ? 'إخفاء' : 'إظهار'; }
  mineBtn.addEventListener('click', function () { paint(mineBtn.textContent === 'إظهار'); });
  mine.appendChild(el('span', '', 'رمز حسابك الحالي: ')); mine.appendChild(mineText); mine.appendChild(mineBtn);
  box.appendChild(mine);
  function loadMine() {
    mine.style.display = 'none'; myPw = '';
    if (role === 'school') return;
    var h = token() ? { Authorization: 'Bearer ' + token() } : {};
    fetch('/api/portal/my-password', { credentials: 'same-origin', headers: h })
      .then(function (r) { return r.json(); })
      .then(function (j) { if (j.password) { myPw = j.password; paint(false); mine.style.display = 'block'; } })
      .catch(function () {});
  }

  function field(label) {
    var w = el('label', 'display:block;margin-bottom:10px;font-size:.9rem', label);
    var i = el('input', 'display:block;width:100%;margin-top:4px;padding:9px 10px;border:1px solid #ccc;border-radius:8px;font-size:1rem;direction:ltr;box-sizing:border-box');
    i.type = 'password'; i.autocomplete = 'off';
    w.appendChild(i); box.appendChild(w);
    return i;
  }
  var cur = field('كلمة السر الحالية');
  var minLen = role === 'school' ? 8 : 6;
  var nw = field('كلمة السر الجديدة (' + minLen + ' خانات على الأقل)');
  var cf = field('أعد كتابة كلمة السر الجديدة للتأكيد');
  var msg = el('div', 'min-height:1.3em;font-size:.9rem;margin-bottom:8px');
  box.appendChild(msg);
  var row = el('div', 'display:flex;gap:8px');
  var save = el('button', 'flex:1;padding:10px;border:0;border-radius:8px;background:#2563eb;color:#fff;font:inherit;cursor:pointer', 'حفظ');
  var close = el('button', 'flex:1;padding:10px;border:1px solid #ccc;border-radius:8px;background:#fff;color:#111;font:inherit;cursor:pointer', 'إلغاء');
  save.type = close.type = 'button';
  row.appendChild(save); row.appendChild(close); box.appendChild(row);
  overlay.appendChild(box);

  function show(text, ok) { msg.textContent = text; msg.style.color = ok ? '#15803d' : '#b91c1c'; }
  function open() { cur.value = nw.value = cf.value = ''; show('', true); overlay.style.display = 'flex'; loadMine(); cur.focus(); }
  function hide() { overlay.style.display = 'none'; }

  save.addEventListener('click', function () {
    if (nw.value.length < minLen) return show('كلمة السر يجب أن تكون ' + minLen + ' خانات على الأقل', false);
    if (nw.value !== cf.value) return show('كلمة السر وتأكيدها غير متطابقتين', false);
    save.disabled = true;
    var headers = { 'Content-Type': 'application/json' };
    if (token()) headers.Authorization = 'Bearer ' + token();
    fetch('/api/portal/change-password', {
      method: 'POST', credentials: 'same-origin', headers: headers,
      body: JSON.stringify({ current_password: cur.value, new_password: nw.value, confirm_password: cf.value })
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error(j.error_ar || j.error || 'تعذّر التغيير');
        show(j.message || 'تم التغيير', true);
        setTimeout(hide, 1500);
      });
    }).catch(function (e) { show(e.message, false); })
      .then(function () { save.disabled = false; });
  });
  close.addEventListener('click', hide);
  overlay.addEventListener('click', function (e) { if (e.target === overlay) hide(); });
  fab.addEventListener('click', open);

  function mount() {
    document.body.appendChild(overlay);
    // الزر في الشريط العلوي بجانب تسجيل الخروج؛ الاحتياطي: زر عائم إن لم يوجد الشريط
    var logoutBtn = document.querySelector('header [onclick^="logout"], .header-controls [onclick^="logout"]');
    var shownDisplay = 'block';
    if (logoutBtn && logoutBtn.parentNode) {
      fab.className = logoutBtn.className;
      fab.style.cssText = 'cursor:pointer;display:none';
      fab.textContent = '';
      var ic = document.createElement('i');
      ic.className = 'fas fa-key';
      fab.appendChild(ic);
      fab.appendChild(document.createTextNode(' تغيير كلمة السر'));
      logoutBtn.parentNode.insertBefore(fab, logoutBtn);
      shownDisplay = getComputedStyle(logoutBtn).display === 'flex' ? 'flex' : 'inline-flex';
    } else {
      document.body.appendChild(fab);
    }
    function sync() { fab.style.display = token() ? shownDisplay : 'none'; }
    sync();
    setInterval(sync, 1000);
  }
  if (document.body) mount(); else document.addEventListener('DOMContentLoaded', mount);
})();
