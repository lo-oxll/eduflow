(function () {
  'use strict';
  var $ = function (s) { return document.querySelector(s); };
  var BASE = location.pathname.replace(/\/phone\/?$/, '');
  var LS_R = 'nfc_phone_reader', LS_K = 'nfc_phone_key';
  var reader = null, wake = null, lastUid = '', lastAt = 0, resetT = null, started = false;

  function lsGet(k) { try { return localStorage.getItem(k) || ''; } catch (e) { return ''; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function lsDel(k) { try { localStorage.removeItem(k); } catch (e) {} }

  function badge(txt, ok) { var b = $('#ps'); b.textContent = txt; b.className = 'badge ' + (ok ? 'ok' : 'bad'); }
  function beep(ok) {
    try {
      var a = new (window.AudioContext || window.webkitAudioContext)(), o = a.createOscillator(), g = a.createGain();
      o.connect(g); g.connect(a.destination); o.frequency.value = ok ? 880 : 220; g.gain.value = 0.1;
      o.start(); o.stop(a.currentTime + (ok ? 0.15 : 0.4));
    } catch (e) {}
    try { if (navigator.vibrate) navigator.vibrate(ok ? 120 : [200, 80, 200]); } catch (e) {}
  }
  function show(cls, status, note, who) {
    var r = $('#res');
    r.className = 'big ' + cls;
    r.textContent = '';
    var s = document.createElement('div'); s.className = 'status'; s.textContent = status; r.appendChild(s);
    if (who) { var w = document.createElement('div'); w.className = 'who'; w.textContent = who; r.appendChild(w); }
    if (note) { var n = document.createElement('div'); n.className = 'note'; n.textContent = note; r.appendChild(n); }
    clearTimeout(resetT);
    resetT = setTimeout(idle, 5000);
  }
  function idle() {
    var r = $('#res');
    r.className = 'big';
    r.textContent = '';
    var s = document.createElement('div'); s.className = 'status'; s.textContent = started ? 'قرّب البطاقة' : 'جاهز'; r.appendChild(s);
    var n = document.createElement('div'); n.className = 'note';
    n.textContent = started ? 'قرّب البطاقة من ظهر الهاتف…' : 'اضغط «بدء القراءة»';
    r.appendChild(n);
  }

  // Web NFC يعيد الرقم بصيغة 04:a1:b2:… ؛ الخادم يقبل HEX كبيراً بلا فواصل (4–32 خانة)
  function normUid(sn) { return String(sn || '').replace(/[^0-9a-fA-F]/g, '').toUpperCase(); }
  window.__normUid = normUid;

  function creds() { return { r: lsGet(LS_R), k: lsGet(LS_K) }; }
  function dev(path, opts) {
    var c = creds();
    opts = opts || {};
    opts.headers = Object.assign({ 'Content-Type': 'application/json', 'X-Device-Key': c.k }, opts.headers || {});
    return fetch(BASE + path, opts).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (j) {
        if (!res.ok) { var e = new Error(j.error || ('HTTP ' + res.status)); e.status = res.status; throw e; }
        return j;
      });
    });
  }

  var LABELS = {
    ok: ['ok', 'تم تسجيل الحضور'], exit_ok: ['ok', 'تم تسجيل الخروج'],
    teacher_in: ['ok', 'تم فتح الحصة'], teacher_out: ['ok', 'تم إغلاق الحصة'],
    dup: ['dup', 'الحضور مسجّل مسبقاً'], done: ['dup', 'الحضور والخروج مسجّلان اليوم'],
    too_early: ['dup', 'الحصة مفتوحة — الخروج لاحقاً'], wrong_class: ['dup', 'البطاقة لصف آخر'],
    no_session: ['dup', 'لم يسجّل المعلم دخوله بعد'], no_class: ['dup', 'الطالب غير مرتبط بصف'],
    class_busy: ['dup', 'القاعة مشغولة بحصة'], need_subject: ['dup', 'اختر المادة من شاشة الحضور'],
    held: ['dup', 'صفحة ربط البطاقات مفتوحة — لم يُسجَّل الحضور'], unknown: ['bad', 'بطاقة غير معروفة']
  };

  function showResult(res, uid) {
    var r = (res && res.result) || {};
    if (res && res.duplicate) { return; }
    if (r.error) { beep(false); show('bad', 'تعذّر التسجيل', r.error); return; }
    var st = r.status || (res && res.code === 200 ? 'ok' : '');
    var l = LABELS[st] || ['dup', st || 'تمت القراءة'];
    var p = r.student || r.teacher || {};
    beep(l[0] === 'ok');
    show(l[0], l[1], st === 'unknown' ? ('UID: ' + uid) : '', p.name || '');
  }

  function send(uid) {
    var c = creds();
    var id = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : (Date.now() + '-' + Math.random().toString(16).slice(2));
    dev('/api/device/scan', { method: 'POST', body: JSON.stringify({ uid: uid, reader_key: c.r, scan_id: id }) })
      .then(function (res) { showResult(res, uid); })
      .catch(function (e) {
        beep(false);
        if (e.status === 401) { show('bad', 'مفتاح الجهاز غير صحيح', 'أعد تسجيل الهاتف'); }
        else { show('bad', 'تعذّر الإرسال', e.message || 'تحقق من الاتصال'); }
      });
  }

  var stream = null, frame = document.createElement('canvas'), scanT = null;
  function stopCam() {
    clearTimeout(scanT);
    if (stream) { stream.getTracks().forEach(function (t) { t.stop(); }); }
    stream = null; $('#cam').hidden = true; $('#qr').textContent = 'مسح QR بالكاميرا';
  }
  function tick() {
    if (!stream) return;
    var v = $('#cam');
    if (v.readyState === v.HAVE_ENOUGH_DATA) {
      frame.width = v.videoWidth; frame.height = v.videoHeight;
      var x = frame.getContext('2d', { willReadFrequently: true });
      x.drawImage(v, 0, 0);
      var d = x.getImageData(0, 0, frame.width, frame.height);
      var code = window.jsQR(d.data, d.width, d.height);
      var m = code && /^(?:EF:([0-9A-F]{4,32})|(EFS:\d+\.[0-9A-F]{16}))$/.exec(code.data);
      if (m) { accept(m[1] || m[2]); }
    }
    scanT = setTimeout(tick, 200);
  }
  var opening = false;
  function toggleCam() {
    if (stream) { stopCam(); return; }
    if (opening) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { show('bad', 'الكاميرا غير متاحة', 'افتح الصفحة في Safari أو Chrome عبر https'); return; }
    opening = true;
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false }).then(function (s) {
      opening = false; stream = s; var v = $('#cam'); v.srcObject = s; v.hidden = false;
      $('#qr').textContent = 'إيقاف الكاميرا'; lockScreen(); tick();
      return v.play();
    }).catch(function (e) {
      opening = false; stopCam();
      show('bad', 'تعذّر تشغيل الكاميرا', e && e.name === 'NotAllowedError' ? 'اسمح للموقع باستخدام الكاميرا' : '');
    });
  }
  document.addEventListener('visibilitychange', function () { if (document.visibilityState !== 'visible') { stopCam(); } });

  function onReading(ev) {
    accept(normUid(ev && ev.serialNumber));
  }
  function accept(uid) {
    if (uid.length < 4) { beep(false); show('bad', 'لم يُقرأ رقم البطاقة', 'جرّب مرة أخرى'); return; }
    var now = Date.now();
    if (uid === lastUid && now - lastAt < 3000) { lastAt = now; return; } // الهاتف يكرر الحدث ما دامت البطاقة ملاصقة
    lastUid = uid; lastAt = now;
    send(uid);
  }

  function lockScreen() {
    try {
      if (navigator.wakeLock) {
        navigator.wakeLock.request('screen').then(function (w) { wake = w; }).catch(function () {});
      }
    } catch (e) {}
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible' && started) { lockScreen(); }
  });

  function startScan() {
    if (!('NDEFReader' in window)) {
      show('bad', 'غير مدعوم', 'قراءة NFC من المتصفح تعمل على Chrome في أندرويد فقط (عبر HTTPS). آيفون غير مدعوم.');
      return;
    }
    try {
      reader = new NDEFReader();
      reader.scan().then(function () {
        started = true;
        reader.onreading = onReading;
        reader.onreadingerror = function () { beep(false); show('bad', 'تعذّرت قراءة البطاقة', 'نوع البطاقة قد لا يدعمه المتصفح'); };
        lockScreen();
        $('#start').textContent = 'القراءة تعمل';
        $('#start').disabled = true;
        idle();
      }).catch(function (e) {
        var denied = e && e.name === 'NotAllowedError';
        show('bad', denied ? 'تم رفض إذن NFC' : 'تعذّر تشغيل القراءة',
          denied ? 'اسمح للموقع باستخدام NFC وفعّل NFC من إعدادات الهاتف' : (e && e.message) || '');
      });
    } catch (e) {
      show('bad', 'تعذّر تشغيل القراءة', (e && e.message) || '');
    }
  }

  function ping() {
    var c = creds();
    if (!c.r || !c.k) { return Promise.reject(new Error('بيانات التسجيل ناقصة')); }
    return dev('/api/device/ping?reader_key=' + encodeURIComponent(c.r));
  }

  function showReady(j) {
    $('#setup').hidden = true;
    $('#ready').hidden = false;
    $('#rinfo').textContent = 'القارئ: ' + creds().r + (j && j.linked ? ' — الصف: ' + (j.class_name || '—') : ' — غير مربوط بقاعة');
    badge(j && j.linked ? 'الهاتف متصل' : 'غير مربوط', !!(j && j.linked));
    if (!(j && j.linked)) {
      show('dup', 'غير مربوط بقاعة', 'عرّف هذا الاسم من صفحة «القاعات والقرّاء» ثم أعد المحاولة');
    }
  }

  function showSetup(msg) {
    $('#ready').hidden = true;
    $('#setup').hidden = false;
    $('#rk').value = creds().r;
    $('#regmsg').textContent = msg || '';
    badge('غير مسجّل', false);
  }

  function register() {
    var r = $('#rk').value.trim(), k = $('#dk').value.trim();
    if (!r || !k) { $('#regmsg').textContent = 'أدخل اسم القارئ والمفتاح'; return; }
    lsSet(LS_R, r); lsSet(LS_K, k);
    $('#regmsg').textContent = 'جارٍ التحقق…';
    ping().then(function (j) { $('#dk').value = ''; showReady(j); })
      .catch(function (e) { lsDel(LS_K); $('#regmsg').textContent = e.status === 401 ? 'مفتاح الجهاز غير صحيح' : (e.message || 'تعذّر الاتصال'); });
  }

  function unregister() { lsDel(LS_R); lsDel(LS_K); location.reload(); }

  function init() {
    // رابط جاهز: /nfc/phone#r=<القارئ>&k=<المفتاح> — الجزء بعد # لا يُرسل للخادم، ويُمسح من الشريط
    if (location.hash.length > 1) {
      var p = new URLSearchParams(location.hash.slice(1));
      if (p.get('r') && p.get('k')) { lsSet(LS_R, p.get('r')); lsSet(LS_K, p.get('k')); }
      try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
    }
    $('#reg').addEventListener('click', register);
    $('#start').addEventListener('click', startScan);
    $('#qr').addEventListener('click', toggleCam);
    $('#unreg').addEventListener('click', unregister);
    if (!window.isSecureContext) { show('bad', 'يتطلب HTTPS', 'افتح الرابط عبر https'); }
    var c = creds();
    if (!c.r || !c.k) { showSetup(''); return; }
    ping().then(showReady).catch(function (e) {
      showSetup(e.status === 401 ? 'مفتاح الجهاز غير صحيح — أعد التسجيل' : (e.message || 'تعذّر الاتصال'));
    });
    setInterval(function () {
      if (document.visibilityState !== 'visible' || $('#ready').hidden) { return; }
      ping().then(function (j) { badge(j.linked ? 'الهاتف متصل' : 'غير مربوط', !!j.linked); })
        .catch(function () { badge('انقطع الاتصال', false); });
    }, 30000);
  }
  init();
})();
