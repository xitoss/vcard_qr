/*
 * Softcard - the public job page (/jobs/<words>-<number>): "Report this job".
 * The application form is added in apply.js.
 */
(function () {
  'use strict';

  async function post(url, body) {
    var res;
    try {
      res = await fetch(url, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(body)
      });
    } catch (e) {
      return { error: 'No connection. Check your internet, then try again.' };
    }
    if (res.ok) return { ok: await res.json().catch(function () { return {}; }) };
    var data = await res.json().catch(function () { return null; });
    return data && data.error ? data : { error: 'Something went wrong. Please try again.' };
  }
  window.SoftcardJob = { post: post };

  var dialog = document.getElementById('report-dialog'), open = document.getElementById('report-open');
  if (!dialog || !open) return;
  var form = document.getElementById('report-form'), error = document.getElementById('report-error');
  var send = document.getElementById('report-send');
  open.addEventListener('click', function () {
    error.hidden = true;
    if (dialog.showModal) dialog.showModal(); else dialog.setAttribute('open', '');
  });
  dialog.querySelectorAll('[data-close]').forEach(function (b) { b.addEventListener('click', function () { dialog.close(); }); });
  form.addEventListener('submit', async function (e) {
    e.preventDefault();
    var reason = (form.querySelector('[name="reason"]:checked') || {}).value;
    if (!reason) { error.textContent = 'Choose what is wrong with this job.'; error.hidden = false; return; }
    send.disabled = true;
    var r = await post(form.getAttribute('data-url'), { reason: reason, details: form.elements.details.value });
    send.disabled = false;
    if (r.error) { error.textContent = r.error; error.hidden = false; return; }
    form.querySelector('.modal-body').innerHTML = '';
    var p = document.createElement('p');
    p.textContent = r.ok.again ? 'You already reported this job. Thank you.' : 'Thank you. Softcard will check this job.';
    form.querySelector('.modal-body').appendChild(p);
    send.hidden = true;
  });
})();
