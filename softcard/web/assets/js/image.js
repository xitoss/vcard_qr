/*
 * Softcard - profile photo validation and in-browser processing.
 *
 * The photo never leaves the browser until the user publishes. It is
 * center-cropped to a square, resized to at most 500 x 500 px, flattened on
 * white and encoded as JPEG (the most widely supported vCard photo format).
 * Quality, then size, is reduced until the JPEG is under about 90 KB.
 */
(function (root) {
  'use strict';

  var MAX_FILE_BYTES = 5 * 1024 * 1024;
  var TARGET_BYTES = 90000;          // JPEG bytes; plenty for a sharp contact photo
  var MIN_SOURCE_PX = 64;
  var SIZES = [500, 440, 380, 320, 260];
  var QUALITIES = [0.92, 0.88, 0.84, 0.8, 0.75, 0.7, 0.65, 0.6];
  var MIME_OK = { 'image/jpeg': 1, 'image/jpg': 1, 'image/pjpeg': 1, 'image/png': 1, 'image/webp': 1 };
  var EXT_OK = /\.(jpe?g|png|webp)$/i;

  function PhotoError(message) {
    this.name = 'PhotoError';
    this.message = message;
  }
  PhotoError.prototype = Object.create(Error.prototype);
  PhotoError.prototype.constructor = PhotoError;

  function formatBytes(n) {
    return n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
  }

  /** Identify the real format from the first bytes (do not trust the extension). */
  function sniffFormat(bytes) {
    var b = bytes;
    if (b.length >= 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return 'jpeg';
    if (b.length >= 8 && b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47 &&
        b[4] === 0x0d && b[5] === 0x0a && b[6] === 0x1a && b[7] === 0x0a) return 'png';
    if (b.length >= 12 && b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 &&
        b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50) return 'webp';
    return null;
  }

  async function validateFile(file) {
    if (!file) throw new PhotoError('No file was selected.');
    var type = (file.type || '').toLowerCase();
    if (!MIME_OK[type] && !EXT_OK.test(file.name || '')) {
      throw new PhotoError('Unsupported image format. Please choose a JPG, PNG or WebP image.');
    }
    if (file.size === 0) throw new PhotoError('The selected file is empty.');
    if (file.size > MAX_FILE_BYTES) {
      throw new PhotoError('The image is ' + formatBytes(file.size) + '. The maximum size is 5 MB.');
    }
    var head = new Uint8Array(await file.slice(0, 12).arrayBuffer());
    var format = sniffFormat(head);
    if (!format) {
      throw new PhotoError('This file is not a valid JPG, PNG or WebP image (its content does not match).');
    }
    return format;
  }

  function decode(file) {
    var viaElement = function () {
      return new Promise(function (resolve, reject) {
        var url = URL.createObjectURL(file);
        var img = new Image();
        img.onload = function () { URL.revokeObjectURL(url); resolve(img); };
        img.onerror = function () {
          URL.revokeObjectURL(url);
          reject(new PhotoError('The image could not be read. It may be damaged or in an unsupported variant.'));
        };
        img.src = url;
      });
    };
    if (typeof root.createImageBitmap === 'function') {
      return root.createImageBitmap(file, { imageOrientation: 'from-image' }).catch(viaElement);
    }
    return viaElement();
  }

  function makeCanvas(size) {
    var c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    return c;
  }

  function context(canvas) {
    var ctx = canvas.getContext('2d');
    if (!ctx) throw new PhotoError('Your browser could not process the image (canvas unavailable).');
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    return ctx;
  }

  /** Center-crop to a square and resize to `target` px with stepwise downscaling. */
  function renderSquare(source, target) {
    var w = source.naturalWidth || source.width;
    var h = source.naturalHeight || source.height;
    var side = Math.min(w, h);
    var sx = (w - side) / 2;
    var sy = (h - side) / 2;
    // First pass: limit the working canvas (mobile browsers cap canvas area).
    var size = Math.min(side, target * 4, 2000);
    var canvas = makeCanvas(size);
    var ctx = context(canvas);
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, size, size);
    ctx.drawImage(source, sx, sy, side, side, 0, 0, size, size);
    while (size / 2 >= target) {
      var half = Math.round(size / 2);
      var next = makeCanvas(half);
      context(next).drawImage(canvas, 0, 0, size, size, 0, 0, half, half);
      canvas = next;
      size = half;
    }
    if (size !== target) {
      var last = makeCanvas(target);
      context(last).drawImage(canvas, 0, 0, size, size, 0, 0, target, target);
      canvas = last;
    }
    return canvas;
  }

  function toJpeg(canvas, quality) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (blob) resolve(blob);
        else reject(new PhotoError('The image could not be compressed.'));
      }, 'image/jpeg', quality);
    });
  }

  function blobToBase64(blob) {
    return new Promise(function (resolve, reject) {
      var reader = new FileReader();
      reader.onload = function () { resolve(String(reader.result).split(',')[1]); };
      reader.onerror = function () { reject(new PhotoError('The image could not be encoded.')); };
      reader.readAsDataURL(blob);
    });
  }

  /**
   * Validate and process a user-selected photo.
   * @returns {Promise<{base64, dataUrl, bytes, size, quality}>}
   */
  async function processPhoto(file) {
    await validateFile(file);
    var source;
    try {
      source = await decode(file);
    } catch (e) {
      throw e instanceof PhotoError ? e
        : new PhotoError('The image could not be read. It may be damaged or in an unsupported variant.');
    }
    try {
      var w = source.naturalWidth || source.width;
      var h = source.naturalHeight || source.height;
      if (!w || !h) throw new PhotoError('The image has no visible content.');
      if (Math.min(w, h) < MIN_SOURCE_PX) {
        throw new PhotoError('The image is too small (' + w + ' x ' + h + ' px). Use at least ' + MIN_SOURCE_PX + ' x ' + MIN_SOURCE_PX + ' px.');
      }
      // Largest size first (never upscale), then progressively smaller ones.
      var first = Math.min(SIZES[0], Math.floor(Math.min(w, h)));
      var sizes = [first].concat(SIZES.filter(function (s) { return s < first; }));
      for (var i = 0; i < sizes.length; i++) {
        var canvas = renderSquare(source, sizes[i]);
        for (var q = 0; q < QUALITIES.length; q++) {
          var blob = await toJpeg(canvas, QUALITIES[q]);
          if (blob.size <= TARGET_BYTES) {
            var base64 = await blobToBase64(blob);
            return {
              base64: base64,
              dataUrl: 'data:image/jpeg;base64,' + base64,
              bytes: blob.size,
              size: sizes[i],
              quality: QUALITIES[q]
            };
          }
        }
      }
      throw new PhotoError('The image could not be compressed enough. Try a simpler photo.');
    } catch (e) {
      throw e instanceof PhotoError ? e : new PhotoError('The image could not be processed in this browser.');
    } finally {
      if (source && typeof source.close === 'function') source.close();
    }
  }

  /**
   * Validate and process a logo: keeps its shape and transparency, scaled to
   * at most `maxPx` (default 400) on its longest side, as PNG.
   * @returns {Promise<{dataUrl, width, height}>}
   */
  async function processLogo(file, maxPx) {
    maxPx = maxPx || 400;
    await validateFile(file);
    var source;
    try {
      source = await decode(file);
    } catch (e) {
      throw e instanceof PhotoError ? e : new PhotoError('The image could not be read. It may be damaged or in an unsupported variant.');
    }
    try {
      var w = source.naturalWidth || source.width;
      var h = source.naturalHeight || source.height;
      if (!w || !h) throw new PhotoError('The image has no visible content.');
      if (Math.max(w, h) < 32) throw new PhotoError('The logo is too small (' + w + ' x ' + h + ' px). Use at least 32 px.');
      for (var px = maxPx; px >= 160; px -= 60) {
        var k = Math.min(1, px / Math.max(w, h));
        var canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(w * k));
        canvas.height = Math.max(1, Math.round(h * k));
        context(canvas).drawImage(source, 0, 0, canvas.width, canvas.height);
        var dataUrl = canvas.toDataURL('image/png');
        if (dataUrl.length * 0.75 <= 180000) return { dataUrl: dataUrl, width: canvas.width, height: canvas.height };
      }
      throw new PhotoError('This logo is too detailed. Try a simpler image or a PNG with fewer colours.');
    } catch (e) {
      throw e instanceof PhotoError ? e : new PhotoError('The image could not be processed in this browser.');
    } finally {
      if (source && typeof source.close === 'function') source.close();
    }
  }

  root.Softcard = root.Softcard || {};
  root.Softcard.image = {
    processLogo: processLogo,
    MAX_FILE_BYTES: MAX_FILE_BYTES,
    TARGET_BYTES: TARGET_BYTES,
    PhotoError: PhotoError,
    sniffFormat: sniffFormat,
    validateFile: validateFile,
    processPhoto: processPhoto,
    formatBytes: formatBytes
  };
})(typeof window !== 'undefined' ? window : globalThis);
