/*
 * Softcard - /dashboard/animated-profile: make the alive profile (from a profile or empty), copy its link, delete it.
 */
(function () {
  'use strict';
  var QC = window.Softcard;

  var form = document.getElementById('alive-new');
  if (form) form.addEventListener('submit', function (e) {
    e.preventDefault();
    var button = form.querySelector('button[type=submit]'), error = document.getElementById('alive-new-error');
    QC.busy(button, async function () {
      error.hidden = true;
      try {
        var res = await QC.api('POST', '/api/alive', { from: document.getElementById('alive-from').value });
        location.href = res.edit;
      } catch (err) {
        error.textContent = err.message;
        error.hidden = false;
      }
    });
  });

  var dialog = document.getElementById('alive-delete'), code = '';
  Array.prototype.forEach.call(document.querySelectorAll('#alive-list [data-code]'), function (row) {
    row.querySelector('[data-action=copy]').addEventListener('click', function () {
      QC.copyText(row.getAttribute('data-link')).then(function (ok) { QC.toast(ok ? 'Link copied.' : 'Could not copy the link.', ok ? '' : 'error'); });
    });
    row.querySelector('[data-action=delete]').addEventListener('click', function () {
      code = row.getAttribute('data-code');
      dialog.showModal();
    });
  });
  if (!dialog) return;
  dialog.querySelector('[data-close]').addEventListener('click', function () { dialog.close(); });
  document.getElementById('alive-delete-yes').addEventListener('click', function () {
    var button = this, error = document.getElementById('alive-delete-error');
    QC.busy(button, async function () {
      try {
        await QC.api('DELETE', '/api/alive/' + code);
        location.reload();
      } catch (err) {
        error.textContent = err.message;
        error.hidden = false;
      }
    });
  });
})();
