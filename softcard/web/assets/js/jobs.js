/*
 * Softcard - the owner's jobs: the list (/dashboard/jobs) and one job (/dashboard/jobs/<number>):
 * copy the link, download the QR code, publish, pause or close, delete.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var dialog = document.getElementById('delete-dialog');
  var pending = null;            // {number, after}

  function askDelete(number, title, after) {
    pending = { number: number, after: after };
    document.getElementById('delete-name').textContent = title;
    QC.openDialog(dialog);
  }

  if (dialog) {
    document.getElementById('delete-confirm').addEventListener('click', function (e) {
      var btn = e.currentTarget;
      if (!pending) return;
      QC.busy(btn, async function () {
        try {
          await QC.api('DELETE', '/api/jobs/' + pending.number);
          QC.closeDialog(dialog);
          QC.toast('The job was deleted.');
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

  var list = document.getElementById('jobs');
  if (list) {
    list.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-action]');
      if (!btn) return;
      var row = btn.closest('[data-number]');
      var action = btn.getAttribute('data-action');
      if (action === 'copy') copy(row.getAttribute('data-link'));
      if (action === 'delete') {
        askDelete(row.getAttribute('data-number'), row.getAttribute('data-title'), function () {
          row.remove();
          if (!list.children.length) window.location.reload();
        });
      }
    });
  }

  var page = document.getElementById('job-owner');
  if (!page) return;
  var number = page.getAttribute('data-number'), link = page.getAttribute('data-link'), title = page.getAttribute('data-title');

  page.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action]');
    if (btn) {
      var action = btn.getAttribute('data-action');
      if (action === 'copy') copy(link);
      if (action === 'png' || action === 'svg') {
        QC.downloadQr(link, title, action).catch(function () { QC.toast('Could not create the QR code.', 'error'); });
      }
      if (action === 'delete') askDelete(number, title, function () { window.location.assign('/dashboard/jobs'); });
      if (action === 'share') navigator.share({ title: title, url: link }).catch(function () { /* closed */ });
      return;
    }
    var status = e.target.closest('[data-status]');
    if (!status || status.disabled) return;
    var to = status.getAttribute('data-status');
    QC.busy(status, async function () {
      try {
        if (to === 'publish') await QC.api('POST', '/api/jobs/' + number + '/publish', {});
        else await QC.api('PUT', '/api/jobs/' + number + '/status', { status: to });
        window.location.reload();
      } catch (err) {
        QC.toast(err.message, 'error');
      }
    });
  });
  var shareBtn = page.querySelector('[data-action="share"]');
  if (shareBtn && navigator.share) shareBtn.hidden = false;

  // "Show in Find jobs and on Google": any time, not counted as a change.
  var listed = document.getElementById('job-listed');
  if (listed) {
    listed.addEventListener('change', async function () {
      var on = listed.checked;
      try {
        await QC.api('PUT', '/api/jobs/' + listed.getAttribute('data-number') + '/listed', { listed: on });
        QC.toast(on ? 'The job is shown in Find jobs and on Google.' : 'Only people with the link or QR code can find the job now.');
      } catch (err) { listed.checked = !on; QC.toast(err.message, 'error'); }
    });
  }
})();
