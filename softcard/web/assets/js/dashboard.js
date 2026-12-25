/*
 * Softcard - dashboard: QR downloads, copy link, QR dialog, delete.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };

  var qrDialog = $('qr-dialog');
  var deleteDialog = $('delete-dialog');
  var active = null;     // the profile card the dialog belongs to

  function info(card) {
    var design = null;
    try { design = JSON.parse(card.getAttribute('data-qr-design') || 'null'); } catch (e) { design = null; }
    return { slug: card.getAttribute('data-slug'), url: card.getAttribute('data-url'), link: card.getAttribute('data-link'), name: card.getAttribute('data-name'),
             design: design };
  }

  async function copyLink(url) {
    var ok = await QC.copyText(url);
    QC.toast(ok ? 'Link copied' : 'Could not copy. Select the link and copy it manually.', ok ? '' : 'error');
  }

  function download(p, format) {
    QC.downloadQr(p.url, p.name, format, 'Q', p.design).catch(function (e) { QC.toast(e.message, 'error'); });
  }

  function showQr(card, created) {
    active = info(card);
    $('qr-dialog-title').textContent = created ? 'Your profile is live' : active.name;
    $('qr-dialog-sub').textContent = created
      ? 'Download the QR code for your business card. You can edit the profile at any time: the code stays the same.'
      : 'Scanning this code opens the profile. It keeps working when you edit the profile.';
    $('qr-dialog-code').innerHTML = QC.qrMarkup(active.url, 'Q', active.design);
    $('qr-dialog-url').textContent = active.link;
    $('qr-dialog-open').href = active.link;
    $('qr-dialog-card').href = card.getAttribute('data-card');
    QC.openDialog(qrDialog);
  }

  qrDialog.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-dialog-action]');
    if (!btn || !active) return;
    var action = btn.getAttribute('data-dialog-action');
    if (action === 'copy') copyLink(active.link);
    else download(active, action);
  });

  document.querySelectorAll('.pcard').forEach(function (card) {
    card.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-action]');
      if (!btn) return;
      var p = info(card);
      var action = btn.getAttribute('data-action');
      if (action === 'svg' || action === 'png') download(p, action);
      else if (action === 'copy') copyLink(p.link);
      else if (action === 'show-qr') showQr(card, false);
      else if (action === 'delete') {
        active = p;
        $('delete-name').textContent = p.name;
        QC.openDialog(deleteDialog);
      }
    });
  });

  $('delete-confirm').addEventListener('click', function () {
    var btn = this;
    if (!active) return;
    btn.setAttribute('data-busy-text', 'Deleting…');
    QC.busy(btn, async function () {
      try {
        await QC.api('DELETE', '/api/profiles/' + encodeURIComponent(active.slug));
        window.location.replace('/dashboard/profiles');
        await new Promise(function () {});
      } catch (err) {
        QC.closeDialog(deleteDialog);
        QC.toast(err.message, 'error');
      }
    });
  });

  // Just created a profile: show its QR code straight away.
  var data = JSON.parse($('dashboard-data').textContent || '{}');
  if (data.created) {
    var card = document.querySelector('.pcard[data-slug="' + data.created + '"]');
    if (card) showQr(card, true);
    history.replaceState(null, '', '/dashboard/profiles');
  }
})();
