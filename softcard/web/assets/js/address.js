/*
 * Softcard - the profile's own address, on the Share page (#link).
 * Saved with PUT /api/profiles/<slug>/address (Premium), removed with DELETE.
 * The page is loaded again afterwards: the link is also in the card and the signature.
 * Below it: may search engines show the profile? PUT /api/profiles/<slug>/listed
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var panel = $('panel-link');
  if (!panel) return;
  var api = '/api/profiles/' + encodeURIComponent(panel.getAttribute('data-slug')) + '/address';
  var DONE = 'softcard-address';

  try {
    var message = sessionStorage.getItem(DONE);
    sessionStorage.removeItem(DONE);
    if (message) QC.toast(message);
  } catch (e) { /* storage is blocked: no message */ }

  async function finish(message) {
    try { sessionStorage.setItem(DONE, message); } catch (e) { /* as above */ }
    window.location.reload();
    await new Promise(function () {});          // keep the button busy until the page is gone
  }

  panel.addEventListener('click', async function (e) {
    var btn = e.target.closest('[data-copy]');
    if (!btn) return;
    var ok = await QC.copyText(btn.getAttribute('data-copy'));
    QC.toast(ok ? 'Link copied' : 'Could not copy. Select the link and copy it manually.', ok ? '' : 'error');
  });

  var form = $('address-form');
  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      QC.clearErrors(form);
      QC.busy($('address-save'), async function () {
        try {
          await QC.api('PUT', api, { address: $('address').value });
          await finish('Address saved');
        } catch (err) {
          QC.fieldError('address', err.message).focus();
        }
      });
    });
  }

  $('listed').addEventListener('change', async function () {
    var box = this, on = box.checked;
    box.disabled = true;
    try {
      await QC.api('PUT', api.replace(/address$/, 'listed'), { listed: on });
      $('listed-state').textContent = on ? 'Shown' : 'Not shown';
      QC.toast(on ? 'Search engines may show this profile' : 'Search engines are asked not to show this profile');
    } catch (err) {
      box.checked = !on;
      QC.toast(err.message, 'error');
    }
    box.disabled = false;
  });

  var dialog = $('address-dialog');
  if (dialog) {
    $('address-remove').addEventListener('click', function () { QC.openDialog(dialog); });
    $('address-remove-confirm').addEventListener('click', function () {
      QC.busy(this, async function () {
        try {
          await QC.api('DELETE', api, {});
          await finish('Address removed');
        } catch (err) {
          QC.closeDialog(dialog);
          QC.toast(err.message, 'error');
        }
      });
    });
  }
})();
