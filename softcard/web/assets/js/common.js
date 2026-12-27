/*
 * Softcard - shared helpers for every site page: API client, toasts,
 * form errors, clipboard, downloads, QR rendering, dialogs and navigation.
 */
(function (root) {
  'use strict';

  var QC = root.Softcard = root.Softcard || {};

  // ------------------------------------------------------------------ API

  function ApiError(message, field, status, data) {
    this.name = 'ApiError';
    this.message = message;
    this.field = field || '';
    this.status = status || 0;
    this.data = data || null;
  }
  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  async function api(method, url, body) {
    var res;
    try {
      res = await fetch(url, {
        method: method,
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
        credentials: 'same-origin',
        cache: 'no-store'
      });
    } catch (e) {
      throw new ApiError('Could not reach the server. Check your internet connection and try again.');
    }
    var data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (res.status === 403 && data && data.redirect === '/verify-email') {
      root.location.assign(data.redirect);       // the account must confirm its email first
    }
    if (!res.ok) {
      var message = (data && data.error) ||
        (res.status === 413 ? 'This is too large to save. Try a smaller photo.' :
         res.status === 429 ? 'Too many requests. Please try again later.' :
         'Something went wrong (error ' + res.status + '). Please try again.');
      throw new ApiError(message, data && data.field, res.status, data);
    }
    return data || {};
  }

  // -------------------------------------------------------------- toasts

  function toast(message, kind) {
    var region = document.getElementById('toasts');
    if (!region) return;
    var el = document.createElement('div');
    el.className = 'toast' + (kind === 'error' ? ' toast-error' : '');
    el.innerHTML = '<svg class="i" aria-hidden="true"><use href="/assets/images/icons.svg#' +
      (kind === 'error' ? 'alert' : 'check') + '"></use></svg>';
    var text = document.createElement('span');
    text.textContent = message;
    el.appendChild(text);
    region.appendChild(el);
    setTimeout(function () { el.remove(); }, kind === 'error' ? 6000 : 3200);
  }

  // --------------------------------------------------------- form errors

  /** Show an error under an input (by element or id) and mark it invalid. */
  function fieldError(input, message, errorEl) {
    if (typeof input === 'string') input = document.getElementById(input);
    if (!input) return null;
    var err = errorEl || document.getElementById('e-' + (input.id || '').replace(/^f-/, ''));
    input.setAttribute('aria-invalid', 'true');
    if (err) { err.textContent = message; err.hidden = false; }
    return input;
  }

  function clearErrors(scope) {
    (scope || document).querySelectorAll('[aria-invalid="true"]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
    (scope || document).querySelectorAll('.field-error').forEach(function (el) { el.hidden = true; el.textContent = ''; });
  }

  function showAlert(el, message) {
    if (typeof el === 'string') el = document.getElementById(el);
    if (!el) return;
    el.textContent = message;
    el.hidden = !message;
  }

  /** Disable a button and show a spinner while `promise` runs. */
  async function busy(button, fn) {
    if (button.disabled) return;
    var html = button.innerHTML;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.innerHTML = '<span class="spinner" aria-hidden="true"></span> ' + '<span>' + (button.getAttribute('data-busy-text') || 'Please wait…') + '</span>';
    try {
      return await fn();
    } finally {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      button.innerHTML = html;
    }
  }

  // ------------------------------------------------- clipboard & download

  function copyText(text) {
    if (navigator.clipboard && root.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallbackCopy(text); });
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.className = 'visually-hidden';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }

  function downloadBlob(blob, filename) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 30000);
  }

  function fileSlug(name) {
    var slug = String(name || '').normalize('NFKD').replace(/[̀-ͯ]/g, '')
      .replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase().slice(0, 60);
    return slug || 'contact';
  }

  // ----------------------------------------------------------------- QR

  // A custom design (colours, shapes, logo) is drawn by qr-style.js when the
  // page loads it; without a design the plain black-and-white code is used.
  function styled(design) { return !!(design && QC.qrStyle && !QC.qrStyle.isDefault(design)); }

  function qrMarkup(text, level, design) {
    if (styled(design)) return QC.qrStyle.svg(text, design, { inline: true, level: level || 'Q' });
    return QC.qr.toSvg(QC.qr.create(text, level || 'Q'), { inline: true });
  }

  /** Download the QR code for `text` as SVG (print) or PNG. */
  async function downloadQr(text, basename, format, level, design) {
    var name = 'qr-' + fileSlug(basename);
    if (styled(design)) {
      if (format === 'png') downloadBlob(await QC.qrStyle.pngBlob(text, design, { level: level || 'Q', px: 1200 }), name + '.png');
      else downloadBlob(new Blob([QC.qrStyle.svg(text, design, { level: level || 'Q', title: basename })], { type: 'image/svg+xml' }), name + '.svg');
      return;
    }
    var code = QC.qr.create(text, level || 'Q');
    if (format === 'png') {
      downloadBlob(await QC.qr.toPngBlob(code, 1200), name + '.png');
    } else {
      downloadBlob(new Blob([QC.qr.toSvg(code, { title: basename })], { type: 'image/svg+xml' }), name + '.svg');
    }
  }

  function renderQrs(scope) {
    if (!QC.qr) return;
    (scope || document).querySelectorAll('[data-qr]').forEach(function (el) {
      var design = null;
      try { design = JSON.parse(el.getAttribute('data-qr-design') || 'null'); } catch (e) { design = null; }
      try { el.innerHTML = qrMarkup(el.getAttribute('data-qr'), 'Q', design); } catch (e) { el.textContent = ''; }
    });
  }

  // ------------------------------------------------------------ dialogs

  function openDialog(dialog) {
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
  }

  function closeDialog(dialog) {
    if (typeof dialog.close === 'function') dialog.close();
    else dialog.removeAttribute('open');
  }

  // --------------------------------------------------------------- init

  function init() {
    var toggle = document.querySelector('[data-nav-toggle]');
    var nav = document.getElementById('site-nav');
    if (toggle && nav) {
      toggle.addEventListener('click', function () {
        var open = nav.classList.toggle('open');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    var menu = document.querySelector('[data-user-menu]');
    if (menu) {
      document.addEventListener('click', function (e) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && menu.open) { menu.open = false; menu.querySelector('summary').focus(); }
      });
    }

    document.querySelectorAll('[data-logout]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        try { await api('POST', '/api/auth/logout', {}); } catch (e) { /* the session is cleared either way */ }
        root.location.href = '/';
      });
    });

    document.querySelectorAll('[data-toggle-password]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var input = document.getElementById(btn.getAttribute('data-toggle-password'));
        var show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
        btn.querySelector('use').setAttribute('href', '/assets/images/icons.svg#' + (show ? 'eye-off' : 'eye'));
      });
    });

    document.querySelectorAll('dialog').forEach(function (dialog) {
      dialog.addEventListener('click', function (e) {
        if (e.target === dialog || e.target.closest('[data-close]')) closeDialog(dialog);
      });
    });

    document.querySelectorAll('[data-meter]').forEach(function (el) {
      el.style.width = Math.max(4, Math.min(100, Number(el.getAttribute('data-meter')) || 0)) + '%';
    });

    renderQrs();
    document.querySelectorAll('[data-datetime]').forEach(dateTime);
  }

  /** The shared date-and-time field (macro datetime_field): a date, a time every 15 minutes, and the moment in words.
   *  The hidden input carries "YYYY-MM-DDTHH:MM" (or nothing) and fires "change" when it changes. */
  function dateTime(box) {
    var value = box.querySelector('input[type="hidden"]');
    var date = box.querySelector('.dt-date');
    var time = box.querySelector('.dt-time');
    var clear = box.querySelector('[data-dt-clear]');
    var said = document.getElementById('s-' + value.name);
    var fallback = box.getAttribute('data-default-time') || '18:00';
    var label = function (hhmm) {
      var p = hhmm.split(':');
      return new Date(2000, 0, 1, +p[0], +p[1]).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    };
    var current = time.value;
    var times = [];
    for (var m = 0; m < 1440; m += 15) times.push(('0' + Math.floor(m / 60)).slice(-2) + ':' + ('0' + m % 60).slice(-2));
    if (current && times.indexOf(current) < 0) { times.push(current); times.sort(); }
    time.length = 1;
    times.forEach(function (t) { time.add(new Option(label(t), t, false, t === current)); });

    function show() {
      var d = date.value, t = time.value;
      if (clear) clear.hidden = !d && !t;
      if (!said) return;
      if (!d) { said.textContent = ''; return; }
      var p = (d + 'T' + (t || fallback)).split(/[-T:]/);
      said.textContent = new Date(+p[0], p[1] - 1, +p[2], +p[3], +p[4]).toLocaleString([],
        { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function update() {
      if (date.value && !time.value) time.value = fallback;
      var next = date.value ? date.value + 'T' + time.value : '';
      show();
      if (next === value.value) return;
      value.value = next;
      value.dispatchEvent(new Event('change', { bubbles: true }));
    }
    date.addEventListener('change', update);
    date.addEventListener('input', update);
    time.addEventListener('change', function () {
      if (!date.value) { date.focus(); show(); return; }
      update();
    });
    // The whole box opens the calendar, not only the small icon (where the browser allows it).
    date.addEventListener('click', function () { try { date.showPicker(); } catch (e) { /* not supported */ } });
    if (clear) clear.addEventListener('click', function () { date.value = ''; time.value = ''; update(); date.focus(); });
    show();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  QC.ApiError = ApiError;
  QC.api = api;
  QC.toast = toast;
  QC.fieldError = fieldError;
  QC.clearErrors = clearErrors;
  QC.showAlert = showAlert;
  QC.busy = busy;
  QC.copyText = copyText;
  QC.downloadBlob = downloadBlob;
  QC.fileSlug = fileSlug;
  QC.qrMarkup = qrMarkup;
  QC.downloadQr = downloadQr;
  QC.renderQrs = renderQrs;
  QC.openDialog = openDialog;
  QC.closeDialog = closeDialog;
})(window);
