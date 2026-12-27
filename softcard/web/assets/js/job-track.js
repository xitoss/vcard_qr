/*
 * Softcard - the applicant's tracking page (/track/<code>): confirm the application,
 * withdraw it, answer an interview invitation, and download the application document
 * (an A4 PDF drawn on a canvas, so every script and name prints as typed).
 */
(function () {
  'use strict';
  var main = document.getElementById('main');
  var code = main && main.getAttribute('data-code');
  if (!code) return;

  async function post(url, body) {
    var res;
    try {
      res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
        body: JSON.stringify(body || {}) });
    } catch (e) {
      return { error: 'No connection. Check your internet, then try again.' };
    }
    if (res.ok) return { ok: await res.json().catch(function () { return {}; }) };
    var data = await res.json().catch(function () { return null; });
    return data && data.error ? data : { error: 'Something went wrong. Please try again.' };
  }
  function busy(button, on) {
    if (on) { button.setAttribute('data-label', button.innerHTML); button.textContent = button.getAttribute('data-busy-text') || 'Please wait…'; }
    else if (button.hasAttribute('data-label')) button.innerHTML = button.getAttribute('data-label');
    button.disabled = on;
  }
  function showError(message) {
    var el = document.getElementById('track-error');
    if (!el) return;
    el.textContent = message;
    el.hidden = !message;
  }
  window.SoftcardTrack = { post: post, busy: busy, showError: showError, code: code };

  var confirmBtn = document.getElementById('confirm-btn');
  if (confirmBtn) {
    confirmBtn.addEventListener('click', async function () {
      busy(confirmBtn, true);
      var r = await post('/api/track/' + code + '/confirm');
      if (r.error) { busy(confirmBtn, false); showError(r.error); return; }
      window.location.reload();
    });
  }

  var dialog = document.getElementById('withdraw-dialog'), withdraw = document.getElementById('withdraw-btn');
  if (dialog && withdraw) {
    withdraw.addEventListener('click', function () { dialog.showModal(); });
    dialog.querySelector('[data-close]').addEventListener('click', function () { dialog.close(); });
    document.getElementById('withdraw-confirm').addEventListener('click', async function (e) {
      var btn = e.currentTarget;
      busy(btn, true);
      var r = await post('/api/track/' + code + '/withdraw');
      if (r.error) { busy(btn, false); dialog.close(); showError(r.error); return; }
      window.location.reload();
    });
  }

  // Answering an interview invitation (asks first).
  var answerDialog = document.getElementById('answer-dialog'), answer = null;
  if (answerDialog) {
    document.querySelectorAll('[data-answer]').forEach(function (b) {
      b.addEventListener('click', function () {
        answer = b.getAttribute('data-answer');
        document.getElementById('answer-text').textContent = b.textContent;
        answerDialog.showModal();
      });
    });
    answerDialog.querySelector('[data-close]').addEventListener('click', function () { answerDialog.close(); });
    document.getElementById('answer-confirm').addEventListener('click', async function (e) {
      var btn = e.currentTarget;
      busy(btn, true);
      var r = await post('/api/track/' + code + '/interview', { response: answer });
      if (r.error) { busy(btn, false); answerDialog.close(); showError(r.error); return; }
      window.location.reload();
    });
  }

  // ------------------------------------------------------ the document

  var dataEl = document.getElementById('doc-data'), pdfBtn = document.getElementById('doc-pdf');
  if (!dataEl || !pdfBtn) return;
  var doc = JSON.parse(dataEl.textContent);
  var W = 1240, H = 1754, M = 96;                 // A4 at 150 dpi, margins
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Bengali", Arial, sans-serif';
  var INK = '#0f172a', MUTED = '#64748b', LINE = '#e2e8f0', BRAND = '#0f766e';

  function lines(ctx, text, width) {
    var out = [];
    String(text || '').split('\n').forEach(function (para) {
      var words = para.split(/\s+/), line = '';
      words.forEach(function (w) {
        var test = line ? line + ' ' + w : w;
        if (ctx.measureText(test).width <= width || !line) {
          line = test;
          while (ctx.measureText(line).width > width && line.length > 1) {        // a very long word or link
            var cut = line.length - 1;
            while (cut > 1 && ctx.measureText(line.slice(0, cut)).width > width) cut--;
            out.push(line.slice(0, cut));
            line = line.slice(cut);
          }
        } else {
          out.push(line);
          line = w;
        }
      });
      out.push(line);
    });
    return out;
  }

  function table(ctx, rows, y, size) {
    var labelW = 300, valueW = W - 2 * M - labelW, lh = Math.round(size * 1.45);
    rows.forEach(function (r) {
      ctx.font = size + 'px ' + FONT;
      var value = lines(ctx, r[1], valueW);
      ctx.font = size + 'px ' + FONT;
      var label = lines(ctx, r[0], labelW - 24);
      var h = Math.max(value.length, label.length) * lh;
      ctx.fillStyle = MUTED;
      label.forEach(function (l, i) { ctx.fillText(l, M, y + i * lh); });
      ctx.fillStyle = INK;
      value.forEach(function (l, i) { ctx.fillText(l, M + labelW, y + i * lh); });
      y += h + Math.round(size * 0.55);
    });
    return y;
  }

  function draw(scale) {
    var c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    var ctx = c.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, W, H);
    ctx.textBaseline = 'top';
    var s = function (n) { return Math.round(n * scale); };
    var y = M;
    ctx.fillStyle = BRAND;
    ctx.fillRect(M, y, W - 2 * M, 8);
    y += 36;
    ctx.fillStyle = INK;
    ctx.font = '700 ' + s(44) + 'px ' + FONT;
    ctx.fillText('Job application', M, y);
    ctx.font = s(22) + 'px ' + FONT;
    ctx.fillStyle = MUTED;
    ctx.textAlign = 'right';
    ctx.fillText('No. ' + doc.number, W - M, y + 6);
    ctx.fillText('Applied ' + doc.applied, W - M, y + 6 + s(32));
    ctx.textAlign = 'left';
    y += s(44) + s(56);

    function heading(text) {
      ctx.fillStyle = BRAND;
      ctx.font = '700 ' + s(22) + 'px ' + FONT;
      ctx.fillText(text.toUpperCase(), M, y);
      y += s(34);
      ctx.fillStyle = LINE;
      ctx.fillRect(M, y - s(8), W - 2 * M, 2);
      y += s(10);
    }
    heading('Job');
    y = table(ctx, doc.job, y, s(22)) + s(18);
    heading('Applicant');
    y = table(ctx, doc.applicant, y, s(22)) + s(18);
    return { canvas: c, y: y, ctx: ctx, s: s };
  }

  function render() {
    // Shrink the text until everything fits on one page with the QR code and the notes.
    var scale = 1, out;
    for (var i = 0; i < 6; i++) {
      out = draw(scale);
      if (out.y <= H - M - 300) break;
      scale *= 0.9;
    }
    var ctx = out.ctx, s = out.s, qrSize = 220, top = H - M - qrSize;
    var qr = window.Softcard.qr.create(doc.qr, 'M'), n = qr.getModuleCount(), cell = qrSize / (n + 4);
    ctx.fillStyle = INK;
    for (var r = 0; r < n; r++) for (var col = 0; col < n; col++) {
      if (qr.isDark(r, col)) ctx.fillRect(M + (col + 2) * cell, top + (r + 2) * cell, Math.ceil(cell), Math.ceil(cell));
    }
    var x = M + qrSize + 32, width = W - M - x;
    ctx.font = '700 ' + s(22) + 'px ' + FONT;
    ctx.fillText('Scan the QR code or click the link to check your application status', x, top + 20, width);
    // The tracking link, blue and underlined. The PDF makes it and the QR code clickable.
    var links = [[M, top, qrSize, qrSize]], ly = top + 20 + s(38), lsize = s(18);
    ctx.font = lsize + 'px ' + FONT;
    ctx.fillStyle = '#1d4ed8';
    lines(ctx, doc.qr, width).forEach(function (l) {
      var lw = ctx.measureText(l).width;
      ctx.fillText(l, x, ly);
      ctx.fillRect(x, ly + Math.round(lsize * 1.2), lw, 1.5);
      links.push([x, ly - 4, lw, lsize + 12]);
      ly += s(26);
    });
    ctx.font = s(19) + 'px ' + FONT;
    ctx.fillStyle = MUTED;
    out.canvas.links = links;
    var notes = ['Keep this document private. Anyone with the code or the link can see your application status.',
      'This confirms that the application was submitted. It is not a job offer.', 'Made with Softcard · softcard.online'];
    var ny = ly + s(10);
    notes.forEach(function (t) { lines(ctx, t, width).forEach(function (l) { ctx.fillText(l, x, ny); ny += s(28); }); ny += s(8); });
    return out.canvas;
  }

  async function pdf(canvas) {
    var links = canvas.links || [], kx = 595.28 / canvas.width, ky = 841.89 / canvas.height;
    var pdfText = function (t) { return '(' + String(t).replace(/[\\()]/g, '\\$&').replace(/[^\x20-\x7e]/g, '') + ')'; };
    var jpeg = new Uint8Array(await (await new Promise(function (ok) { canvas.toBlob(ok, 'image/jpeg', 0.92); })).arrayBuffer());
    var enc = new TextEncoder(), parts = [], length = 0, offsets = [];
    var put = function (x) { var b = typeof x === 'string' ? enc.encode(x) : x; parts.push(b); length += b.length; };
    var obj = function (id, head, stream) {
      offsets[id] = length;
      put(id + ' 0 obj\n' + head);
      if (stream) { put('\nstream\n'); put(stream); put('\nendstream'); }
      put('\nendobj\n');
    };
    var w = '595.28', h = '841.89', content = enc.encode('q ' + w + ' 0 0 ' + h + ' 0 0 cm /Im Do Q');
    put('%PDF-1.4\n%');
    put(new Uint8Array([226, 227, 207, 211, 10]));
    obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
    obj(2, '<< /Type /Pages /Count 1 /Kids [3 0 R] >>');
    obj(3, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + w + ' ' + h + '] /Resources << /XObject << /Im 5 0 R >> >> /Contents 4 0 R' +
      (links.length ? ' /Annots [' + links.map(function (_, i) { return (6 + i) + ' 0 R'; }).join(' ') + ']' : '') + ' >>');
    obj(4, '<< /Length ' + content.length + ' >>', content);
    obj(5, '<< /Type /XObject /Subtype /Image /Width ' + canvas.width + ' /Height ' + canvas.height +
      ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + jpeg.length + ' >>', jpeg);
    links.forEach(function (r, i) {
      var x1 = (r[0] * kx).toFixed(2), y1 = ((canvas.height - r[1] - r[3]) * ky).toFixed(2);
      var x2 = ((r[0] + r[2]) * kx).toFixed(2), y2 = ((canvas.height - r[1]) * ky).toFixed(2);
      obj(6 + i, '<< /Type /Annot /Subtype /Link /Rect [' + x1 + ' ' + y1 + ' ' + x2 + ' ' + y2 + '] /Border [0 0 0] /A << /S /URI /URI ' + pdfText(doc.qr) + ' >> >>');
    });
    var count = 6 + links.length, start = length;
    put('xref\n0 ' + count + '\n0000000000 65535 f \n');
    for (var i = 1; i < count; i++) put(('000000000' + offsets[i]).slice(-10) + ' 00000 n \n');
    put('trailer\n<< /Size ' + count + ' /Root 1 0 R >>\nstartxref\n' + start + '\n%%EOF\n');
    return new Blob(parts, { type: 'application/pdf' });
  }

  pdfBtn.addEventListener('click', async function () {
    busy(pdfBtn, true);
    try {
      var file = await pdf(render());
      var url = URL.createObjectURL(file), a = document.createElement('a');
      a.href = url;
      a.download = doc.file + '.pdf';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    } catch (err) {
      showError('The document could not be created. Please try again.');
    }
    busy(pdfBtn, false);
  });
  window.SoftcardTrack.renderDocument = render;
  window.SoftcardTrack.makePdf = function () { return pdf(render()); };
})();
