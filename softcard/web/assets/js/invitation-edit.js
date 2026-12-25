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

  /** A JPEG data URL of at most 1600 px on its longest side, small enough to upload. */
  function shrink(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        var scale = Math.min(1, 1600 / Math.max(img.naturalWidth, img.naturalHeight));
        var canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
        var ctx = canvas.getContext('2d');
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
    box.querySelector('[data-photo-label]').textContent = key ? 'Change' : box.classList.contains('photo-pick-sm') ? 'Photo' : 'Choose a photo';
    box.querySelector('[data-photo-remove]').hidden = !key;
  }
  var EMPTY = '<svg class="i" aria-hidden="true" focusable="false"><use href="/assets/images/icons.svg#image"></use></svg>';

  function photoError(box, message) {
    var row = box.closest('[data-row]');
    if (row) {
      QC.showAlert('form-error', message);
      document.getElementById('form-error').scrollIntoView({ block: 'nearest' });
    } else {
      QC.fieldError(document.getElementById('f-photo'), message);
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
      var data = await shrink(file);
      var res = await QC.api('POST', '/api/invitations/photos', { photo: data });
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

  // ------------------------------------------------- rows: story and programme

  function rows(listId, addId, templateId) {
    var list = document.getElementById(listId), add = document.getElementById(addId);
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
  var storyList = rows('story', 'story-add', 'story-template');
  var programmeList = rows('programme', 'programme-add', 'programme-template');

  /** The input for an error's field, also inside the rows (story_2_text, programme_0_title). */
  function inputFor(field) {
    var m = /^(story|programme)_(\d+)_(\w+)$/.exec(field);
    if (m) {
      var row = (m[1] === 'story' ? storyList : programmeList).querySelectorAll('[data-row]')[Number(m[2])];
      return row && (row.querySelector('[name="' + m[1] + '_' + m[3] + '"]') || row.querySelector('input.input'));
    }
    return document.getElementById('f-' + field);
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    if (uploading) { QC.showAlert('form-error', 'Please wait until the photos are uploaded.'); return; }
    var v = function (name) { return form.elements[name].value; };
    var body = {
      kind: kind, names: [v('name_0'), v('name_1')], intro: v('intro'), message: v('message'), closing: v('closing'),
      starts: v('starts'), ends: v('ends'), closes: v('closes'), utc_offset: offsetFor(v('starts')),
      venue: v('venue'), address: v('address'),
      photo: document.querySelector('#f-photo [data-photo-key]').value,
      story: Array.prototype.map.call(storyList.querySelectorAll('[data-row]'), function (row) {
        return { date: row.querySelector('[name="story_date"]').value, text: row.querySelector('[name="story_text"]').value,
                 photo: row.querySelector('[data-photo-key]').value };
      }),
      programme: Array.prototype.map.call(programmeList.querySelectorAll('[data-row]'), function (row) {
        return { time: row.querySelector('[name="programme_time"]').value, title: row.querySelector('[name="programme_title"]').value };
      })
    };
    var palette = form.querySelector('[name="palette"]:checked');
    if (palette) body.palette = palette.value;
    if (!body.names[0].trim()) { QC.fieldError('f-name_0', 'The name is required.').focus(); return; }
    if (!body.names[1].trim()) { QC.fieldError('f-name_1', 'The name is required.').focus(); return; }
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
