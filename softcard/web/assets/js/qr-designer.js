/*
 * Softcard - QR code designer panel (templates/_qr_designer.html).
 *
 *   var designer = Softcard.qrDesigner(initialDesign, function (design) { ... });
 *   designer.get(); designer.set(design);
 *
 * The logo is processed in the browser: scaled to at most 256 px and stored
 * as a PNG data URL inside the design.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var S = QC.qrStyle;
  var $ = function (id) { return document.getElementById(id); };

  var NAMES = {
    body: { square: 'Square', dots: 'Dots', rounded: 'Rounded', fluid: 'Fluid', diamond: 'Diamond', classy: 'Classy' },
    frame: { square: 'Square', rounded: 'Rounded', circle: 'Circle', leaf: 'Leaf', soft: 'Soft' },
    ball: { square: 'Square', rounded: 'Rounded', circle: 'Circle', leaf: 'Leaf', diamond: 'Diamond' }
  };
  var LOGO_MAX_FILE = 2 * 1024 * 1024, LOGO_PX = 256, LOGO_MAX_BYTES = 150000;

  function readAsDataUrl(file) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () { resolve(r.result); };
      r.onerror = function () { reject(new Error('The file could not be read.')); };
      r.readAsDataURL(file);
    });
  }

  function loadImg(src) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error('This file is not an image we can use.')); };
      img.src = src;
    });
  }

  /** Any image file -> PNG data URL, at most LOGO_PX on its longest side. */
  async function processLogo(file) {
    if (!/^image\/(png|jpeg|webp|svg\+xml)$/.test(file.type) && !/\.(png|jpe?g|webp|svg)$/i.test(file.name)) {
      throw new Error('Choose a PNG, JPG, WebP or SVG image.');
    }
    if (file.size > LOGO_MAX_FILE) throw new Error('The logo is larger than 2 MB.');
    var img = await loadImg(await readAsDataUrl(file));
    var w = img.naturalWidth || LOGO_PX, h = img.naturalHeight || LOGO_PX;
    for (var px = LOGO_PX; px >= 96; px -= 32) {
      var k = Math.min(1, px / Math.max(w, h));
      var canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(w * k));
      canvas.height = Math.max(1, Math.round(h * k));
      canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
      var url = canvas.toDataURL('image/png');
      if (url.length * 0.75 <= LOGO_MAX_BYTES) return url;
    }
    throw new Error('This logo is too detailed. Try a simpler or smaller image.');
  }

  QC.qrDesigner = function (initial, onChange) {
    var root = $('qr-designer');
    var design = S.normalize(initial);
    var colours = root.querySelectorAll('[data-qrd]');

    // Shape pickers, previewed with the real renderer.
    root.querySelectorAll('[data-qrd-shapes]').forEach(function (box) {
      var kind = box.getAttribute('data-qrd-shapes');
      S.SHAPES[kind].forEach(function (shape) {
        var label = document.createElement('label');
        label.className = 'qrd-shape';
        label.title = NAMES[kind][shape];
        label.innerHTML = '<input type="radio" name="qrd-' + kind + '" value="' + shape + '">' +
          '<span class="qrd-shape-tile">' + S.sample(kind, shape) + '</span><span class="qrd-shape-name">' +
          NAMES[kind][shape] + '</span>';
        box.appendChild(label);
      });
    });

    function paint() {
      colours.forEach(function (el) { el.value = design[el.getAttribute('data-qrd')]; });
      ['body', 'frame', 'ball'].forEach(function (kind) {
        root.querySelectorAll('[name="qrd-' + kind + '"]').forEach(function (r) { r.checked = r.value === design[kind]; });
      });
      root.querySelectorAll('[name="qrd-logo-size"]').forEach(function (r) { r.checked = r.value === design.logo_size; });
      var preview = $('qrd-logo-preview');
      preview.classList.toggle('has-logo', !!design.logo);
      preview.style.backgroundImage = design.logo ? 'url("' + design.logo + '")' : '';
      $('qrd-logo-remove').hidden = !design.logo;
      $('qrd-logo-sizes').hidden = !design.logo;
      var warning = S.scanWarning(design);
      $('qrd-warning').textContent = warning;
      $('qrd-warning').hidden = !warning;
    }

    function changed() {
      paint();
      onChange(S.normalize(design));
    }

    colours.forEach(function (el) {
      el.addEventListener('input', function () { design[el.getAttribute('data-qrd')] = el.value; changed(); });
    });
    root.addEventListener('change', function (e) {
      var m = /^qrd-(body|frame|ball|logo-size)$/.exec(e.target.name || '');
      if (!m) return;
      design[m[1] === 'logo-size' ? 'logo_size' : m[1]] = e.target.value;
      changed();
    });

    $('qrd-logo-input').addEventListener('change', async function () {
      var file = this.files && this.files[0];
      this.value = '';
      var err = $('qrd-logo-error');
      err.hidden = true;
      if (!file) return;
      try {
        design.logo = await processLogo(file);
        changed();
      } catch (e) {
        err.textContent = e.message;
        err.hidden = false;
      }
    });
    $('qrd-logo-remove').addEventListener('click', function () { design.logo = ''; changed(); });
    $('qrd-reset').addEventListener('click', function () { design = S.normalize({}); changed(); });

    paint();
    return {
      get: function () { return S.normalize(design); },
      set: function (d) { design = S.normalize(d); paint(); }
    };
  };
})();
