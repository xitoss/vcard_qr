/*
 * Softcard - sharing a job (/dashboard/jobs/<number>): the ready post, a square picture for social media
 * and a flyer to print (A4 or A5 PDF). Drawn on a canvas, so every script and name shows as typed.
 * The flyer is black text on white with dark lines, so it also prints well in black and white.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var dataEl = document.getElementById('share-data');
  if (!dataEl) return;
  var d = JSON.parse(dataEl.textContent);
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Bengali", Arial, sans-serif';
  var INK = '#0f172a', INK2 = '#334155', MUTED = '#64748b', BRAND = '#0f766e', DARK = '#0b3d3a';
  var logo = null;

  // ------------------------------------------------------------- helpers
  function font(ctx, size, weight) { ctx.font = (weight || 500) + ' ' + size + 'px ' + FONT; }

  /** Words wrapped to maxW, at most `most` lines (the last one ends with … when cut). */
  function wrap(ctx, text, maxW, most) {
    var out = [], line = '';
    String(text || '').split(/\s+/).filter(Boolean).forEach(function (w) {
      var test = line ? line + ' ' + w : w;
      if (ctx.measureText(test).width <= maxW || !line) line = test;
      else { out.push(line); line = w; }
    });
    if (line) out.push(line);
    if (out.length > most) {
      out = out.slice(0, most);
      var last = out[most - 1];
      while (last.length > 1 && ctx.measureText(last + '…').width > maxW) last = last.slice(0, -1);
      out[most - 1] = last.replace(/\s+$/, '') + '…';
    }
    return out.map(function (l) {                          // a single long word still fits
      while (l.length > 1 && ctx.measureText(l).width > maxW) l = l.slice(0, -2) + '…';
      return l;
    });
  }

  /** Draws wrapped text and returns the y below it. */
  function text(ctx, value, x, y, o) {
    font(ctx, o.size, o.weight);
    ctx.fillStyle = o.color || INK;
    ctx.textAlign = o.align || 'left';
    ctx.textBaseline = 'top';
    var lh = o.lh || Math.round(o.size * 1.2), lines = wrap(ctx, value, o.maxW, o.most || 1);
    if (o.spacing && 'letterSpacing' in ctx) ctx.letterSpacing = o.spacing + 'px';
    lines.forEach(function (l, i) { ctx.fillText(l, x, y + i * lh); });
    if ('letterSpacing' in ctx) ctx.letterSpacing = '0px';
    return y + lines.length * lh;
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

  function qr(ctx, value, x, y, size) {
    var q = QC.qr.create(value, 'M'), n = q.getModuleCount(), m = size / (n + 4), path = new Path2D();
    for (var r = 0; r < n; r++) {
      for (var c = 0; c < n;) {
        if (q.isDark(r, c)) {
          var start = c;
          while (c < n && q.isDark(r, c)) c++;
          path.rect(x + (start + 2) * m, y + (r + 2) * m, (c - start) * m + 0.5, m + 0.5);
        } else c++;
      }
    }
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(x, y, size, size);
    ctx.fillStyle = INK;
    ctx.fill(path);
  }

  function drawLogo(ctx, x, y, box) {
    if (!logo) return false;
    var s = Math.min((box - 16) / logo.width, (box - 16) / logo.height);
    var w = logo.width * s, h = logo.height * s;
    ctx.drawImage(logo, x + (box - w) / 2, y + (box - h) / 2, w, h);
    return true;
  }

  // ------------------------------------------------------------- picture (1080 x 1080)
  function picture(ctx) {
    var W = 1080, P = 80;
    ctx.fillStyle = DARK;
    ctx.fillRect(0, 0, W, W);
    var g = ctx.createRadialGradient(W, 0, 40, W, 0, 720);
    g.addColorStop(0, 'rgba(20,184,166,.45)');
    g.addColorStop(1, 'rgba(20,184,166,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, W);
    var textW = W - 2 * P;
    if (logo) {
      ctx.save(); roundRect(ctx, W - P - 120, P, 120, 120, 22); ctx.fillStyle = '#ffffff'; ctx.fill(); ctx.restore();
      drawLogo(ctx, W - P - 120, P, 120);
      textW -= 150;
    }
    var y = text(ctx, "WE'RE HIRING", P, P + 6, { size: 30, weight: 800, color: '#5eead4', maxW: textW, spacing: 4 });
    y = text(ctx, d.title, P, y + 26, { size: 66, weight: 800, color: '#ffffff', maxW: textW, most: 3, lh: 76 });
    y = text(ctx, d.company, P, y + 12, { size: 36, weight: 600, color: '#ccfbf1', maxW: W - 2 * P, most: 1 });
    y += 40;
    d.facts.forEach(function (f) {
      text(ctx, f[0].toUpperCase(), P, y, { size: 21, weight: 700, color: '#99f6e4', maxW: W - 2 * P, spacing: 2 });
      y = text(ctx, f[1], P, y + 28, { size: 32, weight: 600, color: '#ffffff', maxW: W - 2 * P, most: 1 }) + 18;
    });
    // The card at the bottom: QR code, "Apply on Softcard", the short link.
    var cardY = W - P - 280, qs = 236;
    ctx.save(); roundRect(ctx, P, cardY, W - 2 * P, 280, 28); ctx.fillStyle = '#ffffff'; ctx.fill(); ctx.restore();
    qr(ctx, d.link, P + 22, cardY + 22, qs);
    var tx = P + 22 + qs + 30, tw = W - P - 30 - tx;
    var ty = text(ctx, 'Apply on Softcard', tx, cardY + 46, { size: 40, weight: 800, color: INK, maxW: tw });
    ty = text(ctx, d.short_text, tx, ty + 12, { size: 32, weight: 700, color: BRAND, maxW: tw });
    text(ctx, 'Apply by ' + d.until, tx, ty + 22, { size: 27, weight: 500, color: MUTED, maxW: tw, most: 2 });
  }

  // ------------------------------------------------------------- flyer (A4 / A5 portrait, 1240 x 1754)
  function flyer(ctx) {
    var W = 1240, H = 1754, M = 90;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = INK;
    ctx.fillRect(0, 0, W, 18);
    var textW = W - 2 * M;
    if (logo) { drawLogo(ctx, W - M - 160, 70, 160); textW -= 190; }
    var y = text(ctx, "WE'RE HIRING", M, 84, { size: 34, weight: 800, color: BRAND, maxW: textW, spacing: 5 });
    y = text(ctx, d.title, M, y + 22, { size: 80, weight: 800, color: INK, maxW: textW, most: 3, lh: 92 });
    y = text(ctx, d.company, M, y + 14, { size: 42, weight: 600, color: INK2, maxW: W - 2 * M });
    y = Math.max(y, logo ? 250 : 0) + 34;
    ctx.fillStyle = INK; ctx.fillRect(M, y, W - 2 * M, 3);
    y += 36;
    // Facts in two columns.
    var facts = d.facts.concat(d.more, [['Apply by', d.until]]), colW = (W - 2 * M - 40) / 2;
    for (var i = 0; i < facts.length; i += 2) {
      var rowEnd = y;
      for (var k = 0; k < 2 && i + k < facts.length; k++) {
        var x = M + k * (colW + 40);
        text(ctx, facts[i + k][0].toUpperCase(), x, y, { size: 22, weight: 700, color: MUTED, maxW: colW, spacing: 2 });
        rowEnd = Math.max(rowEnd, text(ctx, facts[i + k][1], x, y + 30, { size: 32, weight: 700, color: INK, maxW: colW, most: 2, lh: 38 }));
      }
      y = rowEnd + 26;
    }
    var bottom = H - 90 - 420;                     // where the QR box starts
    function section(title, lines) {
      if (!lines.length || y + 110 > bottom) return;
      y = text(ctx, title, M, y + 14, { size: 32, weight: 800, color: INK, maxW: W - 2 * M }) + 10;
      lines.forEach(function (l) {
        font(ctx, 28, 500);
        var parts = wrap(ctx, l, W - 2 * M - 36, 2);
        if (y + parts.length * 36 > bottom - 20) return;
        ctx.fillStyle = INK; ctx.beginPath(); ctx.arc(M + 9, y + 18, 5, 0, Math.PI * 2); ctx.fill();
        y = text(ctx, l, M + 36, y, { size: 28, weight: 500, color: INK2, maxW: W - 2 * M - 36, most: 2, lh: 36 }) + 8;
      });
    }
    section('What you will do', d.duties);
    section('What we are looking for', d.requirements);
    // The QR box.
    ctx.lineWidth = 4; ctx.strokeStyle = INK;
    roundRect(ctx, M, bottom, W - 2 * M, 420, 24); ctx.stroke();
    var qs = 360;
    qr(ctx, d.link, M + 30, bottom + 30, qs);
    var tx = M + 30 + qs + 36, tw = W - M - 30 - tx;
    var ty = text(ctx, 'Scan to apply', tx, bottom + 56, { size: 54, weight: 800, color: INK, maxW: tw });
    ty = text(ctx, 'or open ' + d.short_text, tx, ty + 14, { size: 32, weight: 700, color: INK, maxW: tw, most: 2, lh: 40 });
    ty = text(ctx, 'Apply on Softcard. No account needed.', tx, ty + 14, { size: 26, weight: 500, color: INK2, maxW: tw, most: 2, lh: 34 });
    if (d.contact) ty = text(ctx, d.contact, tx, ty + 22, { size: 26, weight: 700, color: INK, maxW: tw });
    if (d.reach) text(ctx, d.reach, tx, ty + 6, { size: 24, weight: 500, color: INK2, maxW: tw, most: 2, lh: 32 });
    text(ctx, 'Job no. ' + d.number + '  ·  Never pay money to apply for a job.', W / 2, H - 62, { size: 24, weight: 500, color: MUTED, maxW: W - 2 * M, align: 'center' });
  }

  // ------------------------------------------------------------- files
  function canvas(kind) {
    var el = document.createElement('canvas');
    el.width = kind === 'picture' ? 1080 : 1240;
    el.height = kind === 'picture' ? 1080 : 1754;
    (kind === 'picture' ? picture : flyer)(el.getContext('2d'));
    return el;
  }

  function preview(id, kind) {
    var el = document.getElementById(id);
    if (!el) return;
    var big = canvas(kind), ctx = el.getContext('2d');
    var ratio = Math.min(2, window.devicePixelRatio || 1), w = el.getAttribute('width') * 1, h = el.getAttribute('height') * 1;
    el.width = w * ratio; el.height = h * ratio;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(big, 0, 0, el.width, el.height);
  }

  function blob(el, type, quality) {
    return new Promise(function (resolve, reject) {
      el.toBlob(function (b) { if (b) resolve(b); else reject(new Error('Could not create the file.')); }, type, quality);
    });
  }

  var PAGES = { a4: [595.28, 841.89], a5: [419.53, 595.28] };

  async function pdf(size) {
    var el = canvas('flyer');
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
    put(new Uint8Array([226, 227, 207, 211, 10]));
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

  function save(file, name) {
    var url = URL.createObjectURL(file), a = document.createElement('a');
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  // ------------------------------------------------------------- the page
  document.getElementById('copy-post').addEventListener('click', function () {
    QC.copyText(document.getElementById('share-post').value).then(function () { QC.toast('Post copied. Paste it where you share the job.'); });
  });
  document.getElementById('save-picture').addEventListener('click', function (e) {
    QC.busy(e.currentTarget, async function () {
      try { save(await blob(canvas('picture'), 'image/png'), d.file + '.png'); }
      catch (err) { QC.toast(err.message, 'error'); }
    });
  });
  document.querySelectorAll('[data-flyer]').forEach(function (b) {
    b.addEventListener('click', function () {
      var size = b.getAttribute('data-flyer');
      QC.busy(b, async function () {
        try { save(await pdf(PAGES[size]), d.file + '-flyer-' + size + '.pdf'); }
        catch (err) { QC.toast(err.message, 'error'); }
      });
    });
  });

  function draw() { preview('share-picture', 'picture'); preview('share-flyer', 'flyer'); }
  window.SoftcardJobShare = { canvas: canvas };
  if (d.logo) {
    var img = new Image();
    img.onload = function () { logo = img; draw(); };
    img.onerror = draw;
    img.src = d.logo;
  } else draw();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
})();
