/*
 * QR Contact - Quick vCard QR (/vcard).
 *
 * Everything happens in the browser: the vCard text is encoded directly in
 * the QR code. Nothing is sent to the server. Error-correction level M keeps
 * the code compact (the whole contact is inside it) while still tolerating
 * small marks on a printed card.
 */
(function () {
  'use strict';
  var QC = window.QRContact;
  var $ = function (id) { return document.getElementById(id); };

  var PHONE_RE = /^\+?[0-9 ().\-]+$/;
  var EMAIL_RE = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;
  var URL_RE = /^https?:\/\/[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}(?::[0-9]{1,5})?(?:[/?#]\S*)?$/;

  var inputs = {};
  document.querySelectorAll('[data-q]').forEach(function (el) { inputs[el.getAttribute('data-q')] = el; });
  var current = null;   // {text, name}

  function clean(v) { return String(v || '').replace(/\s+/g, ' ').trim(); }

  function esc(v) {
    return v.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/;/g, '\\;').replace(/,/g, '\\,');
  }

  /** Read and validate the form. Returns {values, errors}. */
  function read() {
    var v = {}, errors = {};
    Object.keys(inputs).forEach(function (k) { v[k] = clean(inputs[k].value); });
    if (v.phone) {
      var digits = (v.phone.match(/[0-9]/g) || []).length;
      if (!PHONE_RE.test(v.phone)) errors.phone = 'Use digits, spaces, a leading + and ( ) - . only.';
      else if (digits < 7 || digits > 15) errors.phone = 'A phone number has 7 to 15 digits.';
    }
    if (v.email && !EMAIL_RE.test(v.email)) errors.email = 'Enter a valid email, for example name@company.com.';
    if (v.website) {
      if (!/^https?:\/\//i.test(v.website)) v.website = 'https://' + v.website;
      if (!URL_RE.test(v.website)) errors.website = 'Enter a valid web address, for example www.company.com.';
    }
    return { values: v, errors: errors };
  }

  function build(v) {
    var parts = v.name.split(' ');
    var family = parts.length > 1 ? parts.pop() : '';
    var given = parts.join(' ');
    var lines = ['BEGIN:VCARD', 'VERSION:3.0',
      'N:' + esc(family) + ';' + esc(given) + ';;;',
      'FN:' + esc(v.name)];
    if (v.org) lines.push('ORG:' + esc(v.org));
    if (v.title) lines.push('TITLE:' + esc(v.title));
    if (v.phone) lines.push('TEL;TYPE=CELL:' + v.phone);
    if (v.email) lines.push('EMAIL;TYPE=INTERNET:' + v.email);
    if (v.website) lines.push('URL:' + v.website);
    lines.push('END:VCARD');
    return lines.join('\r\n');
  }

  function setButtons(on) {
    ['q-svg', 'q-png', 'q-vcf'].forEach(function (id) { $(id).disabled = !on; });
  }

  function update() {
    var r = read();
    ['phone', 'email', 'website'].forEach(function (k) {
      var err = $('qe-' + k);
      if (r.errors[k] && inputs[k].value.trim()) {
        inputs[k].setAttribute('aria-invalid', 'true');
        err.textContent = r.errors[k];
        err.hidden = false;
      } else {
        inputs[k].removeAttribute('aria-invalid');
        err.hidden = true;
      }
    });
    $('q-error').hidden = true;
    var preview = $('q-preview');
    if (!r.values.name) {
      current = null;
      preview.innerHTML = '';
      preview.appendChild($('q-empty-tpl').content.cloneNode(true));
      $('q-bytes').textContent = '';
      setButtons(false);
      return;
    }
    if (Object.keys(r.errors).length) { setButtons(false); return; }
    var text = build(r.values);
    try {
      preview.innerHTML = QC.qrMarkup(text, 'M');
    } catch (e) {
      $('q-error').textContent = 'There is too much text for one QR code. Shorten some fields.';
      $('q-error').hidden = false;
      setButtons(false);
      return;
    }
    current = { text: text, name: r.values.name };
    var bytes = new TextEncoder().encode(text).length;
    $('q-bytes').textContent = bytes + ' bytes';
    setButtons(true);
  }

  // Keep the empty-state markup so it can be restored.
  var tpl = document.createElement('template');
  tpl.id = 'q-empty-tpl';
  tpl.innerHTML = $('q-empty').outerHTML;
  document.body.appendChild(tpl);

  var timer = null;
  Object.keys(inputs).forEach(function (k) {
    inputs[k].addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(update, 120); });
  });
  $('vcard-form').addEventListener('submit', function (e) { e.preventDefault(); });

  $('q-svg').addEventListener('click', function () {
    if (current) QC.downloadQr(current.text, current.name, 'svg', 'M');
  });
  $('q-png').addEventListener('click', function () {
    if (current) QC.downloadQr(current.text, current.name, 'png', 'M').catch(function (e) { QC.toast(e.message, 'error'); });
  });
  $('q-vcf').addEventListener('click', function () {
    if (current) QC.downloadBlob(new Blob([current.text + '\r\n'], { type: 'text/vcard' }), QC.fileSlug(current.name) + '.vcf');
  });

  update();
})();
