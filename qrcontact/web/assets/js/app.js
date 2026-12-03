/*
 * QR Contact - user interface controller.
 */
(function () {
  'use strict';

  var QC = window.QRContact;
  var $ = function (id) { return document.getElementById(id); };

  var state = {
    photo: null,        // {base64, dataUrl, bytes, size}
    photoBusy: false,
    busy: false,
    result: null        // {id, url, vcf_url, name, qr}
  };

  // Every contact field: key -> <input>/<textarea id="f-key">.
  var fields = {};
  QC.validation.ALL_FIELDS.forEach(function (k) { fields[k] = $('f-' + k); });

  // ------------------------------------------------------------------ helpers

  function show(el, visible) { el.hidden = !visible; }
  function setText(id, text) { $(id).textContent = text; }

  function showView(name) {
    ['form', 'success'].forEach(function (v) { show($('view-' + v), v === name); });
    window.scrollTo(0, 0);
    if (name === 'success') $('success-title').focus({ preventScroll: true });
  }

  function initials(name) {
    var parts = String(name || '').trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return '?';
    var first = Array.from(parts[0])[0] || '';
    var last = parts.length > 1 ? (Array.from(parts[parts.length - 1])[0] || '') : '';
    return (first + last).toUpperCase();
  }

  function roleLine(values) {
    return [values.title, values.department, values.org].filter(Boolean).join(' \u00b7 ');
  }

  function fileSlug(name) {
    var slug = String(name || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase().slice(0, 60);
    return slug || 'contact';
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

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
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

  function flashStatus(id, text) {
    var el = $(id);
    el.textContent = text;
    clearTimeout(el._timer);
    el._timer = setTimeout(function () { el.textContent = ''; }, 4000);
  }

  function pageMessage(text, isError) {
    var box = $('page-message');
    box.textContent = text || '';
    box.className = 'alert ' + (isError ? 'alert-error' : 'alert-info');
    show(box, Boolean(text));
    if (text) box.focus();
  }

  // ------------------------------------------------------------ live preview

  function readValues() {
    var values = {};
    Object.keys(fields).forEach(function (k) { values[k] = fields[k].value; });
    return values;
  }

  /** Show how many fields are filled in each collapsed "More details" section. */
  function updateSectionCounts() {
    document.querySelectorAll('details.more').forEach(function (d) {
      var filled = Array.prototype.filter.call(d.querySelectorAll('input, textarea'), function (el) {
        return el.value.trim() !== '';
      }).length;
      var badge = d.querySelector('.more-count');
      badge.textContent = filled + ' added';
      show(badge, filled > 0);
    });
    setText('note-count', String(Array.from(fields.note.value.trim()).length));
  }

  function renderAvatar(prefix, name, dataUrl) {
    var img = $(prefix + '-img');
    if (dataUrl) {
      img.src = dataUrl;
      show(img, true);
      show($(prefix + '-initials'), false);
    } else {
      img.removeAttribute('src');
      show(img, false);
      show($(prefix + '-initials'), true);
      setText(prefix + '-initials', initials(name));
    }
  }

  function updatePreview() {
    var n = QC.validation.normalize;
    var values = {
      name: n(fields.name.value), phone: n(fields.phone.value), email: n(fields.email.value),
      org: n(fields.org.value), title: n(fields.title.value), department: n(fields.department.value)
    };
    var prefix = n(fields.prefix.value);
    var web = n(fields.website.value).replace(/^https?:\/\//i, '');
    setText('card-web', web);
    show($('card-web-row'), Boolean(web));
    setText('card-name', values.name ? (prefix ? prefix + ' ' : '') + values.name : 'Your name');
    setText('card-role', roleLine(values) || 'Position · Organization');
    setText('card-phone', values.phone || '–');
    setText('card-email', values.email || '–');
    renderAvatar('card', values.name, state.photo && state.photo.dataUrl);
  }

  // ------------------------------------------------------------- validation

  function setFieldError(key, message) {
    var err = $('err-' + key);
    if (!err) return;
    err.textContent = message || '';
    show(err, Boolean(message));
    var input = fields[key] || $('f-' + key);
    if (input) input.setAttribute('aria-invalid', message ? 'true' : 'false');
  }

  /** Focus a field, opening its "More details" section if it is collapsed. */
  function focusField(key) {
    var el = fields[key];
    var section = el.closest('details');
    if (section) section.open = true;
    el.focus();
  }

  function showFormError(message, keepFocus) {
    var box = $('form-error');
    box.textContent = message || '';
    show(box, Boolean(message));
    if (message && !keepFocus) box.focus();
  }

  function validateForm() {
    var result = QC.validation.validateContact(readValues());
    Object.keys(fields).forEach(function (k) { setFieldError(k, result.errors[k]); });
    var consentOk = $('f-consent').checked;
    setFieldError('consent', consentOk ? '' : 'Please confirm that these details may be public.');
    var firstBad = Object.keys(fields).filter(function (k) { return result.errors[k]; })[0];
    if (firstBad) focusField(firstBad);
    else if (!consentOk) $('f-consent').focus();
    result.valid = result.valid && consentOk;
    return result;
  }

  // ------------------------------------------------------------------ photo

  function setPhotoBusy(busy) {
    state.photoBusy = busy;
    show($('photo-spinner'), busy);
    $('photo-choose').classList.toggle('is-disabled', busy);
    $('photo-input').disabled = busy;
  }

  function renderPhoto() {
    var p = state.photo;
    var img = $('photo-img');
    if (p) {
      img.src = p.dataUrl;
      show(img, true);
      setText('photo-choose', 'Replace photo');
      show($('photo-remove'), true);
      setText('photo-status', 'Optimised to ' + p.size + ' × ' + p.size + ' px JPEG, ' + QC.image.formatBytes(p.bytes) + '.');
      show($('photo-status'), true);
    } else {
      img.removeAttribute('src');
      show(img, false);
      setText('photo-choose', 'Choose photo');
      show($('photo-remove'), false);
      show($('photo-status'), false);
    }
    updatePreview();
  }

  function setPhotoError(message) {
    var el = $('photo-error');
    el.textContent = message || '';
    show(el, Boolean(message));
  }

  async function handlePhoto(file) {
    if (!file || state.photoBusy) return;
    setPhotoError('');
    setPhotoBusy(true);
    try {
      state.photo = await QC.image.processPhoto(file);
    } catch (err) {
      setPhotoError(err && err.message ? err.message : 'The image could not be processed.');
    } finally {
      setPhotoBusy(false);
      $('photo-input').value = '';
      renderPhoto();
    }
  }

  // ----------------------------------------------------------------- submit

  function setBusy(busy) {
    state.busy = busy;
    $('submit-btn').disabled = busy;
    show($('submit-spinner'), busy);
    $('submit-btn').querySelector('.btn-label').textContent = busy ? 'Creating your card…' : 'Create my QR code';
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (state.busy) return;                       // prevents duplicate submissions
    showFormError('');
    pageMessage('');
    if (state.photoBusy) { showFormError('Please wait until the photo has been processed.'); return; }
    var result = validateForm();
    if (!result.valid) { showFormError('Please correct the highlighted fields.', true); return; }

    setBusy(true);
    try {
      var created = await QC.api.createContact(result.values, state.photo && state.photo.base64, $('f-homepage').value);
      showSuccess(created, result.values);
    } catch (err) {
      if (err.field && fields[err.field]) { setFieldError(err.field, err.message); focusField(err.field); }
      if (err.field === 'photo') setPhotoError(err.message);
      if (err.field === 'consent') setFieldError('consent', err.message);
      showFormError(err.message || 'Something went wrong. Please try again.', Boolean(err.field && fields[err.field]));
    } finally {
      setBusy(false);
    }
  }

  // ---------------------------------------------------------------- success

  function showSuccess(created, values) {
    state.result = { id: created.id, url: created.url, name: values.name, qr: null };

    setText('s-name', values.name);
    setText('s-role', roleLine(values));
    renderAvatar('s', values.name, state.photo && state.photo.dataUrl);
    $('s-url').value = created.url;
    $('open-card-link').href = created.url;
    var vcf = $('dl-vcf-link');
    vcf.href = created.vcf_url + '?download=1';
    vcf.setAttribute('download', fileSlug(values.name) + '.vcf');
    $('s-delete-url').value = location.origin + '/#delete=' + created.id + '.' + created.delete_token;
    show($('success-error'), false);

    var box = $('qr-box');
    box.textContent = '';
    try {
      var qr = QC.qr.create(created.url, 'Q');
      state.result.qr = qr;
      box.innerHTML = QC.qr.toSvg(qr, { title: 'Contact: ' + values.name }).replace(/^<\?xml[^>]*>\s*/, '');
      $('dl-svg-btn').disabled = false;
      $('dl-png-btn').disabled = false;
    } catch (err) {
      box.textContent = 'QR code unavailable';
      $('dl-svg-btn').disabled = true;
      $('dl-png-btn').disabled = true;
      setText('success-error', 'The QR code could not be generated (' + (err.message || 'unknown error') + '). Your card link still works.');
      show($('success-error'), true);
    }
    showView('success');
  }

  function onDownloadSvg() {
    var r = state.result;
    if (!r || !r.qr) return;
    var svg = QC.qr.toSvg(r.qr, { title: 'Contact: ' + r.name });
    downloadBlob(new Blob([svg], { type: 'image/svg+xml' }), fileSlug(r.name) + '-qr.svg');
  }

  function onDownloadPng() {
    var r = state.result;
    if (!r || !r.qr) return;
    QC.qr.toPngBlob(r.qr, 1200).then(function (blob) {
      downloadBlob(blob, fileSlug(r.name) + '-qr.png');
    }, function () {
      setText('success-error', 'PNG export failed in this browser. Please use the SVG download.');
      show($('success-error'), true);
    });
  }

  function copyFrom(inputId, statusId) {
    var value = $(inputId).value;
    copyText(value).then(function (ok) {
      if (ok) flashStatus(statusId, 'Copied to clipboard.');
      else { $(inputId).select(); flashStatus(statusId, 'Press Ctrl+C (or ⌘C) to copy.'); }
    });
  }

  function onAnother() {
    state.result = null;
    state.photo = null;
    $('contact-form').reset();
    Object.keys(fields).forEach(function (k) { setFieldError(k, ''); });
    setFieldError('consent', '');
    setPhotoError('');
    showFormError('');
    renderPhoto();
    document.querySelectorAll('details.more').forEach(function (d) { d.open = false; });
    updateSectionCounts();
    showView('form');
    fields.name.focus();
  }

  // ----------------------------------------------------------------- delete

  async function handleDeleteLink() {
    var m = /^#delete=([a-z0-9]{8,12})\.([A-Za-z0-9_-]{16,64})$/.exec(location.hash);
    if (!m) return;
    history.replaceState(null, '', location.pathname);
    if (!window.confirm('Delete this contact card permanently? Its QR code will stop working.')) return;
    try {
      await QC.api.deleteContact(m[1], m[2]);
      pageMessage('Your card has been deleted. Its QR code no longer works.', false);
    } catch (err) {
      pageMessage(err.message || 'The card could not be deleted.', true);
    }
  }

  // ------------------------------------------------------------------- init

  function init() {
    $('contact-form').addEventListener('submit', onSubmit);
    Object.keys(fields).forEach(function (k) {
      fields[k].addEventListener('input', function () {
        updatePreview();
        updateSectionCounts();
        if (!$('err-' + k).hidden) setFieldError(k, '');
        if (!$('form-error').hidden) showFormError('');
      });
      fields[k].addEventListener('blur', function () {
        if (!fields[k].value) return;
        setFieldError(k, QC.validation.validateContact(readValues()).errors[k]);
      });
    });
    $('f-consent').addEventListener('change', function () { setFieldError('consent', ''); });

    $('photo-input').addEventListener('change', function (e) { handlePhoto(e.target.files[0]); });
    $('photo-remove').addEventListener('click', function () {
      state.photo = null;
      setPhotoError('');
      renderPhoto();
    });
    var zone = $('drop-zone');
    ['dragenter', 'dragover'].forEach(function (t) {
      zone.addEventListener(t, function (e) { e.preventDefault(); zone.classList.add('is-dragging'); });
    });
    ['dragleave', 'drop'].forEach(function (t) {
      zone.addEventListener(t, function () { zone.classList.remove('is-dragging'); });
    });
    zone.addEventListener('drop', function (e) {
      e.preventDefault();
      var file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file) handlePhoto(file);
    });

    $('dl-svg-btn').addEventListener('click', onDownloadSvg);
    $('dl-png-btn').addEventListener('click', onDownloadPng);
    $('copy-url-btn').addEventListener('click', function () { copyFrom('s-url', 'copy-url-status'); });
    $('copy-delete-btn').addEventListener('click', function () { copyFrom('s-delete-url', 'copy-delete-status'); });
    $('another-btn').addEventListener('click', onAnother);

    renderPhoto();
    updateSectionCounts();
    handleDeleteLink();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
