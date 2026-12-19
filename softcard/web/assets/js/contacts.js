/*
 * Softcard - Contacts page: delete received contacts, and switch the
 * "Share your details" button on or off for each profile.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var dialog = $('contact-dialog'), chosen = '';

  function ask(id, name) {
    chosen = id;
    $('contact-dialog-title').textContent = id ? 'Delete this contact?' : 'Delete all contacts?';
    $('contact-dialog-name').textContent = name || '';
    dialog.querySelector('[data-one]').hidden = !id;
    dialog.querySelector('[data-all]').hidden = !!id;
    QC.openDialog(dialog);
  }

  document.querySelectorAll('[data-delete]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var row = btn.closest('[data-id]');
      ask(row.getAttribute('data-id'), row.getAttribute('data-name'));
    });
  });
  if ($('delete-all')) $('delete-all').addEventListener('click', function () { ask(''); });

  $('contact-delete').addEventListener('click', function () {
    QC.busy(this, async function () {
      try {
        await QC.api('DELETE', '/api/received' + (chosen ? '/' + chosen : ''), {});
        window.location.reload();
      } catch (err) {
        QC.closeDialog(dialog);
        QC.toast(err.message, 'error');
      }
    });
  });

  document.querySelectorAll('[data-share-back]').forEach(function (box) {
    box.addEventListener('change', async function () {
      var on = box.checked;
      box.disabled = true;
      try {
        await QC.api('PUT', '/api/profiles/' + encodeURIComponent(box.getAttribute('data-share-back')) + '/share-back', { on: on });
        QC.toast(on ? 'Visitors can now share their details with you' : 'The button is no longer on this profile');
      } catch (err) {
        box.checked = !on;
        QC.toast(err.message, 'error');
      }
      box.disabled = false;
    });
  });
})();
