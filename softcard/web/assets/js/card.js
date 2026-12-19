/*
 * Softcard - visiting card on the Share page (/dashboard/p/<slug>/share#card).
 *
 * The designs are in card-designs.js. This file loads the images, shows the
 * previews and exports PNG at twice the drawing size (2100 x 1200 px), sharp
 * enough to share online or print. The print shop's PDF comes from
 * card-print.js. A card shows only public profile content,
 * in the profile's colour theme. Basic has the Simple design; the others are
 * Premium (their radio buttons are disabled on Basic).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var D = QC.cardDesigns;
  var $ = function (id) { return document.getElementById(id); };
  var card = JSON.parse($('card-data').textContent);
  var W = D.W, H = D.H, SCALE = 2;

  function remember(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* private mode */ } }
  function recall(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }

  /** Select the remembered option if this plan has it, else the default or first one. Returns its value. */
  function choice(name, key, onchange) {
    var radios = Array.prototype.slice.call(document.querySelectorAll('[name="' + name + '"]:not(:disabled)'));
    var saved = recall(key);
    var pick = radios.filter(function (r) { return r.value === saved; })[0] ||
      radios.filter(function (r) { return r.hasAttribute('data-default'); })[0] || radios[0];
    pick.checked = true;
    radios.forEach(function (r) {
      r.addEventListener('change', function () { remember(key, r.value); onchange(r.value); });
    });
    return pick.value;
  }

  // ------------------------------------------------------------- images

  function load(src) {
    if (!src) return Promise.resolve(null);
    return new Promise(function (resolve) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { resolve(null); };
      img.src = src;
    });
  }
  var images = {};
  var ready = Promise.all([
    load(card.photo).then(function (img) { images.photo = img; }),
    load(card.logo).then(function (img) { images.brand = img; }),
    QC.qrStyle.loadLogo(card.qr_design).then(function (img) { images.qrLogo = img; }, function () { /* drawn without it */ })
  ]);

  // ------------------------------------------------------------- drawing

  var style = choice('card-style', 'softcard.cardStyle', function (v) { style = v; render(); });
  var back = choice('card-back', 'softcard.cardBack', function (v) { back = v; render(); });

  function options() {
    return { card: card, photo: images.photo, brand: images.brand, qrLogo: images.qrLogo, back: back };
  }

  function side(canvas, key, which, scale) {
    canvas.width = W * scale;
    canvas.height = H * scale;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    D.draw(ctx, key, which, options());
    return canvas;
  }

  /** Both sides on one image, for sharing online. */
  function combined() {
    var PAD = 70, GAP = 90, R = 26;
    var canvas = document.createElement('canvas');
    canvas.width = (W + PAD * 2) * SCALE;
    canvas.height = (H * 2 + GAP + PAD * 2) * SCALE;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    // A light backdrop for every design, so each side stands out as its own card.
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
      D.draw(ctx, style, s[0], options());
      ctx.restore();
    });
    return canvas;
  }

  function toBlob(canvas) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the image.')); }, 'image/png');
    });
  }

  async function render() {
    await ready;
    side($('card-front'), style, 'front', SCALE);
    side($('card-back'), style, 'back', SCALE);
  }

  /** The file for a download button: 'print' (PDF), 'both', 'front' or 'back' (PNG). */
  async function image(which) {
    await ready;
    if (which === 'print') {
      var pdf = await QC.cardPdf(function (ctx, which) { D.draw(ctx, style, which, options()); });
      return { blob: pdf, name: card.file + '-card-print.pdf' };
    }
    var canvas = which === 'both' ? combined() : side(document.createElement('canvas'), style, which, SCALE);
    var name = card.file + '-card' + (which === 'both' ? '' : '-' + which) + '.png';
    return { blob: await toBlob(canvas), name: name };
  }

  // The choices show this profile's own card, locked designs included.
  ready.then(function () {
    document.querySelectorAll('[data-card-thumb]').forEach(function (c) { side(c, c.getAttribute('data-card-thumb'), 'front', 0.3); });
  });

  document.querySelectorAll('[data-card-download]').forEach(function (btn) {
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
  if (shareBtn && probe && navigator.canShare && navigator.canShare({ files: [probe] })) {
    shareBtn.hidden = false;
    shareBtn.addEventListener('click', function () {
      QC.busy(shareBtn, async function () {
        try {
          var out = await image('both');
          await navigator.share({ files: [new File([out.blob], out.name, { type: 'image/png' })], title: card.name, text: card.link });
        } catch (err) {
          if (err && err.name !== 'AbortError') QC.toast('Sharing failed. Download the image instead.', 'error');
        }
      });
    });
  }

  render();
})();
