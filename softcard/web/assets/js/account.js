/*
 * Softcard - account page: account picture, change email address and password, email a password link, two-step sign-in,
 * delete account.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };

  // Account picture: made square and small in the browser, checked again on the server.
  function squarePicture(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        var side = Math.min(img.naturalWidth, img.naturalHeight), size = Math.min(512, side);
        if (side < 32) { reject(new Error('This picture is too small.')); return; }
        var canvas = document.createElement('canvas');
        canvas.width = canvas.height = size;
        var ctx = canvas.getContext('2d');
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, size, size);
        ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, size, size);
        resolve(canvas.toDataURL('image/jpeg', 0.9));
      };
      img.onerror = function () { URL.revokeObjectURL(url); reject(new Error('This picture could not be read. Use a PNG, JPG or WebP file.')); };
      img.src = url;
    });
  }

  var pictureFile = $('picture-file');
  if (pictureFile) {
    pictureFile.addEventListener('change', async function () {
      var file = pictureFile.files && pictureFile.files[0];
      pictureFile.value = '';
      QC.showAlert('picture-error', '');
      if (!file) return;
      if (file.size > 15 * 1024 * 1024) { QC.showAlert('picture-error', 'This picture is too large (more than 15 MB).'); return; }
      try {
        await QC.api('PUT', '/api/account/picture', { picture: await squarePicture(file) });
        window.location.reload();
      } catch (err) {
        QC.showAlert('picture-error', err.message);
      }
    });
  }
  var pictureRemove = $('picture-remove');
  if (pictureRemove) {
    pictureRemove.addEventListener('click', function () {
      QC.busy(pictureRemove, async function () {
        try {
          await QC.api('DELETE', '/api/account/picture');
          window.location.reload();
        } catch (err) {
          QC.showAlert('picture-error', err.message);
        }
      });
    });
  }

  // "Invite friends": copy the invite link.
  var invite = $('invite-copy');
  if (invite) {
    invite.addEventListener('click', async function () {
      var ok = await QC.copyText(invite.getAttribute('data-copy'));
      QC.toast(ok ? 'Invite link copied' : 'Could not copy. Select the link and copy it manually.', ok ? '' : 'error');
    });
  }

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
  // ---------------------------------------------------- two-step sign-in
  var tf = $('two-factor-dialog');
  if (tf) {
    var hasPassword = tf.getAttribute('data-has-password') === '1';
    var mode = '';            // start, codes or disable
    var changed = false;      // reload when the dialog closes
    var shownCodes = [];
    var panels = ['tf-proof', 'tf-scan', 'tf-codes'];
    var show = function (id) { panels.forEach(function (p) { $(p).hidden = p !== id; }); };
    var TEXT = {
      start: 'Enter your password to start.',
      codes: 'Make new recovery codes. Your old ones will stop working.',
      disable: 'Switch off two-step sign-in. Signing in will then need only your password' + (hasPassword ? '' : ' or Google') + '.'
    };

    var showCodes = function (codes) {
      shownCodes = codes;
      changed = true;
      var list = $('tf-code-list');
      list.textContent = '';
      codes.forEach(function (c) { var li = document.createElement('li'); li.textContent = c; list.appendChild(li); });
      show('tf-codes');
      $('tf-done').focus();
    };

    var startSetup = async function (body) {
      var res = await QC.api('POST', '/api/account/two-factor/start', body);
      var qr = QC.qr.create(res.uri, 'M');
      $('tf-qr').innerHTML = QC.qr.toSvg(qr, { inline: true });
      $('tf-secret').textContent = res.secret;
      $('tf-scan').reset();
      show('tf-scan');
      $('tf_first_code').focus();
    };

    document.querySelectorAll('[data-two-factor]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        mode = btn.getAttribute('data-two-factor');
        QC.clearErrors(tf);
        QC.showAlert('tf-proof-error', '');
        $('tf-proof').reset();
        if (mode === 'start' && !hasPassword) {
          QC.busy(btn, async function () {
            try { await startSetup({}); QC.openDialog(tf); }
            catch (err) { QC.showAlert('tf-error', err.message); }
          });
          return;
        }
        $('tf-proof-text').textContent = TEXT[mode];
        $('tf-code-field').hidden = mode === 'start';
        $('tf-proof-submit').textContent = mode === 'disable' ? 'Switch off' : mode === 'codes' ? 'Make new codes' : 'Continue';
        $('tf-proof-submit').classList.toggle('btn-danger', mode === 'disable');
        $('tf-proof-submit').classList.toggle('btn-primary', mode !== 'disable');
        show('tf-proof');
        QC.openDialog(tf);
        ($('tf_password') || $('tf_code')).focus();
      });
    });

    $('tf-proof').addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(tf);
      QC.showAlert('tf-proof-error', '');
      var body = {};
      if (hasPassword) {
        if (!$('tf_password').value) { QC.fieldError($('tf_password'), 'Enter your password.').focus(); return; }
        body.password = $('tf_password').value;
      }
      if (mode !== 'start') {
        if (!$('tf_code').value.trim()) { QC.fieldError($('tf_code'), 'Enter the code from your app.').focus(); return; }
        body.code = $('tf_code').value.trim();
      }
      var btn = $('tf-proof-submit');
      btn.setAttribute('data-busy-text', btn.textContent.trim() + '…');
      QC.busy(btn, async function () {
        try {
          if (mode === 'start') { await startSetup(body); return; }
          var res = await QC.api('POST', '/api/account/two-factor/' + mode, body);
          if (mode === 'codes') { showCodes(res.codes); return; }
          window.location.reload();
          await new Promise(function () {});
        } catch (err) {
          var input = err.field === 'password' ? $('tf_password') : err.field === 'code' ? $('tf_code') : null;
          if (input) QC.fieldError(input, err.message).focus();
          else QC.showAlert('tf-proof-error', err.message);
        }
      });
    });

    $('tf-scan').addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(tf);
      var input = $('tf_first_code');
      var code = input.value.replace(/\s/g, '');
      if (!/^\d{6}$/.test(code)) { QC.fieldError(input, 'Enter the 6-digit code from your app.').focus(); return; }
      var btn = this.querySelector('[type="submit"]');
      btn.setAttribute('data-busy-text', 'Switching on…');
      QC.busy(btn, async function () {
        try { showCodes((await QC.api('POST', '/api/account/two-factor/enable', { code: code })).codes); }
        catch (err) { QC.fieldError(input, err.message).focus(); }
      });
    });

    var codesText = function () {
      return 'Softcard recovery codes\n' + shownCodes.join('\n') + '\n\nEach code works once.\n';
    };
    $('tf-copy').addEventListener('click', async function () {
      try { await navigator.clipboard.writeText(codesText()); this.textContent = 'Copied'; }
      catch (e) {                           // no clipboard access: select the codes for Ctrl+C
        var range = document.createRange();
        range.selectNodeContents($('tf-code-list'));
        getSelection().removeAllRanges();
        getSelection().addRange(range);
      }
    });
    $('tf-download').addEventListener('click', function () {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([codesText()], { type: 'text/plain' }));
      a.download = 'softcard-recovery-codes.txt';
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    });
    $('tf-done').addEventListener('click', function () { QC.closeDialog(tf); });
    tf.addEventListener('close', function () { if (changed) window.location.reload(); });
  }
})();
