/*
 * Softcard - login and registration forms.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  function bind(form, url, extra) {
    if (!form) return;
    var email = form.querySelector('#email');
    var password = form.querySelector('#password');
    var submit = form.querySelector('[type="submit"]');
    submit.setAttribute('data-busy-text', submit.textContent.trim() + '…');

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(form);
      QC.showAlert('form-error', '');
      var values = { email: email.value.trim(), password: password.value };
      if (!values.email || !EMAIL_RE.test(values.email)) {
        QC.fieldError(email, 'Enter a valid email address, for example name@company.com.').focus();
        return;
      }
      if (!values.password) {
        QC.fieldError(password, 'Enter your password.').focus();
        return;
      }
      if (extra && extra(values) === false) return;
      QC.busy(submit, async function () {
        try {
          var res = await QC.api('POST', url, values);
          window.location.assign(res.redirect || '/dashboard');
          await new Promise(function () {});   // keep the button busy while navigating
        } catch (err) {
          var input = err.field ? form.querySelector('#' + err.field) : null;
          if (input && err.status !== 401) QC.fieldError(input, err.message).focus();
          else { QC.showAlert('form-error', err.message); document.getElementById('form-error').focus(); }
        }
      });
    });
  }

  // ------------------------------------------------------------- login
  var login = document.getElementById('login-form');
  bind(login, '/api/auth/login', function (values) { values.next = login.getAttribute('data-next') || '/dashboard'; });

  // ---------------------------------------------------------- register
  var register = document.getElementById('register-form');
  bind(register, '/api/auth/register', function (values) {
    var terms = register.querySelector('#accept_terms');
    if (!terms.checked) {
      QC.fieldError(terms, 'Please confirm that you are 16 or older and accept the Terms of Use and Privacy Policy.').focus();
      return false;
    }
    values.accept_terms = true;
  });
  if (register) {
    var pw = register.querySelector('#password');
    var meter = document.getElementById('pw-meter');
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
})();
