/*
 * Softcard - designed QR codes: colours, module shapes, eye shapes and a logo.
 *
 * The code is described once as SVG path data (in module units, quiet zone
 * included) and then output as SVG markup or drawn on a canvas with the same
 * paths, so the SVG and PNG downloads look identical.
 *
 * A design is a plain object (see DEFAULT). With a logo the error correction
 * is raised to H (~30% recovery) and the modules under the logo are left out,
 * which keeps the code readable.
 */
(function (root) {
  'use strict';

  var QUIET = 4;
  var DEFAULT = { fg: '#000000', bg: '#ffffff', eye: '#000000', body: 'square', frame: 'square', ball: 'square',
                  logo: '', logo_size: 'm' };
  var SHAPES = {
    body: ['square', 'dots', 'rounded', 'fluid', 'diamond', 'classy'],
    frame: ['square', 'rounded', 'circle', 'leaf', 'soft'],
    ball: ['square', 'rounded', 'circle', 'leaf', 'diamond']
  };
  var LOGO_SIZES = { s: 0.18, m: 0.22, l: 0.26 };   // share of the symbol's width

  function normalize(d) {
    d = d || {};
    var out = {};
    Object.keys(DEFAULT).forEach(function (k) { out[k] = d[k] || DEFAULT[k]; });
    ['fg', 'bg', 'eye'].forEach(function (k) { if (!/^#[0-9a-f]{6}$/i.test(out[k])) out[k] = DEFAULT[k]; });
    ['body', 'frame', 'ball'].forEach(function (k) { if (SHAPES[k].indexOf(out[k]) < 0) out[k] = DEFAULT[k]; });
    if (!LOGO_SIZES[out.logo_size]) out.logo_size = 'm';
    if (!/^data:image\/(png|jpeg|webp);base64,/.test(out.logo)) out.logo = '';
    return out;
  }

  function isDefault(d) {
    var n = normalize(d);
    return Object.keys(DEFAULT).every(function (k) { return n[k] === DEFAULT[k]; });
  }

  // ------------------------------------------------------------ geometry

  function f(n) { return String(Math.round(n * 1000) / 1000); }

  /** Rectangle with its own radius per corner: r = [top-left, top-right, bottom-right, bottom-left]. */
  function rrect(x, y, w, h, r) {
    if (typeof r === 'number') r = [r, r, r, r];
    var m = Math.min(w, h) / 2;
    var tl = Math.min(r[0], m), tr = Math.min(r[1], m), br = Math.min(r[2], m), bl = Math.min(r[3], m);
    var p = 'M' + f(x + tl) + ' ' + f(y) + 'H' + f(x + w - tr);
    if (tr) p += 'A' + f(tr) + ' ' + f(tr) + ' 0 0 1 ' + f(x + w) + ' ' + f(y + tr);
    p += 'V' + f(y + h - br);
    if (br) p += 'A' + f(br) + ' ' + f(br) + ' 0 0 1 ' + f(x + w - br) + ' ' + f(y + h);
    p += 'H' + f(x + bl);
    if (bl) p += 'A' + f(bl) + ' ' + f(bl) + ' 0 0 1 ' + f(x) + ' ' + f(y + h - bl);
    p += 'V' + f(y + tl);
    if (tl) p += 'A' + f(tl) + ' ' + f(tl) + ' 0 0 1 ' + f(x + tl) + ' ' + f(y);
    return p + 'Z';
  }

  function diamond(x, y, s) {
    return 'M' + f(x + s / 2) + ' ' + f(y) + 'L' + f(x + s) + ' ' + f(y + s / 2) + 'L' + f(x + s / 2) + ' ' +
      f(y + s) + 'L' + f(x) + ' ' + f(y + s / 2) + 'Z';
  }

  // Corner radii that round the eye's outer corner and the one opposite (leaf),
  // or every corner except the one facing the centre of the code (soft).
  // corner: 0 = eye at top-left, 1 = top-right, 2 = bottom-left.
  var OUTER = [0, 1, 3], INNER = [2, 3, 1];
  function cornerRadii(shape, corner, r) {
    var radii = [0, 0, 0, 0];
    if (shape === 'leaf') { radii[OUTER[corner]] = r; radii[(OUTER[corner] + 2) % 4] = r; }
    else if (shape === 'soft') { radii = [r, r, r, r]; radii[INNER[corner]] = 0; }
    return radii;
  }

  function framePath(shape, x, y, corner) {
    switch (shape) {
      case 'rounded': return rrect(x, y, 7, 7, 2) + rrect(x + 1, y + 1, 5, 5, 1.2);
      case 'circle': return rrect(x, y, 7, 7, 3.5) + rrect(x + 1, y + 1, 5, 5, 2.5);
      // Leaf radii above ~2.25 stop dense codes from scanning (tested with zxing), so leaf uses 2.
      case 'leaf': return rrect(x, y, 7, 7, cornerRadii(shape, corner, 2)) +
                          rrect(x + 1, y + 1, 5, 5, cornerRadii(shape, corner, 1));
      case 'soft': return rrect(x, y, 7, 7, cornerRadii(shape, corner, 3)) +
                          rrect(x + 1, y + 1, 5, 5, cornerRadii(shape, corner, 2));
      default: return rrect(x, y, 7, 7, 0) + rrect(x + 1, y + 1, 5, 5, 0);
    }
  }

  function ballPath(shape, x, y, corner) {
    switch (shape) {
      case 'rounded': return rrect(x, y, 3, 3, 0.8);
      case 'circle': return rrect(x, y, 3, 3, 1.5);
      case 'leaf': return rrect(x, y, 3, 3, cornerRadii('leaf', corner, 1.5));
      case 'diamond': return diamond(x - 0.25, y - 0.25, 3.5);
      default: return rrect(x, y, 3, 3, 0);
    }
  }

  /** One dark module; nb = {t, r, b, l}: whether each neighbour is dark too. */
  function modulePath(shape, x, y, nb) {
    switch (shape) {
      case 'dots': return rrect(x + 0.1, y + 0.1, 0.8, 0.8, 0.4);
      case 'rounded': return rrect(x + 0.06, y + 0.06, 0.88, 0.88, 0.3);
      case 'fluid': return rrect(x, y, 1, 1, [!nb.t && !nb.l ? 0.5 : 0, !nb.t && !nb.r ? 0.5 : 0,
                                              !nb.b && !nb.r ? 0.5 : 0, !nb.b && !nb.l ? 0.5 : 0]);
      case 'diamond': return diamond(x - 0.02, y - 0.02, 1.04);
      case 'classy': return rrect(x, y, 1, 1, [!nb.t && !nb.l ? 0.45 : 0, 0, !nb.b && !nb.r ? 0.45 : 0, 0]);
      default: return 'M' + x + ' ' + y + 'h1v1h-1z';
    }
  }

  // ------------------------------------------------------------- layout

  function encode(text, level) {
    var lib = root.qrcode;
    if (typeof lib !== 'function') throw new Error('The QR code library failed to load.');
    lib.stringToBytes = lib.stringToBytesFuncs['UTF-8'];
    var qr = lib(0, level);
    qr.addData(text, 'Byte');
    qr.make();
    return qr;
  }

  /** Everything needed to draw a design: path data in module units. */
  function layout(text, design, level) {
    var d = normalize(design);
    var qr = encode(text, d.logo ? 'H' : (level || 'Q'));
    var n = qr.getModuleCount();
    var size = n + QUIET * 2;
    var finder = function (r, c) { return (r < 7 && c < 7) || (r < 7 && c >= n - 7) || (r >= n - 7 && c < 7); };

    // The logo area: a square in the middle; modules inside it are left out.
    var logo = null, hole = function () { return false; };
    if (d.logo) {
      var box = Math.ceil(n * LOGO_SIZES[d.logo_size]);
      if (box % 2 !== n % 2) box += 1;                 // keep it centred on whole modules
      var start = (n - box) / 2;
      logo = { x: start + QUIET, y: start + QUIET, size: box, pad: 0.5 };
      hole = function (r, c) { return r >= start && r < start + box && c >= start && c < start + box; };
    }
    var dark = function (r, c) {
      return r >= 0 && c >= 0 && r < n && c < n && qr.isDark(r, c) && !finder(r, c) && !hole(r, c);
    };

    var body = [];
    for (var r = 0; r < n; r++) {
      if (d.body === 'square') {                      // merge runs: much smaller SVG
        var c = 0;
        while (c < n) {
          if (dark(r, c)) {
            var s = c;
            while (c < n && dark(r, c)) c++;
            body.push('M' + (s + QUIET) + ' ' + (r + QUIET) + 'h' + (c - s) + 'v1h-' + (c - s) + 'z');
          } else c++;
        }
        continue;
      }
      for (var c2 = 0; c2 < n; c2++) {
        if (!dark(r, c2)) continue;
        body.push(modulePath(d.body, c2 + QUIET, r + QUIET,
          { t: dark(r - 1, c2), r: dark(r, c2 + 1), b: dark(r + 1, c2), l: dark(r, c2 - 1) }));
      }
    }

    var eyes = [[0, 0], [n - 7, 0], [0, n - 7]];     // [column, row] of each finder pattern
    var frames = [], balls = [];
    eyes.forEach(function (e, i) {
      frames.push(framePath(d.frame, e[0] + QUIET, e[1] + QUIET, i));
      balls.push(ballPath(d.ball, e[0] + QUIET + 2, e[1] + QUIET + 2, i));
    });
    return { design: d, size: size, body: body.join(''), frames: frames.join(''), balls: balls.join(''), logo: logo };
  }

  // ------------------------------------------------------------- output

  function escapeXml(s) {
    return String(s).replace(/[<>&"']/g, function (c) {
      return { '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' }[c];
    });
  }

  /** SVG markup. options: {level, inline, title, px (pixel size of a standalone file)} */
  function svg(text, design, options) {
    options = options || {};
    var L = layout(text, design, options.level);
    var d = L.design, s = L.size;
    var crisp = d.body === 'square' && d.frame === 'square' && d.ball === 'square';
    var out = (options.inline ? '' : '<?xml version="1.0" encoding="UTF-8"?>\n') +
      '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" viewBox="0 0 ' + s + ' ' + s + '"' +
      (options.inline ? ' role="img" aria-label="QR code"' : ' width="' + (options.px || s * 10) + '" height="' + (options.px || s * 10) + '"') +
      (crisp ? ' shape-rendering="crispEdges"' : '') + '>' +
      (options.title ? '<title>' + escapeXml(options.title) + '</title>' : '') +
      '<rect width="' + s + '" height="' + s + '" fill="' + d.bg + '"/>' +
      '<path fill="' + d.fg + '" d="' + L.body + '"/>' +
      '<path fill="' + d.eye + '" fill-rule="evenodd" d="' + L.frames + '"/>' +
      '<path fill="' + d.eye + '" d="' + L.balls + '"/>';
    if (L.logo) {
      var g = L.logo;
      out += '<image x="' + f(g.x + g.pad) + '" y="' + f(g.y + g.pad) + '" width="' + f(g.size - 2 * g.pad) +
        '" height="' + f(g.size - 2 * g.pad) + '" preserveAspectRatio="xMidYMid meet" href="' + d.logo + '"/>';
    }
    return out + '</svg>' + (options.inline ? '' : '\n');
  }

  var images = {};
  function loadImage(src) {
    if (!images[src]) {
      images[src] = new Promise(function (resolve, reject) {
        var img = new Image();
        img.onload = function () { resolve(img); };
        img.onerror = function () { reject(new Error('The logo image could not be loaded.')); };
        img.src = src;
      });
    }
    return images[src];
  }

  /** The design's logo as a loaded image (null without a logo). */
  function loadLogo(design) {
    var d = normalize(design);
    return d.logo ? loadImage(d.logo) : Promise.resolve(null);
  }

  /** Draw on a canvas context at (x, y), size x size pixels. */
  async function draw(ctx, x, y, size, text, design, options) {
    drawSync(ctx, x, y, size, text, design, options, await loadLogo(design));
  }

  /** Same as draw(), with the logo image already loaded (see loadLogo). */
  function drawSync(ctx, x, y, size, text, design, options, img) {
    options = options || {};
    var L = layout(text, design, options.level);
    var d = L.design;
    if (!L.logo) img = null;
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(size / L.size, size / L.size);
    if (!options.transparent) {
      ctx.fillStyle = d.bg;
      ctx.fillRect(0, 0, L.size, L.size);
    }
    ctx.fillStyle = d.fg;
    ctx.fill(new Path2D(L.body));
    ctx.fillStyle = d.eye;
    ctx.fill(new Path2D(L.frames), 'evenodd');
    ctx.fill(new Path2D(L.balls));
    if (img) {
      var g = L.logo, box = g.size - 2 * g.pad;
      var k = Math.min(box / img.naturalWidth, box / img.naturalHeight);
      var w = img.naturalWidth * k, h = img.naturalHeight * k;
      ctx.drawImage(img, g.x + g.pad + (box - w) / 2, g.y + g.pad + (box - h) / 2, w, h);
    }
    ctx.restore();
  }

  async function pngBlob(text, design, options) {
    options = options || {};
    var px = options.px || 1200;
    var canvas = document.createElement('canvas');
    canvas.width = canvas.height = px;
    await draw(canvas.getContext('2d'), 0, 0, px, text, design, options);
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (b) { if (b) resolve(b); else reject(new Error('PNG export failed.')); }, 'image/png');
    });
  }

  // ------------------------------------------------------------- checks

  function luminance(hex) {
    var v = [1, 3, 5].map(function (i) {
      var c = parseInt(hex.substr(i, 2), 16) / 255;
      return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  }

  /** A warning if the colours may not scan, else ''. */
  function scanWarning(design) {
    var d = normalize(design);
    var bg = luminance(d.bg);
    var worst = Math.min(luminance(d.fg), luminance(d.eye)) > bg ? 'inverted' : '';
    var ratio = function (a) { var l = luminance(a); return (Math.max(l, bg) + 0.05) / (Math.min(l, bg) + 0.05); };
    if (worst) return 'The code is lighter than its background. Many scanners can\'t read inverted codes: use a dark colour on a light background.';
    if (Math.min(ratio(d.fg), ratio(d.eye)) < 3) return 'The colours are too close. Use more contrast between the code and the background, or it may not scan.';
    if (d.logo && d.logo_size === 'l') return 'A large logo hides more of the code. Print it bigger (at least 3 cm) and test it, or choose a smaller logo.';
    return '';
  }

  /** Small preview of one shape option, for the designer's pickers. */
  function sample(kind, shape) {
    var p = '', vb = '0 0 7 7';
    if (kind === 'frame') p = '<path fill-rule="evenodd" d="' + framePath(shape, 0, 0, 0) + '"/>';
    else if (kind === 'ball') { vb = '-0.5 -0.5 4 4'; p = '<path d="' + ballPath(shape, 0, 0, 0) + '"/>'; }
    else {
      var grid = ['10110', '11010', '01111', '10100', '11011'];
      var on = function (r, c) { return r >= 0 && c >= 0 && r < 5 && c < 5 && grid[r][c] === '1'; };
      vb = '-0.5 -0.5 6 6';
      for (var r = 0; r < 5; r++) {
        for (var c = 0; c < 5; c++) {
          if (on(r, c)) p += modulePath(shape, c, r, { t: on(r - 1, c), r: on(r, c + 1), b: on(r + 1, c), l: on(r, c - 1) });
        }
      }
      p = '<path d="' + p + '"/>';
    }
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + vb + '" aria-hidden="true">' + p + '</svg>';
  }

  root.Softcard = root.Softcard || {};
  root.Softcard.qrStyle = {
    DEFAULT: DEFAULT, SHAPES: SHAPES, LOGO_SIZES: LOGO_SIZES,
    normalize: normalize, isDefault: isDefault, svg: svg, draw: draw, drawSync: drawSync, loadLogo: loadLogo, pngBlob: pngBlob,
    scanWarning: scanWarning, sample: sample
  };
})(typeof window !== 'undefined' ? window : globalThis);
