/*
 * Softcard - the public job page (/jobs/<words>-<number>): "Report this job".
 * Also the application form: check the email, send, then "Check your email" or the tracking link.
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

/* The application form: check the email, send, then "Check your email" or the tracking link. */
(function () {
  'use strict';
  var form = document.getElementById('apply-form');
  if (!form || !window.SoftcardJob) return;
  var post = window.SoftcardJob.post;
  var general = document.getElementById('apply-error'), check = document.getElementById('apply-check');
  var next = document.getElementById('apply-next'), send = document.getElementById('apply-send');
  var ticket = '';

  function clear() {
    general.hidden = true;
    form.querySelectorAll('.field-error').forEach(function (el) { el.hidden = true; el.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
  }
  function fieldError(field, message) {
    var m = /^work_(\d+)_(title|company|from|to)$/.exec(field || '');
    var input = document.getElementById('a-' + field);
    var err = document.getElementById(m ? 'ae-work' : 'ae-' + field);
    if (m && input) input.closest('[data-work]').hidden = false;
    if (!err) { general.textContent = message; general.hidden = false; general.scrollIntoView({ block: 'nearest' }); return; }
    err.textContent = message;
    err.hidden = false;
    var target = input && input.matches('input, select, textarea') ? input : (input && input.querySelector('input')) || err;
    if (target.setAttribute) target.setAttribute('aria-invalid', 'true');
    if (target.focus) target.focus();
  }
  function busy(button, on) {
    if (on) { button.setAttribute('data-label', button.innerHTML); button.textContent = button.getAttribute('data-busy-text') || 'Please wait…'; }
    else if (button.hasAttribute('data-label')) button.innerHTML = button.getAttribute('data-label');
    button.disabled = on;
  }

  var addWork = document.getElementById('work-add');
  if (addWork) {
    addWork.addEventListener('click', function () {
      var hidden = form.querySelector('[data-work][hidden]');
      if (hidden) { hidden.hidden = false; hidden.querySelector('input').focus(); }
      if (!form.querySelector('[data-work][hidden]')) addWork.hidden = true;
    });
  }

  function body() {
    var v = function (name) { var el = form.elements[name]; return el ? el.value : ''; };
    var b = {
      name: v('name'), email: v('email').trim(), phone: v('phone'), city: v('city'), experience: v('experience'),
      education: v('education'), skills: v('skills'), profile_link: v('profile_link'),
      expected_salary: v('expected_salary') === '' ? null : v('expected_salary'), start: v('start'), message: v('message'),
      agree: document.getElementById('a-agree').checked, company_site: v('company_site'), token: form.getAttribute('data-token'),
      work_history: [], answers: []
    };
    form.querySelectorAll('[data-work]').forEach(function (row) {
      b.work_history.push({ title: row.querySelector('[name="work_title"]').value, company: row.querySelector('[name="work_company"]').value,
        from: row.querySelector('[name="work_from"]').value, to: row.querySelector('[name="work_to"]').value });
    });
    form.querySelectorAll('[data-answer]').forEach(function (box, i) {
      var picked = box.querySelector('input[type="radio"]:checked'), input = box.querySelector('input:not([type="radio"])');
      b.answers.push(picked ? picked.value : (input ? input.value : ''));
    });
    return b;
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (form.getAttribute('data-preview') === '1') return;
    clear();
    var b = body();
    if (!b.name.trim()) return fieldError('name', 'Your full name is required.');
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(b.email)) return fieldError('email', 'Enter a valid email address.');
    if (!b.phone.trim()) return fieldError('phone', 'Your phone number is required.');
    if (!b.city.trim()) return fieldError('city', 'Your current city is required.');
    if (b.experience === '') return fieldError('experience', 'Enter your total experience in years, 0 if none.');
    if (!b.agree) return fieldError('agree', 'Please agree that the employer receives your details.');
    document.getElementById('apply-check-email').textContent = b.email;
    check.hidden = false;
    next.hidden = true;
    send.focus();
  });
  document.getElementById('apply-change').addEventListener('click', function () {
    check.hidden = true;
    next.hidden = false;
    document.getElementById('a-email').focus();
  });
  send.addEventListener('click', async function () {
    clear();
    busy(send, true);
    var r = await post(form.getAttribute('data-url'), body());
    busy(send, false);
    if (r.error) {
      check.hidden = true;
      next.hidden = false;
      fieldError(r.field, r.error);
      return;
    }
    form.hidden = true;
    if (r.ok.confirm) {
      ticket = r.ok.ticket;
      document.getElementById('apply-wait-email').textContent = r.ok.email;
      document.getElementById('apply-wait').hidden = false;
    } else {
      document.getElementById('apply-done-number').textContent = r.ok.number;
      document.getElementById('apply-done-track').href = r.ok.track_url;
      document.getElementById('apply-done').hidden = false;
    }
    document.getElementById('apply').scrollIntoView({ block: 'start' });
  });
  var resend = document.getElementById('apply-resend');
  resend.addEventListener('click', async function () {
    busy(resend, true);
    var r = await post('/api/jobs/apply/resend', { ticket: ticket });
    busy(resend, false);
    var note = document.getElementById('apply-resend-note');
    if (r.error) { note.textContent = r.error; resend.hidden = true; return; }
    note.textContent = 'Sent again.' + (r.ok.left ? '' : ' That was the last time.');
    if (!r.ok.left) resend.hidden = true;
  });
})();

// "Share this job" (Find jobs): the phone's share sheet, or copy the link.
(function () {
  'use strict';
  var btn = document.getElementById('share-job');
  if (!btn) return;
  btn.addEventListener('click', async function () {
    var url = btn.getAttribute('data-url'), title = btn.getAttribute('data-title');
    if (navigator.share) {
      try { await navigator.share({ title: title, url: url }); return; } catch (e) { if (e && e.name === 'AbortError') return; }
    }
    try {
      await navigator.clipboard.writeText(url);
      var old = btn.innerHTML;
      btn.textContent = 'Link copied';
      setTimeout(function () { btn.innerHTML = old; }, 1800);
    } catch (e) { window.prompt('Copy the link:', url); }
  });
})();
