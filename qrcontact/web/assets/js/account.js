/*
 * QR Contact - account page: change password, delete account.
 */
(function () {
  'use strict';
  var QC = window.QRContact;
  var $ = function (id) { return document.getElementById(id); };

  var pwForm = $('password-form');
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

  var dialog = $('delete-account-dialog');
  $('delete-account').addEventListener('click', function () {
    $('delete-account-form').reset();
    QC.clearErrors(dialog);
    QC.openDialog(dialog);
    $('delete_password').focus();
  });

  $('delete-account-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var pw = $('delete_password');
    QC.clearErrors(dialog);
    if (!pw.value) { QC.fieldError(pw, 'Enter your password to confirm.').focus(); return; }
    var btn = this.querySelector('[type="submit"]');
    btn.setAttribute('data-busy-text', 'Deleting…');
    QC.busy(btn, async function () {
      try {
        var res = await QC.api('DELETE', '/api/account', { password: pw.value });
        window.location.replace(res.redirect || '/');
        await new Promise(function () {});
      } catch (err) {
        QC.fieldError(pw, err.message).focus();
      }
    });
  });
})();
