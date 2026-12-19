/*
 * Softcard - sponsor page (/sponsor).
 *
 * The form (name, website, email, logo) is sent to POST /api/sponsors, which
 * stores a pending sponsor and returns its token. The payment is then made on
 * /checkout?sponsor=<token> (checkout.js).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var form = $('sp-form');
  var submit = $('sp-submit');
  if (form.getAttribute('aria-disabled') === 'true') return;      // sponsorship not configured
  var logo = null;                          // {dataUrl}

  // ------------------------------------------------------------------ logo

  async function takeLogo(file) {
    if (!file) return;
    var err = $('e-logo');
    err.hidden = true;
    $('sp-logo-spinner').hidden = false;
    try {
      logo = await QC.image.processLogo(file, 480);
      $('sp-logo-img').src = logo.dataUrl;
      $('sp-logo-img').hidden = false;
      $('sp-logo-empty').hidden = true;
      $('sp-logo-drop').classList.add('has-logo');
      $('sp-logo-label').textContent = 'Change logo';
    } catch (e) {
      err.textContent = e.message || 'The image could not be processed.';
      err.hidden = false;
    } finally {
      $('sp-logo-spinner').hidden = true;
      $('sp-logo-input').value = '';
    }
  }
  $('sp-logo-input').addEventListener('change', function () { takeLogo(this.files && this.files[0]); });
  var drop = $('sp-logo-drop');
  ['dragenter', 'dragover'].forEach(function (t) { drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.add('drag'); }); });
  ['dragleave', 'drop'].forEach(function (t) { drop.addEventListener(t, function () { drop.classList.remove('drag'); }); });
  drop.addEventListener('drop', function (e) { e.preventDefault(); takeLogo(e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]); });

  // -------------------------------------------------------------- errors

  function fieldError(field, message) {
    var el = $('e-' + field);
    if (!el) { $('sp-error').textContent = message; $('sp-error').hidden = false; return $('sp-error'); }
    el.textContent = message;
    el.hidden = false;
    var input = $('sp-' + field);
    if (input) input.setAttribute('aria-invalid', 'true');
    return input || el;
  }
  function clearErrors() {
    form.querySelectorAll('.field-error').forEach(function (el) { el.hidden = true; el.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
    $('sp-error').hidden = true;
  }

  // -------------------------------------------------------------- submit

  submit.disabled = false;

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    clearErrors();
    var name = $('sp-name').value.trim();
    if (!name) { fieldError('name', 'Enter your company or name.').focus(); return; }
    if (!logo) { fieldError('logo', 'Upload your logo.'); return; }
    if (!$('sp-accept').checked) { fieldError('accept', 'Please accept the sponsorship terms.'); return; }
    QC.busy(submit, async function () {
      try {
        var res = await QC.api('POST', '/api/sponsors', {
          name: name, website: $('sp-website').value, email: $('sp-email').value,
          logo: logo.dataUrl, accept: true
        });
        window.location.assign('/checkout?sponsor=' + encodeURIComponent(res.token));
      } catch (err) {
        var target = fieldError(err.field || '', err.message);
        if (target && target.focus) target.focus();
      }
    });
  });
})();
