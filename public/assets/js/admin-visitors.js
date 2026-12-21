/* بطاقة الزوار في لوحة مدير النظام، تتحدث كل 30 ثانية. */
(function () {
  'use strict';
  function load() {
    var token = localStorage.getItem('token');
    fetch('/api/admin/visitors', { credentials: 'same-origin', headers: token ? { Authorization: 'Bearer ' + token } : {} })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        document.getElementById('visitorsTotal').textContent = j.total;
        document.getElementById('visitorsOnline').textContent = j.online;
      })
      .catch(function () {
        document.getElementById('visitorsTotal').textContent = '—';
        document.getElementById('visitorsOnline').textContent = '—';
      });
  }
  load();
  setInterval(load, 30000);
})();
