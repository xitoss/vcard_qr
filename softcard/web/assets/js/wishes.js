/*
 * Softcard - the owner's wish cards (/dashboard/wishes): the occasion's picture, copy the link, delete.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var symbols = {};
  try { symbols = JSON.parse(document.getElementById('wish-symbols').textContent); } catch (e) { /* none */ }
  document.querySelectorAll('.wish-row-sym').forEach(function (box) {
    var s = symbols[box.getAttribute('data-symbol')];
    if (!s) return;
    box.innerHTML = window.SoftWish.symbol(s.symbol);
    box.classList.add('w-colors');
    for (var k in s.palette) if (/^(bg|bg2|ink|a1|a2|a3|paper)$/.test(k)) box.style.setProperty('--w-' + k, s.palette[k]);
  });

  var dialog = document.getElementById('delete-dialog'), pending = null;
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action]');
    if (!btn) return;
    var row = btn.closest('[data-code]');
    if (btn.getAttribute('data-action') === 'copy') {
      QC.copyText(row.getAttribute('data-link')).then(function () { QC.toast('Link copied.'); });
    } else if (btn.getAttribute('data-action') === 'delete') {
      pending = row;
      document.getElementById('delete-name').textContent = row.getAttribute('data-title');
      QC.openDialog(dialog);
    }
  });
  document.getElementById('delete-confirm').addEventListener('click', function (e) {
    var btn = e.currentTarget;
    if (!pending) return;
    QC.busy(btn, async function () {
      try {
        await QC.api('DELETE', '/api/wishes/' + pending.getAttribute('data-code'));
        QC.closeDialog(dialog);
        QC.toast('The wish card was deleted.');
        pending.remove();
        if (!document.querySelector('#wishes [data-code]')) location.reload();
      } catch (err) {
        QC.toast(err.message, 'error');
      }
    });
  });
})();
