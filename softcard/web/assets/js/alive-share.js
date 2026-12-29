/*
 * Softcard - share an alive profile (/dashboard/animated-profile/<code>/share).
 *
 * QR code: the custom design (colours, shapes, logo), saved with
 * PUT /api/alive/<code>/qr-design. The code holds the alive link.
 * Visiting card: the character is taken from the 3D scene as a picture
 * (the same character and look visitors see), then drawn with a speech box,
 * the name, the job title and the alive QR code. PNG, and the print PDF from
 * card-print.js (actual size, bleed, cut marks, 600 dpi, front and back).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var S = QC.qrStyle;
  var D = QC.cardDesigns;
  var W = D.W, H = D.H, SCALE = 2;
  var $ = function (id) { return document.getElementById(id); };
  var cfg = JSON.parse($('as-config').textContent);
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';

  // ------------------------------------------------------------ QR code
  var saved = S.normalize(cfg.design), design = saved, save = $('qd-save'), logo = null;
  function same(a, b) { return JSON.stringify(S.normalize(a)) === JSON.stringify(S.normalize(b)); }
  function loadLogo() {
    return S.loadLogo(design).then(function (img) { logo = img; }, function () { logo = null; });
  }
  function renderQr() {
    $('qd-preview').innerHTML = S.svg(cfg.link, design, { inline: true, level: 'Q' });
    var dirty = !same(design, saved);
    save.disabled = !dirty;
    $('qd-status').textContent = dirty ? 'Unsaved changes' : '';
  }
  var designer = QC.qrDesigner(cfg.design, function (d) { design = d; renderQr(); loadLogo().then(renderCard); });
  save.addEventListener('click', function () {
    QC.busy(save, async function () {
      try {
        var res = await QC.api('PUT', '/api/alive/' + encodeURIComponent(cfg.code) + '/qr-design', design);
        saved = S.normalize(res.design);
        designer.set(saved);
        design = saved;
        QC.toast('Design saved. Your Animated Profile QR code and card now use it.');
      } catch (e) {
        QC.toast(e.message, 'error');
      }
    }).then(renderQr);
  });
  window.addEventListener('beforeunload', function (e) {
    if (!same(design, saved)) { e.preventDefault(); e.returnValue = ''; }
  });
  function qrName() { return 'alive-qr-' + cfg.file; }
  $('qd-png').addEventListener('click', function () {
    S.pngBlob(cfg.link, design, { level: 'Q', px: 1200 })
      .then(function (b) { QC.downloadBlob(b, qrName() + '.png'); })
      .catch(function (e) { QC.toast(e.message, 'error'); });
  });
  $('qd-svg').addEventListener('click', function () {
    QC.downloadBlob(new Blob([S.svg(cfg.link, design, { level: 'Q', title: cfg.name })], { type: 'image/svg+xml' }), qrName() + '.svg');
  });

  // ------------------------------------------------------------ link
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      var ok = await QC.copyText(btn.getAttribute('data-copy'));
      QC.toast(ok ? 'Link copied.' : 'Copying failed. Select the link and copy it.', ok ? 'success' : 'error');
    });
  });
  var linkShare = $('link-share');
  if (navigator.share) {
    linkShare.hidden = false;
    linkShare.addEventListener('click', function () {
      navigator.share({ title: cfg.name, text: 'Meet my Animated Profile', url: cfg.link }).catch(function () { /* closed */ });
    });
  }

  // ------------------------------------------------------------ the visiting card
  // The card designs of normal profiles (card-designs.js), with the details of the Animated Profile;
  // its codes open the Animated Profile. On the back, the character stands beside the large code, with a speech box.
  var A = null, picture = null;      // picture: the character waving, on a transparent canvas (3 x 4)
  var card = cfg.card, images = {};
  var BUBBLE = 'Scan the code to visit my Animated Profile';
  function lines(ctx, value, maxW) {
    var out = [], line = '';
    value.split(/\s+/).forEach(function (word) {
      var next = line ? line + ' ' + word : word;
      if (line && ctx.measureText(next).width > maxW) { out.push(line); line = word; } else line = next;
    });
    if (line) out.push(line);
    return out;
  }

  function load(src) {
    if (!src) return Promise.resolve(null);
    return new Promise(function (resolve) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { resolve(null); };
      img.src = src;
    });
  }
  function options() {
    return { card: Object.assign({}, card, { qr_design: design }), photo: images.photo, brand: images.brand, qrLogo: logo,
             back: 'profile', backText: '' };
  }
  function character(ctx, x, y, w) {
    if (!picture) return;
    var h = w * 4 / 3;
    ctx.save();
    ctx.fillStyle = 'rgba(15,23,42,.16)';
    ctx.beginPath();
    ctx.ellipse(x + w / 2, y + h * 0.93, w * 0.3, w * 0.06, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    ctx.drawImage(picture, x, y, w, h);
  }
  function bubble(ctx, x, y, w) {
    ctx.font = '600 22px ' + FONT;
    var said = lines(ctx, BUBBLE, w - 40), h = 28 + said.length * 28;
    ctx.save();
    ctx.shadowColor = 'rgba(15,23,42,.18)';
    ctx.shadowBlur = 14;
    ctx.shadowOffsetY = 3;
    D.roundRect(ctx, x, y, w, h, 20);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.beginPath();                                   // the tail, pointing right at the character
    ctx.moveTo(x + w - 2, y + h - 34);
    ctx.lineTo(x + w + 26, y + h - 6);
    ctx.lineTo(x + w - 30, y + h - 2);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
    ctx.strokeStyle = 'rgba(15,23,42,.08)';
    ctx.lineWidth = 1.5;
    D.roundRect(ctx, x, y, w, h, 20);
    ctx.stroke();
    ctx.fillStyle = '#0f172a';
    said.forEach(function (l, i) { ctx.fillText(l, x + 20, y + 40 + i * 28); });
  }
  function draw(ctx, which, key) {
    key = key || style;
    D.draw(ctx, key, which, options());
    if (which === 'back') {
      // the large code is on the right (card-designs.js drawBack): the character just left of it
      bubble(ctx, 84, 330, 360);
      character(ctx, 452, 352, 128);
    }
  }
  function side(canvas, which, scale, key) {
    canvas.width = W * scale;
    canvas.height = H * scale;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    draw(ctx, which, key);
    return canvas;
  }
  function combined() {
    var PAD = 70, GAP = 90, R = 26, canvas = document.createElement('canvas');
    canvas.width = (W + PAD * 2) * SCALE;
    canvas.height = (H * 2 + GAP + PAD * 2) * SCALE;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    ctx.fillStyle = '#e8edf3';
    ctx.fillRect(0, 0, W + PAD * 2, H * 2 + GAP + PAD * 2);
    [['front', PAD], ['back', PAD + H + GAP]].forEach(function (s) {
      ctx.save();
      ctx.shadowColor = 'rgba(2,6,23,.22)';
      ctx.shadowBlur = 36;
      ctx.shadowOffsetY = 12;
      D.roundRect(ctx, PAD, s[1], W, H, R);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.restore();
      ctx.save();
      D.roundRect(ctx, PAD, s[1], W, H, R);
      ctx.clip();
      ctx.translate(PAD, s[1]);
      draw(ctx, s[0]);
      ctx.restore();
    });
    return canvas;
  }
  function toBlob(canvas) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the image.')); }, 'image/png');
    });
  }
  function renderCard() {
    side($('card-front'), 'front', SCALE);
    side($('card-back'), 'back', SCALE);
    document.querySelectorAll('[data-card-thumb]').forEach(function (c) { side(c, 'front', 0.3, c.getAttribute('data-card-thumb')); });
  }
  async function image(which) {
    if (which === 'print') return { blob: await QC.cardPdf(function (ctx, w) { draw(ctx, w); }), name: cfg.file + '-animated-card-print.pdf' };
    var canvas = which === 'both' ? combined() : side(document.createElement('canvas'), which, SCALE);
    return { blob: await toBlob(canvas), name: cfg.file + '-animated-card' + (which === 'both' ? '' : '-' + which) + '.png' };
  }

  // the design, remembered in this browser
  var STYLE_KEY = 'softcard.animatedCardStyle', style;
  (function () {
    var radios = Array.prototype.slice.call(document.querySelectorAll('[name="card-style"]')), saved = null;
    try { saved = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }
    var pick = radios.filter(function (r) { return r.value === saved; })[0] ||
      radios.filter(function (r) { return r.hasAttribute('data-default'); })[0] || radios[0];
    pick.checked = true;
    style = pick.value;
    radios.forEach(function (r) {
      r.addEventListener('change', function () {
        style = r.value;
        try { localStorage.setItem(STYLE_KEY, style); } catch (e) { /* private mode */ }
        renderCard();
      });
    });
  })();

  // The character, once: a hidden 3D scene, one picture at print size, then it's closed.
  async function takePicture() {
    var box = document.createElement('div');
    box.className = 'as-capture';
    box.style.position = 'fixed';
    box.style.left = '-2000px';
    box.style.top = '0';
    box.style.width = '600px';
    box.style.height = '800px';
    document.body.appendChild(box);
    try {
      var m = await Promise.all([import(cfg.three), import(cfg.scene)]);
      A = m[1];
      var c = await A.start(m[0], box, { look: cfg.look, urls: cfg.models, still: true, capture: { width: 900, height: 1200 } });
      box.appendChild(c.canvas);
      picture = c.snapshot({ width: 900, height: 1200, move: 'hi', bare: true, canvas: true });
      c.stop();
    } finally {
      box.parentNode.removeChild(box);
    }
  }

  var buttons = document.querySelectorAll('[data-card-download]');
  buttons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      QC.busy(btn, async function () {
        try {
          var out = await image(btn.getAttribute('data-card-download'));
          QC.downloadBlob(out.blob, out.name);
        } catch (err) {
          QC.toast(err.message, 'error');
        }
      });
    });
  });
  var shareBtn = $('card-share');
  var probe = typeof File === 'function' ? new File([''], 'card.png', { type: 'image/png' }) : null;
  if (probe && navigator.canShare && navigator.canShare({ files: [probe] })) {
    shareBtn.hidden = false;
    shareBtn.addEventListener('click', function () {
      QC.busy(shareBtn, async function () {
        try {
          var out = await image('both');
          await navigator.share({ files: [new File([out.blob], out.name, { type: 'image/png' })], title: cfg.name, text: cfg.link });
        } catch (err) {
          if (err && err.name !== 'AbortError') QC.toast('Sharing failed. Download the image instead.', 'error');
        }
      });
    });
  }

  renderQr();
  renderCard();
  Promise.all([loadLogo(), load(card.photo).then(function (img) { images.photo = img; }), load(card.logo).then(function (img) { images.brand = img; }), takePicture().catch(function () {
    $('card-wait').textContent = 'Your character couldn\'t be drawn in this browser, so the card shows without it.';
    return 'failed';
  })]).then(function (r) {
    if (r[3] !== 'failed') $('card-wait').hidden = true;
    renderCard();
    buttons.forEach(function (b) { b.disabled = false; });
  });
})();
