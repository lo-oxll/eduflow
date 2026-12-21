/* على الهاتف: العرض الافتراضي 50% (عرض 792)، وعلى iOS منع التكبير التلقائي عند الكتابة. */
(function () {
  if (Math.min(screen.width, screen.height) >= 600) return;
  var m = document.querySelector('meta[name="viewport"]');
  if (!m) return;
  var scale = (screen.width / 792).toFixed(3);
  var c = 'width=792';
  // iOS يحترم maximum-scale لمنع تكبير الحقول ويبقى التكبير بالإصبعين متاحاً
  if (/iPhone|iPod/.test(navigator.userAgent)) c += ', initial-scale=' + scale + ', maximum-scale=' + scale;
  m.setAttribute('content', c);
})();
