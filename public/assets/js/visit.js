/* عدّاد الزوار: معرّف عشوائي لكل متصفح، ونبضة كل دقيقة ما دامت الصفحة ظاهرة. */
(function () {
  'use strict';
  var id = '';
  try { id = localStorage.getItem('eduflow_vid') || ''; } catch (e) {}
  if (!id) {
    id = Date.now().toString(36) + Math.random().toString(36).slice(2, 12);
    try { localStorage.setItem('eduflow_vid', id); } catch (e) {}
  }
  function ping() {
    if (document.visibilityState === 'hidden') return;
    fetch('/api/public/visit', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: id })
    }).catch(function () {});
  }
  ping();
  setInterval(ping, 60000);
  document.addEventListener('visibilitychange', ping);
})();
