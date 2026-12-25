/*
 * Softcard - event cards, drawn on a canvas, front side only:
 *   flyer  the owner's flyer, A5 portrait (148 x 210 mm): a picture to share, and a PDF to print
 *   phone  the guest's card after joining, the shape of a phone screen: a picture to keep
 *
 * Drawings are 1000 units wide; the height follows the format. The colours are
 * the profile themes (#theme-data) and the layout is one of LAYOUTS. Premium
 * owners choose both; Basic events use teal and "banner", with "Made with Softcard".
 *
 * data = {format, title, host, date, time, day, month, weekday, where, online, qr, label,
 *         accent, layout, brand, guest: {name, people} | null}
 * images = {logo: HTMLImageElement | null}
 */
(function () {
  'use strict';
  var QC = window.Softcard = window.Softcard || {};
  var W = 1000, X = 84, MAXW = W - 2 * X;
  var SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
  // h: height in units; px: picture width in pixels; pdf: page size in points (only the flyer has a PDF).
  var FORMATS = {
    flyer: { h: 1414, px: 1748, pdf: [419.53, 595.28] },          // A5 at 300 dpi
    phone: { h: 1778, px: 1080 }                                  // 1080 x 1920 px
  };

  var THEMES = { teal: { main: '#0f766e', deep: '#115e59', partner: '#2dd4bf', soft: '#f0fdfa', bright: '#2dd4bf' } };
  try { THEMES = JSON.parse(document.getElementById('theme-data').textContent) || THEMES; } catch (e) { /* keep teal */ }

  var ICONS = {
    calendar: 'M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM16 2v4M8 2v4M3 10h18',
    pin: 'M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM15 10a3 3 0 1 1-6 0a3 3 0 1 1 6 0z',
    globe: 'M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0zM2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z',
    users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M13 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75'
  };

  function format(data) { return FORMATS[data.format] || FORMATS.flyer; }

  function colours(accent) {
    var c = THEMES[accent] || THEMES.teal;
    return { accent: c.main, ink: c.deep, accent2: c.partner, bright: c.bright };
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
    var H = format(data).h;
    var k = { ctx: ctx, d: data, logo: images && images.logo, c: colours(data.accent), H: H };

    k.fill = function (color, x, y, w, h) { ctx.fillStyle = color; ctx.fillRect(x || 0, y || 0, w || W, h || H); };
    k.sweep = function (colors, x, y, w, h) {
      x = x || 0; y = y || 0; w = w || W; h = h || H;
      var g = ctx.createLinearGradient(x, y, x + w, y + h);
      colors.forEach(function (c, i) { g.addColorStop(i / (colors.length - 1), c); });
      k.fill(g, x, y, w, h);
    };
    var font = function (size, weight) { ctx.font = (weight || 500) + ' ' + size + 'px ' + SANS; };

    function split(text, size, weight, maxW, max) {
      font(size, weight);
      var out = [], line = '';
      String(text || '').split(/\s+/).forEach(function (w) {
        var test = line ? line + ' ' + w : w;
        if (ctx.measureText(test).width > maxW && line) { out.push(line); line = w; } else line = test;
      });
      if (line) out.push(line);
      var cut = out.length > max;
      return out.slice(0, max).map(function (l, i) {
        var end = cut && i === max - 1;
        while (l.length > 1 && ctx.measureText(l + (end ? '…' : '')).width > maxW) { l = l.slice(0, -1); end = true; }
        return end ? l.trim() + '…' : l;
      });
    }

    /** How text would be set: {size, lines, lh}. It shrinks from s.size to s.min to fit s.lines lines. */
    k.measure = function (text, s) {
      var size = s.size, min = s.min || size, max = s.lines || 1;
      while (size > min && split(text, size, s.weight, s.maxW, 99).length > max) size -= 2;
      return { size: size, lines: split(text, size, s.weight, s.maxW, max), lh: Math.round(size * (s.leading || 1.16)) };
    };

    /** Draw text with its first baseline at y; returns the baseline of its last line. */
    k.text = function (text, x, y, s) {
      if (!text) return y;
      var m = k.measure(text, s);
      ctx.save();
      if (s.spacing && 'letterSpacing' in ctx) ctx.letterSpacing = s.spacing + 'px';
      font(m.size, s.weight);
      ctx.fillStyle = s.color;
      ctx.textAlign = s.align || 'left';
      ctx.textBaseline = 'alphabetic';
      m.lines.forEach(function (l, i) { ctx.fillText(l, x, y + i * m.lh); });
      ctx.restore();
      return y + (m.lines.length - 1) * m.lh;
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

    /** The details (date, place, guest), first baseline at y; returns the y below them. */
    k.rows = function (x, y, s) {
      var d = k.d, gap = 92, last = y;
      var row = function (icon, main, sub, max) {
        if (!main) return;
        k.icon(icon, x, y - 36, 44, k.c.accent);
        var end = k.text(main, x + 70, y, { size: 40, min: 30, weight: 700, color: '#0f172a', maxW: MAXW - 70, lines: max || 1 });
        if (sub) end = k.text(sub, x + 70, end + 46, { size: 30, min: 22, color: '#475569', maxW: MAXW - 70 });
        last = end;
        y = end + gap;
      };
      if (!s || !s.noDate) row('calendar', d.date, d.time);
      if (d.where && d.where !== 'Online') row('pin', d.where, d.online ? 'and online' : '', 2);
      else if (d.online) row('globe', 'Online', '');
      if (d.guest) row('users', d.guest.name, d.guest.people > 1 ? d.guest.people + ' people' : '1 person');
      return last + 30;
    };

    /** The QR code, centred, as large as fits between top and bottom. */
    k.qr = function (top, bottom) {
      var room = bottom - top - 70, size = Math.max(180, Math.min(440, room - 40));
      var x = (W - size) / 2, y = top + Math.max(20, (room - size) / 2);
      ctx.save();
      ctx.shadowColor = 'rgba(2,6,23,.16)';
      ctx.shadowBlur = 28;
      ctx.shadowOffsetY = 8;
      roundRect(ctx, x, y, size, size, 28);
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
      k.text(k.d.label, W / 2, y + size + 52, { size: 26, weight: 700, spacing: 3, color: k.c.accent, align: 'center', maxW: 600 });
    };

    /** The size the logo takes in a w x h box: [width, height], or null without a logo. */
    k.logoSize = function (w, h) {
      if (!k.logo) return null;
      var s = Math.min(w / k.logo.width, h / k.logo.height);
      return [k.logo.width * s, k.logo.height * s];
    };
    /** Draw the logo (on a white tile when tile); returns its bottom, or y without a logo. */
    k.drawLogo = function (x, y, w, h, tile, center) {
      var size = k.logoSize(w, h);
      if (!size) return y;
      if (center) x = (W - size[0]) / 2;
      if (tile) {
        roundRect(ctx, x - 20, y - 16, size[0] + 40, size[1] + 32, 18);
        ctx.fillStyle = '#ffffff';
        ctx.fill();
      }
      ctx.drawImage(k.logo, x, y, size[0], size[1]);
      return y + size[1] + (tile ? 16 : 0);
    };

    k.brand = function (color) {
      if (k.d.brand) k.text('Made with Softcard', W / 2, H - 50, { size: 24, weight: 600, color: color, align: 'center', maxW: 600 });
    };
    return k;
  }

  // ------------------------------------------------------------- layouts

  var TITLE = { size: 84, min: 54, weight: 800, lines: 3, maxW: MAXW, leading: 1.1 };

  function banner(k) {
    var d = k.d, c = k.c, H = k.H;
    var logo = k.logoSize(320, 100), y = logo ? 110 + logo[1] + 16 + 84 : 140;
    var hostY = y, titleY = y + (d.host ? 76 : 0) + 10;
    var title = k.measure(d.title, TITLE), first = titleY + Math.round(title.size * 0.8);
    var titleEnd = first + (title.lines.length - 1) * title.lh;
    k.fill('#ffffff');
    k.sweep([c.accent, c.ink], 0, 0, W, titleEnd + 80);
    k.drawLogo(X, 110, 320, 100, true);
    if (d.host) k.text(d.host.toUpperCase(), X, hostY, { size: 28, weight: 700, spacing: 3, color: 'rgba(255,255,255,.82)', maxW: MAXW });
    k.text(d.title, X, first, Object.assign({ color: '#ffffff' }, TITLE));
    var rowsEnd = k.rows(X, titleEnd + 80 + 140);
    k.qr(rowsEnd, H - 110);
    k.fill(c.accent, 0, H - 22, W, 22);
    k.brand('#94a3b8');
  }

  function split(k) {
    var d = k.d, c = k.c, H = k.H, short = H < 1500;            // the flyer is shorter than the phone card
    var lh = short ? 60 : 90, day = short ? 150 : 200;
    var logo = k.logoSize(300, lh), y = logo ? 70 + logo[1] + 16 + (short ? 70 : 90) : (short ? 120 : 140);
    var block = y + (short ? 320 : 410);
    k.fill('#ffffff');
    k.sweep([c.accent, c.ink], 0, 0, W, block);
    k.drawLogo(0, 70, 300, lh, true, true);
    k.text((d.weekday || '').toUpperCase(), W / 2, y, { size: short ? 30 : 36, weight: 700, spacing: 6, color: c.bright, align: 'center', maxW: MAXW });
    k.text(d.day, W / 2, y + day, { size: day, weight: 800, color: '#ffffff', align: 'center', maxW: MAXW });
    k.text((d.month || '').toUpperCase(), W / 2, y + day + (short ? 58 : 68), { size: short ? 34 : 40, weight: 700, spacing: 4, color: '#ffffff', align: 'center', maxW: MAXW });
    k.text(d.time, W / 2, y + day + (short ? 110 : 128), { size: short ? 28 : 32, min: 22, color: 'rgba(255,255,255,.85)', align: 'center', maxW: MAXW });
    y = block + (short ? 90 : 100);
    if (d.host) { k.text(d.host.toUpperCase(), X, y, { size: 26, weight: 700, spacing: 3, color: c.accent, maxW: MAXW }); y += short ? 70 : 76; }
    y = k.text(d.title, X, y + 4, Object.assign({}, TITLE, short ? { size: 64, min: 44, lines: 2 } : { size: 72, min: 48 },
      { color: '#0f172a' })) + (short ? 100 : 120);
    var rowsEnd = k.rows(X, y, { noDate: true });
    k.qr(rowsEnd, H - 110);
    k.brand('#94a3b8');
  }

  function minimal(k) {
    var d = k.d, c = k.c, H = k.H;
    k.fill('#fcfcfd');
    k.ctx.save();
    roundRect(k.ctx, 36, 36, W - 72, H - 72, 30);
    k.ctx.lineWidth = 5;
    k.ctx.strokeStyle = c.accent;
    k.ctx.stroke();
    k.ctx.restore();
    var y = k.drawLogo(X, 110, 300, 90, false);
    y = y > 110 ? y + 90 : 180;
    if (d.host) { k.text(d.host.toUpperCase(), X, y, { size: 26, weight: 700, spacing: 3, color: c.accent, maxW: MAXW }); y += 84; }
    y = k.text(d.title, X, y, Object.assign({}, TITLE, { size: 78, min: 50, color: '#0f172a' })) + 52;
    k.ctx.fillStyle = c.accent2;
    roundRect(k.ctx, X, y, 110, 8, 4);
    k.ctx.fill();
    var rowsEnd = k.rows(X, y + 120);
    k.qr(rowsEnd, H - 130);
    k.brand('#94a3b8');
  }

  var LAYOUTS = { banner: banner, split: split, minimal: minimal };

  function draw(ctx, data, images) {
    var k = kit(ctx, data, images);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, W, k.H);
    ctx.clip();
    (LAYOUTS[data.layout] || banner)(k);
    ctx.restore();
  }

  /** A canvas of the card, `width` pixels wide (the format's picture size by default). */
  function canvas(data, images, width) {
    var f = format(data), scale = (width || f.px) / W, el = document.createElement('canvas');
    el.width = Math.round(W * scale);
    el.height = Math.round(f.h * scale);
    var ctx = el.getContext('2d');
    ctx.scale(scale, scale);
    draw(ctx, data, images);
    return el;
  }

  /** Draw the card into a canvas on the page, sharp on high-density screens. */
  function show(el, data, images) {
    var f = format(data), ratio = Math.min(2, window.devicePixelRatio || 1);
    var width = Math.max(400, Math.round((el.clientWidth || 360) * ratio));
    el.width = width;
    el.height = Math.round(width * f.h / W);
    var ctx = el.getContext('2d');
    ctx.setTransform(width / W, 0, 0, width / W, 0, 0);
    draw(ctx, data, images);
  }

  function blob(el, type, quality) {
    return new Promise(function (resolve, reject) {
      el.toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the file.')); }, type, quality);
    });
  }

  /** The picture: A5 at 300 dpi for the flyer, 1080 x 1920 px for the phone. */
  function png(data, images) { return blob(canvas(data, images), 'image/png'); }

  /** The flyer as a one-page A5 PDF, to print. */
  async function pdf(data, images) {
    var size = format(data).pdf || FORMATS.flyer.pdf, el = canvas(data, images);
    var jpeg = new Uint8Array(await (await blob(el, 'image/jpeg', 0.92)).arrayBuffer());
    var enc = new TextEncoder(), parts = [], length = 0, offsets = [];
    var put = function (x) { var b = typeof x === 'string' ? enc.encode(x) : x; parts.push(b); length += b.length; };
    var obj = function (id, head, stream) {
      offsets[id] = length;
      put(id + ' 0 obj\n' + head);
      if (stream) { put('\nstream\n'); put(stream); put('\nendstream'); }
      put('\nendobj\n');
    };
    var w = size[0].toFixed(2), h = size[1].toFixed(2), content = enc.encode('q ' + w + ' 0 0 ' + h + ' 0 0 cm /Im Do Q');
    put('%PDF-1.4\n%');
    put(new Uint8Array([226, 227, 207, 211, 10]));                                // marks the file as binary
    obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
    obj(2, '<< /Type /Pages /Count 1 /Kids [3 0 R] >>');
    obj(3, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + w + ' ' + h + '] /Resources << /XObject << /Im 5 0 R >> >> /Contents 4 0 R >>');
    obj(4, '<< /Length ' + content.length + ' >>', content);
    obj(5, '<< /Type /XObject /Subtype /Image /Width ' + el.width + ' /Height ' + el.height +
      ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + jpeg.length + ' >>', jpeg);
    var start = length;
    put('xref\n0 6\n0000000000 65535 f \n');
    for (var i = 1; i <= 5; i++) put(('000000000' + offsets[i]).slice(-10) + ' 00000 n \n');
    put('trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + start + '\n%%EOF\n');
    return new Blob(parts, { type: 'application/pdf' });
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

  function save(file, name) {
    var url = URL.createObjectURL(file), a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  QC.eventCard = { layouts: Object.keys(LAYOUTS), draw: draw, canvas: canvas, show: show, png: png, pdf: pdf,
    loadImage: loadImage, save: save };
})();
