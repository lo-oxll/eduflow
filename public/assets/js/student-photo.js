(function () {
  'use strict';
  var portal = document.getElementById('portalSection');
  if (!portal) return;
  var box = document.createElement('section');
  box.className = 'section-card';
  box.innerHTML = '<h2 class="h2-student section-title"><i class="fas fa-id-card"></i> صورتي الشخصية للبطاقة</h2>' +
    '<img alt="صورتي الحالية" hidden style="width:132px;height:172px;object-fit:cover;border-radius:8px;display:block;margin-bottom:8px">' +
    '<label>اختر صورة شخصية واضحة<br><input type="file" accept="image/*"></label><p role="status"></p>';
  portal.insertBefore(box, portal.firstChild);
  var img = box.querySelector('img'), input = box.querySelector('input'), msg = box.querySelector('p'), loaded = false;

  function request(body) {
    return fetch('/nfc/api/my-photo', {
      method: body ? 'POST' : 'GET', credentials: 'same-origin',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error(j.error || 'تعذّر الاتصال بالخادم');
        return j;
      });
    });
  }
  function show(src) { img.src = src; img.hidden = false; }
  function load() {
    if (loaded || portal.style.display === 'none') return;
    loaded = true;
    request().then(function (r) { if (r.photo) show(r.photo); })
      .catch(function (e) { loaded = false; msg.textContent = e.message; });
  }
  // قصّ وتصغير إلى مقاس صورة البطاقة قبل الرفع
  function shrink(src) {
    var w = 330, h = 430, c = document.createElement('canvas'); c.width = w; c.height = h;
    var s = Math.max(w / src.width, h / src.height), sw = w / s, sh = h / s, x = c.getContext('2d');
    x.fillStyle = '#fff'; x.fillRect(0, 0, w, h);
    x.drawImage(src, (src.width - sw) / 2, (src.height - sh) / 2, sw, sh, 0, 0, w, h);
    return c.toDataURL('image/jpeg', 0.85);
  }
  input.addEventListener('change', function () {
    var f = input.files[0];
    if (!f) return;
    if (!/^image\//.test(f.type) || f.size > 10 * 1024 * 1024) { msg.textContent = 'اختر صورة أقل من 10 ميغابايت'; return; }
    var fr = new FileReader(), pic = new Image();
    fr.onload = function () {
      pic.onload = function () {
        var data = shrink(pic);
        msg.textContent = 'جارٍ الرفع…';
        request({ photo: data }).then(function () { show(data); msg.textContent = 'تم حفظ الصورة'; })
          .catch(function (e) { msg.textContent = e.message; });
      };
      pic.onerror = function () { msg.textContent = 'تعذّرت قراءة الصورة، جرّب JPG أو PNG'; };
      pic.src = fr.result;
    };
    fr.readAsDataURL(f);
  });
  new MutationObserver(load).observe(portal, { attributes: true, attributeFilter: ['style'] });
  load();
})();
