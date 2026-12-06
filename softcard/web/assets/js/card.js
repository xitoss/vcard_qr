/*
 * Softcard - visiting card designer (/dashboard/p/<slug>/card).
 *
 * The card is drawn on a canvas in the browser, at business-card proportions
 * (3.5 x 2 in, 1050 x 600 units), and exported as PNG at twice that size
 * (2100 x 1200 px), sharp enough to share online or print. It shows only the
 * public profile content, in the profile's colour theme, with a QR code that
 * opens the profile.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var card = JSON.parse($('card-data').textContent);

  var W = 1050, H = 600, SCALE = 2;
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';

  // Same colours as the profile page themes: accent, accent-2, accent-ink, soft.
  var ACCENTS = {
    teal: ['#0f766e', '#2dd4bf', '#115e59', '#f0fdfa'],
    blue: ['#1d4ed8', '#38bdf8', '#1e40af', '#eff6ff'],
    indigo: ['#4338ca', '#818cf8', '#3730a3', '#eef2ff'],
    violet: ['#6d28d9', '#c084fc', '#5b21b6', '#f5f3ff'],
    rose: ['#be123c', '#fb7185', '#9f1239', '#fff1f2'],
    amber: ['#b45309', '#fbbf24', '#92400e', '#fffbeb'],
    emerald: ['#047857', '#34d399', '#065f46', '#ecfdf5'],
    slate: ['#0f172a', '#64748b', '#0f172a', '#f1f5f9']
  };

  // Icons from icons.svg (24 x 24, stroked), as path data.
  var ICONS = {
    phone: 'M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z',
    mail: 'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM22 7l-10 6L2 7',
    globe: 'M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0zM2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z',
    pin: 'M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM15 10a3 3 0 1 1-6 0a3 3 0 1 1 6 0z'
  };

  function mix(a, b, t) {
    var pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16);
    var ch = function (shift) {
      var x = (pa >> shift) & 255, y = (pb >> shift) & 255;
      return Math.round(x + (y - x) * t);
    };
    return 'rgb(' + ch(16) + ',' + ch(8) + ',' + ch(0) + ')';
  }

  function themeFor(style) {
    var c = ACCENTS[card.accent] || ACCENTS.teal;
    var accent = c[0], accent2 = c[1], ink = c[2], soft = c[3];
    if (style === 'bold') {
      return {
        dark: true,
        bg: [mix(ink, '#020617', 0.62), mix(accent, '#020617', 0.42)],
        panel: null,
        glow: accent2,
        name: '#ffffff', title: accent2, text: 'rgba(255,255,255,.88)', muted: 'rgba(255,255,255,.6)',
        iconBg: 'rgba(255,255,255,.09)', iconFg: accent2, rule: [accent2, accent],
        back: [mix(ink, '#020617', 0.55), mix(accent, '#020617', 0.3)]
      };
    }
    return {
      dark: false,
      bg: ['#ffffff', '#ffffff'],
      panel: [accent, ink],
      glow: accent2,
      name: '#0f172a', title: accent, text: '#334155', muted: '#64748b',
      iconBg: soft, iconFg: accent, rule: [accent, accent2],
      back: [accent, ink]
    };
  }

  // ------------------------------------------------------------- helpers

  function font(weight, size) { return weight + ' ' + size + 'px ' + FONT; }

  /** Set the largest font (down to min) that fits; returns the text, ellipsised if needed. */
  function fit(ctx, text, weight, size, min, maxW) {
    var s = size;
    ctx.font = font(weight, s);
    while (s > min && ctx.measureText(text).width > maxW) { s -= 1; ctx.font = font(weight, s); }
    if (ctx.measureText(text).width <= maxW) return text;
    var t = text;
    while (t.length > 1 && ctx.measureText(t + '…').width > maxW) t = t.slice(0, -1);
    return t.trim() + '…';
  }

  function wrap(ctx, text, maxW, maxLines) {
    var words = text.split(/\s+/), lines = [], line = '';
    words.forEach(function (w) {
      var test = line ? line + ' ' + w : w;
      if (ctx.measureText(test).width > maxW && line) { lines.push(line); line = w; } else line = test;
    });
    if (line) lines.push(line);
    return lines.slice(0, maxLines);
  }

  function linear(ctx, x0, y0, x1, y1, colors) {
    var g = ctx.createLinearGradient(x0, y0, x1, y1);
    colors.forEach(function (c, i) { g.addColorStop(i / (colors.length - 1), c); });
    return g;
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function circle(ctx, x, y, r, fill) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = fill;
    ctx.fill();
  }

  function icon(ctx, name, cx, cy, size, color) {
    ctx.save();
    ctx.translate(cx - size / 2, cy - size / 2);
    ctx.scale(size / 24, size / 24);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.stroke(new Path2D(ICONS[name]));
    ctx.restore();
  }

  // The profile's QR design (Premium), and its logo once loaded (see render).
  var design = card.qr_design && QC.qrStyle && !QC.qrStyle.isDefault(card.qr_design) ? card.qr_design : null;
  var logo = null;
  function loadLogo() {
    if (!design) return Promise.resolve(null);
    return QC.qrStyle.loadLogo(design).then(function (img) { logo = img; }, function () { logo = null; });
  }

  /** QR code on a white rounded tile; the tile's padding is the quiet zone. */
  function qrTile(ctx, x, y, size, radius) {
    ctx.save();
    ctx.shadowColor = 'rgba(2,6,23,.18)';
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 6;
    roundRect(ctx, x, y, size, size, radius);
    ctx.fillStyle = design ? QC.qrStyle.normalize(design).bg : '#ffffff';
    ctx.fill();
    ctx.restore();
    if (design) {
      // qr-style adds a 4-module quiet zone; shrink a little so it sits like the plain code.
      var inset = size * 0.04;
      QC.qrStyle.drawSync(ctx, x + inset, y + inset, size - 2 * inset, card.url, design, { level: 'Q', transparent: true }, logo);
      return;
    }
    var qr = QC.qr.create(card.url, 'Q');
    var n = qr.getModuleCount();
    var m = size / (n + 6);            // 3 modules of white on each side, plus the tile
    var ox = x + 3 * m, oy = y + 3 * m;
    var path = new Path2D();
    for (var r = 0; r < n; r++) {
      var c = 0;
      while (c < n) {
        if (qr.isDark(r, c)) {
          var start = c;
          while (c < n && qr.isDark(r, c)) c++;
          path.rect(ox + start * m, oy + r * m, (c - start) * m, m);
        } else c++;
      }
    }
    ctx.fillStyle = '#0f172a';
    ctx.fill(path);
  }

  function decorations(ctx, x, y, w, h, color) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.globalAlpha = 0.09;
    circle(ctx, x + w, y, h * 0.42, color);
    ctx.globalAlpha = 0.07;
    circle(ctx, x, y + h, h * 0.5, color);
    ctx.globalAlpha = 0.12;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(x + w * 0.92, y + h * 0.95, h * 0.28, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  function avatar(ctx, photo, cx, cy, r, t) {
    ctx.save();
    if (t.dark) {
      ctx.shadowColor = t.glow;
      ctx.shadowBlur = 40;
    } else {
      ctx.shadowColor = 'rgba(2,6,23,.28)';
      ctx.shadowBlur = 24;
      ctx.shadowOffsetY = 8;
    }
    circle(ctx, cx, cy, r + 7, t.dark ? t.glow : '#ffffff');
    ctx.restore();
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.clip();
    if (photo) {
      ctx.drawImage(photo, cx - r, cy - r, r * 2, r * 2);
    } else {
      ctx.fillStyle = linear(ctx, cx - r, cy - r, cx + r, cy + r, t.panel || t.back);
      ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
      ctx.fillStyle = '#ffffff';
      ctx.font = font(700, Math.round(r * 0.72));
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(card.initials, cx, cy + 2);
    }
    ctx.restore();
  }

  /** The company logo on a white plate. align: 'left' or 'right' (x is that edge). */
  function logoPlate(ctx, img, x, y, maxW, maxH, align) {
    if (!img) return 0;
    var pad = Math.round(maxH * 0.2);
    var k = Math.min((maxW - 2 * pad) / img.naturalWidth, (maxH - 2 * pad) / img.naturalHeight);
    var w = img.naturalWidth * k, h = img.naturalHeight * k;
    var pw = w + 2 * pad, ph = h + 2 * pad;
    var px = align === 'right' ? x - pw : x;
    ctx.save();
    ctx.shadowColor = 'rgba(2,6,23,.16)';
    ctx.shadowBlur = 14;
    ctx.shadowOffsetY = 4;
    roundRect(ctx, px, y, pw, ph, 12);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.restore();
    ctx.drawImage(img, px + pad, y + pad, w, h);
    return ph;
  }

  function contacts() {
    return [
      ['phone', card.phone], ['mail', card.email], ['globe', card.website], ['pin', card.location]
    ].filter(function (c) { return c[1]; });
  }

  // ------------------------------------------------------------- sides

  function drawFront(ctx, t, photo) {
    var PANEL = 370;
    ctx.fillStyle = linear(ctx, 0, 0, W, H, t.bg);
    ctx.fillRect(0, 0, W, H);
    if (t.panel) {
      ctx.fillStyle = linear(ctx, 0, 0, PANEL, H, t.panel);
      ctx.fillRect(0, 0, PANEL, H);
      decorations(ctx, 0, 0, PANEL, H, '#ffffff');
    } else {
      decorations(ctx, 0, 0, W, H, t.glow);
      ctx.fillStyle = 'rgba(255,255,255,.06)';
      ctx.fillRect(PANEL, 70, 1, H - 140);
    }

    var org = card.org;
    avatar(ctx, photo, PANEL / 2, org ? 250 : 300, 100, t);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    if (org) {
      ctx.fillStyle = '#ffffff';
      ctx.fillText(fit(ctx, org, 700, 26, 16, PANEL - 70), PANEL / 2, 420);
      if (card.department) {
        ctx.fillStyle = 'rgba(255,255,255,.72)';
        ctx.fillText(fit(ctx, card.department, 500, 18, 13, PANEL - 70), PANEL / 2, 452);
      }
    }

    var x = 420, maxW = W - x - 50;
    var rows = contacts();
    var top = rows.length > 3 ? 138 : 158;
    if (brand) {
      logoPlate(ctx, brand, W - 44, 34, 190, 64, 'right');
      top += 26;
    }
    ctx.textAlign = 'left';
    ctx.fillStyle = t.name;
    ctx.fillText(fit(ctx, card.name, 800, 50, 28, maxW), x, top);
    var y = top;
    if (card.title) {
      y += 44;
      ctx.fillStyle = t.title;
      ctx.fillText(fit(ctx, card.title, 600, 24, 16, maxW), x, y);
    }
    y += 32;
    ctx.fillStyle = linear(ctx, x, 0, x + 64, 0, t.rule);
    roundRect(ctx, x, y, 64, 5, 2.5);
    ctx.fill();

    var QR = 132, qrX = W - 50 - QR, qrY = H - 46 - QR - 22;
    var rowY = y + 62;
    rows.forEach(function (row) {
      var limit = rowY + 20 > qrY ? qrX - (x + 56) - 18 : maxW - 56;
      circle(ctx, x + 20, rowY, 20, t.iconBg);
      icon(ctx, row[0], x + 20, rowY, 19, t.iconFg);
      ctx.fillStyle = t.text;
      ctx.textBaseline = 'middle';
      ctx.fillText(fit(ctx, row[1], 500, 21, 14, limit), x + 56, rowY + 1);
      rowY += 54;
    });
    ctx.textBaseline = 'alphabetic';

    qrTile(ctx, qrX, qrY, QR, 16);
    ctx.textAlign = 'center';
    ctx.fillStyle = t.muted;
    ctx.font = font(600, 13);
    ctx.fillText('SCAN TO SAVE', qrX + QR / 2, qrY + QR + 26);
  }

  function drawBack(ctx, t) {
    ctx.fillStyle = linear(ctx, 0, 0, W, H, t.back);
    ctx.fillRect(0, 0, W, H);
    decorations(ctx, 0, 0, W, H, t.dark ? t.glow : '#ffffff');

    var x = 90, maxW = 500;
    var heading = card.org || card.name;
    var sub = card.org ? (card.department || card.website) : card.title;
    var base = 228;
    if (brand) {
      logoPlate(ctx, brand, x, 92, 260, 92, 'left');
      base = 262;
    }
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(fit(ctx, heading, 800, brand ? 40 : 48, 24, maxW), x, base);
    var y = base;
    if (sub) {
      y += 42;
      ctx.fillStyle = 'rgba(255,255,255,.78)';
      ctx.fillText(fit(ctx, sub, 500, 22, 15, maxW), x, y);
    }
    y += 34;
    ctx.fillStyle = t.dark ? linear(ctx, x, 0, x + 64, 0, t.rule) : 'rgba(255,255,255,.85)';
    roundRect(ctx, x, y, 64, 5, 2.5);
    ctx.fill();

    ctx.font = font(500, 20);
    ctx.fillStyle = 'rgba(255,255,255,.88)';
    var lines = wrap(ctx, 'Scan the code to see my full profile and save my contact in one tap.', 420, 3);
    lines.forEach(function (line, i) { ctx.fillText(line, x, y + 58 + i * 30); });

    ctx.fillStyle = 'rgba(255,255,255,.62)';
    ctx.fillText(fit(ctx, card.short_url, 600, 17, 12, maxW), x, H - 84);

    qrTile(ctx, 650, 140, 310, 28);
  }

  // ------------------------------------------------------------- output

  var brand = null;          // the company logo, once loaded
  var brandPromise = null;
  function loadBrand() {
    if (!card.logo) return Promise.resolve(null);
    if (!brandPromise) {
      brandPromise = new Promise(function (resolve) {
        var img = new Image();
        img.onload = function () { brand = img; resolve(img); };
        img.onerror = function () { resolve(null); };
        img.src = card.logo;
      });
    }
    return brandPromise;
  }

  var photoPromise = null;
  function loadPhoto() {
    if (!card.photo) return Promise.resolve(null);
    if (!photoPromise) {
      photoPromise = new Promise(function (resolve) {
        var img = new Image();
        img.onload = function () { resolve(img); };
        img.onerror = function () { resolve(null); };
        img.src = card.photo;
      });
    }
    return photoPromise;
  }

  function side(canvas, which, t, photo) {
    canvas.width = W * SCALE;
    canvas.height = H * SCALE;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    if (which === 'front') drawFront(ctx, t, photo); else drawBack(ctx, t);
    return canvas;
  }

  /** Both sides on one image, for sharing online. */
  function combined(t, photo) {
    var PAD = 70, GAP = 90, R = 26;
    var canvas = document.createElement('canvas');
    canvas.width = (W + PAD * 2) * SCALE;
    canvas.height = (H * 2 + GAP + PAD * 2) * SCALE;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    // A light backdrop for both styles, so each side stands out as its own card.
    ctx.fillStyle = '#e8edf3';
    ctx.fillRect(0, 0, W + PAD * 2, H * 2 + GAP + PAD * 2);
    [['front', PAD], ['back', PAD + H + GAP]].forEach(function (s) {
      ctx.save();
      ctx.shadowColor = 'rgba(2,6,23,.22)';
      ctx.shadowBlur = 36;
      ctx.shadowOffsetY = 12;
      roundRect(ctx, PAD, s[1], W, H, R);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.restore();
      ctx.save();
      roundRect(ctx, PAD, s[1], W, H, R);
      ctx.clip();
      ctx.translate(PAD, s[1]);
      if (s[0] === 'front') drawFront(ctx, t, photo); else drawBack(ctx, t);
      ctx.restore();
    });
    return canvas;
  }

  function toBlob(canvas) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the image.')); }, 'image/png');
    });
  }

  var style = 'classic';
  try { style = localStorage.getItem('softcard.cardStyle') || 'classic'; } catch (e) { /* private mode */ }
  if (style !== 'classic' && style !== 'bold') style = 'classic';

  async function render() {
    var photo = await loadPhoto();
    await loadBrand();
    await loadLogo();
    var t = themeFor(style);
    side($('card-front'), 'front', t, photo);
    side($('card-back'), 'back', t, photo);
  }

  async function image(which) {
    var photo = await loadPhoto();
    await loadBrand();
    await loadLogo();
    var t = themeFor(style);
    var canvas = which === 'both' ? combined(t, photo) : side(document.createElement('canvas'), which, t, photo);
    var name = card.file + '-card' + (which === 'both' ? '' : '-' + which) + '.png';
    return { blob: await toBlob(canvas), name: name };
  }

  document.querySelectorAll('[name="card-style"]').forEach(function (radio) {
    radio.checked = radio.value === style;
    radio.addEventListener('change', function () {
      style = radio.value;
      try { localStorage.setItem('softcard.cardStyle', style); } catch (e) { /* ignore */ }
      render();
    });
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
          await navigator.share({ files: [new File([out.blob], out.name, { type: 'image/png' })], title: card.name, text: card.url });
        } catch (err) {
          if (err && err.name !== 'AbortError') QC.toast('Sharing failed. Download the image instead.', 'error');
        }
      });
    });
  }

  render();
})();
