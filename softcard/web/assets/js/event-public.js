/*
 * Softcard - the public event page (/e/<slug>): join the event, and the
 * "Can't come" page from the guest's email (/e/cancel).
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

  function busy(button, on) {
    if (on) {
      button.setAttribute('data-label', button.innerHTML);
      button.textContent = button.getAttribute('data-busy-text') || 'Please wait…';
    } else if (button.hasAttribute('data-label')) {
      button.innerHTML = button.getAttribute('data-label');
    }
    button.disabled = on;
  }

  // ------------------------------------------------------------- join

  var form = document.getElementById('join-form');
  if (form) {
    var send = document.getElementById('join-send'), general = document.getElementById('join-error');
    var clear = function () {
      general.hidden = true;
      form.querySelectorAll('.field-error').forEach(function (el) { el.hidden = true; el.textContent = ''; });
      form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
    };
    var fail = function (message, field) {
      var err = field && document.getElementById('e-' + field), input = field && form.elements[field];
      if (!err || !input) { general.textContent = message; general.hidden = false; general.scrollIntoView({ block: 'nearest' }); return; }
      err.textContent = message;
      err.hidden = false;
      input.setAttribute('aria-invalid', 'true');
      input.focus();
    };
    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      if (send.disabled) return;
      clear();
      var body = { token: form.getAttribute('data-token'), people: Number(form.elements.people.value) || 1 };
      ['name', 'email', 'phone', 'note', 'company_site'].forEach(function (key) { body[key] = form.elements[key].value; });
      body.answers = Array.prototype.map.call(form.querySelectorAll('[data-answer]'), function (input) { return input.value; });
      if (!body.name.trim()) { fail('Your name is required.', 'name'); return; }
      if (!body.email.trim()) { fail('Your email address is required.', 'email'); return; }
      if (form.elements.phone.required && !body.phone.trim()) { fail('Your phone number is required.', 'phone'); return; }
      var missing = Array.prototype.filter.call(form.querySelectorAll('[data-answer][required]'), function (i) { return !i.value.trim(); })[0];
      if (missing) { fail('Please answer this question.', missing.name); return; }
      busy(send, true);
      var result = await post(form.getAttribute('data-url'), body);
      busy(send, false);
      if (result.error) { fail(result.error, result.field); return; }
      if (result.ok && result.ok.pass_url) {
        var pass = document.getElementById('join-pass');
        pass.href = result.ok.pass_url;
        pass.hidden = false;
      }
      if (result.ok && result.ok.online_url) {
        var link = document.getElementById('join-online-link');
        link.href = result.ok.online_url;
        link.textContent = result.ok.online_url.replace(/^https?:\/\//, '');
        document.getElementById('join-online').hidden = false;
      }
      form.hidden = true;
      var done = document.getElementById('join-done');
      done.hidden = false;
      done.scrollIntoView({ block: 'nearest' });
    });
  }

  // ---------------------------------------------------------- can't come

  var cancel = document.getElementById('cancel-confirm');
  if (cancel) {
    cancel.addEventListener('click', async function () {
      if (cancel.disabled) return;
      var error = document.getElementById('cancel-error');
      error.hidden = true;
      busy(cancel, true);
      var problem = await post('/api/e/cancel', { token: cancel.getAttribute('data-token') });
      busy(cancel, false);
      if (problem.error) { error.textContent = problem.error; error.hidden = false; return; }
      document.getElementById('cancel-ask').hidden = true;
      document.getElementById('cancel-done').hidden = false;
    });
  }
})();
