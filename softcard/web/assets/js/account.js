/*
 * Softcard - account page: change password, email a password link, delete account.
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
