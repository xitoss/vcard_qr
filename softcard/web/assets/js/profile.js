/*
 * Softcard - public profile (/p/<slug>) and 1.x card (/c/<id>) pages.
 *
 * "Save contact" is a plain link to the vCard, which iPhone opens as a contact.
 * Android browsers always download vCard files, and a website cannot open the
 * contact form itself (intent: links to it were tried on a phone and refused).
 * So on profiles a sheet offers two choices: download the contact, then tap
 * Open, or open the number in the phone app. 1.x cards show a hint.
 * On 1.x cards, iPadOS Safari (which reports a Mac user agent) is sent to the
 * vCard directly, as iPhone Safari is by the server.
 */
(function () {
  'use strict';
  var main = document.querySelector('[data-vcf]');
  if (!main) return;
  var vcf = main.getAttribute('data-vcf');
  var ua = navigator.userAgent;
  var isIPadOS = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1 && !/CriOS|FxiOS|EdgiOS/.test(ua);
  var isAndroid = /Android/i.test(ua);

  if (isIPadOS && main.hasAttribute('data-legacy')) {
    window.location.replace(vcf);
    return;
  }
  if (isAndroid) {
    if (main.hasAttribute('data-legacy')) {
      document.getElementById('save-btn').href = vcf + '?download=1';
      var hint = document.getElementById('android-hint');
      if (hint) hint.hidden = false;
    }
    var sheet = document.getElementById('save-sheet');
    if (sheet && typeof sheet.showModal === 'function') {
      var step = function (n) {
        sheet.querySelectorAll('[data-step]').forEach(function (el) { el.hidden = el.getAttribute('data-step') !== n; });
      };
      document.querySelectorAll('[data-save]').forEach(function (a) {
        a.addEventListener('click', function (e) { e.preventDefault(); step('1'); sheet.showModal(); });
      });
      document.getElementById('sheet-get').addEventListener('click', function () { step('2'); });
      document.getElementById('sheet-close').addEventListener('click', function () { sheet.close(); });
      sheet.addEventListener('click', function (e) { if (e.target === sheet) sheet.close(); });   // the backdrop
    }
  }

  // Once the main "Save contact" button scrolls away, keep one docked at the bottom.
  var dock = document.getElementById('dock');
  var saveBtn = document.getElementById('save-btn');
  if (dock && saveBtn && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      var away = !entries[0].isIntersecting && entries[0].boundingClientRect.top < 0;
      dock.hidden = false;
      dock.classList.toggle('show', away);
    }).observe(saveBtn);
  }

  var share = document.getElementById('share-btn');
  var toast = document.getElementById('toast');
  function say(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.hidden = false;
    clearTimeout(say.t);
    say.t = setTimeout(function () { toast.hidden = true; }, 2600);
  }
  if (share) {
    var url = main.getAttribute('data-url') || window.location.href;
    share.addEventListener('click', function () {
      if (navigator.share) {
        navigator.share({ title: main.getAttribute('data-name') || document.title, url: url }).catch(function () {});
      } else if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(function () { say('Link copied'); }, function () { say(url); });
      } else {
        say(url);
      }
    });
  }
})();
