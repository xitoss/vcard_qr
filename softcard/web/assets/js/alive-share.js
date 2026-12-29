/*
 * Softcard - share an alive profile (/dashboard/alive/<code>/share).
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
  var A = null, picture = null;      // picture: the character waving, on a transparent canvas
  var back = ['#eef9f6', '#d5f0ea', '#c4e8df'], dark = false;   // dark: Terminal and Space, with light text

  function text(ctx, value, x, y, o) {
    var size = o.size;
    ctx.font = (o.weight || 400) + ' ' + size + 'px ' + FONT;
    while (o.maxW && size > (o.min || 12) && ctx.measureText(value).width > o.maxW) {
      size -= 1;
      ctx.font = (o.weight || 400) + ' ' + size + 'px ' + FONT;
    }
    ctx.fillStyle = o.color;
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(value, x, y, o.maxW || undefined);
  }
  function lines(ctx, value, maxW) {
    var out = [], line = '';
    value.split(/\s+/).forEach(function (word) {
      var next = line ? line + ' ' + word : word;
      if (line && ctx.measureText(next).width > maxW) { out.push(line); line = word; } else line = next;
    });
    if (line) out.push(line);
    return out;
  }
  function gradient(ctx, colours, x0, y0, x1, y1) {
    var g = ctx.createLinearGradient(x0, y0, x1, y1);
    colours.forEach(function (c, i) { g.addColorStop(i / (colours.length - 1), c); });
    return g;
  }
  function qrTile(ctx, x, y, size, pad) {
    ctx.save();
    ctx.shadowColor = 'rgba(15,23,42,.14)';
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 4;
    D.roundRect(ctx, x - pad, y - pad, size + 2 * pad, size + 2 * pad, 18);
    ctx.fillStyle = S.normalize(design).bg;
    ctx.fill();
    ctx.restore();
    S.drawSync(ctx, x, y, size, cfg.link, design, { level: 'Q' }, logo);
  }

  function front(ctx) {
    var a = cfg.accent;
    ctx.fillStyle = gradient(ctx, back, 0, 0, 0, H);
    ctx.fillRect(0, 0, W, H);
    // the character: a soft shadow, then the picture, standing on the bottom edge
    ctx.save();
    ctx.fillStyle = 'rgba(15,23,42,.12)';
    ctx.beginPath();
    ctx.ellipse(215, 566, 120, 18, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    if (picture) ctx.drawImage(picture, 5, 92, 420, 560);
    // the speech box, its tail pointing at the character's head
    var bx = 400, by = 46, bw = W - bx - 44;
    ctx.font = '600 30px ' + FONT;
    var hello = lines(ctx, 'Hi, I\'m ' + (cfg.name || 'Your Name') + '. Scan me to say hello!', bw - 56).slice(0, 3);
    var bh = 44 + hello.length * 40;
    ctx.save();
    ctx.shadowColor = 'rgba(15,23,42,.12)';
    ctx.shadowBlur = 20;
    ctx.shadowOffsetY = 6;
    D.roundRect(ctx, bx, by, bw, bh, 28);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(bx + 2, by + bh - 52);
    ctx.lineTo(bx - 34, by + bh - 6);
    ctx.lineTo(bx + 40, by + bh - 2);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
    ctx.fillStyle = '#0f172a';
    hello.forEach(function (l, i) { ctx.fillText(l, bx + 28, by + 58 + i * 40); });
    // name and job title, beside the code
    var q = 176, qx = W - q - 54, qy = H - q - 54, tx = 430, maxW = qx - tx - 40;
    text(ctx, cfg.name || 'Your Name', tx, 392, { size: 44, weight: 800, min: 24, maxW: maxW, color: dark ? '#f8fafc' : '#0f172a' });
    if (cfg.title) text(ctx, cfg.title, tx, 434, { size: 25, weight: 600, min: 15, maxW: maxW, color: dark ? a.line : a.main });
    if (cfg.org) text(ctx, cfg.org, tx, 470, { size: 21, min: 14, maxW: maxW, color: dark ? '#cbd5e1' : '#475569' });
    text(ctx, cfg.shown, tx, 548, { size: 18, weight: 600, min: 12, maxW: maxW, color: dark ? '#e2e8f0' : '#334155' });
    qrTile(ctx, qx, qy, q, 12);
  }

  function backSide(ctx) {
    var a = cfg.accent;
    ctx.fillStyle = gradient(ctx, [a.main, a.deep], 0, 0, W, H);
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255,255,255,.07)';
    ctx.beginPath();
    ctx.arc(W - 90, 70, 230, 0, Math.PI * 2);
    ctx.fill();
    var q = 300, qx = 110, qy = (H - q) / 2;
    qrTile(ctx, qx, qy, q, 20);
    var tx = qx + q + 80, maxW = W - tx - 60;
    text(ctx, 'Meet my', tx, 236, { size: 34, weight: 600, maxW: maxW, color: 'rgba(255,255,255,.85)' });
    text(ctx, 'Animated Profile', tx, 290, { size: 50, weight: 800, min: 26, maxW: maxW, color: '#ffffff' });
    text(ctx, 'Scan the code and say hello.', tx, 344, { size: 23, min: 14, maxW: maxW, color: 'rgba(255,255,255,.9)' });
    text(ctx, cfg.shown, tx, 400, { size: 20, weight: 600, min: 12, maxW: maxW, color: '#ffffff' });
  }

  function draw(ctx, which) { if (which === 'back') backSide(ctx); else front(ctx); }

  function side(canvas, which, scale) {
    canvas.width = W * scale;
    canvas.height = H * scale;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    draw(ctx, which);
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
  }
  async function image(which) {
    if (which === 'print') return { blob: await QC.cardPdf(draw), name: cfg.file + '-alive-card-print.pdf' };
    var canvas = which === 'both' ? combined() : side(document.createElement('canvas'), which, SCALE);
    return { blob: await toBlob(canvas), name: cfg.file + '-alive-card' + (which === 'both' ? '' : '-' + which) + '.png' };
  }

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
      back = (A.THEMES[cfg.theme] || A.THEMES.simple).back;
      dark = !!(A.THEMES[cfg.theme] || {}).dark;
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
  Promise.all([loadLogo(), takePicture().catch(function () {
    $('card-wait').textContent = 'Your character couldn\'t be drawn in this browser, so the card shows without it.';
    return 'failed';
  })]).then(function (r) {
    if (r[1] !== 'failed') $('card-wait').hidden = true;
    renderCard();
    buttons.forEach(function (b) { b.disabled = false; });
  });
})();
