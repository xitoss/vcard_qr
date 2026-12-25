/*
 * Softcard - profile editor (/dashboard/new, /dashboard/p/<slug>).
 *
 * Scalar fields carry data-field="<key>". Repeatable sections are rendered
 * from <template id="tpl-<list>"> with inputs carrying data-key="<key>";
 * dates use <key>_month + <key>_year and are combined into YYYY or YYYY-MM.
 * The server validates everything and answers errors with a field path such
 * as "experience.2.title", which is mapped back to the input here.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };

  var cfg = JSON.parse($('editor-data').textContent);
  var profile = cfg.profile;              // null for a new profile
  var data = profile ? profile.data : {};
  var LISTS = ['experience', 'education', 'projects', 'certifications', 'languages', 'links'];

  var state = {
    photo: null,          // new photo {base64, dataUrl}
    removePhoto: false,
    photoBusy: false,
    logo: null,           // new logo {dataUrl}
    removeLogo: false,
    logoBusy: false,
    skills: (data.skills || []).slice(),
    dirty: false,
    saving: false
  };
  var seq = 0;

  // ------------------------------------------------------------- scalars

  var fields = {};
  document.querySelectorAll('[data-field]').forEach(function (el) { fields[el.getAttribute('data-field')] = el; });
  Object.keys(fields).forEach(function (k) { fields[k].value = data[k] || ''; });
  $('f-label').value = profile ? profile.label : '';

  document.querySelectorAll('[data-counter-for]').forEach(function (counter) {
    var input = $(counter.getAttribute('data-counter-for'));
    var update = function () { counter.textContent = input.value.length + ' / ' + input.maxLength; };
    input.addEventListener('input', update);
    update();
  });

  var accent = data.accent || 'teal';
  document.querySelectorAll('[data-accent]').forEach(function (r) { r.checked = r.value === accent; });
  if (cfg.premium) document.querySelectorAll('[data-design]').forEach(function (r) { r.checked = r.value === (data.design || 'basic'); });

  // A profession suggests themes that suit it (any theme can be chosen).
  function suggest() {
    var chosen = document.querySelector('[data-profession]:checked');
    var themes = chosen ? chosen.getAttribute('data-themes').split(' ') : [];
    document.querySelectorAll('[data-theme]').forEach(function (label) {
      var on = themes.indexOf(label.getAttribute('data-theme')) >= 0;
      label.classList.toggle('is-suggested', on);
      label.querySelector('.swatch-tip').hidden = !on;
    });
  }
  var profession = data.profession || '';
  document.querySelectorAll('[data-profession]').forEach(function (r) {
    r.checked = r.value === profession;
    r.addEventListener('change', suggest);
  });
  suggest();

  // Previews use the colour and profession chosen here, even before they are saved.
  document.querySelectorAll('[data-design-preview]').forEach(function (a) {
    a.addEventListener('click', function () {
      var colour = document.querySelector('[data-accent]:checked');
      var job = document.querySelector('[data-profession]:checked');
      a.href = a.href.split('&')[0] + (colour ? '&accent=' + colour.value : '') +
        (job ? '&profession=' + encodeURIComponent(job.value) : '');
    });
  });

  // --------------------------------------------------------------- lists

  function splitPeriod(value) {
    var m = /^(\d{4})(?:-(\d{2}))?$/.exec(value || '');
    return m ? { year: m[1], month: m[2] || '' } : { year: value || '', month: '' };
  }

  function itemTitle(list, node) {
    var v = function (k) { var el = node.querySelector('[data-key="' + k + '"]'); return el ? el.value.trim() : ''; };
    switch (list) {
      case 'experience': return [v('title'), v('company')].filter(Boolean).join(' · ');
      case 'education': return v('school');
      case 'languages': return [v('name'), v('level')].filter(Boolean).join(' · ');
      case 'links': return v('label');
      default: return v('name');
    }
  }

  function refreshItem(list, node) {
    var title = node.querySelector('[data-item-title]');
    var text = itemTitle(list, node);
    if (!title.hasAttribute('data-placeholder')) title.setAttribute('data-placeholder', title.textContent);
    title.textContent = text || title.getAttribute('data-placeholder');
    title.classList.toggle('placeholder', !text);
    var current = node.querySelector('[data-key="current"]');
    if (current) {
      node.querySelectorAll('[data-key^="end_"]').forEach(function (el) { el.disabled = current.checked; });
    }
  }

  function refreshList(list) {
    var container = document.querySelector('[data-list="' + list + '"]');
    if (!container) return;
    var count = container.children.length;
    var max = cfg.lists[list];
    var add = document.querySelector('[data-add="' + list + '"]');
    add.disabled = count >= max;
    document.querySelector('[data-count-for="' + list + '"]').textContent = count ? count + ' / ' + max : '';
    Array.prototype.forEach.call(container.children, function (node, i) {
      node.querySelector('[data-move="-1"]').disabled = i === 0;
      node.querySelector('[data-move="1"]').disabled = i === count - 1;
    });
  }

  function addItem(list, values, focus) {
    var container = document.querySelector('[data-list="' + list + '"]');
    if (!container) return null;
    var node = $('tpl-' + list).content.firstElementChild.cloneNode(true);
    var uid = list + '-' + (++seq);
    values = values || {};
    node.querySelectorAll('[data-key]').forEach(function (input) {
      var key = input.getAttribute('data-key');
      input.id = uid + '-' + key;
      var m = /^(.*)_(month|year)$/.exec(key);
      if (m) input.value = splitPeriod(values[m[1]])[m[2]];
      else if (input.type === 'checkbox') input.checked = values[key] === true;
      else input.value = values[key] || '';
      var errorKey = m ? m[1] : key;
      input.setAttribute('aria-describedby', uid + '-e-' + errorKey);
    });
    node.querySelectorAll('label[data-for]').forEach(function (label) { label.htmlFor = uid + '-' + label.getAttribute('data-for'); });
    node.querySelectorAll('[data-error-for]').forEach(function (err) { err.id = uid + '-e-' + err.getAttribute('data-error-for'); });
    node.addEventListener('input', function () { refreshItem(list, node); });
    node.addEventListener('change', function () { refreshItem(list, node); });
    node.querySelector('[data-remove]').addEventListener('click', function () {
      node.remove();
      refreshList(list);
      markDirty();
    });
    node.querySelectorAll('[data-move]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var dir = Number(btn.getAttribute('data-move'));
        if (dir < 0 && node.previousElementSibling) container.insertBefore(node, node.previousElementSibling);
        if (dir > 0 && node.nextElementSibling) container.insertBefore(node.nextElementSibling, node);
        refreshList(list);
        btn.focus();
        markDirty();
      });
    });
    container.appendChild(node);
    refreshItem(list, node);
    refreshList(list);
    if (focus) {
      var first = node.querySelector('input, select, textarea');
      if (first) first.focus();
    }
    return node;
  }

  function collectItem(node) {
    var item = {}, periods = {};
    node.querySelectorAll('[data-key]').forEach(function (input) {
      var key = input.getAttribute('data-key');
      var m = /^(.*)_(month|year)$/.exec(key);
      if (m) { (periods[m[1]] = periods[m[1]] || {})[m[2]] = input.value.trim(); return; }
      item[key] = input.type === 'checkbox' ? input.checked : input.value;
    });
    Object.keys(periods).forEach(function (k) {
      var p = periods[k];
      item[k] = p.year ? (p.month ? p.year + '-' + p.month : p.year) : (p.month ? 'month-' + p.month : '');
    });
    return item;
  }

  LISTS.forEach(function (list) {
    (data[list] || []).forEach(function (values) { addItem(list, values); });
    var add = document.querySelector('[data-add="' + list + '"]');
    if (add) add.addEventListener('click', function () { addItem(list, null, true); markDirty(); });
  });

  // -------------------------------------------------------------- skills

  var skillsBox = $('skills-box');
  var skillsInput = $('skills-input');

  function renderSkills() {
    if (!skillsBox) return;
    skillsBox.querySelectorAll('.tag').forEach(function (t) { t.remove(); });
    state.skills.forEach(function (skill, i) {
      var tag = $('tpl-tag').content.firstElementChild.cloneNode(true);
      tag.querySelector('[data-tag-text]').textContent = skill;
      var btn = tag.querySelector('button');
      btn.setAttribute('aria-label', 'Remove ' + skill);
      btn.addEventListener('click', function () { state.skills.splice(i, 1); renderSkills(); markDirty(); skillsInput.focus(); });
      skillsBox.insertBefore(tag, skillsInput);
    });
    $('skills-count').textContent = state.skills.length + ' / ' + cfg.skills.max;
    skillsInput.disabled = state.skills.length >= cfg.skills.max;
    skillsInput.placeholder = state.skills.length ? 'Add another skill' : 'e.g. Product strategy';
  }

  function addSkills(text) {
    var added = false;
    text.split(/[,\n]/).forEach(function (raw) {
      var skill = raw.replace(/\s+/g, ' ').trim().slice(0, cfg.skills.limit);
      if (!skill || state.skills.length >= cfg.skills.max) return;
      if (state.skills.some(function (s) { return s.toLowerCase() === skill.toLowerCase(); })) return;
      state.skills.push(skill);
      added = true;
    });
    if (added) { renderSkills(); markDirty(); }
  }

  if (skillsBox) {
    skillsBox.addEventListener('click', function (e) { if (e.target === skillsBox) skillsInput.focus(); });
    skillsInput.addEventListener('keydown', function (e) {
      if ((e.key === 'Enter' || e.key === ',') && skillsInput.value.trim()) {
        e.preventDefault();
        addSkills(skillsInput.value);
        skillsInput.value = '';
      } else if (e.key === 'Enter') {
        e.preventDefault();
      } else if (e.key === 'Backspace' && !skillsInput.value && state.skills.length) {
        state.skills.pop();
        renderSkills();
        markDirty();
      }
    });
    skillsInput.addEventListener('paste', function (e) {
      var text = (e.clipboardData || window.clipboardData).getData('text');
      if (/[,\n]/.test(text)) { e.preventDefault(); addSkills(text); }
    });
    skillsInput.addEventListener('blur', function () {
      if (skillsInput.value.trim()) { addSkills(skillsInput.value); skillsInput.value = ''; }
    });
    renderSkills();
  }

  // --------------------------------------------------------------- photo

  var photoImg = $('photo-img');
  var photoInitials = $('photo-initials');

  function renderPhoto() {
    var src = state.photo ? state.photo.dataUrl : (!state.removePhoto && profile && profile.photo ? profile.photo : '');
    photoImg.hidden = !src;
    photoInitials.hidden = !!src;
    if (src) photoImg.src = src; else photoImg.removeAttribute('src');
    $('photo-remove').hidden = !src;
    $('photo-choose-label').textContent = src ? 'Change photo' : 'Upload photo';
  }

  async function takePhoto(file) {
    if (!file || state.photoBusy) return;
    var err = $('e-photo');
    err.hidden = true;
    state.photoBusy = true;
    $('photo-spinner').hidden = false;
    try {
      state.photo = await QC.image.processPhoto(file);
      state.removePhoto = false;
      renderPhoto();
      markDirty();
    } catch (e) {
      err.textContent = e.message || 'The image could not be processed.';
      err.hidden = false;
    } finally {
      state.photoBusy = false;
      $('photo-spinner').hidden = true;
      $('photo-input').value = '';
    }
  }

  $('photo-input').addEventListener('change', function () { takePhoto(this.files && this.files[0]); });
  $('photo-remove').addEventListener('click', function () {
    state.photo = null;
    state.removePhoto = !!(profile && profile.has_photo);
    renderPhoto();
    markDirty();
  });
  var drop = $('photo-drop');
  ['dragenter', 'dragover'].forEach(function (t) {
    drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.add('drag'); });
  });
  ['dragleave', 'drop'].forEach(function (t) {
    drop.addEventListener(t, function () { drop.classList.remove('drag'); });
  });
  drop.addEventListener('drop', function (e) {
    e.preventDefault();
    takePhoto(e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]);
  });
  renderPhoto();

  // ---------------------------------------------------------------- logo

  function renderLogo() {
    var src = state.logo ? state.logo.dataUrl : (!state.removeLogo && profile && profile.logo ? profile.logo : '');
    $('logo-img').hidden = !src;
    $('logo-empty').hidden = !!src;
    $('logo-drop').classList.toggle('has-logo', !!src);
    if (src) $('logo-img').src = src; else $('logo-img').removeAttribute('src');
    $('logo-remove').hidden = !src;
    $('logo-choose-label').textContent = src ? 'Change logo' : 'Upload logo';
  }

  async function takeLogo(file) {
    if (!file || state.logoBusy) return;
    var err = $('e-logo');
    err.hidden = true;
    state.logoBusy = true;
    $('logo-spinner').hidden = false;
    try {
      state.logo = await QC.image.processLogo(file, 400);
      state.removeLogo = false;
      renderLogo();
      markDirty();
    } catch (e) {
      err.textContent = e.message || 'The image could not be processed.';
      err.hidden = false;
    } finally {
      state.logoBusy = false;
      $('logo-spinner').hidden = true;
      $('logo-input').value = '';
    }
  }

  $('logo-input').addEventListener('change', function () { takeLogo(this.files && this.files[0]); });
  $('logo-remove').addEventListener('click', function () {
    state.logo = null;
    state.removeLogo = !!(profile && profile.has_logo);
    renderLogo();
    markDirty();
  });
  var logoDrop = $('logo-drop');
  ['dragenter', 'dragover'].forEach(function (t) {
    logoDrop.addEventListener(t, function (e) { e.preventDefault(); logoDrop.classList.add('drag'); });
  });
  ['dragleave', 'drop'].forEach(function (t) {
    logoDrop.addEventListener(t, function () { logoDrop.classList.remove('drag'); });
  });
  logoDrop.addEventListener('drop', function (e) {
    e.preventDefault();
    takeLogo(e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]);
  });
  renderLogo();

  // ---------------------------------------------------------- dirty state

  var status = $('save-status');
  function markDirty() {
    if (state.saving) return;
    state.dirty = true;
    status.textContent = 'Unsaved changes';
  }
  document.querySelector('.editor-sections').addEventListener('input', function (e) {
    if (e.target.id !== 'photo-input' && e.target.id !== 'logo-input') markDirty();
  });
  document.querySelector('.editor-sections').addEventListener('change', function (e) {
    if (e.target.matches('select, [type="checkbox"], [type="radio"]')) markDirty();
  });
  window.addEventListener('beforeunload', function (e) {
    if (state.dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  // ---------------------------------------------------------------- save

  function collect() {
    var d = {};
    Object.keys(fields).forEach(function (k) { d[k] = fields[k].value; });
    if (cfg.premium) {
      d.skills = state.skills.slice();
      LISTS.forEach(function (list) {
        var container = document.querySelector('[data-list="' + list + '"]');
        d[list] = container ? Array.prototype.map.call(container.children, collectItem) : [];
      });
      var checked = document.querySelector('[data-accent]:checked');
      d.accent = checked ? checked.value : 'teal';
      d.design = document.querySelector('[data-design]:checked').value;
      var job = document.querySelector('[data-profession]:checked');
      d.profession = job ? job.value : '';
    }
    var body = { label: $('f-label').value, data: d };
    if (state.photo) body.photo = state.photo.base64;
    else if (state.removePhoto) body.remove_photo = true;
    if (state.logo) body.logo = state.logo.dataUrl;
    else if (state.removeLogo) body.remove_logo = true;
    return body;
  }

  /** Put a server error next to its field. Returns the element to focus.
   *  List paths use the index in the submitted array, which is the DOM order. */
  function showFieldError(path, message) {
    if (!path) return null;
    if (fields[path]) return QC.fieldError(fields[path], message);
    if (path === 'label') return QC.fieldError('f-label', message);
    if (path === 'photo') { QC.showAlert('e-photo', message); return drop; }
    if (path === 'logo') { QC.showAlert('e-logo', message); return logoDrop; }
    if (path === 'skills' && skillsInput) { QC.showAlert('e-skills', message); return skillsInput; }
    var m = /^(\w+)\.(\d+)\.(\w+)$/.exec(path);
    if (m) {
      var container = document.querySelector('[data-list="' + m[1] + '"]');
      var node = container && container.children[Number(m[2])];
      if (node) {
        var input = node.querySelector('[data-key="' + m[3] + '"]') || node.querySelector('[data-key="' + m[3] + '_year"]');
        var err = node.querySelector('[data-error-for="' + m[3] + '"]');
        if (input) { input.setAttribute('aria-invalid', 'true'); }
        if (err) { err.textContent = message; err.hidden = false; }
        return input || node;
      }
    }
    var listErr = $('e-' + path.split('.')[0]);
    if (listErr) { listErr.textContent = message; listErr.hidden = false; return listErr; }
    return null;
  }

  var saveBtn = $('save-btn');
  saveBtn.setAttribute('data-busy-text', 'Saving…');

  function save() {
    if (state.saving) return;
    if (state.photoBusy || state.logoBusy) { QC.toast('Please wait until the image is ready.', 'error'); return; }
    QC.clearErrors(document.querySelector('.editor-sections'));
    QC.showAlert('form-error', '');
    if (!fields.name.value.trim()) {
      QC.fieldError(fields.name, 'Your full name is required.');
      fields.name.scrollIntoView({ block: 'center' });
      fields.name.focus({ preventScroll: true });
      return;
    }
    var body = collect();
    state.saving = true;
    QC.busy(saveBtn, async function () {
      try {
        if (!profile) {
          var created = await QC.api('POST', '/api/profiles', body);
          state.dirty = false;
          window.location.assign('/dashboard/profiles?created=' + encodeURIComponent(created.slug));
          await new Promise(function () {});
        }
        var res = await QC.api('PUT', '/api/profiles/' + encodeURIComponent(profile.slug), body);
        profile.has_photo = res.has_photo;
        profile.photo = res.photo;
        state.photo = null;
        state.removePhoto = false;
        renderPhoto();
        profile.has_logo = res.has_logo;
        profile.logo = res.logo;
        state.logo = null;
        state.removeLogo = false;
        renderLogo();
        state.dirty = false;
        status.textContent = 'All changes saved';
        QC.toast('Changes saved. Your QR code shows the new version.');
      } catch (err) {
        var target = showFieldError(err.field, err.message);
        QC.showAlert('form-error', err.message);
        var focusEl = target || $('form-error');
        focusEl.scrollIntoView({ block: 'center', behavior: 'smooth' });
        if (focusEl.focus) focusEl.focus({ preventScroll: true });
      } finally {
        state.saving = false;
      }
    });
  }

  saveBtn.addEventListener('click', save);
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); }
  });

  // ------------------------------------------------------ QR in sidebar

  document.querySelectorAll('[data-qr-download]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      QC.downloadQr(profile.url, fields.name.value || 'profile', btn.getAttribute('data-qr-download'), 'Q', profile.qr_design)
        .catch(function (e) { QC.toast(e.message, 'error'); });
    });
  });

  // ------------------------------------------------- section highlight

  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.editor-nav a[href^="#sec-"]'));
  if ('IntersectionObserver' in window && navLinks.length) {
    var visible = {};
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { visible[en.target.id] = en.isIntersecting; });
      var first = navLinks.find(function (a) { return visible[a.getAttribute('href').slice(1)]; });
      navLinks.forEach(function (a) { a.classList.toggle('active', a === first); });
    }, { rootMargin: '-140px 0px -55% 0px' });
    document.querySelectorAll('.esec').forEach(function (s) { observer.observe(s); });
  }
})();
