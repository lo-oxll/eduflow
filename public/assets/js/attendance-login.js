(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var token = '', subjects = [], students = [];
  var norm = function (g) { g = String(g || ''); var i = g.indexOf(' - '); return i < 0 ? g : g.slice(i + 3); };
  function api(url, body) {
    var h = { 'Content-Type': 'application/json' };
    if (token) h.Authorization = 'Bearer ' + token;
    return fetch(url, { method: body ? 'POST' : 'GET', headers: h, credentials: 'same-origin', body: body && JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error_ar || j.error); return j; }); });
  }
  function fill(el, label, values) {
    el.innerHTML = '';
    if (values.length !== 1) el.add(new Option(label, ''));
    values.forEach(function (v) { el.add(new Option(v, v)); });
  }
  function unique(a) { return a.filter(function (v, i) { return v && a.indexOf(v) === i; }); }
  function onGrade() {
    var g = $('grade').value;
    fill($('subject'), 'اختر المادة', unique(subjects.filter(function (s) { return norm(s.grade_level) === g; }).map(function (s) { return s.name; })));
    fill($('room'), 'اختر القاعة', unique(students.filter(function (s) { return norm(s.grade) === g; }).map(function (s) { return s.room; })));
  }
  $('grade').onchange = onGrade;
  $('go').onclick = function () {
    var role = $('role').value, code = $('code').value.trim(), password = $('pw').value;
    $('msg').textContent = '';
    api('/api/' + role + '/login', role === 'teacher' ? { teacher_code: code, password: password } : { code: code, password: password })
      .then(function (j) {
        token = j.token;
        var me = j[role];
        var base = '/api/' + role + '/' + me.id;
        return Promise.all([api(base + '/subjects'), api(base + '/students')]).then(function (res) {
          subjects = res[0].subjects || []; students = res[1].students || [];
          fill($('grade'), 'اختر الصف', unique(subjects.map(function (s) { return norm(s.grade_level); })));
          // المعلم: يُحدد تلقائياً من مواده، ويبقى الاختيار متاحاً إن كان له أكثر من صف
          if (role === 'teacher' && $('grade').options.length > 1 && !$('grade').options[0].value) $('grade').selectedIndex = 1;
          onGrade();
          if (role === 'teacher') ['subject', 'room'].forEach(function (id) { var e = $(id); if (e.options.length > 1 && !e.options[0].value) e.selectedIndex = 1; });
          $('login').hidden = true; $('pick').hidden = false;
        });
      })
      .catch(function (e) { $('msg').textContent = e.message || 'تعذّر الدخول'; });
  };
  $('open').onclick = function () {
    var v = [$('grade').value, $('subject').value, $('room').value];
    if (!v[0] || !v[1] || !v[2]) { $('msg').textContent = 'حدد الصف والمادة والقاعة'; return; }
    location.href = '/nfc/attendance?class=' + encodeURIComponent(v[0]) + '&subject=' + encodeURIComponent(v[1]) + '&room=' + encodeURIComponent(v[2]);
  };
})();
