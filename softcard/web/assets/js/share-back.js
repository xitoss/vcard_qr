/*
 * Softcard - "Share your details" on a public profile: the visitor sends their
 * name, phone or email and a short message to the owner of the profile
 * (POST /api/share-back/<slug>). Only loaded where the owner switched it on.
 */
(function () {
  'use strict';
  var open = document.getElementById('back-btn'), sheet = document.getElementById('back-sheet');
  if (!open || !sheet || typeof sheet.showModal !== 'function' || !window.fetch) return;
  var form = document.getElementById('back-form'), send = document.getElementById('back-send');
  var general = document.getElementById('back-error');
  document.getElementById('back').hidden = false;

  function step(n) {
    sheet.querySelectorAll('[data-step]').forEach(function (el) { el.hidden = el.getAttribute('data-step') !== n; });
  }
  function clear() {
    general.hidden = true;
    form.querySelectorAll('[data-error]').forEach(function (el) { el.hidden = true; });
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
  }
  function fail(message, field) {
    var err = field && form.querySelector('[data-error="' + field + '"]'), input = field && form.elements[field];
    if (!err || !input) { err = general; input = null; }
    err.textContent = message;
    err.hidden = false;
    if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); } else err.scrollIntoView({ block: 'nearest' });
  }

  open.addEventListener('click', function () { clear(); step('form'); sheet.showModal(); });
  sheet.addEventListener('click', function (e) {
    if (e.target === sheet && !form.elements.name.value && !form.elements.note.value) sheet.close();   // the backdrop
    if (e.target.closest('[data-back-close]')) sheet.close();
  });

  form.addEventListener('submit', async function (e) {
    e.preventDefault();
    if (send.disabled) return;
    clear();
    var body = { token: form.getAttribute('data-token') };
    ['name', 'phone', 'email', 'note', 'company_site'].forEach(function (key) { body[key] = form.elements[key].value; });
    var label = send.textContent;
    send.disabled = true;
    send.textContent = 'Sending…';
    var problem = null;
    try {
      var res = await fetch(form.getAttribute('data-url'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(body)
      });
      if (!res.ok) {
        problem = await res.json().catch(function () { return null; });
        if (!problem || !problem.error) problem = { error: 'Something went wrong. Please try again.' };
      }
    } catch (err) {
      problem = { error: 'No connection. Check your internet, then try again.' };
    }
    send.disabled = false;
    send.textContent = label;
    if (problem) { fail(problem.error, problem.field); return; }
    form.reset();
    step('sent');
  });
})();
