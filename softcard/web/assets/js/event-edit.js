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

  // In person, online or both: show only the fields that apply.
  function showKind() {
    var kind = (form.querySelector('[name="kind"]:checked') || {}).value || 'in_person';
    form.querySelectorAll('[data-kind-show]').forEach(function (el) {
      el.hidden = el.getAttribute('data-kind-show').split(' ').indexOf(kind) < 0;
    });
    return kind;
  }
  form.querySelectorAll('[name="kind"]').forEach(function (r) { r.addEventListener('change', showKind); });

  // Agenda lines and questions: rows that can be added and removed.
  function rows(listId, addId, templateId) {
    var list = document.getElementById(listId), add = document.getElementById(addId);
    var max = Number(list.getAttribute('data-max'));
    var update = function () { add.hidden = list.querySelectorAll('[data-row]').length >= max; };
    add.addEventListener('click', function () {
      list.appendChild(document.getElementById(templateId).content.cloneNode(true));
      update();
      var inputs = list.querySelectorAll('[data-row]:last-child input');
      if (inputs.length) inputs[0].focus();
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
  var agendaList = rows('agenda', 'agenda-add', 'agenda-template');
  var questionList = rows('questions', 'questions-add', 'questions-template');

  /** The input for an error's field, also inside the rows (agenda_2_title, question_0). */
  function inputFor(field) {
    var m = /^agenda_(\d+)_(time|title)$/.exec(field);
    if (m) {
      var line = agendaList.querySelectorAll('[data-row]')[Number(m[1])];
      return line && line.querySelector('[name="agenda_' + m[2] + '"]');
    }
    m = /^question_(\d+)$/.exec(field);
    if (m) {
      var q = questionList.querySelectorAll('[data-row]')[Number(m[1])];
      return q && q.querySelector('[name="question_text"]');
    }
    return document.getElementById('f-' + field);
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('form-error', '');
    var v = function (name) { return form.elements[name].value; };
    var places = v('max_people').trim();
    var body = {
      title: v('title'), host: v('host'), starts: v('starts'), ends: v('ends'), closes: v('closes'),
      utc_offset: offsetFor(v('starts')), place: v('place'), online_url: v('online_url'), description: v('description'),
      max_people: places === '' ? null : Number(places),
      kind: showKind(), venue: v('venue'), price: v('price'), profile: v('profile'),
      phone_required: document.getElementById('f-phone_required').checked,
      info: { dress_code: v('info_dress_code'), bring: v('info_bring'), parking: v('info_parking') },
      contact: { name: v('contact_name'), email: v('contact_email'), phone: v('contact_phone'), whatsapp: v('contact_whatsapp') },
      agenda: Array.prototype.map.call(agendaList.querySelectorAll('[data-row]'), function (row) {
        return { time: row.querySelector('[name="agenda_time"]').value, title: row.querySelector('[name="agenda_title"]').value };
      }),
      questions: Array.prototype.map.call(questionList.querySelectorAll('[data-row]'), function (row) {
        return { text: row.querySelector('[name="question_text"]').value, required: row.querySelector('[name="question_required"]').checked };
      })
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
        var input = err.field && inputFor(err.field);
        if (input && input.id) QC.fieldError(input, err.message).focus();
        else if (input) { input.setAttribute('aria-invalid', 'true'); input.focus(); QC.showAlert('form-error', err.message); }
        else { QC.showAlert('form-error', err.message); document.getElementById('form-error').scrollIntoView({ block: 'nearest' }); }
      }
    });
  });
})();
