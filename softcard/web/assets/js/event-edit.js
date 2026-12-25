/*
 * Softcard - create or change an event (/dashboard/events/new, /dashboard/events/<slug>/edit).
 * Times are typed in the owner's time zone; the server gets them with the offset from UTC.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var form = document.getElementById('event-form');
  if (!form) return;
  var slug = form.getAttribute('data-slug');
  var fixedOffset = form.hasAttribute('data-offset') ? Number(form.getAttribute('data-offset')) : null;
  var cover = null, removeCover = false;
  var preview = document.getElementById('cover-preview'), removeBtn = document.getElementById('cover-remove');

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
      ? 'Times are in the time zone of the event (' + label(off) + ').'
      : 'Times are in your time zone' + (zone ? ', ' + zone.replace(/_/g, ' ') : '') + ' (' + label(off) + ').';
  }
  form.elements.starts.addEventListener('change', showZone);
  showZone();

  function showCover(url) {
    preview.innerHTML = '';
    if (url) {
      var img = document.createElement('img');
      img.src = url;
      img.alt = '';
      preview.appendChild(img);
    }
    preview.hidden = !url;
    removeBtn.hidden = !url;
  }

  function shrink(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        var scale = Math.min(1, 1600 / img.naturalWidth, 900 / img.naturalHeight);
        var canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
        var ctx = canvas.getContext('2d');
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL('image/jpeg', 0.85));
      };
      img.onerror = function () { URL.revokeObjectURL(url); reject(new Error('This picture could not be read. Use a PNG, JPG or WebP file.')); };
      img.src = url;
    });
  }

  document.getElementById('f-cover').addEventListener('change', async function (e) {
    var file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    QC.clearErrors(form);
    if (file.size > 15 * 1024 * 1024) { QC.fieldError('f-cover', 'This picture is too large (more than 15 MB).'); return; }
    try {
      cover = await shrink(file);
      removeCover = false;
      showCover(cover);
    } catch (err) {
      QC.fieldError('f-cover', err.message);
    }
  });
  removeBtn.addEventListener('click', function () {
    cover = null;
    removeCover = true;
    showCover('');
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    var v = function (name) { return form.elements[name].value; };
    var places = v('max_people').trim();
    var body = {
      title: v('title'), host: v('host'), starts: v('starts'), ends: v('ends'), closes: v('closes'),
      utc_offset: offsetFor(v('starts')), place: v('place'), online_url: v('online_url'), description: v('description'),
      max_people: places === '' ? null : Number(places)
    };
    if (places !== '' && !(Number.isInteger(body.max_people) && body.max_people > 0)) {
      QC.fieldError('f-max_people', 'Enter a whole number, or leave it empty for no limit.').focus();
      return;
    }
    if (!body.title.trim()) { QC.fieldError('f-title', 'The name of the event is required.').focus(); return; }
    if (!body.starts) { QC.fieldError('f-starts', 'The start is required.').focus(); return; }
    if (cover) body.cover = cover;
    if (slug && removeCover) body.remove_cover = true;
    if (!slug) body.notify = document.getElementById('f-notify').checked;
    var button = document.getElementById('event-save');
    QC.busy(button, async function () {
      try {
        var res = await QC.api(slug ? 'PUT' : 'POST', slug ? '/api/events/' + slug : '/api/events', body);
        window.location.assign(slug ? res.page + '?saved=1' : '/dashboard/events?created=' + res.slug);
      } catch (err) {
        var input = err.field && document.getElementById('f-' + err.field);
        if (input) QC.fieldError(input, err.message).focus();
        else { QC.showAlert('form-error', err.message); document.getElementById('form-error').scrollIntoView({ block: 'nearest' }); }
      }
    });
  });
})();
