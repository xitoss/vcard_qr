/*
 * Softcard - create or change a job (/dashboard/jobs/new, /dashboard/jobs/<number>/edit).
 * The last date is typed in the owner's time zone; the server gets it with the offset from UTC.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var form = document.getElementById('job-form');
  if (!form) return;
  var data = JSON.parse(document.getElementById('job-data').textContent);
  var number = form.getAttribute('data-number');
  var fixedOffset = form.hasAttribute('data-offset') ? Number(form.getAttribute('data-offset')) : null;
  var logoData = null, removeLogo = false, savedLogo = form.getAttribute('data-logo') || '';
  var remoteFrom = (data.remote_from || []).slice();

  function offsetFor(value) {
    if (fixedOffset !== null) return fixedOffset;
    var d = value ? new Date(value) : new Date();
    return isNaN(d.getTime()) ? -new Date().getTimezoneOffset() : -d.getTimezoneOffset();
  }
  function label(minutes) {
    var h = Math.floor(Math.abs(minutes) / 60), m = Math.abs(minutes) % 60;
    return 'GMT' + (minutes < 0 ? '-' : '+') + h + (m ? ':' + (m < 10 ? '0' : '') + m : '');
  }
  var note = document.getElementById('tz-note');
  function showZone() {
    var zone = '';
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { zone = ''; }
    var off = offsetFor(form.elements.apply_until.value);
    note.textContent = fixedOffset !== null
      ? 'Times are in the time zone of the job (' + label(off) + ').'
      : 'Times are in your time zone' + (zone ? ', ' + zone.replace(/_/g, ' ') : '') + ' (' + label(off) + ').';
  }
  form.elements.apply_until.addEventListener('change', showZone);
  showZone();

  function picked(name) { return (form.querySelector('[name="' + name + '"]:checked') || {}).value; }

  // Workplace: remote jobs ask where applicants can be from; city and country become optional.
  function showWorkplace() {
    var remote = picked('workplace') === 'remote';
    form.querySelectorAll('[data-remote-only]').forEach(function (el) { el.hidden = !remote; });
    form.querySelectorAll('[data-remote-optional]').forEach(function (el) { el.hidden = !remote; });
    return picked('workplace');
  }
  form.querySelectorAll('[name="workplace"]').forEach(function (r) { r.addEventListener('change', showWorkplace); });

  // Salary: range, fixed amount or negotiable.
  function showSalary() {
    var kind = picked('salary_kind');
    form.querySelectorAll('[data-salary-show]').forEach(function (el) {
      el.hidden = el.getAttribute('data-salary-show').split(' ').indexOf(kind) < 0;
    });
    form.querySelectorAll('[data-salary-label]').forEach(function (el) { el.hidden = el.getAttribute('data-salary-label') !== kind; });
    return kind;
  }
  form.querySelectorAll('[name="salary_kind"]').forEach(function (r) { r.addEventListener('change', showSalary); });

  // Choosing a country suggests its currency, until the owner picks one themselves.
  var currency = document.getElementById('f-currency');
  var currencyTouched = !!number;
  currency.addEventListener('change', function () { currencyTouched = true; });
  document.getElementById('f-country').addEventListener('change', function () {
    var suggested = data.currency_of[this.value];
    if (suggested && !currencyTouched) currency.value = suggested;
  });

  // Remote: the countries applicants can be from, as removable chips.
  var chips = document.getElementById('remote-chips'), add = document.getElementById('f-remote_from');
  function drawChips() {
    chips.replaceChildren();
    remoteFrom.forEach(function (code) {
      var chip = document.createElement('span');
      chip.className = 'job-chip';
      chip.textContent = data.countries[code] || code;
      var x = document.createElement('button');
      x.type = 'button';
      x.setAttribute('aria-label', 'Remove ' + (data.countries[code] || code));
      x.setAttribute('data-code', code);
      x.textContent = '×';
      chip.appendChild(x);
      chips.appendChild(chip);
    });
    if (!remoteFrom.length) {
      var none = document.createElement('span');
      none.className = 'muted small';
      none.textContent = 'Anywhere';
      chips.appendChild(none);
    }
    add.disabled = remoteFrom.length >= data.max_remote;
  }
  add.addEventListener('change', function () {
    if (this.value && remoteFrom.indexOf(this.value) < 0) remoteFrom.push(this.value);
    this.value = '';
    drawChips();
  });
  chips.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-code]');
    if (!btn) return;
    remoteFrom = remoteFrom.filter(function (c) { return c !== btn.getAttribute('data-code'); });
    drawChips();
    add.focus();
  });
  drawChips();

  // WhatsApp: "Same as tel".
  var same = document.getElementById('f-whatsapp_same'), wa = document.getElementById('f-contact_whatsapp');
  same.addEventListener('change', function () { wa.disabled = same.checked; if (same.checked) wa.value = ''; });

  // The logo, shown in the field itself, with whether it is saved.
  var thumb = document.getElementById('logo-thumb'), emptyThumb = thumb.innerHTML;
  var removeBtn = document.getElementById('logo-remove');
  function logoState() {
    var src = logoData || (removeLogo ? '' : savedLogo);
    if (src) {
      var img = document.createElement('img');
      img.src = src;
      img.alt = 'Your logo';
      thumb.replaceChildren(img);
    } else {
      thumb.innerHTML = emptyThumb;
    }
    var status = document.getElementById('logo-status');
    status.textContent = logoData ? 'New logo chosen. It is saved with the job.'
      : (removeLogo && savedLogo) ? 'The logo will be removed when you save.'
      : savedLogo ? 'Logo saved.' : 'No logo yet.';
    status.classList.toggle('is-pending', !!logoData || (removeLogo && !!savedLogo));
    document.getElementById('logo-pick-text').textContent = src ? 'Change logo' : 'Choose a logo';
    removeBtn.hidden = !src;
  }
  document.getElementById('f-logo').addEventListener('change', function () {
    var file = this.files && this.files[0];
    this.value = '';
    QC.clearErrors(form);
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) { QC.fieldError('f-logo', 'This picture is too large (more than 10 MB).'); return; }
    var url = URL.createObjectURL(file), img = new Image();
    img.onload = function () {
      URL.revokeObjectURL(url);
      var scale = Math.min(1, 600 / Math.max(img.naturalWidth, img.naturalHeight));
      var c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(img.naturalWidth * scale));
      c.height = Math.max(1, Math.round(img.naturalHeight * scale));
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      logoData = c.toDataURL('image/png');
      removeLogo = false;
      logoState();
    };
    img.onerror = function () { URL.revokeObjectURL(url); QC.fieldError('f-logo', 'This picture could not be read. Use a PNG, JPG or WebP file.'); };
    img.src = url;
  });
  removeBtn.addEventListener('click', function () { logoData = null; removeLogo = true; logoState(); });

  // The owner's questions: rows that can be added and removed; choices only for "Choice".
  var questions = document.getElementById('questions'), addQuestion = document.getElementById('questions-add');
  function updateQuestions() { addQuestion.hidden = questions.querySelectorAll('[data-row]').length >= Number(questions.getAttribute('data-max')); }
  addQuestion.addEventListener('click', function () {
    questions.appendChild(document.getElementById('questions-template').content.cloneNode(true));
    updateQuestions();
    questions.querySelector('[data-row]:last-child input').focus();
  });
  questions.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-row-remove]');
    if (!btn) return;
    btn.closest('[data-row]').remove();
    updateQuestions();
    addQuestion.focus();
  });
  questions.addEventListener('change', function (e) {
    if (e.target.name !== 'question_kind') return;
    e.target.closest('[data-row]').querySelector('[name="question_choices"]').hidden = e.target.value !== 'choice';
  });
  updateQuestions();

  var submitter = null;
  form.querySelectorAll('[type="submit"]').forEach(function (b) { b.addEventListener('click', function () { submitter = b; }); });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var button = e.submitter || submitter || form.querySelector('[type="submit"]');
    var publish = button.getAttribute('data-publish') === '1';
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    var v = function (name) { return form.elements[name].value; };
    var checked = function (name) { var el = form.querySelector('[name="' + name + '"]'); return !!(el && el.checked); };
    var body = {
      title: v('title'), job_type: v('job_type'), vacancies: v('vacancies').trim(), workplace: showWorkplace(),
      city: v('city'), country: v('country'), remote_from: remoteFrom,
      salary_kind: showSalary(), salary_min: v('salary_min').trim(), salary_max: v('salary_max').trim(),
      currency: v('currency'), salary_period: v('salary_period'),
      experience: v('experience'), education: v('education'),
      duties: v('duties'), requirements: v('requirements'), benefits: v('benefits'), hours: v('hours'),
      apply_until: v('apply_until'), utc_offset: offsetFor(v('apply_until')),
      company: v('company'), company_site: v('company_site'), company_about: v('company_about'), profile: v('profile'),
      contact: {
        name: v('contact_name'), title: v('contact_title'), email: v('contact_email'), phone: v('contact_phone'),
        whatsapp: same.checked ? '' : v('contact_whatsapp'), whatsapp_same: same.checked,
        show: { name: checked('show_name'), email: checked('show_email'), phone: checked('show_phone'),
                whatsapp: checked('show_whatsapp'), profile: checked('show_profile') }
      }
    };
    body.form = { fields: {}, questions: [] };
    form.querySelectorAll('[name^="field_"]').forEach(function (s) { body.form.fields[s.name.slice(6)] = s.value; });
    questions.querySelectorAll('[data-row]').forEach(function (row) {
      body.form.questions.push({
        text: row.querySelector('[name="question_text"]').value, kind: row.querySelector('[name="question_kind"]').value,
        choices: row.querySelector('[name="question_choices"]').value.split('\n'),
        required: row.querySelector('[name="question_required"]').checked
      });
    });
    ['vacancies', 'salary_min', 'salary_max', 'experience'].forEach(function (k) { body[k] = body[k] === '' ? null : Number(body[k]); });
    if (form.elements.listed) body.listed = form.elements.listed.checked;
    if (logoData) body.logo = logoData;
    if (number && removeLogo) body.remove_logo = true;
    if (!number) body.publish = publish;
    if (!body.title.trim()) { QC.fieldError('f-title', 'The job title is required.').focus(); return; }
    if (!body.apply_until) { QC.fieldError('f-apply_until', 'The last date to apply is required.').focus(); return; }
    QC.busy(button, async function () {
      try {
        var res = await QC.api(number ? 'PUT' : 'POST', number ? '/api/jobs/' + number : '/api/jobs', body);
        var target = res.number;
        if (number && publish) {
          try { await QC.api('POST', '/api/jobs/' + number + '/publish', {}); }
          catch (err) { window.location.assign(res.page + '?saved=1&error=' + encodeURIComponent(err.message)); return; }
        }
        if (!number && res.error) { window.location.assign(res.page + '?saved=1&error=' + encodeURIComponent(res.error)); return; }
        window.location.assign(number ? res.page + '?saved=1' : '/dashboard/jobs?created=' + target);
      } catch (err) {
        var input = err.field && (document.getElementById('f-' + err.field));
        var qm = err.field && /^question_(\d+)$/.exec(err.field);
        if (qm) input = (questions.querySelectorAll('[data-row]')[Number(qm[1])] || document).querySelector('[name="question_text"]');
        if (err.field && err.field.indexOf('contact_') === 0) input = document.getElementById('f-' + err.field);
        if (input && input.id) QC.fieldError(input, err.message).focus();
        else if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); QC.showAlert('form-error', err.message); }
        else { QC.showAlert('form-error', err.message); document.getElementById('form-error').scrollIntoView({ block: 'nearest' }); }
      }
    });
  });
})();
