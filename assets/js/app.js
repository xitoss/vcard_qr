/*
 * vCard Studio - user interface controller.
 */
(function () {
  'use strict';

  var VS = window.VCardStudio;
  var STORAGE_KEY = 'vcard-studio:pending';
  var PENDING_MAX_AGE = 14 * 24 * 3600 * 1000;
  var MAX_CODE_CHARS = 62000;

  var $ = function (id) { return document.getElementById(id); };
  var repoInfo = VS.publish.detectRepository();

  var state = {
    photo: null,          // {base64, dataUrl, bytes, size}
    photoBusy: false,
    busy: false,
    pending: null,        // persisted submission being tracked
    controller: null,     // AbortController of the wait loop
    localVcfUrl: null,
    result: null          // {url, qr, name}
  };

  var fields = {
    name: $('f-name'), phone: $('f-phone'), email: $('f-email'), org: $('f-org'), title: $('f-title')
  };

  // ------------------------------------------------------------------ helpers

  function show(el, visible) { el.hidden = !visible; }

  function setText(id, text) { $(id).textContent = text; }

  function showView(name) {
    ['form', 'publish', 'success'].forEach(function (v) { show($('view-' + v), v === name); });
    window.scrollTo(0, 0);
    var heading = { form: null, publish: $('publish-title'), success: $('success-title') }[name];
    if (heading) heading.focus({ preventScroll: true });
  }

  function initials(name) {
    var parts = String(name || '').trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return '?';
    var first = Array.from(parts[0])[0] || '';
    var last = parts.length > 1 ? (Array.from(parts[parts.length - 1])[0] || '') : '';
    return (first + last).toUpperCase();
  }

  function roleLine(values) {
    return [values.title, values.org].filter(Boolean).join(' · ');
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

  // ------------------------------------------------------------- persistence

  function savePending(p) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(p)); } catch (e) { /* private mode: tracking still works in this tab */ }
  }

  function loadPending() {
    try {
      var p = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
      if (p && p.v === 1 && /^[a-f0-9]{32}$/.test(p.nonce) && Date.now() - p.createdAt < PENDING_MAX_AGE) return p;
    } catch (e) { /* ignore corrupt data */ }
    clearPending();
    return null;
  }

  function clearPending() {
    try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* ignore */ }
  }

  function photoFromCode(code) {
    try {
      var json = code.split('\n')[1];
      return JSON.parse(json).photo || '';
    } catch (e) { return ''; }
  }

  // ------------------------------------------------------------ live preview

  function readValues() {
    return {
      name: fields.name.value, phone: fields.phone.value, email: fields.email.value,
      org: fields.org.value, title: fields.title.value
    };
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
    var v = VS.validation;
    var values = {
      name: v.normalize(fields.name.value), phone: v.normalize(fields.phone.value),
      email: v.normalize(fields.email.value), org: v.normalize(fields.org.value), title: v.normalize(fields.title.value)
    };
    setText('card-name', values.name || 'Your name');
    setText('card-role', roleLine(values) || 'Position · Organization');
    setText('card-phone', values.phone || '–');
    setText('card-email', values.email || '–');
    renderAvatar('card', values.name, state.photo && state.photo.dataUrl);
  }

  // ------------------------------------------------------------- validation

  function setFieldError(key, message) {
    var err = $('err-' + key);
    err.textContent = message || '';
    show(err, Boolean(message));
    var input = fields[key] || $('f-' + key);
    if (input) input.setAttribute('aria-invalid', message ? 'true' : 'false');
  }

  function showFormError(message) {
    var box = $('form-error');
    box.textContent = message;
    show(box, Boolean(message));
    if (message) box.focus();
  }

  function validateForm(requireConsent) {
    var result = VS.validation.validateContact(readValues());
    Object.keys(fields).forEach(function (k) { setFieldError(k, result.errors[k]); });
    var consentOk = !requireConsent || $('f-consent').checked;
    setFieldError('consent', consentOk ? '' : 'Please confirm that these details may be published publicly.');
    var firstBad = Object.keys(fields).filter(function (k) { return result.errors[k]; })[0];
    if (firstBad) fields[firstBad].focus();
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
      var status = $('photo-status');
      status.textContent = 'Optimised to ' + p.size + ' × ' + p.size + ' px JPEG, ' + VS.image.formatBytes(p.bytes) + '.';
      show(status, true);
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
      state.photo = await VS.image.processPhoto(file);
    } catch (err) {
      setPhotoError(err && err.message ? err.message : 'The image could not be processed.');
      // keep any previously accepted photo
    } finally {
      setPhotoBusy(false);
      $('photo-input').value = '';
      renderPhoto();
    }
  }

  // ----------------------------------------------------------- form actions

  function buildLocalVcf(values, photoBase64) {
    return VS.vcard.buildVCard(values, { photoBase64: photoBase64 || null });
  }

  function onDownloadOnly() {
    if (state.photoBusy) { showFormError('Please wait until the photo has been processed.'); return; }
    showFormError('');
    var result = validateForm(false);
    if (!result.valid) return;
    var text = buildLocalVcf(result.values, state.photo && state.photo.base64);
    downloadBlob(new Blob([text], { type: 'text/vcard;charset=utf-8' }), fileSlug(result.values.name) + '.vcf');
  }

  function onSubmit(event) {
    event.preventDefault();
    if (state.busy) return;
    showFormError('');
    if (state.photoBusy) { showFormError('Please wait until the photo has been processed.'); return; }
    var result = validateForm(true);
    if (!result.valid) {
      showFormError('Please correct the highlighted fields.');
      return;
    }
    if (!repoInfo) {
      showFormError('Publishing is not configured for this address. The site owner must set "owner" and "repo" in assets/js/config.js. You can still use "Download .vcf only".');
      return;
    }
    state.busy = true;
    var btn = $('submit-btn');
    btn.disabled = true;
    btn.querySelector('.btn-label').textContent = 'Generating…';
    try {
      var photo = state.photo && state.photo.base64;
      buildLocalVcf(result.values, photo); // proves the vCard can be generated before publishing
      var submission = VS.publish.createSubmission(result.values, photo);
      if (submission.code.length > MAX_CODE_CHARS) {
        throw new Error('The card is too large to submit. Please use a smaller photo.');
      }
      var pending = {
        v: 1,
        nonce: submission.nonce,
        createdAt: Date.now(),
        values: result.values,
        hasPhoto: Boolean(photo),
        code: submission.code
      };
      savePending(pending);
      startPublishing(pending, false);
    } catch (err) {
      showFormError(err.message || 'The vCard could not be generated.');
    } finally {
      state.busy = false;
      btn.disabled = false;
      btn.querySelector('.btn-label').textContent = 'Generate & publish';
    }
  }

  // ------------------------------------------------------------- publishing

  function setStep(name, status) {
    var el = document.querySelector('.step[data-step="' + name + '"]');
    el.classList.remove('is-done', 'is-active', 'is-error');
    if (status) el.classList.add('is-' + status);
    if (status === 'active') el.setAttribute('aria-current', 'step');
    else el.removeAttribute('aria-current');
  }

  function setSubmitted(issue) {
    setStep('submit', 'done');
    show($('submit-instructions'), false);
    var done = $('submit-done-text');
    done.textContent = '';
    done.append('Submitted on GitHub');
    if (issue && issue.url) {
      done.append(' as ');
      var a = document.createElement('a');
      a.href = issue.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = 'issue #' + issue.number;
      done.append(a);
    }
    done.append('.');
    show(done, true);
  }

  function hidePublishError() {
    show($('publish-error'), false);
    show($('network-warning'), false);
  }

  function showPublishError(err) {
    var kind = err.kind || 'error';
    setText('publish-error-text', err.message || 'Something went wrong.');
    if (err.issue && err.issue.url) {
      $('error-issue-link').href = err.issue.url;
      show($('error-issue-link'), true);
      setSubmitted(err.issue);
      setText('workflow-text', kind === 'rejected' ? 'The submission was rejected.' : 'The workflow did not finish.');
    }
    var retryable = ['timeout', 'unreachable', 'network', 'error'].indexOf(kind) >= 0;
    show($('check-again-btn'), retryable);
    var failedStep = kind === 'unreachable' ? 'verify' : (kind === 'timeout' ? null : 'workflow');
    if (failedStep) setStep(failedStep, 'error');
    show($('publish-error'), true);
    $('publish-error').focus();
  }

  function onStatus(s) {
    show($('network-warning'), s.phase === 'offline');
    if (s.phase === 'offline') return;
    if (s.issue) {
      var link = $('error-issue-link');
      link.href = s.issue.url;
      show(link, true);
      state.pending.issue = { number: s.issue.number, url: s.issue.url };
      savePending(state.pending);
    }
    switch (s.phase) {
      case 'waiting-submit':
        if (state.pending.issue) {
          setSubmitted(state.pending.issue);
          setStep('workflow', 'active');
          setText('workflow-text', 'Checking the status of your submission…');
        } else {
          setStep('submit', 'active');
        }
        break;
      case 'processing':
        setSubmitted(s.issue);
        setStep('workflow', 'active');
        setText('workflow-text', 'GitHub Actions is validating your submission and saving the contact file…');
        break;
      case 'awaiting-approval':
        setSubmitted(s.issue);
        setStep('workflow', 'active');
        setText('workflow-text', 'Your submission is valid and is waiting for a maintainer to approve it. You can close this tab and come back later.');
        break;
      case 'published':
        setSubmitted(s.issue);
        setStep('workflow', 'active');
        setText('workflow-text', 'Saved to the repository. Deploying to GitHub Pages (usually 1–3 minutes)…');
        break;
      case 'verifying':
        if (!state.pending.issue) setSubmitted(null);
        else setSubmitted(state.pending.issue);
        setStep('workflow', 'done');
        setText('workflow-text', 'Published to contacts/' + s.receipt.id + '.vcf.');
        setStep('verify', 'active');
        setText('verify-text', 'Checking ' + s.receipt.url + ' …');
        break;
    }
  }

  function startPublishing(pending, resumed) {
    state.pending = pending;
    var values = pending.values;
    var photo = photoFromCode(pending.code);

    setText('pub-name', values.name);
    ['generate', 'submit', 'workflow', 'verify'].forEach(function (s) { setStep(s, null); });
    setStep('generate', 'done');
    var vcf = buildLocalVcf(values, photo);
    setText('gen-text', 'vCard 3.0, ' + VS.image.formatBytes(new Blob([vcf]).size) + (photo ? ', photo embedded.' : ', no photo.'));
    if (state.localVcfUrl) URL.revokeObjectURL(state.localVcfUrl);
    state.localVcfUrl = URL.createObjectURL(new Blob([vcf], { type: 'text/vcard;charset=utf-8' }));
    var local = $('local-vcf-link');
    local.href = state.localVcfUrl;
    local.download = fileSlug(values.name) + '.vcf';

    var link = VS.publish.issueUrl(repoInfo, { nonce: pending.nonce, code: pending.code });
    $('open-github-btn').href = link.url;
    $('open-github-prefilled-btn').href = link.url;
    show($('submit-prefill-flow'), link.prefilled);
    show($('submit-copy-flow'), !link.prefilled);
    show($('submit-instructions'), true);
    show($('submit-done-text'), false);
    $('code-box').value = pending.code;
    setText('copy-status', '');
    setText('workflow-text', 'Starts automatically after you submit the form.');
    setText('verify-text', 'The QR code is created only after the public file has been checked.');
    show($('error-issue-link'), false);
    show($('resume-banner'), resumed);

    showView('publish');
    runWait();
  }

  async function runWait() {
    if (state.controller) state.controller.abort();
    var controller = new AbortController();
    state.controller = controller;
    hidePublishError();
    var p = state.pending;
    try {
      var result = await VS.publish.waitForPublication({
        nonce: p.nonce,
        expected: { name: p.values.name, phone: p.values.phone, hasPhoto: p.hasPhoto },
        repoInfo: repoInfo,
        signal: controller.signal,
        onStatus: onStatus
      });
      if (state.controller !== controller) return;
      setStep('verify', 'done');
      showSuccess(result);
    } catch (err) {
      if (err && err.kind === 'aborted') return;
      if (state.controller !== controller) return;
      showPublishError(err);
    }
  }

  function cancelPublishing() {
    if (state.controller) state.controller.abort();
    state.controller = null;
    state.pending = null;
    clearPending();
    show($('resume-banner'), false);
  }

  function onEdit() {
    var submitted = state.pending && state.pending.issue;
    var msg = submitted
      ? 'Your submission is already on GitHub and may still be published. Stop tracking it and go back to the form?'
      : 'Go back to the form? If you have already submitted the GitHub form, the contact may still be published.';
    if (!window.confirm(msg)) return;
    var values = state.pending && state.pending.values;
    cancelPublishing();
    if (values) Object.keys(fields).forEach(function (k) { fields[k].value = values[k] || ''; });
    updatePreview();
    showView('form');
  }

  // ---------------------------------------------------------------- success

  function showSuccess(result) {
    var p = state.pending;
    renderSuccess({
      url: result.receipt.url,
      id: result.receipt.id,
      values: p.values,
      photo: photoFromCode(p.code),
      issue: p.issue
    });
    show($('resume-banner'), false);
    clearPending();
    state.controller = null;
  }

  /** Fill in and show the success screen. card = {url, id, values, photo, issue}. */
  function renderSuccess(card) {
    var values = card.values;
    state.result = { url: card.url, id: card.id, name: values.name, values: values, qr: null, mode: 'contact' };

    setText('s-name', values.name);
    setText('s-role', roleLine(values));
    renderAvatar('s', values.name, card.photo ? 'data:image/jpeg;base64,' + card.photo : null);
    $('s-url').value = card.url;
    var vcfLink = $('dl-vcf-link');
    vcfLink.href = card.url;
    vcfLink.download = fileSlug(values.name) + '.vcf';
    show($('s-delete-tip'), Boolean(card.issue));
    var reopen = new URL('#card=' + card.id, VS.publish.siteBase()).href;
    $('s-reopen-link').href = reopen;
    $('s-reopen-link').textContent = reopen;

    var radio = document.querySelector('input[name="qr-mode"][value="contact"]');
    radio.checked = true;
    renderQr('contact');
    showView('success');
  }

  /** Draw the QR code for the chosen type: 'contact' (vCard inside) or 'link' (URL). */
  function renderQr(mode) {
    var r = state.result;
    if (!r) return;
    r.mode = mode;
    var box = $('qr-box');
    var err = $('success-error');
    box.textContent = '';
    show(err, false);
    try {
      // Embedded contact: level M keeps the denser code printable. URL: level Q.
      var content = mode === 'contact' ? VS.vcard.buildQrVCard(r.values) : r.url;
      var qr = VS.qr.create(content, mode === 'contact' ? 'M' : 'Q');
      r.qr = qr;
      box.innerHTML = VS.qr.toSvg(qr, { title: 'Contact: ' + r.name }).replace(/^<\?xml[^>]*>\s*/, '');
      $('dl-svg-btn').disabled = false;
      $('dl-png-btn').disabled = false;
      setText('qr-caption', mode === 'contact'
        ? 'Scan with a phone camera, then tap "Add contact".'
        : 'Scan with a phone camera to open the contact file.');
      // About 0.4 mm per module scans reliably with phone cameras.
      var cm = Math.max(2, Math.ceil((qr.getModuleCount() + 8) * 0.4) / 10);
      setText('qr-size-tip', 'Print this code at least ' + cm.toFixed(1) + ' × ' + cm.toFixed(1) +
        ' cm and keep the white border around it.');
    } catch (e) {
      r.qr = null;
      box.textContent = 'QR code unavailable';
      $('dl-svg-btn').disabled = true;
      $('dl-png-btn').disabled = true;
      err.textContent = 'The QR code could not be generated (' + (e.message || 'unknown error') + ').' +
        (mode === 'contact' ? ' Try the Link QR instead.' : ' Your vCard URL above still works.');
      show(err, true);
    }
  }

  function qrFileName(r, ext) {
    return fileSlug(r.name) + (r.mode === 'contact' ? '-contact-qr.' : '-link-qr.') + ext;
  }

  function onDownloadSvg() {
    var r = state.result;
    if (!r || !r.qr) return;
    var svg = VS.qr.toSvg(r.qr, { title: 'Contact: ' + r.name });
    downloadBlob(new Blob([svg], { type: 'image/svg+xml' }), qrFileName(r, 'svg'));
  }

  /** Reopen a published card from its address: index.html#card=<id>. */
  async function openPublishedCard(id) {
    var url = new URL('contacts/' + id + '.vcf', VS.publish.siteBase()).href;
    try {
      var res = await fetch(url + '?t=' + Date.now(), { cache: 'no-store' });
      if (!res.ok) throw new Error(res.status === 404 ? 'This card does not exist or was removed.' : 'HTTP ' + res.status);
      var c = VS.vcard.readContact(await res.text());
      if (!c.name || !c.phone) throw new Error('The card file could not be read.');
      renderSuccess({
        url: url, id: id, photo: c.photoBase64,
        values: { name: c.name, phone: c.phone, email: c.email, org: c.org, title: c.title }
      });
      setText('success-title', 'Your digital business card');
    } catch (e) {
      showFormError('Could not open card ' + id + ': ' + e.message);
    }
  }

  function onDownloadPng() {
    var r = state.result;
    if (!r || !r.qr) return;
    VS.qr.toPngBlob(r.qr, 1200).then(function (blob) {
      downloadBlob(blob, qrFileName(r, 'png'));
    }, function () {
      var e = $('success-error');
      e.textContent = 'PNG export failed in this browser. Please use the SVG download.';
      show(e, true);
    });
  }

  function onCopyUrl() {
    var url = $('s-url').value;
    copyText(url).then(function (ok) {
      if (ok) flashStatus('copy-url-status', 'Copied to clipboard.');
      else {
        $('s-url').select();
        flashStatus('copy-url-status', 'Press Ctrl+C (or ⌘C) to copy.');
      }
    });
  }

  function onAnother() {
    if (location.hash) history.replaceState(null, '', location.pathname + location.search);
    setText('success-title', 'Your digital business card is ready');
    state.result = null;
    state.pending = null;
    state.photo = null;
    $('contact-form').reset();
    Object.keys(fields).forEach(function (k) { setFieldError(k, ''); });
    setFieldError('consent', '');
    setPhotoError('');
    showFormError('');
    renderPhoto();
    showView('form');
    fields.name.focus();
  }

  // ------------------------------------------------------------------- init

  function init() {
    var form = $('contact-form');
    form.addEventListener('submit', onSubmit);
    Object.keys(fields).forEach(function (k) {
      fields[k].addEventListener('input', function () {
        updatePreview();
        if (!$('err-' + k).hidden) setFieldError(k, '');
        if (!$('form-error').hidden) showFormError('');
      });
      fields[k].addEventListener('blur', function () {
        if (!fields[k].value) return;
        var r = VS.validation.validateContact(readValues());
        setFieldError(k, r.errors[k]);
      });
    });
    $('f-consent').addEventListener('change', function () { setFieldError('consent', ''); });
    $('download-only-btn').addEventListener('click', onDownloadOnly);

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

    $('copy-code-btn').addEventListener('click', function () {
      copyText(state.pending.code).then(function (ok) {
        if (ok) flashStatus('copy-status', '✓ Copied. Now open the GitHub form.');
        else {
          var d = document.querySelector('.code-details');
          d.open = true;
          $('code-box').select();
          setText('copy-status', 'Automatic copy failed. Select the code below and copy it manually.');
        }
      });
    });
    $('code-box').addEventListener('focus', function () { this.select(); });
    $('check-again-btn').addEventListener('click', runWait);
    $('edit-btn').addEventListener('click', onEdit);

    $('dl-svg-btn').addEventListener('click', onDownloadSvg);
    $('dl-png-btn').addEventListener('click', onDownloadPng);
    $('copy-url-btn').addEventListener('click', onCopyUrl);
    $('another-btn').addEventListener('click', onAnother);

    if (repoInfo) {
      var rl = $('repo-link');
      rl.href = repoInfo.url;
      rl.textContent = repoInfo.slug;
      show($('repo-footer'), true);
    }

    document.querySelectorAll('input[name="qr-mode"]').forEach(function (input) {
      input.addEventListener('change', function () { if (input.checked) renderQr(input.value); });
    });

    renderPhoto();
    var cardMatch = /^#card=([a-f0-9]{10})$/.exec(location.hash);
    var pending = loadPending();
    if (cardMatch) openPublishedCard(cardMatch[1]);
    else if (pending && repoInfo) startPublishing(pending, true);
    window.addEventListener('hashchange', function () {
      var m = /^#card=([a-f0-9]{10})$/.exec(location.hash);
      if (m && !(state.result && state.result.id === m[1])) openPublishedCard(m[1]);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
