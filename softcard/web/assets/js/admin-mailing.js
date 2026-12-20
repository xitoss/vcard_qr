/*
 * Softcard admin panel - emails to all users: the editor (/emails/<id>), with a
 * preview made by the server, and the progress page, which keeps itself fresh.
 * Unsaved text is kept in this browser, because a login ends after 12 hours.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  if (document.querySelector('[data-refresh]')) setTimeout(function () { window.location.replace(window.location.pathname); }, 20000);

  // Links in the preview open in a new tab, not inside the frame.
  document.querySelectorAll('.mailing-view').forEach(function (frame) {
    function links() {
      frame.contentDocument.addEventListener('click', function (e) {
        var a = e.target.closest('a');
        if (!a) return;
        e.preventDefault();
        if (/^https?:/.test(a.href)) window.open(a.href, '_blank', 'noopener');
      });
    }
    frame.addEventListener('load', links);
    if (frame.contentDocument && frame.contentDocument.readyState === 'complete' && frame.contentDocument.body.children.length) links();
  });

  var form = $('mailing-form');
  if (!form) return;
  var fields = form.elements, view = $('mailing-view'), KEY = 'softcard-mailing-' + form.getAttribute('data-id');
  var NAMES = ['subject', 'body'];
  function values() { var v = {}; NAMES.forEach(function (n) { v[n] = fields[n].value; }); return v; }

  // ------------------------------------------------------------- preview
  var timer = null, asked = 0;
  function preview() {
    var mine = ++asked, data = new FormData(), v = values();
    data.append('csrf', fields.csrf.value);
    data.append('kind', form.getAttribute('data-kind'));
    NAMES.forEach(function (n) { data.append(n, v[n]); });
    fetch('/emails/preview', { method: 'POST', body: data }).then(function (r) {
      if (r.redirected || r.status === 403) throw new Error('Your login has ended. Copy your text, then load this page again.');
      if (!r.ok) throw new Error('The preview is not available.');
      return r.text();
    }).then(function (html) {
      if (mine !== asked || !view.contentDocument) return;
      // Only the body is replaced, so the frame keeps its place. Scripts can't run in it (see admin_mailings.as_email).
      view.contentDocument.body.innerHTML = new DOMParser().parseFromString(html, 'text/html').body.innerHTML;
      $('preview-status').textContent = '';
    }).catch(function (e) { if (mine === asked) $('preview-status').textContent = e.message; });
  }

  // ------------------------------------------------------ unsaved changes
  var dirty = form.hasAttribute('data-unsaved');
  function keep() { try { localStorage.setItem(KEY, JSON.stringify(values())); } catch (e) { /* storage is full or blocked */ } }
  function forget() { try { localStorage.removeItem(KEY); } catch (e) { /* as above */ } }
  function changed() {
    dirty = true;
    clearTimeout(timer);
    timer = setTimeout(function () { keep(); preview(); }, 400);
  }
  form.addEventListener('input', changed);
  form.addEventListener('submit', function () { clearTimeout(timer); keep(); dirty = false; });
  window.addEventListener('beforeunload', function (e) { if (dirty) e.preventDefault(); });
  if (dirty) view.addEventListener('load', preview, { once: true });

  var kept = null;
  try { kept = JSON.parse(localStorage.getItem(KEY)); } catch (e) { /* as above */ }
  if (kept && !dirty) {
    if (NAMES.every(function (n) { return String(kept[n] || '').trim() === fields[n].value.trim(); })) forget();
    else $('mailing-backup').hidden = false;
  }
  $('backup-use').addEventListener('click', function () {
    NAMES.forEach(function (n) { if (typeof kept[n] === 'string') fields[n].value = kept[n]; });
    $('mailing-backup').hidden = true;
    changed();
  });
  $('backup-drop').addEventListener('click', function () { forget(); $('mailing-backup').hidden = true; });

  window.markdownTools($('m-body'), changed);
})();
