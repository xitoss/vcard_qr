/*
 * Softcard - event cards, drawn on a canvas: the guest's card (after joining)
 * and the cards the owner shares (a small picture and a printable PDF).
 *
 * A card is 1050 x 600 units, the size of the visiting card (3.5 x 2 in), so
 * the print shop PDF comes from card-print.js. The colours are the profile
 * themes (#theme-data); the layout is one of LAYOUTS. Premium owners choose
 * both; Basic events use teal and "banner", with "Made with Softcard".
 *
 * data = {title, host, date, time, day, month, weekday, where, online, qr, label,
 *         accent, layout, brand, guest: {name, people} | null}
 * images = {logo: HTMLImageElement | null}
 */
(function () {
  'use strict';
  var QC = window.Softcard = window.Softcard || {};
  var W = 1050, H = 600;
  var SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';

  var THEMES = { teal: { main: '#0f766e', deep: '#115e59', partner: '#2dd4bf', soft: '#f0fdfa', bright: '#2dd4bf' } };
  try { THEMES = JSON.parse(document.getElementById('theme-data').textContent) || THEMES; } catch (e) { /* keep teal */ }

  var ICONS = {
    calendar: 'M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM16 2v4M8 2v4M3 10h18',
    pin: 'M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM15 10a3 3 0 1 1-6 0a3 3 0 1 1 6 0z',
    globe: 'M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0zM2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z',
    users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M13 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75'
  };

  function colours(accent) {
    var c = THEMES[accent] || THEMES.teal;
    return { accent: c.main, ink: c.deep, accent2: c.partner, soft: c.soft, bright: c.bright };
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

  function kit(ctx, data, images) {
    var k = { ctx: ctx, d: data, logo: images && images.logo, c: colours(data.accent) };

    k.fill = function (color, x, y, w, h) { ctx.fillStyle = color; ctx.fillRect(x || 0, y || 0, w || W, h || H); };
    k.sweep = function (colors, x, y, w, h) {
      x = x || 0; y = y || 0; w = w || W; h = h || H;
      var g = ctx.createLinearGradient(x, y, x + w, y + h);
      colors.forEach(function (c, i) { g.addColorStop(i / (colors.length - 1), c); });
      k.fill(g, x, y, w, h);
    };
    k.font = function (size, weight) { ctx.font = (weight || 500) + ' ' + size + 'px ' + SANS; };

    /** Lines of text that fit maxW, at most `lines` of them (the last is cut with an ellipsis). */
    k.lines = function (text, size, weight, maxW, lines) {
      k.font(size, weight);
      var out = [], line = '';
      String(text || '').split(/\s+/).forEach(function (w) {
        var test = line ? line + ' ' + w : w;
        if (ctx.measureText(test).width > maxW && line) { out.push(line); line = w; } else line = test;
      });
      if (line) out.push(line);
      if (out.length > lines) {
        out = out.slice(0, lines);
        var last = out[lines - 1];
        while (last.length > 1 && ctx.measureText(last + '…').width > maxW) last = last.slice(0, -1);
        out[lines - 1] = last.trim() + '…';
      }
      return out.map(function (l) {
        while (l.length > 1 && ctx.measureText(l).width > maxW) l = l.slice(0, -2) + '…';
        return l;
      });
    };

    /** Text in up to `lines` lines, shrinking from size to min first. Returns the y below it. */
    k.text = function (text, x, y, s) {
      if (!text) return y;
      var size = s.size, min = s.min || size, lines = s.lines || 1, out;
      do { out = k.lines(text, size, s.weight, s.maxW || W, lines); size -= 2; }
      while (size >= min && out.length && k.lines(text, size + 2, s.weight, s.maxW || W, 99).length > lines);
      size += 2;
      ctx.save();
      if (s.spacing && 'letterSpacing' in ctx) ctx.letterSpacing = s.spacing + 'px';
      k.font(size, s.weight);
      ctx.fillStyle = s.color;
      ctx.textAlign = s.align || 'left';
      ctx.textBaseline = 'alphabetic';
      var lh = Math.round(size * (s.leading || 1.18));
      out.forEach(function (l, i) { ctx.fillText(l, x, y + i * lh); });
      ctx.restore();
      return y + (out.length - 1) * lh;
    };

    k.icon = function (name, x, y, size, color) {
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(size / 24, size / 24);
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.stroke(new Path2D(ICONS[name]));
      ctx.restore();
    };

    /** The details: date and time, place, guest. Returns the y below them. */
    k.rows = function (x, y, maxW, s) {
      var d = k.d, gap = s.gap || 64;
      var row = function (icon, main, sub, lines) {
        if (!main) return;
        k.icon(icon, x, y - 24, 30, s.icon);
        var end = k.text(main, x + 48, y, { size: s.size || 26, min: 18, weight: 700, color: s.main, maxW: maxW - 48, lines: lines || 1 });
        if (sub) end = k.text(sub, x + 48, end + 32, { size: 20, min: 15, color: s.sub, maxW: maxW - 48 }) - 6;
        y = end + gap;
      };
      if (!s.noDate) row('calendar', d.date, d.time);
      if (d.where && d.where !== 'Online') row('pin', d.where, d.online ? 'and online' : '', s.placeLines || 1);
      else if (d.online) row('globe', 'Online', '');
      if (d.guest) row('users', d.guest.name, d.guest.people > 1 ? d.guest.people + ' people' : '1 person');
      return y;
    };

    k.qr = function (x, y, size, label, labelColor) {
      ctx.save();
      ctx.shadowColor = 'rgba(2,6,23,.18)';
      ctx.shadowBlur = 18;
      ctx.shadowOffsetY = 6;
      roundRect(ctx, x, y, size, size, 18);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.restore();
      var qr = QC.qr.create(k.d.qr, 'Q'), n = qr.getModuleCount(), m = size / (n + 6), path = new Path2D();
      for (var r = 0; r < n; r++) {
        for (var c = 0; c < n;) {
          if (qr.isDark(r, c)) {
            var start = c;
            while (c < n && qr.isDark(r, c)) c++;
            path.rect(x + (start + 3) * m, y + (r + 3) * m, (c - start) * m, m);
          } else c++;
        }
      }
      ctx.fillStyle = '#0f172a';
      ctx.fill(path);
      if (label) k.text(label, x + size / 2, y + size + 28, { size: 14, weight: 700, spacing: 2, color: labelColor, align: 'center', maxW: size + 40 });
    };

    /** The owner's logo in a box, on a white tile when `tile`. Returns true if drawn. */
    k.drawLogo = function (x, y, w, h, tile) {
      if (!k.logo) return false;
      var img = k.logo, s = Math.min(w / img.width, h / img.height), iw = img.width * s, ih = img.height * s;
      if (tile) {
        roundRect(ctx, x - 14, y - 12, iw + 28, ih + 24, 14);
        ctx.fillStyle = '#ffffff';
        ctx.fill();
      }
      ctx.drawImage(img, x, y + (h - ih) / 2 * (tile ? 0 : 1), iw, ih);
      return true;
    };

    k.brand = function (x, y, color, align) {
      if (k.d.brand) k.text('Made with Softcard', x, y, { size: 15, weight: 600, color: color, align: align || 'left' });
    };
    return k;
  }

  // ------------------------------------------------------------- layouts

  function banner(k) {
    var d = k.d, c = k.c, band = 232;
    k.fill('#ffffff');
    k.sweep([c.accent, c.ink], 0, 0, W, band);
    var right = k.drawLogo(W - 64 - 150, 52, 150, 70, true) ? 240 : 64;
    var y = 86;
    if (d.host) { k.text(d.host.toUpperCase(), 64, y, { size: 16, weight: 700, spacing: 2, color: 'rgba(255,255,255,.78)', maxW: W - 64 - right }); y += 50; }
    else y += 20;
    k.text(d.title, 64, y + 6, { size: 50, min: 34, weight: 800, lines: 2, color: '#ffffff', maxW: W - 64 - right, leading: 1.1 });
    var size = 214;
    k.rows(64, 300, W - 64 - size - 120, { icon: c.accent, main: '#0f172a', sub: '#475569', gap: 56, placeLines: d.guest ? 1 : 2 });
    k.qr(W - 64 - size, 272, size, d.label, c.accent);
    k.fill(c.accent, 0, H - 14, W, 14);
    k.brand(64, H - 36, '#94a3b8');
  }

  function split(k) {
    var d = k.d, c = k.c, side = 360;
    k.fill('#ffffff');
    k.sweep([c.accent, c.ink], 0, 0, side, H);
    var mid = side / 2;
    k.text((d.weekday || '').toUpperCase(), mid, 120, { size: 22, weight: 700, spacing: 4, color: c.bright, align: 'center', maxW: side - 60 });
    k.text(d.day, mid, 262, { size: 140, weight: 800, color: '#ffffff', align: 'center', maxW: side - 40 });
    k.text((d.month || '').toUpperCase(), mid, 318, { size: 26, weight: 700, spacing: 3, color: '#ffffff', align: 'center', maxW: side - 60 });
    k.text(d.time, mid, 380, { size: 20, min: 15, lines: 2, color: 'rgba(255,255,255,.82)', align: 'center', maxW: side - 60 });
    k.drawLogo(mid - 70, H - 120, 140, 60, true);
    var x = side + 56, maxW = W - x - 56, y = 96;
    if (d.host) { k.text(d.host.toUpperCase(), x, y, { size: 16, weight: 700, spacing: 2, color: c.accent, maxW: maxW }); y += 50; }
    y = k.text(d.title, x, y + 4, { size: 44, min: 30, weight: 800, lines: 2, color: '#0f172a', maxW: maxW, leading: 1.12 }) + 64;
    var size = 180, rowsW = maxW - size - 40;
    k.rows(x, y, rowsW, { icon: c.accent, main: '#0f172a', sub: '#475569', size: 22, gap: 58, noDate: true, placeLines: 3 });
    k.qr(W - 56 - size, H - 56 - size - 26, size, d.label, c.accent);
    k.brand(x, H - 40, '#94a3b8');
  }

  function minimal(k) {
    var d = k.d, c = k.c;
    k.fill('#fcfcfd');
    k.ctx.save();
    roundRect(k.ctx, 26, 26, W - 52, H - 52, 22);
    k.ctx.lineWidth = 3;
    k.ctx.strokeStyle = c.accent;
    k.ctx.stroke();
    k.ctx.restore();
    var x = 82, size = 220, maxW = W - x - size - 130, y = 116;
    if (k.drawLogo(x, 66, 150, 56, false)) y = 168;
    if (d.host) { k.text(d.host.toUpperCase(), x, y, { size: 15, weight: 700, spacing: 2, color: c.accent, maxW: maxW }); y += 50; }
    y = k.text(d.title, x, y, { size: 46, min: 30, weight: 800, lines: 2, color: '#0f172a', maxW: maxW, leading: 1.12 }) + 30;
    k.ctx.fillStyle = c.accent2;
    roundRect(k.ctx, x, y, 64, 5, 2.5);
    k.ctx.fill();
    k.rows(x, y + 64, maxW, { icon: c.accent, main: '#0f172a', sub: '#475569', size: 23, gap: 58, placeLines: d.guest ? 1 : 2 });
    k.qr(W - 82 - size, (H - size) / 2 - 14, size, d.label, c.accent);
    k.brand(W - 82 - size / 2, H - 50, '#94a3b8', 'center');
  }

  /** The back of the printed card: the title and a large code. */
  function back(k) {
    var d = k.d, c = k.c, x = 84, size = 360;
    k.sweep([c.accent, c.ink]);
    var y = k.drawLogo(x, 84, 220, 80, true) ? 236 : 190;
    y = k.text(d.title, x, y, { size: 40, min: 26, weight: 800, lines: 3, color: '#ffffff', maxW: 440, leading: 1.12 }) + 34;
    k.ctx.fillStyle = c.bright;
    roundRect(k.ctx, x, y, 64, 5, 2.5);
    k.ctx.fill();
    k.text(d.guest ? 'Show this code at the entrance.' : 'Scan with your phone\'s camera to see the event and join.',
      x, y + 54, { size: 21, lines: 3, color: 'rgba(255,255,255,.88)', maxW: 420, leading: 1.4 });
    k.qr(W - 76 - size, (H - size) / 2, size, '', '');
    if (d.brand) k.text('Made with Softcard', x, H - 56, { size: 15, weight: 600, color: 'rgba(255,255,255,.7)' });
  }

  var LAYOUTS = { banner: banner, split: split, minimal: minimal };

  function draw(ctx, data, side, images) {
    var k = kit(ctx, data, images);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, W, H);
    ctx.clip();
    if (side === 'back') back(k); else (LAYOUTS[data.layout] || banner)(k);
    ctx.restore();
  }

  function canvas(data, side, images, scale) {
    var el = document.createElement('canvas');
    el.width = W * scale;
    el.height = H * scale;
    var ctx = el.getContext('2d');
    ctx.scale(scale, scale);
    draw(ctx, data, side, images);
    return el;
  }

  function loadImage(url) {
    return new Promise(function (resolve) {
      if (!url) { resolve(null); return; }
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { resolve(null); };
      img.src = url;
    });
  }

  function save(blob, name) {
    var url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  /** PNG of the front, 2100 x 1200 px. */
  function png(data, images) {
    return new Promise(function (resolve, reject) {
      canvas(data, 'front', images, 2).toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the picture.')); }, 'image/png');
    });
  }

  /** The print shop PDF (front and back, with bleed and cut marks), from card-print.js. */
  function pdf(data, images) {
    return QC.cardPdf(function (ctx, side) { draw(ctx, data, side, images); });
  }

  QC.eventCard = { W: W, H: H, layouts: Object.keys(LAYOUTS), draw: draw, canvas: canvas, png: png, pdf: pdf,
    loadImage: loadImage, save: save };
})();
