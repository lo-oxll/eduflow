(function () {
  'use strict';
  // 80 × 50 mm at 300 dpi = 945 × 591 px. التصميم مرسوم بعرض W ويُصغَّر إلى الناتج
  var PX_W = 945, PX_H = 591, MM_W = 80, MM_H = 50;
  var W = 1011, K = PX_W / W, H = PX_H / K;
  var $ = function (s) { return document.querySelector(s); };
  var dlg = $('#cardDlg'), student = null, photo = null;

  function year() {
    var d = new Date(), y = d.getMonth() >= 7 ? d.getFullYear() : d.getFullYear() - 1;
    return y + '-' + (y + 1);
  }
  function page() {
    var c = document.createElement('canvas'); c.width = PX_W; c.height = PX_H;
    var x = c.getContext('2d'); x.scale(K, K); x.fillStyle = '#fff'; x.fillRect(0, 0, W, H);
    return c;
  }
  // يصغّر الخط حتى يتسع النص دون قصّه
  function text(x, str, px, py, max, size, weight) {
    do { x.font = weight + ' ' + size + 'px Tahoma, Arial, sans-serif'; size -= 2; }
    while (x.measureText(str).width > max && size > 16);
    x.fillText(str, px, py, max);
  }
  var NAVY = '#0b1f3a', GOLD = '#c8a24a', GREY = '#6b7280';
  function rounded(x, px, py, w, h, r) {
    x.beginPath(); x.moveTo(px + r, py);
    x.arcTo(px + w, py, px + w, py + h, r); x.arcTo(px + w, py + h, px, py + h, r);
    x.arcTo(px, py + h, px, py, r); x.arcTo(px, py, px + w, py, r); x.closePath();
  }
  function frame(title, footer) {
    var c = page(), x = c.getContext('2d');
    x.direction = 'rtl'; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.fillStyle = NAVY; x.fillRect(0, 0, W, 118); x.fillRect(0, H - 58, W, 58);
    x.fillStyle = GOLD; x.fillRect(0, 118, W, 8);
    x.fillStyle = '#fff'; text(x, title, W / 2, 60, W - 100, 48, 'bold');
    x.fillStyle = GOLD; text(x, footer, W / 2, H - 29, W - 100, 28, 'bold');
    return c;
  }
  function front(img, yr) {
    var c = frame($('#cardSchool').value.trim(), 'بطاقة طالب'), x = c.getContext('2d');
    var bw = 290, bh = 378, bx = W - bw - 48, by = 160;
    var s = Math.max(bw / img.width, bh / img.height), sw = bw / s, sh = bh / s;
    x.save(); rounded(x, bx, by, bw, bh, 22); x.clip();
    x.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, bx, by, bw, bh);
    x.restore();
    rounded(x, bx, by, bw, bh, 22); x.lineWidth = 6; x.strokeStyle = GOLD; x.stroke();
    var right = bx - 44, max = right - 48;
    x.textAlign = 'right';
    x.fillStyle = NAVY; text(x, student.name || '', right, 205, max, 56, 'bold');
    x.fillStyle = GOLD; x.fillRect(right - 120, 252, 120, 6);
    [['الصف والشعبة', student.class_name || '—', 305], ['السنة الدراسية', yr, 438]].forEach(function (f) {
      x.fillStyle = GREY; text(x, f[0], right, f[2], max, 28, 'normal');
      x.fillStyle = NAVY; text(x, f[1], right, f[2] + 52, max, 42, 'bold');
    });
    return c;
  }
  function back() {
    var c = frame($('#cardSchool').value.trim(), 'عند العثور على البطاقة تُسلَّم إلى إدارة المدرسة'), x = c.getContext('2d');
    var q = qrcode(0, 'M'); q.addData(student.qr); q.make();
    var n = q.getModuleCount(), m = Math.floor(350 / n), size = m * n;
    var ox = Math.round((W - size) / 2), oy = 150;
    x.fillStyle = '#000';
    for (var r = 0; r < n; r++) for (var k = 0; k < n; k++) if (q.isDark(r, k)) x.fillRect(ox + k * m, oy + r * m, m, m);
    x.fillStyle = NAVY; text(x, student.name || '', W / 2, 542, W - 100, 34, 'bold');
    return c;
  }
  function build(img, yr, into) {
    var doc = into || new window.jspdf.jsPDF({ orientation: 'landscape', unit: 'mm', format: [MM_W, MM_H] });
    if (into) doc.addPage([MM_W, MM_H], 'landscape');
    doc.addImage(front(img, yr).toDataURL('image/jpeg', 0.92), 'JPEG', 0, 0, MM_W, MM_H);
    doc.addPage([MM_W, MM_H], 'landscape');
    doc.addImage(back().toDataURL('image/png'), 'PNG', 0, 0, MM_W, MM_H);
    return doc;
  }

  function showDialog(note) {
    $('#cardWho').textContent = student.name + ' — ' + (student.class_name || '');
    $('#cardPhoto').value = ''; $('#cardMsg').textContent = note;
    $('#cardMake').disabled = !photo;
    if (!dlg.open) dlg.showModal();
  }
  function make() {
    build(photo, $('#cardYear').value.trim()).save('card-' + student.id + '.pdf');
  }
  // صورة الطالب من بوابته: إن وُجدت يُنزَّل PDF مباشرة، وإلا تُطلب من المدرسة
  window.openCard = function (s) {
    student = s; photo = null;
    $('#cardSchool').value = s.school_name || '';
    $('#cardYear').value = $('#cardYear').value || year();
    api('/api/students/' + encodeURIComponent(s.id) + '/photo').then(function (r) {
      if (student !== s) return;
      if (!r.photo) { showDialog('الطالب لم يرفع صورته بعد، اختر صورة'); return; }
      var img = new Image();
      img.onload = function () {
        if (student !== s) return;
        photo = img;
        if (!$('#cardSchool').value.trim()) { showDialog('أدخل اسم المدرسة'); return; }
        try { make(); } catch (e) { console.error(e); showDialog('تعذّر إنشاء الملف'); }
      };
      img.onerror = function () { showDialog('صورة الطالب تالفة، اختر صورة'); };
      img.src = r.photo;
    }).catch(function (e) { console.error(e); showDialog('تعذّر جلب صورة الطالب، اخترها يدوياً'); });
  };
  function load(src) {
    return new Promise(function (ok, fail) {
      var img = new Image();
      img.onload = function () { ok(img); }; img.onerror = fail; img.src = src;
    });
  }
  // ملف واحد لعدة طلاب (صفحتان لكل طالب)؛ من لا صورة له يُتخطّى ويُذكر اسمه
  window.buildCards = async function (list, yr, progress) {
    var doc = null, skipped = [];
    for (var i = 0; i < list.length; i++) {
      progress(i + 1, list.length);
      var r = await api('/api/students/' + encodeURIComponent(list[i].id) + '/photo');
      if (!r.photo) { skipped.push(list[i].name); continue; }
      var img = await load(r.photo);
      student = list[i];
      $('#cardSchool').value = student.school_name || '';
      doc = build(img, yr, doc);
    }
    if (doc) doc.save('qr-cards.pdf');
    return skipped;
  };
  window.academicYear = year;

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
    try { make(); dlg.close(); }
    catch (e) { $('#cardMsg').textContent = 'تعذّر إنشاء الملف'; console.error(e); }
  });
  $('#cardCancel').addEventListener('click', function () { dlg.close(); });
})();
