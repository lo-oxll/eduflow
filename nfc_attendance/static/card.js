(function () {
  'use strict';
  // CR80 (85.6 × 54 mm) at ~300 dpi
  var W = 1011, H = 638, MM_W = 85.6, MM_H = 54;
  var $ = function (s) { return document.querySelector(s); };
  var dlg = $('#cardDlg'), student = null, photo = null;

  function year() {
    var d = new Date(), y = d.getMonth() >= 7 ? d.getFullYear() : d.getFullYear() - 1;
    return y + '-' + (y + 1);
  }
  function page() {
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, W, H);
    return c;
  }
  // يصغّر الخط حتى يتسع النص دون قصّه
  function text(x, str, px, py, max, size, weight) {
    do { x.font = weight + ' ' + size + 'px Tahoma, Arial, sans-serif'; size -= 2; }
    while (x.measureText(str).width > max && size > 16);
    x.fillText(str, px, py, max);
  }
  function front(img, yr) {
    var c = page(), x = c.getContext('2d');
    x.fillStyle = '#111'; x.fillRect(0, 0, W, 90);
    x.direction = 'rtl'; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.fillStyle = '#fff'; text(x, $('#cardSchool').value.trim(), W / 2, 46, W - 80, 44, 'bold');
    var bw = 330, bh = 430, bx = W - bw - 50, by = 140;
    var s = Math.max(bw / img.width, bh / img.height);
    var sw = bw / s, sh = bh / s;
    x.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, bx, by, bw, bh);
    x.fillStyle = '#111'; x.textAlign = 'right';
    var right = bx - 40, max = right - 40;
    text(x, student.name || '', right, 220, max, 58, 'bold');
    text(x, 'الصف: ' + (student.class_name || '—'), right, 360, max, 44, 'normal');
    x.direction = 'rtl';
    text(x, 'السنة الدراسية: ' + yr, right, 460, max, 40, 'normal');
    return c;
  }
  function back() {
    var c = page(), x = c.getContext('2d');
    var q = qrcode(0, 'M'); q.addData('EF:' + student.uid); q.make();
    var n = q.getModuleCount(), m = Math.floor(540 / n), size = m * n;
    var ox = Math.round((W - size) / 2), oy = Math.round((H - size) / 2);
    x.fillStyle = '#000';
    for (var r = 0; r < n; r++) for (var k = 0; k < n; k++) if (q.isDark(r, k)) x.fillRect(ox + k * m, oy + r * m, m, m);
    return c;
  }
  function build(img, yr) {
    var doc = new window.jspdf.jsPDF({ orientation: 'landscape', unit: 'mm', format: [MM_W, MM_H] });
    doc.addImage(front(img, yr).toDataURL('image/jpeg', 0.92), 'JPEG', 0, 0, MM_W, MM_H);
    doc.addPage([MM_W, MM_H], 'landscape');
    doc.addImage(back().toDataURL('image/png'), 'PNG', 0, 0, MM_W, MM_H);
    return doc;
  }

  window.openCard = function (s) {
    student = s; photo = null;
    $('#cardWho').textContent = s.name + ' — ' + (s.class_name || '');
    $('#cardPhoto').value = ''; $('#cardSchool').value = s.school_name || ''; $('#cardMsg').textContent = '';
    $('#cardYear').value = $('#cardYear').value || year();
    $('#cardMake').disabled = true;
    dlg.showModal();
  };
  $('#cardPhoto').addEventListener('change', function () {
    var f = this.files[0];
    photo = null; $('#cardMake').disabled = true; $('#cardMsg').textContent = '';
    if (!f) return;
    if (!/^image\//.test(f.type) || f.size > 10 * 1024 * 1024) { $('#cardMsg').textContent = 'اختر صورة أقل من 10 ميغابايت'; return; }
    var img = new Image(); // CSP يسمح بصور data: وليس blob:
    var fr = new FileReader();
    fr.onload = function () {
      img.onload = function () { photo = img; $('#cardMake').disabled = false; };
      img.onerror = function () { $('#cardMsg').textContent = 'تعذّرت قراءة الصورة، جرّب JPG أو PNG'; };
      img.src = fr.result;
    };
    fr.readAsDataURL(f);
  });
  $('#cardMake').addEventListener('click', function () {
    var yr = $('#cardYear').value.trim();
    if (!photo || !yr || !$('#cardSchool').value.trim()) { $('#cardMsg').textContent = 'الصورة واسم المدرسة والسنة الدراسية مطلوبة'; return; }
    try { build(photo, yr).save('card-' + student.id + '.pdf'); dlg.close(); }
    catch (e) { $('#cardMsg').textContent = 'تعذّر إنشاء الملف'; console.error(e); }
  });
  $('#cardCancel').addEventListener('click', function () { dlg.close(); });
})();
