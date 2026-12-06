/*
 * Softcard - sponsor page (/sponsor).
 *
 * 1. The form (name, website, email, logo) is sent to POST /api/sponsors,
 *    which stores a pending sponsor and returns its token.
 * 2. Paddle's checkout overlay opens with the token in customData.
 * 3. After checkout.completed, the page polls /api/sponsors/<token> until the
 *    webhook has activated the sponsor.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var form = $('sp-form');
  var submit = $('sp-submit');
  var cfgEl = $('sp-checkout');
  if (!cfgEl) return;                       // sponsorship not configured: the form stays disabled
  var cfg = JSON.parse(cfgEl.textContent);
  var logo = null;                          // {dataUrl}
  var token = null;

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

  // ------------------------------------------------------------ checkout

  function done(title, text) {
    $('sp-done-title').textContent = title;
    $('sp-done-text').textContent = text;
  }

  function waitForActivation() {
    form.hidden = true;
    $('sp-done').hidden = false;
    $('sp-done').scrollIntoView({ block: 'center' });
    var tries = 0;
    var timer = setInterval(async function () {
      tries += 1;
      try {
        var res = await QC.api('GET', '/api/sponsors/' + encodeURIComponent(token));
        if (res.active) {
          clearInterval(timer);
          try { window.Paddle.Checkout.close(); } catch (e) { /* already closed */ }
          done('Thank you for sponsoring Softcard!', 'Your logo is now live on our home page. Paddle has emailed you the receipt.');
          return;
        }
      } catch (e) { /* keep trying */ }
      if (tries >= 45) {
        clearInterval(timer);
        done('Thank you! Your payment went through.', 'Your logo can take a few minutes to appear on the home page. Paddle has emailed you the receipt.');
      }
    }, 2000);
  }

  if (!window.Paddle) {
    submit.disabled = false;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.toast('The payment form could not load. Disable any ad or script blocker for this site and reload the page.', 'error');
    });
    return;
  }
  if (cfg.environment === 'sandbox') window.Paddle.Environment.set('sandbox');
  window.Paddle.Initialize({
    token: cfg.token,
    eventCallback: function (event) {
      if (event && event.name === 'checkout.completed' && token) waitForActivation();
    }
  });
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
        token = res.token;
        var email = $('sp-email').value.trim();
        window.Paddle.Checkout.open({
          items: [{ priceId: cfg.price, quantity: 1 }],
          customer: email ? { email: email } : undefined,
          customData: { sponsor_token: token },
          settings: { displayMode: 'overlay', theme: 'light', locale: 'en' }
        });
      } catch (err) {
        var target = fieldError(err.field || '', err.message);
        if (target && target.focus) target.focus();
      }
    });
  });
})();
