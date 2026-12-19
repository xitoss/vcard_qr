/*
 * Softcard - public profile (/p/<slug>) and 1.x card (/c/<id>) pages.
 *
 * "Save contact" is a plain link to the vCard, which iPhone opens as a contact.
 * On Android, profiles replace that link with an intent that asks for the
 * phone's own "new contact" screen; if the browser can't open it, it goes to
 * the vCard instead. 1.x cards download the vCard and show a hint.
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

  // Android's "insert contact" intent, filled from the link's data-* attributes.
  function contactIntent(a) {
    var extras = [['name', 'name'], ['phone', 'phone'], ['email', 'email'], ['company', 'company'],
                  ['job_title', 'title'], ['postal', 'address'], ['notes', 'note']];
    var out = 'intent:#Intent;action=android.intent.action.INSERT;type=vnd.android.cursor.dir/raw_contact;';
    extras.forEach(function (x) {
      var value = a.getAttribute('data-' + x[1]);
      if (value) out += 'S.' + x[0] + '=' + encodeURIComponent(value) + ';';
    });
    return out + 'S.browser_fallback_url=' + encodeURIComponent(new URL(vcf, window.location.href).href) + ';end';
  }

  if (isIPadOS && main.hasAttribute('data-legacy')) {
    window.location.replace(vcf);
    return;
  }
  if (isAndroid) {
    document.querySelectorAll('[data-save]').forEach(function (a) { a.href = contactIntent(a); });
    if (main.hasAttribute('data-legacy')) {
      document.getElementById('save-btn').href = vcf + '?download=1';
      var hint = document.getElementById('android-hint');
      if (hint) hint.hidden = false;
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
