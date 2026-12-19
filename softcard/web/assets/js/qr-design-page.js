/*
 * Softcard - QR code design of a profile (/dashboard/p/<slug>/qr).
 * Saved with PUT /api/profiles/<slug>/qr-design (Premium only).
 *
 * The code holds either the profile link, or the contact itself (a short vCard
 * from the server), which phone cameras open as a new contact.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var S = QC.qrStyle;
  var $ = function (id) { return document.getElementById(id); };
  var cfg = JSON.parse($('qd-data').textContent);

  var saved = S.normalize(cfg.premium ? cfg.design : {});
  var design = saved;
  var save = $('qd-save');

  function same(a, b) { return JSON.stringify(S.normalize(a)) === JSON.stringify(S.normalize(b)); }

  var kind = 'profile';
  var opens = $('qd-opens').textContent;

  // What to draw. A contact code holds more text, so it uses a lower error
  // correction level and no logo: that keeps the modules large enough to scan.
  function code() {
    if (kind !== 'contact') return { text: cfg.url, design: design, level: 'Q' };
    return { text: cfg.contact, design: Object.assign({}, design, { logo: '' }), level: 'M' };
  }

  document.querySelectorAll('[name="qr-kind"]').forEach(function (radio) {
    radio.checked = radio.value === kind;          // browsers may restore the last choice on reload
    radio.addEventListener('change', function () {
      kind = radio.value;
      $('qd-contact-note').hidden = kind !== 'contact';
      $('qd-opens').textContent = kind === 'contact' ? 'Adds you to contacts' : opens;
      render();
    });
  });

  function render() {
    var c = code();
    $('qd-preview').innerHTML = S.svg(c.text, c.design, { inline: true, level: c.level });
    if (save) {
      var dirty = !same(design, saved);
      save.disabled = !dirty;
      $('qd-status').textContent = dirty ? 'Unsaved changes' : '';
    }
  }

  var designer = QC.qrDesigner(cfg.premium ? cfg.design : {}, function (d) { design = d; render(); });

  if (save) {
    save.addEventListener('click', function () {
      QC.busy(save, async function () {
        try {
          var res = await QC.api('PUT', '/api/profiles/' + encodeURIComponent(cfg.slug) + '/qr-design', design);
          saved = S.normalize(res.design);
          designer.set(saved);
          design = saved;
          QC.toast('Design saved. Your QR codes now use it.');
        } catch (e) {
          QC.toast(e.message, 'error');
        }
      }).then(render);
    });
    window.addEventListener('beforeunload', function (e) {
      if (!same(design, saved)) { e.preventDefault(); e.returnValue = ''; }
    });
  }

  function name() { return (kind === 'contact' ? 'qr-contact-' : 'qr-') + QC.fileSlug(cfg.name || 'profile'); }
  $('qd-png').addEventListener('click', function () {
    var c = code();
    S.pngBlob(c.text, c.design, { level: c.level, px: 1200 })
      .then(function (b) { QC.downloadBlob(b, name() + '.png'); })
      .catch(function (e) { QC.toast(e.message, 'error'); });
  });
  $('qd-svg').addEventListener('click', function () {
    var c = code();
    QC.downloadBlob(new Blob([S.svg(c.text, c.design, { level: c.level, title: cfg.name })], { type: 'image/svg+xml' }), name() + '.svg');
  });

  render();
})();
