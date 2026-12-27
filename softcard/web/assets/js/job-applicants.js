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
