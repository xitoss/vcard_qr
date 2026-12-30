/*
 * Softcard - wish cards (plan X): draws a wish card into an element, for the page the link opens (/w/<code>)
 * and for the live preview in the creator. Also draws the link preview picture (1200 x 630) on a canvas.
 *
 *   SoftWish.render(root, data, {preview, open})   data: wishes.card() {scene, symbol, cover, title, palette, to,
 *                                                   greeting, message, sender, number, number_kind, photo}
 *   SoftWish.picture(data) -> Promise<data URL>     the link preview picture (JPEG)
 *   SoftWish.symbol(name)  -> SVG markup            the small picture of an occasion (colours from the palette)
 *
 * Scenes (plain, balloons, petals, lights) and covers (envelope, gift, heart, lantern) are drawn by code: SVG and
 * CSS animations, no pictures to download. Colours come from CSS variables, so a new palette needs no new code.
 * A new scene is one entry in SCENES; a new symbol one entry in SYMBOLS. Everything is still under reduce motion.
 * No inline styles (the page's CSP): positions are set with element.style, colours with classes (.f1 .f2 .f3).
 */
(function (root) {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  var reduce = root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // A small random generator with a seed, so a scene looks the same each time it's drawn.
  function rng(seed) {
    var s = seed >>> 0 || 1;
    return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  }
  function seedOf(text) {
    var h = 2166136261;
    for (var i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
    return h >>> 0;
  }
  function el(tag, cls, parent) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (parent) parent.appendChild(e);
    return e;
  }
  function svg(viewBox, inner, cls) {
    return '<svg class="' + (cls || '') + '" viewBox="' + viewBox + '" aria-hidden="true" focusable="false">' + inner + '</svg>';
  }
  function vars(e, map) { for (var k in map) e.style.setProperty('--' + k, map[k]); }

  // ------------------------------------------------------------------ symbols (64 x 64)
  var SYMBOLS = {
    balloon: '<path class="f1" d="M32 6c11 0 19 9 19 20 0 13-11 22-19 22S13 39 13 26C13 15 21 6 32 6Z"/><path class="f2" d="M29 48h6l-3 5Z"/><path class="s3" d="M32 53c-4 4 4 6 0 10" fill="none" stroke-width="2"/><path class="hi" d="M23 18c2-4 5-6 9-7" fill="none" stroke-width="3" stroke-linecap="round"/>',
    cap: '<path class="f1" d="M4 24 32 12l28 12-28 12Z"/><path class="f1" d="M16 30v12c0 4 8 8 16 8s16-4 16-8V30l-16 7Z"/><path class="s2" d="M54 26v16" fill="none" stroke-width="2.5"/><circle class="f2" cx="54" cy="44" r="3.5"/>',
    heart: '<path class="f1" d="M32 56S6 40 6 22C6 13 13 7 21 7c5 0 9 3 11 7 2-4 6-7 11-7 8 0 15 6 15 15 0 18-26 34-26 34Z"/><path class="hi" d="M15 20c0-4 3-7 7-7" fill="none" stroke-width="3" stroke-linecap="round"/>',
    rings: '<circle class="s1" cx="24" cy="36" r="15" fill="none" stroke-width="5"/><circle class="s2" cx="40" cy="36" r="15" fill="none" stroke-width="5"/><path class="f3" d="M20 17l4-7 4 7-4 4Z"/>',
    flower: '<g class="f1"><ellipse cx="32" cy="16" rx="8" ry="11"/><ellipse cx="32" cy="16" rx="8" ry="11" transform="rotate(72 32 30)"/><ellipse cx="32" cy="16" rx="8" ry="11" transform="rotate(144 32 30)"/><ellipse cx="32" cy="16" rx="8" ry="11" transform="rotate(216 32 30)"/><ellipse cx="32" cy="16" rx="8" ry="11" transform="rotate(288 32 30)"/></g><circle class="f2" cx="32" cy="30" r="7"/><path class="s3" d="M32 44v16" fill="none" stroke-width="3"/>',
    diya: '<path class="f2" d="M32 8c5 8 7 12 7 16a7 7 0 0 1-14 0c0-4 2-8 7-16Z"/><path class="f3" d="M32 16c2 4 3 6 3 8a3 3 0 0 1-6 0c0-2 1-4 3-8Z"/><path class="f1" d="M6 34h52c-2 12-13 20-26 20S8 46 6 34Z"/><path class="s3" d="M14 40h36" fill="none" stroke-width="2" stroke-dasharray="3 4"/>',
    lotus: '<path class="f1" d="M32 12c7 9 9 19 0 34-9-15-7-25 0-34Z"/><path class="f2" d="M32 46C22 42 12 34 10 22c10 2 18 10 22 24Z"/><path class="f2" d="M32 46c10-4 20-12 22-24-10 2-18 10-22 24Z"/><path class="s3" d="M8 50c8 4 40 4 48 0" fill="none" stroke-width="3"/>',
    lantern: '<path class="s3" d="M32 2v8" fill="none" stroke-width="2"/><rect class="f3" x="24" y="9" width="16" height="5" rx="2"/><ellipse class="f1" cx="32" cy="33" rx="20" ry="19"/><path class="s2" d="M32 14c-8 6-8 32 0 38M32 14c8 6 8 32 0 38" fill="none" stroke-width="2"/><rect class="f3" x="24" y="51" width="16" height="5" rx="2"/><path class="s2" d="M28 56v6M32 56v7M36 56v6" fill="none" stroke-width="2"/>',
    star: '<path class="f1" d="M32 6l7 16 17 2-13 11 4 17-15-9-15 9 4-17L8 24l17-2Z"/><circle class="f2" cx="52" cy="10" r="3"/><circle class="f3" cx="10" cy="50" r="2.5"/>'
  };
  function symbol(name, cls) { return svg('0 0 64 64', SYMBOLS[name] || SYMBOLS.star, 'w-sym ' + (cls || '')); }

  // ------------------------------------------------------------------ scenes: the moving layer behind the words
  function particle(fx, cls, markup, v) {
    var p = el('span', 'w-p ' + cls, fx);
    p.innerHTML = markup;
    vars(p, v);
    return p;
  }
  var BALLOON = '<path d="M20 2c10 0 17 8 17 18 0 12-10 20-17 20S3 32 3 20C3 10 10 2 20 2Z"/><path d="M17 40h6l-3 4Z"/><path class="w-string" d="M20 44c-4 6 4 10 0 16s4 10 0 16" fill="none"/>';
  var PETAL = '<path d="M10 0C16 6 18 14 10 26 2 14 4 6 10 0Z"/>';
  var HEART = '<path d="M12 22S1 15 1 7.5C1 3.6 4 1 7.4 1 9.6 1 11.2 2.3 12 4c.8-1.7 2.4-3 4.6-3C20 1 23 3.6 23 7.5 23 15 12 22 12 22Z"/>';
  var LANTERN = '<rect x="7" y="0" width="10" height="3" rx="1" class="w-lt-cap"/><ellipse cx="12" cy="15" rx="11" ry="12"/><rect x="7" y="26" width="10" height="3" rx="1" class="w-lt-cap"/>';

  var SCENES = {
    balloons: function (fx, r) {
      for (var i = 0; i < 16; i++) {
        var depth = i % 3;
        particle(fx, 'w-balloon d' + depth + ' f' + (1 + i % 3), svg('0 0 40 80', BALLOON),
          { x: (r() * 100).toFixed(1) + '%', s: (depth === 0 ? 34 : depth === 1 ? 50 : 70) + 'px',
            d: (14 + r() * 10 - depth * 2).toFixed(1) + 's', delay: (-r() * 20).toFixed(1) + 's', sway: (r() * 30 - 15).toFixed(0) + 'px' });
      }
      for (var j = 0; j < 34; j++) {
        particle(fx, 'w-confetti f' + (1 + j % 3), '', { x: (r() * 100).toFixed(1) + '%', s: (6 + r() * 6).toFixed(0) + 'px',
          d: (7 + r() * 7).toFixed(1) + 's', delay: (-r() * 14).toFixed(1) + 's', spin: (r() > 0.5 ? 1 : -1) * (360 + r() * 360) + 'deg' });
      }
    },
    petals: function (fx, r) {
      for (var i = 0; i < 26; i++) {
        var heart = i % 5 === 0;
        particle(fx, 'w-petal f' + (heart ? 1 : 2 + i % 2), heart ? svg('0 0 24 23', HEART) : svg('0 0 20 26', PETAL),
          { x: (r() * 100).toFixed(1) + '%', s: (heart ? 16 + r() * 12 : 12 + r() * 14).toFixed(0) + 'px',
            d: (10 + r() * 10).toFixed(1) + 's', delay: (-r() * 20).toFixed(1) + 's', sway: (r() * 80 - 40).toFixed(0) + 'px',
            spin: (r() * 540 - 270).toFixed(0) + 'deg' });
      }
      el('span', 'w-glow', fx);
    },
    lights: function (fx, r, data) {
      for (var i = 0; i < 40; i++) {
        particle(fx, 'w-star', '', { x: (r() * 100).toFixed(1) + '%', y: (r() * 70).toFixed(1) + '%', s: (1.5 + r() * 2.5).toFixed(1) + 'px',
          d: (2 + r() * 4).toFixed(1) + 's', delay: (-r() * 6).toFixed(1) + 's' });
      }
      if (data.symbol === 'lantern') el('span', 'w-moon', fx);
      if (data.symbol === 'diya') {
        var mandala = el('span', 'w-mandala', fx);
        var petals = '';
        for (var k = 0; k < 16; k++) petals += '<ellipse cx="100" cy="38" rx="9" ry="26" transform="rotate(' + (k * 22.5) + ' 100 100)"/>';
        mandala.innerHTML = svg('0 0 200 200', '<g class="s1" fill="none" stroke-width="1.5">' + petals + '<circle cx="100" cy="100" r="36"/><circle cx="100" cy="100" r="88"/></g><g class="f2">' +
          '<circle cx="100" cy="100" r="6"/></g>');
        var row = el('span', 'w-diyas', fx);
        for (var d = 0; d < 7; d++) {
          var diya = particle(row, 'w-diya', symbol('diya'), { delay: (-r() * 2).toFixed(2) + 's' });
          diya.style.order = d;
        }
        for (var s = 0; s < 18; s++) {
          particle(fx, 'w-spark f' + (1 + s % 3), '', { x: (r() * 100).toFixed(1) + '%', s: (3 + r() * 4).toFixed(0) + 'px',
            d: (5 + r() * 6).toFixed(1) + 's', delay: (-r() * 10).toFixed(1) + 's' });
        }
      } else {
        for (var l = 0; l < 12; l++) {
          var depth = l % 3;
          particle(fx, 'w-lantern d' + depth + ' f' + (l % 4 === 0 ? 2 : 1), svg('0 0 24 30', LANTERN),
            { x: (r() * 100).toFixed(1) + '%', s: (depth === 0 ? 20 : depth === 1 ? 30 : 44) + 'px',
              d: (18 + r() * 12 - depth * 3).toFixed(1) + 's', delay: (-r() * 28).toFixed(1) + 's', sway: (r() * 40 - 20).toFixed(0) + 'px' });
        }
        if (data.symbol === 'lotus') particle(fx, 'w-lotus', symbol('lotus'), {});
      }
    },
    plain: function (fx, r) {
      for (var i = 0; i < 6; i++) {
        particle(fx, 'w-blob f' + (1 + i % 3), '', { x: (r() * 90).toFixed(1) + '%', y: (r() * 90).toFixed(1) + '%',
          s: (120 + r() * 160).toFixed(0) + 'px', d: (16 + r() * 14).toFixed(1) + 's', delay: (-r() * 20).toFixed(1) + 's' });
      }
      for (var j = 0; j < 14; j++) {
        particle(fx, 'w-twinkle f' + (1 + j % 3), symbol('star'), { x: (r() * 100).toFixed(1) + '%', y: (r() * 100).toFixed(1) + '%',
          s: (10 + r() * 12).toFixed(0) + 'px', d: (3 + r() * 4).toFixed(1) + 's', delay: (-r() * 6).toFixed(1) + 's' });
      }
    }
  };

  // ------------------------------------------------------------------ covers: what the person sees before opening
  var COVERS = {
    envelope: function (data) {
      return svg('0 0 240 170',
        '<rect class="fp w-env-back" x="10" y="20" width="220" height="140" rx="10"/>' +
        '<path class="f2 w-env-inner" d="M10 30 120 100 230 30V160H10Z"/>' +
        '<path class="fp w-env-front" d="M10 160 120 88 230 160Z"/>' +
        '<g class="w-env-flap"><path class="f1" d="M10 30c0-6 4-10 10-10h200c6 0 10 4 10 10L120 104Z"/></g>' +
        '<g class="w-env-seal"><circle class="f3" cx="120" cy="100" r="20"/><g transform="translate(104 84) scale(.5)">' + (SYMBOLS[data.symbol] || SYMBOLS.star).replace(/class="(f|s)[123]"/g, 'class="$1p"') + '</g></g>', 'w-cover-art w-cover-envelope');
    },
    gift: function () {
      return svg('0 0 200 200',
        '<g class="w-gift-box"><rect class="f1" x="30" y="92" width="140" height="96" rx="8"/><rect class="f2" x="88" y="92" width="24" height="96"/></g>' +
        '<g class="w-gift-lid"><rect class="f1" x="20" y="70" width="160" height="28" rx="6"/><rect class="f2" x="88" y="70" width="24" height="28"/>' +
        '<path class="f2" d="M100 70c-10-26-42-30-42-12 0 10 20 12 42 12Zm0 0c10-26 42-30 42-12 0 10-20 12-42 12Z"/><circle class="f3" cx="100" cy="68" r="7"/></g>' +
        '<path class="hi" d="M44 106v30" fill="none" stroke-width="5" stroke-linecap="round"/>', 'w-cover-art w-cover-gift');
    },
    heart: function () {
      return svg('0 0 200 190', '<path class="f1 w-heart-shape" d="M100 180S8 124 8 64C8 34 30 12 60 12c18 0 32 10 40 24 8-14 22-24 40-24 30 0 52 22 52 52 0 60-92 116-92 116Z"/>' +
        '<path class="hi" d="M40 60c0-14 10-24 24-24" fill="none" stroke-width="8" stroke-linecap="round"/>' +
        '<path class="f2" d="M150 30l4 10 10 4-10 4-4 10-4-10-10-4 10-4Z"/>', 'w-cover-art w-cover-heart');
    },
    diya: function () {
      return svg('0 0 220 200', '<circle class="f1 w-lantern-glow" cx="110" cy="70" r="70" opacity=".35"/>' +
        '<path class="f2 w-flame" d="M110 10c18 28 26 44 26 58a26 26 0 0 1-52 0c0-14 8-30 26-58Z"/>' +
        '<path class="f3" d="M110 40c7 12 10 19 10 25a10 10 0 0 1-20 0c0-6 3-13 10-25Z"/>' +
        '<path class="f1" d="M14 110h192c-8 46-48 76-96 76S22 156 14 110Z"/><path class="s3" d="M40 132h140" fill="none" stroke-width="5" stroke-dasharray="10 12" stroke-linecap="round"/>' +
        '<path class="f2" d="M14 110h192v8H14Z"/>', 'w-cover-art w-cover-diya');
    },
    lantern: function () {
      return svg('0 0 200 240', '<circle class="f2 w-lantern-glow" cx="100" cy="130" r="92"/>' +
        '<path class="s3" d="M100 0v30" fill="none" stroke-width="4"/><rect class="f3" x="72" y="28" width="56" height="16" rx="5"/>' +
        '<ellipse class="f1" cx="100" cy="126" rx="70" ry="84"/><path class="s2" d="M100 44c-30 22-30 142 0 164M100 44c30 22 30 142 0 164M60 60c-14 30-14 104 0 132M140 60c14 30 14 104 0 132" fill="none" stroke-width="3"/>' +
        '<rect class="f3" x="72" y="206" width="56" height="16" rx="5"/><path class="s3" d="M86 222v16M100 222v18M114 222v16" fill="none" stroke-width="3"/>', 'w-cover-art w-cover-lantern');
    }
  };

  // ------------------------------------------------------------------ the words
  function lines(message) {
    var parts = String(message || '').split(/\n/);
    var out = [];
    if (parts.length === 1) {
      var sentences = parts[0].match(/[^.!?]+[.!?]+["')\u201d]*\s*|[^.!?]+$/g) || [];
      // short sentences stay together, so no line has only two words
      sentences.forEach(function (s) {
        s = s.trim();
        if (!s) return;
        if (out.length && (out[out.length - 1].length < 28 || s.length < 18)) out[out.length - 1] += ' ' + s;
        else out.push(s);
      });
      return out;
    }
    parts.forEach(function (p) { out.push(p.trim()); });
    return out;
  }

  function palette(rootEl, p) {
    vars(rootEl, { 'w-bg': p.bg, 'w-bg2': p.bg2, 'w-ink': p.ink, 'w-a1': p.a1, 'w-a2': p.a2, 'w-a3': p.a3, 'w-paper': p.paper });
    rootEl.classList.toggle('is-dark', !!p.dark);
  }

  function render(rootEl, data, opts) {
    opts = opts || {};
    var timers = rootEl._wishTimers || [];
    timers.forEach(clearTimeout);
    rootEl._wishTimers = [];
    rootEl.textContent = '';
    rootEl.className = 'wish wish-' + data.scene + ' sym-' + data.symbol + (opts.preview ? ' is-preview' : '');
    palette(rootEl, data.palette);

    var fx = el('div', 'w-fx', rootEl);
    fx.setAttribute('aria-hidden', 'true');
    (SCENES[data.scene] || SCENES.plain)(fx, rng(seedOf(data.scene + data.symbol)), data);

    // the cover
    var cover = el('button', 'w-cover', rootEl);
    cover.type = 'button';
    cover.setAttribute('aria-label', 'Open your wish' + (data.to ? ', ' + data.to : ''));
    var art = el('span', 'w-cover-wrap', cover);
    art.innerHTML = (COVERS[data.cover] || COVERS.envelope)(data);
    el('span', 'w-cover-title', cover).textContent = data.title || 'A wish';
    var forLine = el('span', 'w-cover-for', cover);
    forLine.textContent = data.to ? 'For ' + data.to : '';
    el('span', 'w-cover-tap', cover).textContent = 'Tap to open';

    // the card
    var cardEl = el('div', 'w-card', rootEl);
    cardEl.hidden = true;
    var lineEls = [];
    function line(e) { e.classList.add('w-line'); lineEls.push(e); return e; }
    if (data.number) {
      var num = line(el('p', 'w-number', cardEl));
      num.textContent = String(data.number);
    }
    var h = line(el('h1', 'w-greeting', cardEl));
    h.textContent = data.greeting || ('Dear ' + (data.to || ''));
    if (data.photo) {
      var fig = line(el('figure', 'w-photo', cardEl));
      var img = el('img', '', fig);
      img.src = data.photo;
      img.alt = data.to ? 'A photo for ' + data.to : 'A photo';
      img.decoding = 'async';
    }
    var msg = el('div', 'w-message', cardEl);
    lines(data.message).forEach(function (t) {
      var p = line(el('p', t ? '' : 'w-gap', msg));
      p.textContent = t;
    });
    var from = line(el('p', 'w-from', cardEl));
    el('span', '', from).textContent = 'From ';
    el('strong', '', from).textContent = data.sender || '';
    var again = line(el('button', 'w-again', cardEl));
    again.type = 'button';
    again.innerHTML = svg('0 0 24 24', '<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>', 'w-again-ic');
    el('span', '', again).textContent = 'Open again';

    function later(fn, ms) { rootEl._wishTimers.push(setTimeout(fn, ms)); }
    function showCard(instant) {
      cover.hidden = true;
      cardEl.hidden = false;
      rootEl.classList.add('is-open');
      if (instant || reduce) { lineEls.forEach(function (e) { e.classList.add('in'); }); return; }
      var t = 150;
      lineEls.forEach(function (e, i) {
        later(function () { e.classList.add('in'); }, t);
        t += e.classList.contains('w-greeting') || e.classList.contains('w-number') ? 700 : i === lineEls.length - 1 ? 300 : 900;
      });
      if (!opts.preview) later(function () { h.focus({ preventScroll: true }); }, 200);
    }
    function open() {
      if (rootEl.classList.contains('is-opening')) return;
      if (reduce) { showCard(true); return; }
      rootEl.classList.add('is-opening');
      later(function () { rootEl.classList.remove('is-opening'); showCard(false); }, 1100);
    }
    function close() {
      rootEl._wishTimers.forEach(clearTimeout);
      rootEl._wishTimers = [];
      lineEls.forEach(function (e) { e.classList.remove('in'); });
      rootEl.classList.remove('is-open');
      cardEl.hidden = true;
      cover.hidden = false;
      cover.focus({ preventScroll: true });
    }
    h.tabIndex = -1;
    cover.addEventListener('click', open);
    again.addEventListener('click', function () { close(); if (opts.preview) open(); });
    if (opts.open) showCard(true);
    return { open: open, close: close, showCard: showCard };
  }

  // ------------------------------------------------------------------ the link preview picture
  function canvasSymbol(ctx, name, p, x, y, size) {
    var markup = '<svg xmlns="' + NS + '" viewBox="0 0 64 64" width="' + size + '" height="' + size + '"><style>' +
      '.f1{fill:' + p.a1 + '}.f2{fill:' + p.a2 + '}.f3{fill:' + p.a3 + '}.s1{stroke:' + p.a1 + '}.s2{stroke:' + p.a2 + '}.s3{stroke:' + p.a3 + '}' +
      '.hi{stroke:rgba(255,255,255,.55)}.fp{fill:' + p.paper + '}</style>' + (SYMBOLS[name] || SYMBOLS.star) + '</svg>';
    return new Promise(function (resolve) {
      var img = new Image();
      img.onload = function () { ctx.drawImage(img, x, y, size, size); resolve(); };
      img.onerror = function () { resolve(); };
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(markup);
    });
  }
  function fitText(ctx, text, max, size, weight, family) {
    do { ctx.font = weight + ' ' + size + 'px ' + family; size -= 2; } while (ctx.measureText(text).width > max && size > 28);
  }
  function picture(data) {
    var W = 1200, H = 630, p = data.palette;
    var c = document.createElement('canvas');
    c.width = W; c.height = H;
    var ctx = c.getContext('2d'), r = rng(seedOf(data.scene + data.symbol));
    var g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, p.bg); g.addColorStop(1, p.bg2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    var cols = [p.a1, p.a2, p.a3], i;
    ctx.save();
    if (data.scene === 'balloons') {
      for (i = 0; i < 14; i++) {
        var bx = r() * W, by = r() * H, bs = 26 + r() * 40;
        ctx.globalAlpha = 0.75; ctx.fillStyle = cols[i % 3];
        ctx.beginPath(); ctx.ellipse(bx, by, bs * 0.8, bs, 0, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 0.4; ctx.strokeStyle = p.ink; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(bx, by + bs); ctx.quadraticCurveTo(bx - 10, by + bs + 30, bx, by + bs + 60); ctx.stroke();
      }
    } else if (data.scene === 'petals') {
      for (i = 0; i < 30; i++) {
        ctx.globalAlpha = 0.6; ctx.fillStyle = cols[1 + i % 2];
        ctx.save(); ctx.translate(r() * W, r() * H); ctx.rotate(r() * 6.3);
        ctx.beginPath(); ctx.ellipse(0, 0, 9 + r() * 8, 16 + r() * 10, 0, 0, Math.PI * 2); ctx.fill(); ctx.restore();
      }
    } else if (data.scene === 'lights') {
      for (i = 0; i < 70; i++) { ctx.globalAlpha = 0.4 + r() * 0.6; ctx.fillStyle = p.ink; ctx.beginPath(); ctx.arc(r() * W, r() * H * 0.8, 1 + r() * 2, 0, 7); ctx.fill(); }
      for (i = 0; i < 9; i++) {
        var lx = r() * W, ly = r() * H, ls = 30 + r() * 50, rg = ctx.createRadialGradient(lx, ly, 0, lx, ly, ls * 2);
        rg.addColorStop(0, p.a1); rg.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.globalAlpha = 0.5; ctx.fillStyle = rg; ctx.beginPath(); ctx.arc(lx, ly, ls * 2, 0, 7); ctx.fill();
      }
    } else {
      for (i = 0; i < 6; i++) { ctx.globalAlpha = 0.25; ctx.fillStyle = cols[i % 3]; ctx.beginPath(); ctx.arc(r() * W, r() * H, 90 + r() * 140, 0, 7); ctx.fill(); }
    }
    ctx.restore();
    // a soft panel for the words, so they're readable over any scene
    ctx.globalAlpha = p.dark ? 0.35 : 0.7;
    ctx.fillStyle = p.dark ? '#000' : p.paper;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(70, 95, W - 140, H - 190, 36); else ctx.rect(70, 95, W - 140, H - 190);
    ctx.fill();
    ctx.globalAlpha = 1;
    var fonts = document.fonts && document.fonts.load ? Promise.all([document.fonts.load('600 80px "Wish Serif"'), document.fonts.load('600 30px system-ui')]).catch(function () {}) : Promise.resolve();
    return fonts.then(function () { return canvasSymbol(ctx, data.symbol, p, 130, 195, 240); }).then(function () {
      var serif = '"Wish Serif", Georgia, "Times New Roman", serif', sans = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
      ctx.fillStyle = p.ink; ctx.textBaseline = 'alphabetic';
      ctx.font = '600 34px ' + sans;
      ctx.globalAlpha = 0.85;
      ctx.fillText(String(data.title || 'A wish').toUpperCase(), 430, data.to ? 262 : 330);
      ctx.globalAlpha = 1;
      if (data.to) {
        ctx.font = 'italic 500 52px ' + serif;
        ctx.fillText('for', 430, 340);
        fitText(ctx, data.to, W - 430 - 120, 104, '600', serif);
        ctx.fillText(data.to, 430, 440);
      }
      return c.toDataURL('image/jpeg', 0.88);
    });
  }

  function auto() {
    var node = document.getElementById('wish-data'), target = document.getElementById('wish');
    if (!node || !target) return;
    var data;
    try { data = JSON.parse(node.textContent); } catch (e) { return; }
    render(target, data, {});
  }

  root.SoftWish = { render: render, picture: picture, symbol: symbol, lines: lines };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})(window);
