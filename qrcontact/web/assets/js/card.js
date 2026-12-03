/*
 * QR Contact - contact page (/c/<id>).
 *
 * iPhone Safari never sees this page: the server sends the vCard directly and
 * iOS shows the contact card. iPadOS Safari reports a Mac user agent, so it is
 * detected here and sent to the vCard. Android browsers always download vCard
 * files, so the button asks for a named download and a hint explains the
 * single "Open" tap that imports the contact (photo included).
 */
(function () {
  'use strict';
  var main = document.querySelector('[data-vcf]');
  if (!main) return;
  var vcf = main.getAttribute('data-vcf');
  var ua = navigator.userAgent;
  var isIPadOS = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1 && !/CriOS|FxiOS|EdgiOS/.test(ua);
  var isAndroid = /Android/i.test(ua);

  if (isIPadOS) {
    window.location.replace(vcf);
    return;
  }
  if (isAndroid) {
    document.getElementById('save-btn').href = vcf + '?download=1';
    document.getElementById('android-hint').hidden = false;
  }
})();
