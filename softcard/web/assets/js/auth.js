/*
 * Softcard - sign-in pages: log in, register, confirm email, forgot and
 * reset password, the two-step sign-in code, and finishing a Google sign-up.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  var TERMS_MSG = 'Please confirm that you are 16 or older and accept the Terms of Use and Privacy Policy.';
  var $ = function (id) { return document.getElementById(id); };

  /*
   * Submit `form` as JSON to `url`. collect() returns the body, or false after
   * showing a field error. onDone(res) runs on success (default: follow res.redirect).
   */
  function bind(form, url, collect, onDone) {
    if (!form) return;
    var submit = form.querySelector('[type="submit"]');
    submit.setAttribute('data-busy-text', submit.textContent.trim() + '…');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(form);
      QC.showAlert('form-error', '');
      var values = collect();
      if (values === false) return;
      QC.busy(submit, async function () {
        try {
          var res = await QC.api('POST', url, values);
          if (onDone) { onDone(res); return; }
          window.location.assign(res.redirect || '/dashboard');
          await new Promise(function () {});   // keep the button busy while navigating
        } catch (err) {
          var input = err.field ? $(err.field) : null;
          if (input && err.status !== 401) QC.fieldError(input, err.message).focus();
          else { QC.showAlert('form-error', err.message); $('form-error').focus(); }
        }
      });
    });
  }

  function emailValue(input) {
    var value = input.value.trim();
    if (!value || !EMAIL_RE.test(value)) {
      QC.fieldError(input, 'Enter a valid email address, for example name@company.com.').focus();
      return false;
    }
    return value;
  }

  function termsAccepted() {
    var terms = $('accept_terms');
    if (!terms.checked) { QC.fieldError(terms, TERMS_MSG).focus(); return false; }
    return true;
  }

  // ------------------------------------------------------------- login
  var login = $('login-form');
  bind(login, '/api/auth/login', function () {
    var email = emailValue($('email'));
    if (email === false) return false;
    if (!$('password').value) { QC.fieldError($('password'), 'Enter your password.').focus(); return false; }
    return { email: email, password: $('password').value, next: login.getAttribute('data-next') || '/dashboard' };
  });

  // ---------------------------------------------------------- register
  var register = $('register-form');
  bind(register, '/api/auth/register', function () {
    var email = emailValue($('email'));
    if (email === false) return false;
    if (!$('password').value) { QC.fieldError($('password'), 'Choose a password.').focus(); return false; }
    if (!termsAccepted()) return false;
    return { email: email, password: $('password').value, accept_terms: true };
  });
  if (register) {
    var pw = $('password');
    var meter = $('pw-meter');
    pw.addEventListener('input', function () {
      var v = pw.value;
      var classes = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter(function (re) { return re.test(v); }).length;
      var score = 0;
      if (v.length >= 8) score = 1;
      if (v.length >= 10 && classes >= 2) score = 2;
      if (v.length >= 12 && classes >= 3) score = 3;
      if (v.length >= 16 || (v.length >= 14 && classes === 4)) score = 4;
      meter.setAttribute('data-score', String(v ? Math.max(score, 1) : 0));
    });
  }

  // --------------------------------------------- two-step sign-in code
  bind($('two-factor-form'), '/api/auth/two-factor', function () {
    var raw = $('code').value.trim();
    var digits = raw.replace(/[\s-]/g, '');
    if (!/^\d{6}$/.test(digits) && !/^[a-z0-9]{4}-?[a-z0-9]{4}$/i.test(raw.replace(/\s/g, ''))) {
      QC.fieldError($('code'), 'Enter the 6-digit code from your app, or a recovery code.').focus();
      return false;
    }
    return { code: raw };
  });

  // ------------------------------------------------------ confirm email
  var verify = $('verify-form');
  bind(verify, '/api/auth/verify', function () {
    var code = $('code').value.replace(/\D/g, '');
    if (code.length !== 6) { QC.fieldError($('code'), 'Enter the 6-digit code from the email.').focus(); return false; }
    return { code: code };
  });
  if ($('resend')) {
    var resend = $('resend');
    var waitLabel = $('resend-wait');
    var timer = null;
    var countdown = function (seconds) {
      clearInterval(timer);
      var left = seconds;
      var tick = function () {
        resend.disabled = left > 0;
        waitLabel.textContent = left > 0 ? ' (in ' + left + ' s)' : '';
        if (left-- <= 0) clearInterval(timer);
      };
      tick();
      timer = setInterval(tick, 1000);
    };
    countdown(parseInt(resend.getAttribute('data-wait'), 10) || 0);
    resend.addEventListener('click', async function () {
      resend.disabled = true;
      try {
        var res = await QC.api('POST', '/api/auth/verify/resend', {});
        if (res.redirect) { window.location.assign(res.redirect); return; }
        if ($('send-warning') && !$('send-warning').hidden) { window.location.reload(); return; }  // show the normal page
        QC.toast('We sent you a new code.');
        countdown(res.wait || 60);
        if ($('code')) { $('code').value = ''; $('code').focus(); }
      } catch (err) {
        QC.showAlert('form-error', err.message);
        resend.disabled = false;
      }
    });
    $('restart').addEventListener('click', async function () {
      try { await QC.api('POST', '/api/auth/logout', {}); } catch (e) { /* signed out either way */ }
      window.location.assign('/register');
    });
  }

  // ---------------------------------------------------- forgot password
  var forgot = $('forgot-form');
  bind(forgot, '/api/auth/forgot', function () {
    var email = emailValue($('email'));
    return email === false ? false : { email: email };
  }, function () {
    $('forgot-email').textContent = $('email').value.trim();
    $('forgot-start').hidden = true;
    $('forgot-done').hidden = false;
  });

  // ----------------------------------------------------- reset password
  var reset = $('reset-form');
  bind(reset, '/api/auth/reset', function () {
    if ($('password').value.length < 8) {
      QC.fieldError($('password'), 'Use at least 8 characters for your password.').focus();
      return false;
    }
    return { token: reset.getAttribute('data-token'), password: $('password').value };
  });

  // ------------------------------------- undo a change of the email address
  var restore = $('restore-form');
  bind(restore, '/api/auth/restore-email', function () { return { token: restore.getAttribute('data-token') }; });

  // ------------------------------------------ no more emails about features
  var unsubscribe = $('unsubscribe-form');
  bind(unsubscribe, '/unsubscribe?token=' + encodeURIComponent(unsubscribe ? unsubscribe.getAttribute('data-token') : ''),
    function () { return {}; });

  // ------------------------------------------------ finish Google sign-up
  bind($('google-finish-form'), '/api/auth/google/finish', function () {
    return termsAccepted() ? { accept_terms: true } : false;
  });
})();
