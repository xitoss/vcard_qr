/*
 * Softcard - account page: change email address and password, email a password link, delete account.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };

  var pwForm = $('password-form');
  if (pwForm) {
    pwForm.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(pwForm);
      QC.showAlert('password-error', '');
      var current = $('current_password'), next = $('new_password');
      if (!current.value) { QC.fieldError(current, 'Enter your current password.').focus(); return; }
      if (next.value.length < 8) { QC.fieldError(next, 'Use at least 8 characters for your new password.').focus(); return; }
      var btn = pwForm.querySelector('[type="submit"]');
      btn.setAttribute('data-busy-text', 'Updating…');
      QC.busy(btn, async function () {
        try {
          await QC.api('POST', '/api/account/password', { current_password: current.value, new_password: next.value });
          pwForm.reset();
          QC.toast('Password updated. Other devices have been logged out.');
        } catch (err) {
          var input = err.field ? $(err.field) : null;
          if (input) QC.fieldError(input, err.message).focus();
          else QC.showAlert('password-error', err.message);
        }
      });
    });
  }

  $('news').addEventListener('change', async function () {
    var box = this, on = box.checked;
    box.disabled = true;
    try {
      await QC.api('PUT', '/api/account/news', { on: on });
      QC.toast(on ? 'We\'ll email you about new features' : 'You won\'t get emails about new features any more');
    } catch (err) {
      box.checked = !on;
      QC.toast(err.message, 'error');
    }
    box.disabled = false;
  });

  // "Email me a link": set a first password (Google accounts) or reset a forgotten one.
  document.querySelectorAll('[data-password-link]').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      btn.disabled = true;
      try {
        await QC.api('POST', '/api/account/password-link', {});
        QC.toast('Check your email: we sent you a link. It expires in 1 hour.');
      } catch (err) {
        QC.toast(err.message, 'error');
      }
      setTimeout(function () { btn.disabled = false; }, 5000);
    });
  });

  // Change the email address: the new address and the password, then the emailed code.
  var emailDialog = $('email-dialog'), emailForm = $('email-form'), codeForm = $('email-code-form');
  function emailStep(code) {
    emailForm.hidden = code;
    codeForm.hidden = !code;
    (code ? $('email_code') : $('new_email')).focus();
  }
  function emailSubmit(form, url, body, done) {
    QC.clearErrors(emailDialog);
    QC.showAlert('email-error', '');
    QC.busy(form.querySelector('[type="submit"]'), async function () {
      try {
        await done(await QC.api('POST', url, body));
      } catch (err) {
        var input = err.field ? $(err.field) : form === codeForm ? $('email_code') : null;
        if (input) QC.fieldError(input, err.message).focus();
        else QC.showAlert('email-error', err.message);
      }
    });
  }
  $('change-email').addEventListener('click', function () {
    QC.openDialog(emailDialog);
    if (!emailForm) return;
    QC.clearErrors(emailDialog);
    QC.showAlert('email-error', '');
    emailForm.reset();
    codeForm.reset();
    emailStep(false);
  });
  if (emailForm) {
    if ($('have-code')) $('have-code').addEventListener('click', function () { emailStep(true); });
    $('email-back').addEventListener('click', function () { QC.clearErrors(emailDialog); emailStep(false); });
    emailForm.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(emailDialog);
      var address = $('new_email').value.trim(), password = $('email_password').value;
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(address)) {
        QC.fieldError('new_email', 'Enter a valid email address, for example name@company.com.').focus();
        return;
      }
      if (!password) { QC.fieldError('email_password', 'Enter your password.').focus(); return; }
      emailSubmit(emailForm, '/api/account/email', { email: address, password: password }, function (res) {
        $('email-target').textContent = res.email;
        codeForm.reset();
        emailStep(true);
      });
    });
    codeForm.addEventListener('submit', function (e) {
      e.preventDefault();
      emailSubmit(codeForm, '/api/account/email/confirm', { code: $('email_code').value }, async function (res) {
        window.location.assign('/account?email=' + (res.receipts ? 'changed' : 'receipts'));
        await new Promise(function () {});       // stay busy while the page loads
      });
    });
  }

  var dialog = $('delete-account-dialog');
  var confirmInput = $('delete_password') || $('confirm_email');
  $('delete-account').addEventListener('click', function () {
    $('delete-account-form').reset();
    QC.clearErrors(dialog);
    QC.openDialog(dialog);
    confirmInput.focus();
  });

  $('delete-account-form').addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(dialog);
    if (!confirmInput.value.trim()) {
      QC.fieldError(confirmInput, confirmInput.id === 'delete_password' ? 'Enter your password to confirm.'
        : 'Type your email address to confirm.').focus();
      return;
    }
    var body = confirmInput.id === 'delete_password' ? { password: confirmInput.value } : { confirm_email: confirmInput.value };
    var btn = this.querySelector('[type="submit"]');
    btn.setAttribute('data-busy-text', 'Deleting…');
    QC.busy(btn, async function () {
      try {
        var res = await QC.api('DELETE', '/api/account', body);
        window.location.replace(res.redirect || '/');
        await new Promise(function () {});
      } catch (err) {
        QC.fieldError(confirmInput, err.message).focus();
      }
    });
  });
})();
