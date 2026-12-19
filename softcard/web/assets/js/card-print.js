/*
 * Softcard - the visiting card as a PDF for a print shop (used by card.js).
 *
 * Two pages, front and back, at actual size. Each page has the card (the trim
 * size, 3.5 x 2 in), its background continued 1/8 in past every edge (the
 * bleed, so that a slightly shifted cut leaves no white line), and marks in
 * the corners that show where to cut. TrimBox and BleedBox tell printing
 * software the same. The sides are pictures at 600 dpi, in RGB.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var D = QC.cardDesigns;
  var SCALE = 2;                                  // 600 dpi: 300 units are one inch
  var BLEED = 37.5;                               // units: 1/8 in, about 3 mm
  var PT = 72 / 300;                              // PDF points in one unit
  var MARGIN = 32;                                // points around the bleed, for the marks

  /** One side with its bleed. paint(ctx) draws the card at 0, 0. */
  function withBleed(paint) {
    var b = BLEED * SCALE, w = D.W * SCALE, h = D.H * SCALE;
    var canvas = document.createElement('canvas');
    canvas.width = w + 2 * b;
    canvas.height = h + 2 * b;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(SCALE, 0, 0, SCALE, b, b);
    paint(ctx);
    // Continue the outermost pixels outwards: first the sides, then top and bottom with the corners.
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(canvas, b, b, 1, h, 0, b, b, h);
    ctx.drawImage(canvas, b + w - 1, b, 1, h, b + w, b, b, h);
    ctx.drawImage(canvas, 0, b, w + 2 * b, 1, 0, 0, w + 2 * b, b);
    ctx.drawImage(canvas, 0, b + h - 1, w + 2 * b, 1, 0, b + h, w + 2 * b, b);
    return canvas;
  }

  function jpeg(canvas) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (blob) blob.arrayBuffer().then(function (buf) { resolve(new Uint8Array(buf)); }, reject);
        else reject(new Error('Could not create the file.'));
      }, 'image/jpeg', 1);                        // best quality: codes and small text stay sharp
    });
  }

  function n(v) { return String(Math.round(v * 1000) / 1000); }
  function box(v) { return '[' + v.map(n).join(' ') + ']'; }

  /** The PDF, from [{name, canvas}]. */
  async function build(sides) {
    var bleed = BLEED * PT, w = D.W * PT, h = D.H * PT, at = MARGIN + bleed;      // at: the card's left and bottom
    var pageW = w + 2 * at, pageH = h + 2 * at;
    var parts = [], size = 0, offsets = [];
    var encoder = new TextEncoder();
    var put = function (data) {
      var bytes = typeof data === 'string' ? encoder.encode(data) : data;
      parts.push(bytes);
      size += bytes.length;
    };
    var object = function (id, head, stream) {
      offsets[id] = size;
      put(id + ' 0 obj\n' + head);
      if (stream) { put('\nstream\n'); put(stream); put('\nendstream'); }
      put('\nendobj\n');
    };

    // Two marks at each corner, on the cut lines but outside the bleed.
    var marks = '';
    [at, at + w].forEach(function (x) {
      marks += [n(x), '4 m', n(x), n(MARGIN - 4), 'l', n(x), n(pageH - 4), 'm', n(x), n(pageH - MARGIN + 4), 'l '].join(' ');
    });
    [at, at + h].forEach(function (y) {
      marks += ['4', n(y), 'm', n(MARGIN - 4), n(y), 'l', n(pageW - 4), n(y), 'm', n(pageW - MARGIN + 4), n(y), 'l '].join(' ');
    });

    put('%PDF-1.4\n%');
    put(new Uint8Array([226, 227, 207, 211, 10]));                                // marks the file as binary
    object(1, '<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None /Duplex /DuplexFlipLongEdge >> >>');
    object(2, '<< /Type /Pages /Count ' + sides.length + ' /Kids [' + sides.map(function (s, i) { return (4 + i * 3) + ' 0 R'; }).join(' ') + '] >>');
    object(3, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
    for (var i = 0; i < sides.length; i++) {
      var id = 4 + i * 3, c = sides[i].canvas, trim = [at, at, at + w, at + h];
      object(id, '<< /Type /Page /Parent 2 0 R /MediaBox ' + box([0, 0, pageW, pageH]) +
        ' /BleedBox ' + box([MARGIN, MARGIN, pageW - MARGIN, pageH - MARGIN]) + ' /TrimBox ' + box(trim) +
        ' /Resources << /Font << /F 3 0 R >> /XObject << /Card ' + (id + 2) + ' 0 R >> >> /Contents ' + (id + 1) + ' 0 R >>');
      var content = encoder.encode(
        'q ' + n(w + 2 * bleed) + ' 0 0 ' + n(h + 2 * bleed) + ' ' + n(MARGIN) + ' ' + n(MARGIN) + ' cm /Card Do Q\n' +
        '0.25 w 0 G ' + marks + 'S\n' +
        'BT /F 6 Tf 0.35 g ' + n(at + 8) + ' 12 Td (' + sides[i].name + '   Cut size 3.5 x 2 in \\(88.9 x 50.8 mm\\)   Bleed 1/8 in \\(3.2 mm\\)) Tj ET');
      object(id + 1, '<< /Length ' + content.length + ' >>', content);
      var data = await jpeg(c);
      object(id + 2, '<< /Type /XObject /Subtype /Image /Width ' + c.width + ' /Height ' + c.height +
        ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + data.length + ' >>', data);
    }
    var start = size;
    put('xref\n0 ' + offsets.length + '\n0000000000 65535 f \n');
    for (var k = 1; k < offsets.length; k++) put(('000000000' + offsets[k]).slice(-10) + ' 00000 n \n');
    put('trailer\n<< /Size ' + offsets.length + ' /Root 1 0 R >>\nstartxref\n' + start + '\n%%EOF\n');
    return new Blob(parts, { type: 'application/pdf' });
  }

  /** draw(ctx, 'front' | 'back') draws one side at 0, 0. */
  QC.cardPdf = function (draw) {
    return build([['front', 'Front'], ['back', 'Back']].map(function (s) {
      return { name: s[1], canvas: withBleed(function (ctx) { draw(ctx, s[0]); }) };
    }));
  };
})();
