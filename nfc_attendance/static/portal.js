(function () {
  'use strict';
  var video = $('#cam'), msg = $('#modeMsg');
  var stream = null, timer = null, nfcStop = null, lastUid = '', lastAt = 0, run = 0;
  var frame = document.createElement('canvas');

  function record(uid) {
    var now = Date.now(), same = uid === lastUid && now - lastAt < 3000;
    lastUid = uid; lastAt = now;
    if (same) return; // البطاقة ما زالت أمام الكاميرا/الهاتف
    api('/api/portal-scan', { method: 'POST', body: { uid: uid } })
      .then(function (r) { showResult(r, uid); })
      .catch(function (e) { beep(false); show('dup', statusHead(false) + note(esc(e.message))); });
  }
  function stop() {
    run++;
    clearTimeout(timer);
    if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
    stream = null; video.hidden = true;
    if (nfcStop) nfcStop.abort();
    nfcStop = null;
  }
  function tick() {
    if (!stream) return;
    if (video.readyState === video.HAVE_ENOUGH_DATA) {
      frame.width = video.videoWidth; frame.height = video.videoHeight;
      var x = frame.getContext('2d', { willReadFrequently: true });
      x.drawImage(video, 0, 0);
      var d = x.getImageData(0, 0, frame.width, frame.height);
      var code = window.jsQR(d.data, d.width, d.height);
      var m = code && /^(?:EF:([0-9A-F]{4,32})|(EFS:\d+\.[0-9A-F]{16}))$/.exec(code.data);
      if (m) record(m[1] || m[2]);
    }
    timer = setTimeout(tick, 200);
  }
  function select(id) {
    stop();
    $('#modeQr').setAttribute('aria-pressed', String(id === 'qr'));
    $('#modeNfc').setAttribute('aria-pressed', String(id === 'nfc'));
    $('#modeQr').classList.toggle('ghost', id !== 'qr');
    $('#modeNfc').classList.toggle('ghost', id !== 'nfc');
    $('#res').style.minHeight = '30vh'; // تبقى النتيجة ظاهرة تحت الكاميرا على الجوال
    return run;
  }
  $('#modeQr').addEventListener('click', function () {
    var mine = select('qr');
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { msg.textContent = 'الكاميرا غير متاحة، افتح الصفحة عبر https'; return; }
    msg.textContent = 'وجّه الكاميرا إلى رمز QR';
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false }).then(function (s) {
      if (mine !== run) { s.getTracks().forEach(function (t) { t.stop(); }); return; }
      stream = s; video.srcObject = s; video.hidden = false; tick();
      return video.play();
    }).catch(function () {
      if (mine !== run) return;
      stop(); msg.textContent = 'تعذّر تشغيل الكاميرا، اسمح للموقع باستخدامها';
    });
  });
  $('#modeNfc').addEventListener('click', function () {
    select('nfc');
    if (!('NDEFReader' in window)) { msg.textContent = 'هذا الجهاز لا يقرأ NFC من المتصفح. قرّب البطاقة من القارئ الخارجي، أو اختر QR.'; return; }
    var ctl = new AbortController(), rd = new NDEFReader();
    nfcStop = ctl;
    rd.onreading = function (ev) {
      var uid = String(ev.serialNumber || '').replace(/[^0-9a-f]/gi, '').toUpperCase();
      if (uid.length >= 4) record(uid);
    };
    rd.onreadingerror = function () { beep(false); msg.textContent = 'تعذّرت قراءة البطاقة'; };
    rd.scan({ signal: ctl.signal }).then(function () { msg.textContent = 'قرّب البطاقة من ظهر الهاتف'; })
      .catch(function (e) { if (e.name !== 'AbortError') msg.textContent = 'تعذّر تشغيل NFC، فعّله واسمح للموقع باستخدامه'; });
  });
  $('#lesson').addEventListener('click', function () {
    var b = this; b.disabled = true;
    api('/api/my/lesson', { method: 'POST', body: {} })
      .then(function (r) { showResult(r, ''); })
      .catch(function (e) { msg.textContent = e.message; })
      .then(function () { b.disabled = false; });
  });
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState !== 'visible' && stream) { stop(); $('#modeQr').setAttribute('aria-pressed', 'false'); msg.textContent = 'اضغط QR لإعادة تشغيل الكاميرا'; }
  });
})();
