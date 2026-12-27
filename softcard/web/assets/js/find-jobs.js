/*
 * Softcard - Find jobs (/jobs): the filters open in a panel on a phone; empty fields are left out of the
 * address, so it stays short and readable.
 */
(function () {
  'use strict';
  var form = document.getElementById('find-form'), panel = document.getElementById('find-filters');
  if (!form || !panel) return;
  var openBtn = document.querySelector('[data-filters-open]');
  function setOpen(on) {
    panel.classList.toggle('is-open', on);
    document.body.classList.toggle('find-panel-open', on);
    if (openBtn) openBtn.setAttribute('aria-expanded', String(on));
    if (on) { var first = panel.querySelector('select, input'); if (first) first.focus(); }
  }
  if (openBtn) openBtn.addEventListener('click', function () { setOpen(true); });
  panel.querySelector('[data-filters-close]').addEventListener('click', function () { setOpen(false); if (openBtn) openBtn.focus(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && panel.classList.contains('is-open')) setOpen(false); });

  form.addEventListener('submit', function () {
    var neg = form.querySelector('input[type=checkbox][name=neg]');
    form.querySelectorAll('input[type=hidden][name=neg]').forEach(function (h) { h.disabled = !neg || neg.checked; });
    form.querySelectorAll('input[name], select[name]').forEach(function (el) {
      if (el.type === 'hidden' || el.type === 'checkbox') return;
      if (!el.value) el.disabled = true;           // no "?q=&where=&type=..." in the address
    });
    if (neg && neg.checked) neg.disabled = true;     // included is the default
  });
  // On a computer, a changed filter shows the jobs at once.
  panel.addEventListener('change', function (e) {
    if (window.matchMedia('(min-width: 900px)').matches && e.target.matches('select, input[type=checkbox]')) form.requestSubmit();
  });
})();
