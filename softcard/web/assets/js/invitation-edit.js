/*
 * Softcard - create or change an invitation (/dashboard/invitations/new/<kind>, /dashboard/invitations/<slug>/edit).
 * Photos are uploaded as soon as they are chosen (made smaller first); the form then sends only their keys.
 * Times are typed in the owner's time zone; the server gets them with the offset from UTC.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var form = document.getElementById('invite-form');
  if (!form) return;
  var slug = form.getAttribute('data-slug'), kind = form.getAttribute('data-kind');
  var fixedOffset = form.hasAttribute('data-offset') ? Number(form.getAttribute('data-offset')) : null;
  var uploading = 0;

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
    var off = offsetFor(form.elements.starts.value);
    note.textContent = fixedOffset !== null
      ? 'Times are in the time zone of the invitation (' + label(off) + ').'
      : 'Times are in your time zone' + (zone ? ', ' + zone.replace(/_/g, ' ') : '') + ' (' + label(off) + ').';
  }
  form.elements.starts.addEventListener('change', showZone);
  showZone();

  // ------------------------------------------------------------ photos

  /** A JPEG data URL of at most 1600 px on its longest side, small enough to upload (a logo: a PNG of 600 px). */
  function shrink(file, logo) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        var scale = Math.min(1, (logo ? 600 : 1600) / Math.max(img.naturalWidth, img.naturalHeight));
        var canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
        var ctx = canvas.getContext('2d');
        if (logo) {                                   // keep the transparency
          ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
          resolve(canvas.toDataURL('image/png'));
          return;
        }
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        var quality = 0.85, data = canvas.toDataURL('image/jpeg', quality);
        while (data.length > 950000 && quality > 0.45) {
          quality -= 0.1;
          data = canvas.toDataURL('image/jpeg', quality);
        }
        resolve(data);
      };
      img.onerror = function () { URL.revokeObjectURL(url); reject(new Error('This photo could not be read. Use a PNG, JPG or WebP file.')); };
      img.src = url;
    });
  }

  function setPhoto(box, key, url) {
    var thumb = box.querySelector('[data-photo-thumb]');
    box.querySelector('[data-photo-key]').value = key || '';
    if (url) {
      var img = document.createElement('img');
      img.src = url;
      img.alt = '';
      thumb.replaceChildren(img);
    } else {
      thumb.innerHTML = EMPTY;
    }
    box.querySelector('[data-photo-label]').textContent = key ? 'Change'
      : box.classList.contains('photo-pick-sm') ? 'Photo' : box.hasAttribute('data-photo-kind') ? 'Choose the logo' : 'Choose a photo';
    box.querySelector('[data-photo-remove]').hidden = !key;
  }
  var EMPTY = '<svg class="i" aria-hidden="true" focusable="false"><use href="/assets/images/icons.svg#image"></use></svg>';

  function photoError(box, message) {
    var row = box.closest('[data-row]');
    if (row) {
      QC.showAlert('form-error', message);
      document.getElementById('form-error').scrollIntoView({ block: 'nearest' });
    } else {
      QC.fieldError(box.closest('.field') || document.getElementById('f-photo'), message);
    }
  }

  form.addEventListener('change', async function (e) {
    var input = e.target.closest('[data-photo-file]');
    if (!input) return;
    var box = input.closest('[data-photo]'), file = input.files && input.files[0];
    input.value = '';
    if (!file) return;
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    if (file.size > 25 * 1024 * 1024) { photoError(box, 'This photo is too large (more than 25 MB).'); return; }
    var labelEl = box.querySelector('[data-photo-label]');
    uploading += 1;
    box.classList.add('is-busy');
    labelEl.textContent = 'Uploading…';
    try {
      var logo = box.getAttribute('data-photo-kind') === 'logo';
      var data = await shrink(file, logo);
      var res = await QC.api('POST', '/api/invitations/photos', logo ? { photo: data, kind: 'logo' } : { photo: data });
      setPhoto(box, res.key, data);
    } catch (err) {
      setPhoto(box, box.querySelector('[data-photo-key]').value, box.querySelector('[data-photo-thumb] img') ? box.querySelector('[data-photo-thumb] img').src : '');
      photoError(box, err.message);
    }
    uploading -= 1;
    box.classList.remove('is-busy');
  });

  form.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-photo-remove]');
    if (!btn) return;
    setPhoto(btn.closest('[data-photo]'), '', '');
  });

  // ------------------------------------------- rows: story, programme and photos

  function rows(listId, addId, templateId) {
    var list = document.getElementById(listId), add = document.getElementById(addId);
    if (!list) return null;                      // this type doesn't have them
    var max = Number(list.getAttribute('data-max'));
    var update = function () { add.hidden = list.querySelectorAll('[data-row]').length >= max; };
    add.addEventListener('click', function () {
      list.appendChild(document.getElementById(templateId).content.cloneNode(true));
      var row = list.querySelector('[data-row]:last-child');
      update();
      var first = row.querySelector('input.input');
      if (first) first.focus();
    });
    list.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-row-remove]');
      if (!btn) return;
      btn.closest('[data-row]').remove();
      update();
      add.focus();
    });
    update();
    return list;
  }
  var lists = {
    story: rows('story', 'story-add', 'story-template'),
    programme: rows('programme', 'programme-add', 'programme-template'),
    photos: rows('photos', 'photos-add', 'photos-template'),
    whatson: rows('whatson', 'whatson-add', 'whatson-template'),
    facts: rows('facts', 'facts-add', 'facts-template')
  };

  // Business: some parts belong to one occasion only.
  function showOccasion() {
    var picked = form.querySelector('[name="occasion"]:checked');
    var occasion = picked ? picked.value : form.getAttribute('data-occasion');
    form.querySelectorAll('[data-occasions]').forEach(function (el) {
      el.hidden = el.getAttribute('data-occasions').split(' ').indexOf(occasion) < 0;
    });
  }
  if (form.querySelector('[data-occasions]')) {
    form.addEventListener('change', function (e) { if (e.target.name === 'occasion') showOccasion(); });
    showOccasion();
  }

  /** The input for an error's field, also inside the rows (story_2_text, programme_0_title, photos_1_text). */
  function inputFor(field) {
    var m = /^(story|programme|photos|whatson|facts)_(\d+)_(\w+)$/.exec(field);
    if (m) {
      var row = lists[m[1]] && lists[m[1]].querySelectorAll('[data-row]')[Number(m[2])];
      return row && (row.querySelector('[name="' + m[1] + '_' + m[3] + '"]') || row.querySelector('input.input'));
    }
    return document.getElementById('f-' + field);
  }

  /** The rows of a list as objects: each field from its input, and the photo key. */
  function rowValues(name, fields) {
    if (!lists[name]) return undefined;
    return Array.prototype.map.call(lists[name].querySelectorAll('[data-row]'), function (row) {
      var out = {};
      fields.forEach(function (f) {
        var el = f === 'photo' ? row.querySelector('[data-photo-key]') : row.querySelector('[name="' + name + '_' + f + '"]');
        out[f] = el ? el.value : '';
      });
      return out;
    });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    if (uploading) { QC.showAlert('form-error', 'Please wait until the photos are uploaded.'); return; }
    // Not every type has every field (Business has no first line), so a missing field is empty.
    var v = function (name) { return form.elements[name] ? form.elements[name].value : ''; };
    var body = {
      kind: kind, intro: v('intro'), message: v('message'), closing: v('closing'),
      starts: v('starts'), ends: v('ends'), closes: v('closes'), utc_offset: offsetFor(v('starts')),
      venue: v('venue'), address: v('address')
    };
    var photo = document.querySelector('#f-photo [data-photo-key]');
    if (photo) body.photo = photo.value;
    var logoKey = document.querySelector('#f-logo [data-photo-key]');
    if (logoKey) body.logo = logoKey.value;
    ['host', 'title', 'bring', 'dress', 'parking', 'company', 'host_title', 'entrance', 'contact_name', 'contact_phone'].forEach(function (k) {
      if (form.elements[k]) body[k] = form.elements[k].value;
    });
    ['kids', 'pets', 'hide_address', 'ask_diet', 'ask_vehicle'].forEach(function (k) {
      if (form.elements[k]) body[k] = form.elements[k].checked;
    });
    ['wording', 'occasion'].forEach(function (k) {
      var picked = form.querySelector('[name="' + k + '"]:checked');
      if (picked) body[k] = picked.value;
    });
    if (form.elements.name_0) body.names = [v('name_0'), v('name_1')];
    if (form.elements.name) { body.name = v('name'); body.age = v('age') ? Number(v('age')) : null; }
    if (lists.story) body.story = rowValues('story', ['date', 'text', 'photo']);
    if (lists.programme) body.programme = rowValues('programme', ['time', 'title', 'who']);
    if (lists.photos) body.photos = rowValues('photos', ['photo', 'text']);
    if (lists.whatson) body.whatson = rowValues('whatson', ['icon', 'text']);
    if (lists.facts) body.facts = rowValues('facts', ['value', 'suffix', 'label']);
    var palette = form.querySelector('[name="palette"]:checked') || form.querySelector('input[type="color"][name="palette"]');
    if (palette) body.palette = palette.value;
    if (body.names && !body.names[0].trim()) { QC.fieldError('f-name_0', 'The name is required.').focus(); return; }
    if (body.names && !body.names[1].trim()) { QC.fieldError('f-name_1', 'The name is required.').focus(); return; }
    if (form.elements.name && !body.name.trim()) { QC.fieldError('f-name', 'The name is required.').focus(); return; }
    if (form.elements.age && !form.elements.age.checkValidity()) {
      QC.fieldError('f-age', 'The age must be a number from 1 to ' + form.elements.age.max + ', or empty.').focus(); return;
    }
    if (!body.starts) { QC.fieldError('f-starts', 'The date and time are required.').focus(); return; }
    var button = document.getElementById('invite-save');
    QC.busy(button, async function () {
      try {
        var res = await QC.api(slug ? 'PUT' : 'POST', slug ? '/api/invitations/' + slug : '/api/invitations', body);
        window.location.assign(slug ? res.page + '?saved=1' : res.page + '?created=1');
      } catch (err) {
        var input = err.field && inputFor(err.field);
        if (input && input.id) QC.fieldError(input, err.message).focus();
        else if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); QC.showAlert('form-error', err.message); }
        else { QC.showAlert('form-error', err.message); document.getElementById('form-error').scrollIntoView({ block: 'nearest' }); }
      }
    });
  });
})();
