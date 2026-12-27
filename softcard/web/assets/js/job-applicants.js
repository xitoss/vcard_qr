/*
 * Softcard - the owner's applicants: the list (/dashboard/jobs/<number>/applicants), where several
 * can get a new status at once, and one applicant (/dashboard/jobs/<number>/applicants/<seq>):
 * status, rating, private notes, delete.
 */
(function () {
  'use strict';
  var QC = window.Softcard;

  // ------------------------------------------------------------ the list
  var list = document.getElementById('applicants-page');
  if (list) {
    var number = list.getAttribute('data-number');
    var bar = document.getElementById('bulk-bar'), all = document.getElementById('pick-all');
    var picks = function () { return Array.prototype.slice.call(list.querySelectorAll('[data-pick]')); };
    var chosen = function () { return picks().filter(function (p) { return p.checked; }).map(function (p) { return Number(p.getAttribute('data-pick')); }); };
    var update = function () {
      var n = chosen().length;
      if (!bar) return;
      bar.hidden = !n;
      document.getElementById('bulk-count').textContent = n + ' selected';
      if (all) { all.checked = n && n === picks().length; all.indeterminate = n > 0 && n < picks().length; }
    };
    list.addEventListener('change', function (e) {
      if (e.target === all) picks().forEach(function (p) { p.checked = all.checked; });
      if (e.target === all || e.target.hasAttribute('data-pick')) update();
    });
    var dialog = document.getElementById('bulk-dialog');
    if (bar) {
      document.getElementById('bulk-apply').addEventListener('click', function () {
        var select = document.getElementById('bulk-status');
        var n = chosen().length;
        document.getElementById('bulk-text').textContent = n + ' applicant' + (n === 1 ? '' : 's') + ' will be changed to “' +
          select.options[select.selectedIndex].text + '”.';
        QC.openDialog(dialog);
      });
      document.getElementById('bulk-confirm').addEventListener('click', function (e) {
        var btn = e.currentTarget;
        QC.busy(btn, async function () {
          try {
            var r = await QC.api('PUT', '/api/jobs/' + number + '/applicants', { seqs: chosen(), status: document.getElementById('bulk-status').value });
            QC.closeDialog(dialog);
            QC.toast(r.changed + ' changed.');
            window.location.reload();
          } catch (err) { QC.toast(err.message, 'error'); }
        });
      });
    }
    update();
  }

  // ------------------------------------------------------- one applicant
  var page = document.getElementById('applicant-page');
  if (!page) return;
  var url = '/api/jobs/' + page.getAttribute('data-number') + '/applicants/' + page.getAttribute('data-seq');

  async function save(changes, ok) {
    try {
      var r = await QC.api('PUT', url, changes);
      if (ok) QC.toast(ok);
      document.dispatchEvent(new CustomEvent('applicant:saved', { detail: { changes: changes, result: r } }));
      return r;
    } catch (err) { QC.toast(err.message, 'error'); return null; }
  }

  var status = document.getElementById('status'), statusDialog = document.getElementById('status-dialog');
  if (status) {
    var confirmed = false;
    var apply = async function () {
      var value = status.value;
      var r = await save({ status: value }, 'Status saved. The applicant sees it now.');
      if (r) status.setAttribute('data-saved', value); else status.value = status.getAttribute('data-saved');
    };
    status.addEventListener('change', function () {
      if (status.value === 'not_selected') { confirmed = false; QC.openDialog(statusDialog); return; }
      apply();
    });
    document.getElementById('status-confirm').addEventListener('click', function () { confirmed = true; QC.closeDialog(statusDialog); apply(); });
    statusDialog.addEventListener('close', function () {
      if (!confirmed) status.value = status.getAttribute('data-saved');   // cancelled: back to the saved status
    });
  }

  var rating = page.querySelector('.rating');
  rating.addEventListener('click', async function (e) {
    var star = e.target.closest('[data-star]');
    if (!star) return;
    var n = Number(star.getAttribute('data-star'));
    if (n === Number(rating.getAttribute('data-rating'))) n = 0;            // the same star again: no rating
    var r = await save({ rating: n || null });
    if (!r) return;
    rating.setAttribute('data-rating', n);
    rating.querySelectorAll('[data-star]').forEach(function (b) {
      b.setAttribute('aria-checked', String(Number(b.getAttribute('data-star')) === n));
    });
  });

  var notes = document.getElementById('notes'), notesState = document.getElementById('notes-state'), timer = null, savedNotes = notes.value;
  var saveNotes = async function () {
    if (notes.value === savedNotes) return;
    notesState.textContent = 'Saving…';
    var r = await save({ notes: notes.value });
    if (r) { savedNotes = notes.value; notesState.textContent = 'Saved.'; } else notesState.textContent = '';
  };
  notes.addEventListener('input', function () { clearTimeout(timer); notesState.textContent = ''; timer = setTimeout(saveNotes, 1200); });
  notes.addEventListener('blur', function () { clearTimeout(timer); saveNotes(); });

  var deleteDialog = document.getElementById('delete-dialog');
  document.getElementById('delete-applicant').addEventListener('click', function () { QC.openDialog(deleteDialog); });
  document.getElementById('delete-confirm').addEventListener('click', function (e) {
    QC.busy(e.currentTarget, async function () {
      try {
        await QC.api('DELETE', url);
        window.location.assign('/dashboard/jobs/' + page.getAttribute('data-number') + '/applicants');
      } catch (err) { QC.toast(err.message, 'error'); }
    });
  });
})();

/*
 * One applicant: the interview (invite, change, cancel) and "Update applicant" (a ready message for the
 * email app, Gmail, Outlook or WhatsApp, or copied).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var page = document.getElementById('applicant-page');
  if (!page) return;
  var base = '/api/jobs/' + page.getAttribute('data-number') + '/applicants/' + page.getAttribute('data-seq');

  function reloadWith(message) {
    var url = new URL(window.location.href);
    if (message) url.searchParams.set('update', message); else url.searchParams.delete('update');
    window.location.assign(url.toString());
  }

  // ------------------------------------------------------------ interview
  var dialog = document.getElementById('interview-dialog');
  if (dialog) {
    var form = document.getElementById('interview-form'), clash = document.getElementById('interview-clash'), clashOk = false;
    var showKind = function () {
      var kind = (form.querySelector('[name="kind"]:checked') || {}).value;
      document.getElementById('link-field').hidden = kind !== 'video';
      document.getElementById('place-field').hidden = kind === 'video';
      document.getElementById('place-label').innerHTML = kind === 'phone'
        ? 'Phone number you will call from <span class="muted">(optional)</span>' : 'Place';
    };
    form.addEventListener('change', function (e) { if (e.target.name === 'kind') showKind(); clashOk = false; clash.hidden = true; });
    showKind();
    document.querySelectorAll('[data-interview]').forEach(function (b) {
      b.addEventListener('click', function () { clash.hidden = true; clashOk = false; QC.openDialog(dialog); });
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var btn = document.getElementById('interview-save');
      QC.clearErrors(form);
      document.getElementById('interview-error').hidden = true;
      var body = {
        starts_at: form.elements.starts_at.value, utc_offset: Number(form.elements.utc_offset.value),
        kind: (form.querySelector('[name="kind"]:checked') || {}).value, place: form.elements.place.value,
        link: form.elements.link.value, note: form.elements.note.value, clash_ok: clashOk
      };
      QC.busy(btn, async function () {
        try {
          var r = await QC.api('PUT', base + '/interview', body);
          reloadWith(r.message);
        } catch (err) {
          if (err.status === 409 && err.data && err.data.clash) {
            clash.textContent = err.message + ' Press the button again to save it anyway.';
            clash.hidden = false; clashOk = true;
            return;
          }
          if (err.field) QC.fieldError('f-' + err.field, err.message);
          else { var box = document.getElementById('interview-error'); box.textContent = err.message; box.hidden = false; }
        }
      });
    });
  }
  var cancelBtn = document.getElementById('interview-cancel'), cancelDialog = document.getElementById('interview-cancel-dialog');
  if (cancelBtn && cancelDialog) {
    cancelBtn.addEventListener('click', function () { QC.openDialog(cancelDialog); });
    document.getElementById('interview-cancel-confirm').addEventListener('click', function (e) {
      QC.busy(e.currentTarget, async function () {
        try { var r = await QC.api('DELETE', base + '/interview', {}); reloadWith(r.message); }
        catch (err) { QC.toast(err.message, 'error'); }
      });
    });
  }

  // ------------------------------------------------------ update applicant
  var dataEl = document.getElementById('messages-data'), updateDialog = document.getElementById('update-dialog');
  if (!dataEl || !updateDialog) return;
  var data = JSON.parse(dataEl.textContent);
  var type = document.getElementById('u-type'), subject = document.getElementById('u-subject'), text = document.getElementById('u-body');
  var byKey = {};
  data.types.forEach(function (t) { byKey[t.key] = t; });
  var fill = function (key) {
    var t = byKey[key] || byKey.own;
    type.value = t.key; subject.value = t.subject; text.value = t.body;
    links();
  };
  var links = function () {
    var s = subject.value, b = text.value, enc = encodeURIComponent;
    document.getElementById('u-long').hidden = (s.length + b.length) < 1400;
    updateDialog.querySelector('[data-via="mail"]').href = 'mailto:' + data.email + '?subject=' + enc(s) + '&body=' + enc(b);
    updateDialog.querySelector('[data-via="gmail"]').href = 'https://mail.google.com/mail/?view=cm&fs=1&to=' + enc(data.email) + '&su=' + enc(s) + '&body=' + enc(b);
    updateDialog.querySelector('[data-via="outlook"]').href = 'https://outlook.live.com/mail/0/deeplink/compose?to=' + enc(data.email) + '&subject=' + enc(s) + '&body=' + enc(b);
    var wa = updateDialog.querySelector('[data-via="whatsapp"]');
    if (wa) wa.href = 'https://wa.me/' + data.whatsapp + '?text=' + enc((s ? s + '\n\n' : '') + b);
  };
  type.addEventListener('change', function () { fill(type.value); });
  subject.addEventListener('input', links);
  text.addEventListener('input', links);
  var log = function (via) { QC.api('POST', base + '/message', { type: type.value, via: via }).catch(function () {}); };
  updateDialog.addEventListener('click', function (e) {
    var el = e.target.closest('[data-via]');
    if (!el) return;
    var via = el.getAttribute('data-via');
    if (via === 'copy') {
      QC.copyText((subject.value ? subject.value + '\n\n' : '') + text.value).then(function () { QC.toast('Message copied.'); });
    }
    log(via);
  });
  var open = function (key) { fill(key || data['default']); QC.openDialog(updateDialog); };
  document.querySelectorAll('[data-update]').forEach(function (b) { b.addEventListener('click', function () { open(); }); });
  // After a status change: offer it with the message for the new status.
  var statusMessage = { 'new': 'review', shortlisted: 'shortlisted', invited: 'invitation', selected: 'selected', not_selected: 'not_selected' };
  document.addEventListener('applicant:saved', function (e) {
    var st = e.detail.changes.status;
    if (!st) return;
    data['default'] = byKey[statusMessage[st]] ? statusMessage[st] : 'own';
    var tell = document.getElementById('status-tell');
    if (tell) tell.hidden = false;
  });
  if (data.open && byKey[data.open]) {
    open(data.open);
    var url = new URL(window.location.href); url.searchParams.delete('update');
    window.history.replaceState(null, '', url.toString());
  }
})();
