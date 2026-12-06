/*
 * Softcard - QR code design of a profile (/dashboard/p/<slug>/qr).
 * Saved with PUT /api/profiles/<slug>/qr-design (Premium only).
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

  function render() {
    $('qd-preview').innerHTML = S.svg(cfg.url, design, { inline: true, level: 'Q' });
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

  function name() { return 'qr-' + QC.fileSlug(cfg.name || 'profile'); }
  $('qd-png').addEventListener('click', function () {
    S.pngBlob(cfg.url, design, { level: 'Q', px: 1200 })
      .then(function (b) { QC.downloadBlob(b, name() + '.png'); })
      .catch(function (e) { QC.toast(e.message, 'error'); });
  });
  $('qd-svg').addEventListener('click', function () {
    QC.downloadBlob(new Blob([S.svg(cfg.url, design, { level: 'Q', title: cfg.name })], { type: 'image/svg+xml' }), name() + '.svg');
  });

  render();
})();
