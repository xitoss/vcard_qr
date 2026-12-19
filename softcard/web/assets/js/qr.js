/*
 * Softcard - QR code rendering (SVG and PNG).
 *
 * Encoding is done by qrcode-generator (MIT, assets/vendor/qrcode-generator).
 * Error correction level Q (~25% recovery) suits printed business cards: it
 * tolerates wear and small marks, and a short URL keeps the symbol small.
 * A profile code contains only the public URL. The optional contact code on the
 * Share page (qr-design-page.js) contains a short vCard.
 */
(function (root) {
  'use strict';

  var QUIET_ZONE = 4; // modules; required by the QR specification

  function create(text, level) {
    var lib = root.qrcode;
    if (typeof lib !== 'function') throw new Error('The QR code library failed to load.');
    lib.stringToBytes = lib.stringToBytesFuncs['UTF-8'];
    var qr = lib(0, level || 'Q');
    qr.addData(text, 'Byte');
    qr.make();
    return qr;
  }

  function escapeXml(s) {
    return String(s).replace(/[<>&"']/g, function (c) {
      return { '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' }[c];
    });
  }

  /** Build the module path: one rectangle per horizontal run of dark modules. */
  function pathData(qr) {
    var n = qr.getModuleCount();
    var d = [];
    for (var y = 0; y < n; y++) {
      var x = 0;
      while (x < n) {
        if (qr.isDark(y, x)) {
          var start = x;
          while (x < n && qr.isDark(y, x)) x++;
          d.push('M' + (start + QUIET_ZONE) + ' ' + (y + QUIET_ZONE) + 'h' + (x - start) + 'v1h-' + (x - start) + 'z');
        } else {
          x++;
        }
      }
    }
    return d.join('');
  }

  /**
   * SVG for the QR code. By default a standalone document (for download and
   * print); with options.inline, markup for embedding in a page (no XML
   * prolog, no fixed size).
   */
  function toSvg(qr, options) {
    options = options || {};
    var size = qr.getModuleCount() + QUIET_ZONE * 2;
    var px = options.pixelsPerModule || 10;
    return (options.inline ? '' : '<?xml version="1.0" encoding="UTF-8"?>\n') +
      '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" viewBox="0 0 ' + size + ' ' + size + '"' +
      (options.inline ? ' role="img" aria-label="QR code"' : ' width="' + size * px + '" height="' + size * px + '"') +
      ' shape-rendering="crispEdges">' +
      (options.title ? '<title>' + escapeXml(options.title) + '</title>' : '') +
      '<rect width="' + size + '" height="' + size + '" fill="#ffffff"/>' +
      '<path fill="#000000" d="' + pathData(qr) + '"/>' +
      '</svg>\n';
  }

  /** PNG with an integer number of pixels per module (keeps edges sharp). */
  function toPngBlob(qr, minPixels) {
    var size = qr.getModuleCount() + QUIET_ZONE * 2;
    var scale = Math.max(1, Math.ceil((minPixels || 1200) / size));
    var canvas = document.createElement('canvas');
    canvas.width = canvas.height = size * scale;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#000000';
    var n = qr.getModuleCount();
    for (var y = 0; y < n; y++) {
      for (var x = 0; x < n; x++) {
        if (qr.isDark(y, x)) ctx.fillRect((x + QUIET_ZONE) * scale, (y + QUIET_ZONE) * scale, scale, scale);
      }
    }
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (blob) resolve(blob);
        else reject(new Error('PNG export failed.'));
      }, 'image/png');
    });
  }

  root.Softcard = root.Softcard || {};
  root.Softcard.qr = { create: create, toSvg: toSvg, toPngBlob: toPngBlob, QUIET_ZONE: QUIET_ZONE };
})(typeof window !== 'undefined' ? window : globalThis);
