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
    if (action === 'share') navigator.share({ title: title, url: link }).catch(function () { /* closed */ });
  });
  var shareBtn = page.querySelector('[data-action="share"]');
  if (shareBtn && navigator.share) shareBtn.hidden = false;

  // ------------------------------------------- event card and design

  var EC = QC.eventCard, cardCanvas = document.getElementById('card-canvas');
  if (EC && cardCanvas) {
    var data = JSON.parse(document.getElementById('card-data').textContent);
    var images = { logo: null }, logoData = null, removeLogo = false;
    var render = function () { EC.show(cardCanvas, data, images); };
    EC.loadImage(data.logo).then(function (img) { images.logo = img; render(); });

    page.querySelectorAll('[data-card]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (btn.disabled) return;
        btn.disabled = true;
        try {
          var pdf = btn.getAttribute('data-card') === 'pdf';
          EC.save(await (pdf ? EC.pdf : EC.png)(data, images), data.file + '-flyer' + (pdf ? '.pdf' : '.png'));
        } catch (err) {
          QC.toast(err.message || 'Could not create the file.', 'error');
        }
        btn.disabled = false;
      });
    });

    var designForm = document.getElementById('design-form');
    if (designForm) {
      var picked = function (name) { return (designForm.querySelector('[name="' + name + '"]:checked') || {}).value; };
      designForm.addEventListener('change', function (e) {
        if (e.target.name === 'layout' || e.target.name === 'accent') {
          data.layout = picked('layout');
          data.accent = picked('accent');
          render();
        }
      });
      var removeBtn = document.getElementById('logo-remove');
      var thumb = document.getElementById('logo-thumb');
      var emptyThumb = thumb.innerHTML;
      var savedLogo = data.logo || '';
      // Show in the field itself whether there is a logo, and whether it is saved.
      function logoState() {
        var src = logoData || (removeLogo ? '' : savedLogo);
        if (src) {
          var img = document.createElement('img');
          img.src = src;
          img.alt = 'Your logo';
          thumb.replaceChildren(img);
        } else {
          thumb.innerHTML = emptyThumb;
        }
        var text = logoData ? 'New logo chosen. Press “Save design” to keep it.'
          : (removeLogo && savedLogo) ? 'The logo will be removed when you press “Save design”.'
          : savedLogo ? 'Logo saved.' : 'No logo yet.';
        var status = document.getElementById('logo-status');
        status.textContent = text;
        status.classList.toggle('is-pending', !!logoData || (removeLogo && !!savedLogo));
        document.getElementById('logo-pick-text').textContent = src ? 'Change logo' : 'Choose a logo';
        removeBtn.hidden = !src;
      }
      document.getElementById('f-logo').addEventListener('change', function () {
        var file = this.files && this.files[0];
        this.value = '';
        QC.clearErrors(designForm);
        if (!file) return;
        if (file.size > 10 * 1024 * 1024) { QC.fieldError('f-logo', 'This picture is too large (more than 10 MB).'); return; }
        var url = URL.createObjectURL(file), img = new Image();
        img.onload = function () {
          URL.revokeObjectURL(url);
          var scale = Math.min(1, 600 / Math.max(img.naturalWidth, img.naturalHeight));
          var c = document.createElement('canvas');
          c.width = Math.max(1, Math.round(img.naturalWidth * scale));
          c.height = Math.max(1, Math.round(img.naturalHeight * scale));
          c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
          logoData = c.toDataURL('image/png');
          removeLogo = false;
          EC.loadImage(logoData).then(function (loaded) { images.logo = loaded; render(); });
          logoState();
        };
        img.onerror = function () { URL.revokeObjectURL(url); QC.fieldError('f-logo', 'This picture could not be read. Use a PNG, JPG or WebP file.'); };
        img.src = url;
      });
      removeBtn.addEventListener('click', function () {
        logoData = null;
        removeLogo = true;
        images.logo = null;
        logoState();
        render();
      });
      designForm.addEventListener('submit', function (e) {
        e.preventDefault();
        QC.clearErrors(designForm);
        QC.showAlert('design-error', '');
        var body = { layout: picked('layout'), accent: picked('accent') };
        if (logoData) body.logo = logoData;
        if (removeLogo) body.remove_logo = true;
        QC.busy(document.getElementById('design-save'), async function () {
          try {
            var res = await QC.api('PUT', '/api/events/' + slug + '/design', body);
            data.logo = res.logo;
            savedLogo = res.logo || '';
            logoData = null;
            removeLogo = false;
            logoState();
            QC.toast('Design saved. The event page and the cards use it now.');
          } catch (err) {
            if (err.field === 'logo') QC.fieldError('f-logo', err.message);
            else QC.showAlert('design-error', err.message);
          }
        });
      });
    }
  }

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
