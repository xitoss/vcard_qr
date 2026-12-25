/*
 * Softcard - the owner's events: the list (/dashboard/events) and one event
 * with its guests (/dashboard/events/<slug>): copy the link, download the QR
 * code, email on/off, remove a guest, delete the event.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var dialog = document.getElementById('delete-dialog');
  var pending = null;            // {slug, title, after}

  function askDelete(slug, title, after) {
    pending = { slug: slug, title: title, after: after };
    document.getElementById('delete-name').textContent = title;
    QC.openDialog(dialog);
  }

  if (dialog) {
    document.getElementById('delete-confirm').addEventListener('click', function (e) {
      var btn = e.currentTarget;
      if (!pending) return;
      QC.busy(btn, async function () {
        try {
          await QC.api('DELETE', '/api/events/' + pending.slug);
          QC.closeDialog(dialog);
          QC.toast('The event was deleted.');
          pending.after();
        } catch (err) {
          QC.toast(err.message, 'error');
        }
      });
    });
  }

  function copy(link) {
    QC.copyText(link).then(function (ok) { QC.toast(ok ? 'Link copied.' : 'Could not copy. Select the link and copy it.', ok ? '' : 'error'); });
  }

  // ---------------------------------------------------------- the list

  var list = document.getElementById('events');
  if (list) {
    list.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-action]');
      if (!btn) return;
      var row = btn.closest('[data-slug]');
      var action = btn.getAttribute('data-action');
      if (action === 'copy') copy(row.getAttribute('data-link'));
      if (action === 'delete') {
        askDelete(row.getAttribute('data-slug'), row.getAttribute('data-title'), function () {
          row.remove();
          if (!list.children.length) window.location.reload();
        });
      }
    });
  }

  // --------------------------------------------------------- one event

  var page = document.getElementById('event-owner');
  if (!page) return;
  var slug = page.getAttribute('data-slug'), link = page.getAttribute('data-link'), title = page.getAttribute('data-title');

  page.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action]');
    if (!btn) return;
    var action = btn.getAttribute('data-action');
    if (action === 'copy') copy(link);
    if (action === 'png' || action === 'svg') {
      QC.downloadQr(link, title, action).catch(function () { QC.toast('Could not create the QR code.', 'error'); });
    }
    if (action === 'delete') askDelete(slug, title, function () { window.location.assign('/dashboard/events'); });
  });

  var notify = document.getElementById('notify');
  if (notify) {
    notify.addEventListener('change', async function () {
      var on = notify.checked;
      notify.disabled = true;
      try {
        await QC.api('PUT', '/api/events/' + slug + '/notify', { on: on });
        QC.toast(on ? 'You get an email when somebody joins.' : 'No more emails about guests.');
      } catch (err) {
        notify.checked = !on;
        QC.toast(err.message, 'error');
      }
      notify.disabled = false;
    });
  }

  var guests = document.getElementById('guests');
  if (guests) {
    guests.addEventListener('click', async function (e) {
      var btn = e.target.closest('[data-remove]');
      if (!btn) return;
      var row = btn.closest('[data-id]');
      if (!window.confirm('Remove ' + row.getAttribute('data-name') + ' from the guest list?')) return;
      btn.disabled = true;
      try {
        await QC.api('DELETE', '/api/events/' + slug + '/guests/' + row.getAttribute('data-id'));
        window.location.reload();
      } catch (err) {
        btn.disabled = false;
        QC.toast(err.message, 'error');
      }
    });
  }
})();
