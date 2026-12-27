/*
 * Softcard - the owner's invitations: the list (/dashboard/invitations) and one invitation
 * (/dashboard/invitations/<slug>): copy the link, QR code, preview, colours and scenes,
 * replies on/off, emails on/off, remove a reply, delete the invitation.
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
          await QC.api('DELETE', '/api/invitations/' + pending.slug);
          QC.closeDialog(dialog);
          QC.toast('The invitation was deleted.');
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

  var list = document.getElementById('invitations');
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

  // ---------------------------------------------------- one invitation

  var page = document.getElementById('invite-owner');
  if (!page) return;
  var slug = page.getAttribute('data-slug'), link = page.getAttribute('data-link'), title = page.getAttribute('data-title');
  var preview = document.getElementById('preview');

  function reloadPreview() {
    preview.src = preview.src.split('#')[0].replace(/&r=\d+$/, '') + '&r=' + Date.now();
  }

  page.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action]');
    if (!btn) return;
    var action = btn.getAttribute('data-action');
    if (action === 'copy') copy(link);
    if (action === 'png' || action === 'svg') {
      QC.downloadQr(link, title, action).catch(function () { QC.toast('Could not create the QR code.', 'error'); });
    }
    if (action === 'delete') askDelete(slug, title, function () { window.location.assign('/dashboard/invitations'); });
    if (action === 'share') navigator.share({ title: title, url: link }).catch(function () { /* closed */ });
    if (action === 'reload') reloadPreview();
  });
  var shareBtn = page.querySelector('[data-action="share"]');
  if (shareBtn && navigator.share) shareBtn.hidden = false;

  // ------------------------------------------------ colours and scenes

  var sceneList = document.getElementById('scene-list');
  function updateMoves() {
    var items = sceneList.querySelectorAll('.scene-item');
    items.forEach(function (li, i) {
      li.querySelector('[data-move="-1"]').disabled = i === 0;
      li.querySelector('[data-move="1"]').disabled = i === items.length - 1;
    });
  }
  sceneList.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-move]');
    if (!btn) return;
    var li = btn.closest('.scene-item');
    if (btn.getAttribute('data-move') === '-1') {
      var before = li.previousElementSibling;
      if (before && before.classList.contains('scene-item')) sceneList.insertBefore(li, before);
    } else {
      var after = li.nextElementSibling;
      if (after && after.classList.contains('scene-item')) sceneList.insertBefore(after, li);
    }
    updateMoves();
    if (btn.disabled) li.querySelector('[data-move]:not(:disabled)').focus();
    else btn.focus();
  });
  updateMoves();

  document.getElementById('design-form').addEventListener('submit', function (e) {
    e.preventDefault();
    QC.showAlert('design-error', '');
    var body = {
      palette: (document.querySelector('[name="palette"]:checked') || document.querySelector('input[type="color"][name="palette"]') || {}).value,
      scenes: Array.prototype.filter.call(sceneList.querySelectorAll('.scene-item'), function (li) {
        return li.querySelector('input[type="checkbox"]').checked;
      }).map(function (li) { return li.getAttribute('data-scene'); })
    };
    QC.busy(document.getElementById('design-save'), async function () {
      try {
        await QC.api('PUT', '/api/invitations/' + slug + '/design', body);
        QC.toast('Saved. Guests see the new colours and scenes now.');
        reloadPreview();
      } catch (err) {
        QC.showAlert('design-error', err.message);
      }
    });
  });

  function toggle(id, path, onText, offText) {
    var box = document.getElementById(id);
    box.addEventListener('change', async function () {
      var on = box.checked;
      box.disabled = true;
      try {
        await QC.api('PUT', '/api/invitations/' + slug + path, { on: on });
        QC.toast(on ? onText : offText);
        if (path === '/replies') reloadPreview();
      } catch (err) {
        box.checked = !on;
        QC.toast(err.message, 'error');
      }
      box.disabled = false;
    });
  }
  toggle('notify', '/notify', 'You get an email when a guest replies.', 'No more emails about replies.');
  toggle('replies-on', '/replies', 'Guests can reply.', 'Replies are closed. Guests can still open the invitation.');

  var replies = document.getElementById('replies');
  if (replies) {
    replies.addEventListener('click', async function (e) {
      var btn = e.target.closest('[data-remove]');
      if (!btn) return;
      var row = btn.closest('[data-id]');
      if (!window.confirm('Remove the reply of ' + row.getAttribute('data-name') + '?')) return;
      btn.disabled = true;
      try {
        await QC.api('DELETE', '/api/invitations/' + slug + '/replies/' + row.getAttribute('data-id'));
        window.location.reload();
      } catch (err) {
        btn.disabled = false;
        QC.toast(err.message, 'error');
      }
    });
  }
})();
