/*
 * Softcard - visiting card designs, drawn on a canvas (used by card.js).
 *
 * A card is 1050 x 600 units: 3.5 x 2 in, so 300 units are one inch. Every
 * design has a front, which draws itself with the kit below, and a back, which
 * is a background plus colours for the shared back layout.
 *
 * Codes: the front has a small code with the profile link. The back has a
 * large one (3 cm) with the link or the contact itself; a contact holds more
 * text, so its code is only readable at that size.
 *
 * For printing, keep text, frames and codes at least 30 units from the edge: a
 * cut can be a little off, and card-print.js continues the background past it.
 *
 * To add a design: add it to DESIGNS here and to CARD_DESIGNS in profiles.py.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var W = 1050, H = 600;
  var SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
  var SERIF = 'Georgia, "Times New Roman", "Noto Serif", serif';
  var MONO = 'ui-monospace, "SF Mono", Consolas, "Roboto Mono", Menlo, monospace';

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
    pin: 'M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM15 10a3 3 0 1 1-6 0a3 3 0 1 1 6 0z',
    drop: 'M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5S5 13 5 15a7 7 0 0 0 7 7z'
  };
  var LETTERS = { phone: 'T', mail: 'E', globe: 'W', pin: 'A', drop: 'B' };     // instead of icons, in Mono

  function mix(a, b, t) {
    var pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16);
    return '#' + [16, 8, 0].map(function (shift) {
      var x = (pa >> shift) & 255, y = (pb >> shift) & 255;
      return ('0' + Math.round(x + (y - x) * t).toString(16)).slice(-2);
    }).join('');
  }

  function colours(accent) {
    var c = ACCENTS[accent] || ACCENTS.teal;
    // bright: readable on dark backgrounds (the second slate is too dim there)
    return { accent: c[0], accent2: c[1], ink: c[2], soft: c[3], bright: accent === 'slate' ? '#cbd5e1' : c[1] };
  }

  // ------------------------------------------------------------- helpers

  function wrap(ctx, text, maxW) {
    var lines = [], line = '';
    text.split(/\s+/).forEach(function (w) {
      var test = line ? line + ' ' + w : w;
      if (ctx.measureText(test).width > maxW && line) { lines.push(line); line = w; } else line = test;
      while (line.length > 1 && ctx.measureText(line).width > maxW) {      // one word wider than the line
        var n = line.length - 1;
        while (n > 1 && ctx.measureText(line.slice(0, n)).width > maxW) n--;
        lines.push(line.slice(0, n));
        line = line.slice(n);
      }
    });
    if (line) lines.push(line);
    return lines;
  }

  /** From the left edge of a contact row to its text. */
  function inset(s) { return s.iconBg ? 56 : s.letters ? 34 : 38; }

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

  function polygon(ctx, points, fill) {
    ctx.beginPath();
    points.forEach(function (p, i) { if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); });
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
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

  /** Drawing tools bound to one canvas and one card.
   *  o = {card, photo, brand (company logo), qrLogo, back: 'profile' | 'contact'}; images are loaded or null. */
  function kit(ctx, o) {
    var card = o.card;
    var design = card.qr_design && !QC.qrStyle.isDefault(card.qr_design) ? card.qr_design : null;
    var k = { ctx: ctx, card: card, photo: o.photo, brand: o.brand, c: colours(card.accent) };

    k.fill = function (color, x, y, w, h) { ctx.fillStyle = color; ctx.fillRect(x || 0, y || 0, w || W, h || H); };
    k.sweep = function (colors, x, y, w, h) {
      x = x || 0; y = y || 0; w = w || W; h = h || H;
      k.fill(linear(ctx, x, y, x + w, y + h, colors), x, y, w, h);
    };

    /** One line of text: shrinks from size to min to fit maxW, then is cut with an ellipsis. */
    k.text = function (text, x, y, s) {
      if (!text) return;
      var size = s.size, min = s.min || Math.round(s.size * 0.5);
      var set = function () { ctx.font = (s.weight || 500) + ' ' + size + 'px ' + (s.family || SANS); };
      var tooWide = function (v) { return s.maxW && ctx.measureText(v).width > s.maxW; };
      ctx.save();
      if (s.spacing && 'letterSpacing' in ctx) ctx.letterSpacing = s.spacing + 'px';
      set();
      while (size > min && tooWide(text)) { size -= 1; set(); }
      if (tooWide(text)) {
        while (text.length > 1 && tooWide(text + '…')) text = text.slice(0, -1);
        text = text.trim() + '…';
      }
      ctx.textAlign = s.align || 'left';
      ctx.textBaseline = s.middle ? 'middle' : 'alphabetic';
      ctx.fillStyle = s.color;
      ctx.fillText(text, x, y);
      ctx.restore();
    };

    k.rule = function (x, y, colors) {
      roundRect(ctx, x, y, 64, 5, 2.5);
      ctx.fillStyle = linear(ctx, x, 0, x + 64, 0, colors);
      ctx.fill();
    };

    var blood = card.blood_group && 'Blood group ' + card.blood_group;
    k.contacts = [['phone', card.phone], ['mail', card.email], ['globe', card.website], ['pin', card.address], ['drop', blood]]
      .filter(function (c) { return c[1]; });

    /** Text that is never cut: it takes as many lines as it needs. steps = [most lines, smallest size]
     *  in order of preference; the last one shrinks the text until it is no taller than room. */
    k.fit = function (text, maxW, size, room, steps, weight, family) {
      var block, s;
      steps.some(function (t) {
        for (s = size; s >= t[1]; s--) {
          ctx.font = weight + ' ' + s + 'px ' + (family || SANS);
          var lines = wrap(ctx, text, maxW), step = Math.round(s * 1.2);
          block = { lines: lines, size: s, step: step, height: lines.length * step };
          if (lines.length <= t[0] && (block.height <= room || lines.length === 1)) return true;
        }
        return false;
      });
      return block;
    };
    k.address = function (text, maxW, size, room, family) {
      return k.fit(text, maxW, size, room, [[1, 18], [2, 16], [3, 15], [99, 8]], 500, family);
    };

    /** One contact row, centred on y. An address comes with its block of lines. */
    k.row = function (row, x, y, maxW, s, block) {
      var r = s.iconBg ? 20 : 11, left = x + inset(s), end = x + maxW - left;
      if (s.iconBg) circle(ctx, x + r, y, r, s.iconBg);
      if (s.letters) k.text(LETTERS[row[0]], x, y + 1, { size: 19, weight: 800, color: s.iconFg, middle: true });
      else icon(ctx, row[0], x + r, y, s.iconBg ? 19 : 22, s.iconFg);
      if (!block) k.text(row[1], left, y + 1, { size: s.size || 21, min: 13, maxW: end, color: s.color, middle: true, family: s.family });
      else block.lines.forEach(function (line, i) {
        k.text(line, left, y + 1 + (i - (block.lines.length - 1) / 2) * block.step,
          { size: block.size, color: s.color, middle: true, family: s.family });
      });
    };

    /** The contact rows, from y down to s.bottom at most. Rows level with the front code stop before it.
     *  A tall address pushes the rows below it down, and all rows move closer together to make room. */
    k.rows = function (x, y, maxW, s) {
      var n = Math.max(1, k.contacts.length - 1), span = (s.bottom || 548) - y, tight = s.iconBg ? 42 : 34;
      var gap = Math.min(s.gap || 50, span / n), narrow = Math.min(maxW, k.code.x - 18 - x), block = null, extra = 0;
      k.contacts.forEach(function (row, i) {
        if (row[0] !== 'pin') return;
        var width = y + i * gap + 70 > k.code.y ? narrow : maxW;
        block = k.address(row[1], width - inset(s), s.size || 21, 44 + span - n * tight, s.family);
        extra = Math.max(0, block.height - 44);
        gap = Math.min(gap, (span - extra) / n);
      });
      k.contacts.forEach(function (row) {
        var tall = row[0] === 'pin' ? extra / 2 : 0;
        y += tall;
        k.row(row, x, y, y + 28 > k.code.y ? narrow : maxW, s, row[0] === 'pin' && block);
        y += tall + gap;
      });
    };

    /** The photo filling a rectangle, or the initials on a colour. */
    k.portrait = function (x, y, w, h, bg) {
      var img = k.photo;
      if (img) {
        var z = Math.max(w / img.naturalWidth, h / img.naturalHeight), sw = w / z, sh = h / z;
        ctx.drawImage(img, (img.naturalWidth - sw) / 2, (img.naturalHeight - sh) / 2, sw, sh, x, y, w, h);
        return;
      }
      k.sweep(bg, x, y, w, h);
      k.text(card.initials, x + w / 2, y + h / 2 + 2,
        { size: Math.round(Math.min(w, h) * 0.36), weight: 700, color: '#ffffff', align: 'center', middle: true });
    };

    k.avatar = function (cx, cy, r, s) {
      ctx.save();
      ctx.shadowColor = s.glow || 'rgba(2,6,23,.28)';
      ctx.shadowBlur = s.glow ? 40 : 24;
      ctx.shadowOffsetY = s.glow ? 0 : 8;
      circle(ctx, cx, cy, r + 7, s.ring || '#ffffff');
      ctx.restore();
      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.clip();
      k.portrait(cx - r, cy - r, r * 2, r * 2, s.bg || [k.c.accent, k.c.ink]);
      ctx.restore();
    };

    /** The company logo on a white plate; x is its left, right or centre, y its top (its centre for 'middle').
     *  Returns its height (0 without a logo). */
    k.logo = function (x, y, maxW, maxH, align) {
      var img = k.brand;
      if (!img) return 0;
      var pad = Math.round(maxH * 0.2);
      var z = Math.min((maxW - 2 * pad) / img.naturalWidth, (maxH - 2 * pad) / img.naturalHeight);
      var w = img.naturalWidth * z, h = img.naturalHeight * z;
      var pw = w + 2 * pad, ph = h + 2 * pad;
      var px = align === 'right' ? x - pw : align === 'center' || align === 'middle' ? x - pw / 2 : x;
      if (align === 'middle') y -= ph / 2;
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
    };

    /** A code on a rounded tile, whose padding is the quiet zone. look = the profile's QR design, or null. */
    function tile(text, level, look, x, y, size, radius) {
      ctx.save();
      ctx.shadowColor = 'rgba(2,6,23,.18)';
      ctx.shadowBlur = 18;
      ctx.shadowOffsetY = 6;
      roundRect(ctx, x, y, size, size, radius);
      ctx.fillStyle = look ? QC.qrStyle.normalize(look).bg : '#ffffff';
      ctx.fill();
      ctx.restore();
      if (look) {
        // qr-style adds a 4-module quiet zone; shrink a little so it sits like the plain code.
        var inset = size * 0.04;
        QC.qrStyle.drawSync(ctx, x + inset, y + inset, size - 2 * inset, text, look, { level: level, transparent: true }, o.qrLogo);
        return;
      }
      var qr = QC.qr.create(text, level);
      var n = qr.getModuleCount();
      var m = size / (n + 6);            // 3 modules of white on each side, plus the tile
      var path = new Path2D();
      for (var r = 0; r < n; r++) {
        var c = 0;
        while (c < n) {
          if (qr.isDark(r, c)) {
            var start = c;
            while (c < n && qr.isDark(r, c)) c++;
            path.rect(x + (start + 3) * m, y + (r + 3) * m, (c - start) * m, m);
          } else c++;
        }
      }
      ctx.fillStyle = '#0f172a';
      ctx.fill(path);
    }

    /** Where the front code goes; call before rows() so that the text keeps clear of it. */
    k.placeCode = function (x, y, size) { k.code = { x: x, y: y, size: size }; };
    k.drawCode = function (labelColor, family) {
      var q = k.code;
      tile(card.url, 'Q', design, q.x, q.y, q.size, 16);
      k.text('SCAN FOR PROFILE', q.x + q.size / 2, q.y + q.size + 24,
        { size: 12, weight: 600, color: labelColor, align: 'center', family: family });
    };
    k.backCode = function (x, y, size) {
      // As on the Share page: a contact code has no logo and level M, to keep its modules large.
      if (o.back === 'contact') tile(card.contact, 'M', design && Object.assign({}, design, { logo: '' }), x, y, size, 28);
      else tile(card.url, 'Q', design, x, y, size, 28);
    };
    k.backText = o.back === 'contact'
      ? 'Scan with your phone\'s camera to add me to your contacts.'
      : 'Scan the code to see my full profile and save my contact.';
    return k;
  }

  // ------------------------------------------------------------- fronts

  // The usual place of the small front code: bottom right, with room for its label.
  var CODE = 146, CODE_X = W - 56 - CODE, CODE_Y = H - 80 - CODE;

  function simple(k) {
    var c = k.c, card = k.card;
    k.fill('#ffffff');
    k.fill(c.accent, 0, H - 20, W, 20);
    k.placeCode(CODE_X, CODE_Y, CODE);
    k.logo(W - 56, 48, 200, 76, 'right');
    var maxW = k.brand ? 660 : W - 128;
    k.text(card.name, 64, 128, { size: 48, weight: 700, color: '#0f172a', maxW: maxW });
    k.text(card.title, 64, 172, { size: 24, color: c.accent, maxW: maxW });
    k.text(card.org, 64, 208, { size: 21, color: '#64748b', maxW: maxW });
    k.rows(64, 318, W - 128, { iconFg: c.accent, color: '#334155' });
    k.drawCode('#64748b');
  }

  // Classic (light, with a colour panel) and Bold (dark): the company on the left, the person on the right.
  function panelled(dark) {
    return function (k) {
      var PANEL = 370, c = k.c, card = k.card, ctx = k.ctx;
      var t = dark
        ? { name: '#ffffff', title: c.bright, text: 'rgba(255,255,255,.88)', muted: 'rgba(255,255,255,.6)',
            iconBg: 'rgba(255,255,255,.09)', iconFg: c.bright, rule: [c.accent2, c.accent] }
        : { name: '#0f172a', title: c.accent, text: '#334155', muted: '#64748b',
            iconBg: c.soft, iconFg: c.accent, rule: [c.accent, c.accent2] };
      if (dark) {
        k.sweep([mix(c.ink, '#020617', 0.62), mix(c.accent, '#020617', 0.42)]);
        decorations(ctx, 0, 0, W, H, c.accent2);
        k.fill('rgba(255,255,255,.06)', PANEL, 70, 1, H - 140);
      } else {
        k.fill('#ffffff');
        k.sweep([c.accent, c.ink], 0, 0, PANEL, H);
        decorations(ctx, 0, 0, PANEL, H, '#ffffff');
      }
      // The company: logo and name. Without a logo its place stays empty.
      var logo = k.logo(PANEL / 2, card.org ? 260 : 300, 270, 170, 'middle');
      if (card.org) {
        var org = k.fit(card.org, PANEL - 70, 28, 130, [[1, 22], [2, 18], [99, 12]], 700);
        org.lines.forEach(function (line, i) {
          k.text(line, PANEL / 2, 260 + (logo || 140) / 2 + 54 + i * org.step, { size: org.size, weight: 700, color: '#ffffff', align: 'center' });
        });
      }

      // The person: photo, with the name, job title and department beside it.
      var x = 420, maxW = W - x - 50, r = 60, mid = 126, tx = x + 2 * r + 34, tw = W - 46 - tx;
      k.avatar(x + r + 7, mid, r, dark
        ? { ring: c.accent2, glow: c.accent2, bg: [mix(c.ink, '#020617', 0.55), mix(c.accent, '#020617', 0.3)] } : { ring: c.accent2 });
      var name = k.fit(card.name, tw, 44, 84, [[1, 32], [2, 24], [99, 14]], 800);
      var y = mid - (name.height + (card.title ? 34 : 0) + (card.department ? 30 : 0)) / 2 + name.size * 0.95;
      name.lines.forEach(function (line, i) { k.text(line, tx, y + i * name.step, { size: name.size, weight: 800, color: t.name }); });
      y += (name.lines.length - 1) * name.step;
      if (card.title) k.text(card.title, tx, y += 36, { size: 23, weight: 600, min: 14, maxW: tw, color: t.title });
      if (card.department) k.text(card.department, tx, y + 30, { size: 19, min: 13, maxW: tw, color: t.muted });
      y = 224;
      k.rule(x, y, t.rule);
      k.placeCode(W - 50 - 132, H - 200, 132);
      k.rows(x, y + 54, maxW, { gap: 54, iconBg: t.iconBg, iconFg: t.iconFg, color: t.text });
      k.drawCode(t.muted);
    };
  }

  function portrait(k) {
    var c = k.c, card = k.card, SIDE = 380, x = SIDE + 52, maxW = W - x - 56;
    k.fill('#ffffff');
    k.portrait(0, 0, SIDE, H, [c.accent, c.ink]);
    k.fill(c.accent, SIDE, 0, 10, H);
    k.placeCode(CODE_X, CODE_Y, CODE);
    var y = 96;
    if (k.brand) y += k.logo(x, 44, 200, 70, 'left') - 14;
    k.text((card.org || '').toUpperCase(), x, y, { size: 17, weight: 700, spacing: 2, color: c.accent, maxW: maxW });
    k.text(card.name, x, y + 60, { size: 48, weight: 800, color: '#0f172a', maxW: maxW });
    k.text(card.title, x, y + 98, { size: 23, color: '#475569', maxW: maxW });
    k.rows(x, Math.max(y + 170, 320), maxW, { gap: 52, iconFg: c.accent, color: '#334155', size: 20 });
    k.drawCode('#64748b');
  }

  function corner(k) {
    var c = k.c, card = k.card, ctx = k.ctx;
    k.fill('#ffffff');
    polygon(ctx, [[W - 520, 0], [W, 0], [W, 400]], c.accent2);
    polygon(ctx, [[W - 470, 0], [W, 0], [W, 362]], linear(ctx, W - 470, 0, W, 362, [c.accent, c.ink]));
    polygon(ctx, [[0, H - 34], [0, H], [380, H]], c.accent2);
    polygon(ctx, [[0, H - 22], [0, H], [250, H]], c.accent);
    k.avatar(W - 150, 150, 92, {});
    k.placeCode(CODE_X, CODE_Y + 4, CODE);
    var y = 130 + (k.logo(64, 40, 200, 70, 'left') ? 46 : 0);
    k.text(card.name, 64, y, { size: 50, weight: 800, color: '#0f172a', maxW: 500 });
    k.text(card.title, 64, y + 42, { size: 24, weight: 600, color: c.accent, maxW: 560 });
    k.text(card.org, 64, y + 76, { size: 20, color: '#64748b', maxW: 600 });
    k.rows(64, 330, W - 128, { gap: 52, bottom: 540, iconBg: c.soft, iconFg: c.accent, color: '#334155' });
    k.drawCode('#64748b');
  }

  function wave(k) {
    var c = k.c, card = k.card, ctx = k.ctx;
    var swell = function (lift, alpha, fill) {
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.moveTo(0, 410 - lift);
      ctx.bezierCurveTo(280, 310 - lift, 560, 480 - lift, W, 330 - lift);
      ctx.lineTo(W, H);
      ctx.lineTo(0, H);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.globalAlpha = 1;
    };
    k.fill('#ffffff');
    swell(34, 0.25, c.accent2);
    swell(16, 0.5, c.accent2);
    swell(0, 1, linear(ctx, 0, 330, W, H, [c.accent, c.ink]));
    k.avatar(152, 178, 88, { ring: c.accent2 });
    k.logo(W - 56, 40, 190, 66, 'right');
    var x = 284, y = k.brand ? 172 : 152, maxW = W - x - 56;
    k.text(card.name, x, y, { size: 48, weight: 800, color: '#0f172a', maxW: maxW });
    k.text(card.title, x, y + 42, { size: 24, weight: 600, color: c.accent, maxW: maxW });
    k.text(card.org, x, y + 76, { size: 20, color: '#64748b', maxW: maxW });
    k.placeCode(CODE_X, CODE_Y, CODE);
    // On the wave: two columns, then the address across both.
    var white = { size: 20, iconFg: '#ffffff', color: '#ffffff' };
    var short = k.contacts.filter(function (row) { return row[0] !== 'pin'; });
    var rowsUsed = Math.ceil(short.length / 2), top = rowsUsed > 1 && card.address ? 440 : 478;
    short.forEach(function (row, i) { k.row(row, 64 + (i % 2) * 366, top + Math.floor(i / 2) * 48, 348, white); });
    if (card.address) {
      var wide = CODE_X - 18 - 64, from = top + rowsUsed * 48 - 34;
      var block = k.address(card.address, wide - inset(white), white.size, H - 36 - from);
      k.row(['pin', card.address], 64, Math.max(from + 38, from + block.height / 2), wide, white, block);
    }
    k.drawCode('rgba(255,255,255,.85)');
  }

  function frame(ctx, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.strokeRect(36, 36, W - 72, H - 72);
    ctx.lineWidth = 1;
    ctx.strokeRect(43, 43, W - 86, H - 86);
  }

  function executive(k) {
    var c = k.c, card = k.card, mid = W / 2, maxW = W - 200;
    k.fill('#fdfbf7');
    frame(k.ctx, c.accent);
    var y = k.logo(mid, 56, 220, 68, 'center') ? 184 : 146;
    k.text(card.name, mid, y, { size: 52, weight: 700, family: SERIF, color: '#1c1917', align: 'center', maxW: maxW });
    k.text([card.title, card.org].filter(Boolean).join(', '), mid, y + 40,
      { size: 22, weight: 400, family: SERIF, color: c.accent, align: 'center', maxW: maxW });
    polygon(k.ctx, [[mid - 7, y + 68], [mid, y + 61], [mid + 7, y + 68], [mid, y + 75]], c.accent);
    k.fill(c.accent, mid - 100, y + 67.5, 80, 1);
    k.fill(c.accent, mid + 20, y + 67.5, 80, 1);
    var line = { size: 19, min: 13, weight: 400, family: SERIF, color: '#44403c', align: 'center', maxW: maxW };
    y += 108;
    [[card.phone, card.email], [card.website, card.blood_group && 'Blood group ' + card.blood_group]]
      .map(function (p) { return p.filter(Boolean).join('   ·   '); })
      .filter(Boolean)
      .forEach(function (text) { k.text(text, mid, y, line); y += 29; });
    if (card.address) {
      var block = k.address(card.address, maxW, line.size, 383 - (y - 16), SERIF);
      block.lines.forEach(function (text, i) { k.text(text, mid, y + i * block.step, Object.assign({}, line, { size: block.size, maxW: 0 })); });
    }
    k.placeCode(mid - 64, 390, 128);
    k.drawCode('#78716c', SERIF);
  }

  function glassBack(k) {
    var c = k.c, ctx = k.ctx;
    k.sweep([c.ink, c.accent, mix(c.accent, c.accent2, 0.35)]);
    ctx.save();
    ctx.globalAlpha = 0.3;
    circle(ctx, W - 130, 60, 210, c.accent2);
    ctx.globalAlpha = 0.16;
    circle(ctx, 120, H - 10, 240, '#ffffff');
    ctx.restore();
    k.fill('rgba(2,6,23,.22)');                     // keeps white text readable on every colour
  }

  function glass(k) {
    var card = k.card, ctx = k.ctx;
    glassBack(k);
    roundRect(ctx, 44, 44, W - 88, H - 88, 30);
    ctx.fillStyle = 'rgba(255,255,255,.12)';
    ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.35)';
    ctx.lineWidth = 1.5;
    ctx.stroke();
    k.avatar(170, 176, 78, {});
    k.logo(W - 72, 70, 180, 64, 'right');
    var x = 290, y = k.brand ? 182 : 158, maxW = W - x - 84;
    k.text(card.name, x, y, { size: 46, weight: 700, color: '#ffffff', maxW: maxW });
    k.text([card.title, card.org].filter(Boolean).join(' · '), x, y + 40, { size: 22, color: 'rgba(255,255,255,.88)', maxW: maxW });
    k.placeCode(W - 84 - 140, H - 108 - 140, 140);
    k.rows(84, 322, W - 168, { gap: 52, bottom: 520, iconBg: 'rgba(255,255,255,.18)', iconFg: '#ffffff', color: '#ffffff' });
    k.drawCode('rgba(255,255,255,.85)');
  }

  function ribbon(k) {
    var c = k.c, card = k.card, SIDE = 310, left = W - SIDE, mid = left + SIDE / 2, maxW = left - 64 - 40;
    k.fill('#ffffff');
    k.sweep([c.accent, c.ink], left, 0, SIDE, H);
    k.fill(c.accent2, left - 8, 0, 8, H);
    k.logo(mid, 60, 220, 92, 'center');
    k.placeCode(mid - 100, k.brand ? 214 : 180, 200);
    k.avatar(126, 138, 62, { ring: c.accent2 });
    k.text(card.name, 222, 132, { size: 42, weight: 800, color: '#0f172a', maxW: maxW - 158 });
    k.text(card.title, 222, 168, { size: 21, weight: 600, color: c.accent, maxW: maxW - 158 });
    k.text([card.org, card.org && card.department].filter(Boolean).join(' · '), 64, 258, { size: 22, weight: 600, color: '#475569', maxW: maxW });
    k.rows(64, 326, maxW, { gap: 56, iconBg: c.soft, iconFg: c.accent, color: '#334155' });
    k.drawCode('rgba(255,255,255,.85)');
  }

  function mono(k) {
    var c = k.c, card = k.card;
    k.fill('#ffffff');
    k.placeCode(CODE_X, CODE_Y, CODE);
    k.logo(W - 56, 48, 200, 76, 'right');
    var words = card.name.toUpperCase().split(' '), last = words.length > 1 ? words.pop() : '';
    var big = { size: 80, weight: 900, color: '#0a0a0a', maxW: W - 128 };
    k.text(words.join(' '), 60, 130, Object.assign({}, big, { maxW: k.brand ? 690 : W - 128 }));
    k.text(last, 60, 212, big);
    k.fill(c.accent, 64, last ? 244 : 160, 46, 10);
    k.text([card.title, card.org].filter(Boolean).join(' / ').toUpperCase(), 130, last ? 256 : 172,
      { size: 18, weight: 700, spacing: 1.5, color: '#404040', maxW: W - 194 });
    k.rows(64, 350, k.code.x - 18 - 64, { gap: 46, letters: true, size: 20, iconFg: c.accent, color: '#171717' });
    k.drawCode('#525252');
  }

  function terminalBack(k) {
    k.sweep(['#0b1120', mix(k.c.ink, '#020617', 0.75)]);
    for (var y = 25; y < H; y += 25) for (var x = 25; x < W; x += 25) k.fill('rgba(148,163,184,.2)', x - 1, y - 1, 2, 2);
  }

  function terminal(k) {
    var c = k.c, card = k.card, ctx = k.ctx;
    terminalBack(k);
    k.fill(c.bright, 64, 72, 6, 128);
    var x = 94, maxW = 590;
    k.text(card.name, x, 112, { size: 42, weight: 700, family: MONO, color: '#f8fafc', maxW: maxW });
    k.text(card.title, x, 154, { size: 21, family: MONO, color: c.bright, maxW: maxW });
    k.text(card.org, x, 190, { size: 18, family: MONO, color: '#94a3b8', maxW: maxW });
    var px = W - 66 - 190, py = 66;
    k.portrait(px, py, 190, 190, [mix(c.accent, '#020617', 0.2), mix(c.ink, '#020617', 0.5)]);
    ctx.strokeStyle = c.bright;
    ctx.lineWidth = 4;
    [[0, 0], [1, 0], [0, 1], [1, 1]].forEach(function (q) {      // corner brackets around the photo
      var qx = px - 10 + q[0] * 210, qy = py - 10 + q[1] * 210, dx = q[0] ? -34 : 34, dy = q[1] ? -34 : 34;
      ctx.beginPath();
      ctx.moveTo(qx + dx, qy);
      ctx.lineTo(qx, qy);
      ctx.lineTo(qx, qy + dy);
      ctx.stroke();
    });
    k.logo(64, 222, 180, 64, 'left');
    k.placeCode(CODE_X, CODE_Y + 6, CODE);
    k.rows(64, 346, W - 128, { gap: 52, iconFg: c.bright, color: '#e2e8f0', size: 19, family: MONO });
    k.drawCode('#94a3b8', MONO);
  }

  // ------------------------------------------------------------- backs

  var ON_DARK = { head: '#ffffff', sub: 'rgba(255,255,255,.78)', text: 'rgba(255,255,255,.88)' };
  var ON_LIGHT = { head: '#0f172a', sub: '#475569', text: '#334155' };

  function drawBack(k, design) {
    var card = k.card, x = 84, maxW = 480, size = 360;
    var s = Object.assign({}, design.back.light ? ON_LIGHT : ON_DARK, design.back);
    s.paint(k);
    var put = function (text, y, o) { k.text(text, x, y, Object.assign({ family: s.family, maxW: maxW }, o)); };
    var y = k.logo(x, 84, 260, 92, 'left') ? 250 : 214;
    put(card.org || card.name, y, { size: k.brand ? 40 : 46, weight: 800, min: 22, color: s.head });
    var sub = card.org ? (card.department || card.website) : card.title;
    if (sub) {
      y += 40;
      put(sub, y, { size: 22, min: 15, color: s.sub });
    }
    y += 32;
    k.rule(x, y, s.rule ? s.rule(k.c) : ['#ffffff', '#ffffff']);
    k.ctx.font = '500 20px ' + (s.family || SANS);
    wrap(k.ctx, k.backText, 420).forEach(function (line, i) { put(line, y + 56 + i * 30, { size: 20, color: s.text }); });
    k.backCode(W - 76 - size, (H - size) / 2, size);
  }

  var brandRule = function (c) { return [c.accent, c.accent2]; };
  var brightRule = function (c) { return [c.bright, c.accent]; };

  var DESIGNS = {
    simple: { front: simple, back: { light: true, rule: brandRule, paint: function (k) {
      k.fill('#ffffff');
      k.fill(k.c.accent, 0, H - 20, W, 20);
    } } },
    classic: { front: panelled(false), back: { paint: function (k) {
      k.sweep([k.c.accent, k.c.ink]);
      decorations(k.ctx, 0, 0, W, H, '#ffffff');
    } } },
    bold: { front: panelled(true), back: { rule: brightRule, paint: function (k) {
      k.sweep([mix(k.c.ink, '#020617', 0.55), mix(k.c.accent, '#020617', 0.3)]);
      decorations(k.ctx, 0, 0, W, H, k.c.accent2);
    } } },
    portrait: { front: portrait, back: { light: true, rule: brandRule, paint: function (k) {
      k.fill('#ffffff');
      k.sweep([k.c.accent, k.c.ink], W - 256, 0, 256, H);
    } } },
    corner: { front: corner, back: { light: true, rule: brandRule, paint: function (k) {
      k.fill('#ffffff');
      polygon(k.ctx, [[W - 480, H], [W - 180, 0], [W, 0], [W, H]], k.c.accent2);
      polygon(k.ctx, [[W - 440, H], [W - 140, 0], [W, 0], [W, H]], linear(k.ctx, W - 440, 0, W, H, [k.c.accent, k.c.ink]));
    } } },
    wave: { front: wave, back: { paint: function (k) {
      var ctx = k.ctx;
      k.sweep([k.c.accent, k.c.ink]);
      [470, 520].forEach(function (top) {
        ctx.beginPath();
        ctx.moveTo(0, top);
        ctx.bezierCurveTo(280, top - 110, 560, top + 70, W, top - 90);
        ctx.lineTo(W, H);
        ctx.lineTo(0, H);
        ctx.closePath();
        ctx.fillStyle = 'rgba(2,6,23,.16)';
        ctx.fill();
      });
    } } },
    executive: { front: executive, back: { light: true, family: SERIF, head: '#1c1917', rule: brandRule, paint: function (k) {
      k.fill('#fdfbf7');
      frame(k.ctx, k.c.accent);
    } } },
    glass: { front: glass, back: { paint: glassBack } },
    ribbon: { front: ribbon, back: { paint: function (k) {
      k.sweep([k.c.accent, k.c.ink]);
      k.fill(k.c.accent2, 0, 0, 14, H);
    } } },
    mono: { front: mono, back: { rule: function (c) { return [c.bright, c.bright]; }, paint: function (k) { k.fill('#0a0a0a'); } } },
    terminal: { front: terminal, back: { family: MONO, rule: brightRule, paint: terminalBack } }
  };

  /** Draw one side ('front' or 'back') of a design; see kit() for o. */
  function draw(ctx, key, side, o) {
    var k = kit(ctx, o);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, W, H);
    ctx.clip();
    if (side === 'front') DESIGNS[key].front(k); else drawBack(k, DESIGNS[key]);
    ctx.restore();
  }

  QC.cardDesigns = { W: W, H: H, keys: Object.keys(DESIGNS), draw: draw, roundRect: roundRect };
})();
