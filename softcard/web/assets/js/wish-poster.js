/* Softcard wish card posters (plan X.11): a still picture where only 2 or 3 parts move.
   A design is data (softcard/wish_designs.py): "bg" layers drawn once, "fx" layers drawn every frame and a "text"
   layout; a theme changes only colours ("@key" in a layer is the theme's colour). Everything is drawn on a
   1080 x 1350 canvas, so the page, the creator's preview, the picture to share (PNG) and the link preview (JPEG)
   all come from the same code and always match.

   SoftPoster.create(canvas, {design, theme, values, still, fill}) -> a poster that animates itself; fill: the canvas
   fills the screen (the page a link opens) and the design reaches its edges, with the card in the middle
   poster.set({design, theme, values}) -> Promise, poster.png() -> Promise<Blob>, poster.preview() -> Promise<data URL>
   values: {greeting, to, message, sender, number, sub}. Everything typed is drawn as plain text. */
(function () {
  "use strict";
  var W = 1080, H = 1350, TAU = Math.PI * 2;
  // The frame: everything is drawn in the card's own units (the 1080 x 1350 card, where the words and the main art
  // are), but on the page the frame fills the screen, so it reaches past the card on every side: X0..X1, Y0..Y1.
  // The background, frame lines, bunting, stars, hills and the falling parts stretch to the frame's edges.
  var X0 = 0, X1 = W, Y0 = 0, Y1 = H;
  function frame(f) { X0 = -f.ox; X1 = f.fw - f.ox; Y0 = -f.oy; Y1 = f.fh - f.oy; }
  var CARD = {fw: W, fh: H, ox: 0, oy: 0};
  // pin: "x" or "xy" keeps a picture as far from the frame's edge as it is from the card's edge (corner flowers,
  // the golden frame's stars), so it follows the screen's edges; the middle of the card stays where it is.
  function pinX(x, pin) { return !pin || x === 540 ? x : x < 540 ? X0 + x : X1 - (W - x); }
  function pinY(y, pin) { return pin !== "xy" || y === 675 ? y : y < 675 ? Y0 + y : Y1 - (H - y); }
  var sd = 7;
  function R() { sd = (sd * 16807) % 2147483647; return sd / 2147483647; }
  function seed(n) { sd = n; }

  var FONTS = {
    vibes: ["400", "'Great Vibes','Galada',cursive"],
    pacifico: ["400", "Pacifico,'Galada',cursive"],
    marcellus: ["400", "Marcellus,'Noto Serif Bengali',serif"],
    parisienne: ["400", "Parisienne,'Galada',cursive"],
    cormorant: ["500", "'Cormorant Garamond','Noto Serif Bengali',serif"],
    nunito: ["600", "Nunito,'Noto Serif Bengali',sans-serif"]
  };
  function font(key, px, italic) {
    var f = FONTS[key] || FONTS.cormorant;
    return (italic && key === "cormorant" ? "italic " : "") + f[0] + " " + Math.round(px) + "px " + f[1];
  }

  // ------------------------------------------------------------------ small helpers
  function res(v, th) {
    if (Array.isArray(v)) return v.map(function (x) { return res(x, th); });
    return typeof v === "string" && v.charAt(0) === "@" ? (th[v.slice(1)] || "#ffffff") : v;
  }
  function vgrad(c, stops, y0, y1) {
    var g = c.createLinearGradient(0, y0 || 0, 0, y1 || H);
    stops.forEach(function (s, i) { g.addColorStop(i / Math.max(1, stops.length - 1), s); });
    return g;
  }
  function glow(c, x, y, r, col, a) {
    var g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, col); g.addColorStop(1, col.slice(0, 7) + "00");
    c.globalAlpha = a; c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.globalAlpha = 1;
  }
  var ART = {};
  function spr(c, img, x, y, w, rot, a, ax, ay) {
    if (!img || !img.width) return;
    var h = w * img.height / img.width;
    c.save(); c.globalAlpha = a == null ? 1 : a; c.translate(x, y); c.rotate(rot || 0);
    c.drawImage(img, -w * (ax == null ? .5 : ax), -h * (ay == null ? .5 : ay), w, h); c.restore();
  }
  function wave(c, x, y, len, t, col) {
    c.strokeStyle = col; c.lineWidth = 3.2; c.beginPath(); c.moveTo(x, y);
    for (var i = 1; i <= 24; i++) { var k = i / 24; c.lineTo(x + Math.sin(k * 6.5 - t * 1.3) * 15 * k, y + len * k); }
    c.stroke();
  }
  function star4(c, x, y, r) {
    c.beginPath();
    for (var i = 0; i < 8; i++) { var a = i * Math.PI / 4, k = i % 2 ? r * .28 : r; c.lineTo(x + Math.cos(a) * k, y + Math.sin(a) * k); }
    c.closePath(); c.fill();
  }

  // ------------------------------------------------------------------ the background, drawn once
  var BG = {
    grad: function (c, L, th) { c.fillStyle = vgrad(c, th.bg); c.fillRect(X0, Y0, X1 - X0, Y1 - Y0); },
    glow: function (c, L, th) { glow(c, L.x, L.y, L.r, res(L.c, th), L.a); },
    dots: function (c, L, th) {
      for (var i = 0; i < L.n; i++) { c.globalAlpha = R() * L.a; c.fillStyle = res(L.c, th); c.beginPath(); c.arc(X0 + R() * (X1 - X0), Y0 + R() * (L.y1 - Y0), R() * 1.5 + .3, 0, TAU); c.fill(); }
      c.globalAlpha = 1;
    },
    city: function (c, L) {
      [["#ffffff16", L.base, 70], ["#00000030", L.base + 30, 100], ["#00000058", L.base + 68, 120]].forEach(function (row, d) {
        var x = X0 - 10;
        while (x < X1) {
          var w = 34 + R() * 62, h = row[2] * (.35 + R()), y = row[1] - h * .5;
          c.fillStyle = row[0]; c.fillRect(x, y, w + 1, Y1 - y);
          if (R() > .72) c.fillRect(x + w / 2 - 2, y - 34, 4, 34);
          if (d) for (var yy = y + 10; yy < y + 170; yy += 13) for (var xx = x + 7; xx < x + w - 8; xx += 12) if (R() > .64) {
            c.globalAlpha = .25 + R() * .5; c.fillStyle = R() > .25 ? "#ffcf86" : "#ffb0a0"; c.fillRect(xx, yy, 4, 6); c.globalAlpha = 1;
          }
          x += w + R() * 5;
        }
      });
    },
    fade: function (c, L, th) {
      var g = c.createLinearGradient(0, L.y0, 0, L.y1); g.addColorStop(0, th.deep + "00"); g.addColorStop(1, th.deep);
      c.fillStyle = g; c.fillRect(X0, L.y0, X1 - X0, L.y1 - L.y0); c.fillStyle = th.deep; c.fillRect(X0, L.y1, X1 - X0, Y1 - L.y1);
    },
    bokeh: function (c, L, th) {
      var cols = res(L.c, th), y0 = L.y0 > 0 ? L.y0 : Y0, n = Math.round(L.n * (X1 - X0) / W);
      for (var i = 0; i < n; i++) {
        var x = X0 + R() * (X1 - X0), e = Math.min(1, Math.abs(x - 540) / 540);
        c.globalAlpha = (.05 + R() * .13) * (.35 + e) * (L.k || 1); c.fillStyle = cols[i % cols.length];
        c.beginPath(); c.arc(x, y0 + R() * (Y1 - y0), 8 + R() * 34, 0, TAU); c.fill();
      }
      c.globalAlpha = 1;
    },
    frame: function (c, L, th) {
      var W = X1 - X0, H = Y1 - Y0; c.save(); c.translate(X0, Y0);
      c.strokeStyle = res(L.c, th); c.globalAlpha = .8; c.lineWidth = 2; c.strokeRect(38, 38, W - 76, H - 76);
      c.globalAlpha = .45; c.lineWidth = 1; c.strokeRect(49, 49, W - 98, H - 98); c.globalAlpha = 1; c.restore();
    },
    rays: function (c, L) {
      c.save(); c.translate(L.x, L.y); c.fillStyle = L.c;
      for (var i = 0; i < L.n; i += 2) { c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, 4000, i / L.n * TAU, (i + 1) / L.n * TAU); c.fill(); }
      c.restore();
    },
    bunting: function (c, L, th) {
      var cols = res(L.c, th), y0 = Y0 + L.y, dp = L.dip, fw = X1 - X0, n = Math.max(L.n, Math.round(L.n * fw / W));
      c.strokeStyle = res(L.line, th); c.lineWidth = 3; c.beginPath(); c.moveTo(X0, y0 + 14); c.quadraticCurveTo(540, y0 + dp * 2, X1, y0 + 14); c.stroke();
      for (var i = 0; i < n; i++) {
        var k = (i + .5) / n, x = X0 + k * fw, y = y0 + 14 + (dp * 2 - 14) * 2 * k * (1 - k);
        c.fillStyle = cols[i % cols.length]; c.beginPath(); c.moveTo(x - 36, y - 3); c.lineTo(x + 36, y - 3); c.lineTo(x, y + 66); c.fill();
        c.fillStyle = "#0000001a"; c.beginPath(); c.moveTo(x, y - 3); c.lineTo(x + 36, y - 3); c.lineTo(x, y + 66); c.fill();
      }
    },
    shadow: function (c, L) { c.fillStyle = L.c; c.beginPath(); c.ellipse(L.x, L.y, L.rx, L.ry, 0, 0, TAU); c.fill(); },
    clouds: function (c, L, th) {
      var col = res(L.c, th);
      for (var i = 0; i < Math.ceil((X1 - X0) / 135) + 1; i++) {
        var x = X0 + i * 135 + R() * 60 - 40, y = L.y + R() * 90, r = 120 + R() * 110;
        c.save(); c.translate(x, y); c.scale(1.9, .55); glow(c, 0, 0, r, col, L.a); c.restore();
      }
    },
    hills: function (c, L, th) {
      var col = res(L.c, th);
      [[1170, .55, 70], [1240, 1, 55]].forEach(function (h) {
        c.globalAlpha = h[1]; c.fillStyle = col; c.beginPath(); c.moveTo(X0, Y1);
        for (var x = X0 - 20; x <= X1 + 20; x += 20) c.lineTo(x, h[0] + Math.sin(x / 190 + h[2]) * h[2] * .6 + Math.sin(x / 71 + h[2]) * 9);
        c.lineTo(X1 + 20, Y1); c.fill();
      });
      c.globalAlpha = 1;
    },
    // Still water across the bottom, from y down, with a few soft lines of light on it.
    water: function (c, L, th) {
      var top = res(L.c, th), y = L.y, g = c.createLinearGradient(0, y, 0, Y1);
      g.addColorStop(0, top); g.addColorStop(1, res(L.c2 || L.c, th));
      c.fillStyle = g; c.fillRect(X0, y, X1 - X0, Y1 - y);
      c.strokeStyle = res(L.line || "#ffffff", th); c.lineCap = "round";
      for (var i = 0; i < 26; i++) {
        var ly = y + 14 + Math.pow(R(), 1.4) * (Y1 - y - 20), lx = X0 + R() * (X1 - X0), lw = 30 + R() * 140;
        c.globalAlpha = (L.a || .25) * (1 - (ly - y) / (Y1 - y + 1) * .6); c.lineWidth = 2 + R() * 2;
        c.beginPath(); c.moveTo(lx - lw / 2, ly); c.lineTo(lx + lw / 2, ly); c.stroke();
      }
      c.globalAlpha = 1;
    },
    // Watercolour: soft, uneven washes of colour ([x, y, r, colour, alpha] each).
    wash: function (c, L, th) {
      L.at.forEach(function (b) {
        var col = res(b[3], th);
        for (var i = 0; i < 7; i++) {
          c.save(); c.translate(pinX(b[0], L.pin) + (R() - .5) * b[2] * .5, pinY(b[1], L.pin) + (R() - .5) * b[2] * .4); c.rotate(R() * 3);
          c.scale(1 + R() * .6, .7 + R() * .4); glow(c, 0, 0, b[2] * (.55 + R() * .5), col, b[4] * (.35 + R() * .4)); c.restore();
        }
      });
    },
    // A rangoli: rings of coloured petals and dots around a flower, at [x, y] with radius r.
    // Alpona: white line art of petals, rings and dots drawn on the floor (Bengali New Year).
    alpona: function (c, L, th) {
      var col = res(L.c, th), r0 = L.r;
      c.save(); c.translate(L.x, L.y); c.scale(1, L.squash || 1); c.strokeStyle = col; c.fillStyle = col; c.globalAlpha = L.a || .9; c.lineWidth = L.lw || 5; c.lineCap = "round";
      var petals = function (r, n, len, wd, rot) {
        for (var j = 0; j < n; j++) { c.save(); c.rotate(j * TAU / n + (rot || 0)); c.beginPath(); c.moveTo(r, 0);
          c.bezierCurveTo(r + len * .35, -wd, r + len * .8, -wd * .7, r + len, 0); c.bezierCurveTo(r + len * .8, wd * .7, r + len * .35, wd, r, 0); c.stroke();
          c.beginPath(); c.moveTo(r + len * .2, 0); c.lineTo(r + len * .7, 0); c.stroke(); c.restore(); }
      };
      petals(r0 * .12, 8, r0 * .22, r0 * .07);
      c.beginPath(); c.arc(0, 0, r0 * .1, 0, TAU); c.stroke();
      c.beginPath(); c.arc(0, 0, r0 * .4, 0, TAU); c.stroke();
      petals(r0 * .42, 16, r0 * .24, r0 * .06, TAU / 32);
      c.beginPath(); c.arc(0, 0, r0 * .7, 0, TAU); c.stroke();
      for (var i = 0; i < 48; i++) { var a = i * TAU / 48; c.beginPath(); c.arc(Math.cos(a) * r0 * .78, Math.sin(a) * r0 * .78, (L.lw || 5) * .9, 0, TAU); c.fill(); }
      for (var k = 0; k < 24; k++) { c.save(); c.rotate(k * TAU / 24); c.beginPath(); c.arc(r0 * .9, 0, r0 * .08, Math.PI * .5, Math.PI * 1.5, true); c.stroke(); c.restore(); }
      c.beginPath(); c.arc(0, 0, r0, 0, TAU); c.stroke();
      c.restore();
    },
    rangoli: function (c, L, th) {
      var cols = res(L.c, th), k = L.rings || 4;
      c.save(); c.translate(L.x, L.y); c.scale(1, L.squash || .42);
      for (var i = k; i >= 1; i--) {
        var r = L.r * i / k, n = 6 + i * 4, col = cols[i % cols.length];
        c.fillStyle = cols[(i + 1) % cols.length]; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
        c.fillStyle = col;
        for (var j = 0; j < n; j++) { var an = j * TAU / n; c.save(); c.rotate(an); c.beginPath(); c.ellipse(r * .86, 0, r / k * .42, r / k * .22 + 6, 0, 0, TAU); c.fill(); c.restore(); }
        c.fillStyle = "#ffffff"; c.globalAlpha = .8;
        for (var j2 = 0; j2 < n * 2; j2++) { var a2 = j2 * TAU / (n * 2); c.beginPath(); c.arc(Math.cos(a2) * r * .99, Math.sin(a2) * r * .99, 3.2, 0, TAU); c.fill(); }
        c.globalAlpha = 1;
      }
      c.restore();
    },
    // A kolam: a diamond of dots with looping lines drawn round them, seen in perspective (squash), at [x, y].
    kolam: function (c, L, th) {
      var col = res(L.c, th), g = L.g || 46, n = L.n || 5;
      c.save(); c.translate(L.x, L.y); c.scale(1, L.squash || .45); c.strokeStyle = col; c.fillStyle = col; c.lineWidth = 4; c.globalAlpha = L.a || .9;
      for (var i = -n; i <= n; i++) for (var j = -n; j <= n; j++) {
        if (Math.abs(i) + Math.abs(j) > n) continue;
        var x = i * g, y = j * g, r = g * .5;
        c.beginPath(); c.arc(x, y, 4, 0, TAU); c.fill();
        c.beginPath(); c.moveTo(x, y - r); c.quadraticCurveTo(x + r * .9, y - r * .9, x + r, y); c.quadraticCurveTo(x + r * .9, y + r * .9, x, y + r);
        c.quadraticCurveTo(x - r * .9, y + r * .9, x - r, y); c.quadraticCurveTo(x - r * .9, y - r * .9, x, y - r); c.stroke();
      }
      c.beginPath();
      for (var k = 0; k <= 64; k++) { var an = k / 64 * TAU, rr = (n + .8) * g * (1 + .06 * Math.cos(an * 8)); c.lineTo(Math.cos(an) * rr, Math.sin(an) * rr); }
      c.stroke(); c.restore();
    },
    // A mosque against the sky: a big dome, two smaller ones and two minarets, with lit windows, standing on the
    // frame's bottom edge; a fainter copy behind it gives depth. c: its colour, lit: the windows, back: the copy.
    mosque: function (c, L, th) {
      var dy0 = Y1 - H, col = res(L.c, th);
      function dome(px, w, y) {
        c.beginPath(); c.moveTo(px - w, y);
        c.bezierCurveTo(px - w * 1.25, y - w * .75, px - w * .3, y - w * 1.05, px, y - w * 1.62);
        c.bezierCurveTo(px + w * .3, y - w * 1.05, px + w * 1.25, y - w * .75, px + w, y); c.fill();
        c.fillRect(px - 2, y - w * 1.62 - 26, 4, 30); c.beginPath(); c.arc(px, y - w * 1.62 - 32, 7, 0, TAU); c.fill();
      }
      function building(dy, fill, o) {
        c.fillStyle = fill; dome(540 + o, 128, 1232 + dy); c.fillRect(392 + o, 1228 + dy, 296, 200);
        [-1, 1].forEach(function (s) {
          dome(540 + o + s * 214, 62, 1262 + dy); c.fillRect(540 + o + s * 214 - 74, 1258 + dy, 148, 200);
          var mx = 540 + o + s * 348;
          c.fillRect(mx - 15, 1080 + dy, 30, 300); c.fillRect(mx - 24, 1130 + dy, 48, 11); c.fillRect(mx - 24, 1210 + dy, 48, 11);
          dome(mx, 20, 1082 + dy); dome(mx + s * 104, 44, 1290 + dy); c.fillRect(mx + s * 104 - 54, 1287 + dy, 108, 90);
        });
        c.fillRect(X0, 1312 + dy, X1 - X0, Y1 - 1312 - dy + 10);
      }
      building(dy0 - 44, res(L.back || "#00000018", th), 74); building(dy0, col, 0);
      c.fillStyle = res(L.lit || "#ffc86a", th); c.globalAlpha = .9;
      [[540, 20, 1266], [478, 13, 1274], [602, 13, 1274], [326, 11, 1284], [754, 11, 1284]].forEach(function (d) {
        var px = d[0], w = d[1], y = d[2] + dy0;
        c.beginPath(); c.moveTo(px - w, y + 30); c.lineTo(px - w, y + 12); c.quadraticCurveTo(px - w, y - 4, px, y - w);
        c.quadraticCurveTo(px + w, y - 4, px + w, y + 12); c.lineTo(px + w, y + 30); c.fill();
      });
      c.globalAlpha = 1;
    },
    // A lattice of 8-point stars (a soft pattern behind festive Islamic designs), across the whole frame.
    lattice: function (c, L, th) {
      var col = res(L.c, th), g = L.size || 120;
      c.save(); c.strokeStyle = col; c.globalAlpha = L.a; c.lineWidth = 1.6;
      for (var y = Math.floor(Y0 / g) * g; y < Y1 + g; y += g) for (var x = 540 - Math.ceil((540 - X0) / g) * g; x < X1 + g; x += g) {
        c.beginPath();
        for (var k = 0; k < 16; k++) { var an = k * Math.PI / 8, r = k % 2 ? g * .2 : g * .34; c.lineTo(x + Math.cos(an) * r, y + Math.sin(an) * r); }
        c.closePath(); c.stroke();
        c.beginPath(); c.moveTo(x + g * .34, y); c.lineTo(x + g * .66, y); c.moveTo(x, y + g * .34); c.lineTo(x, y + g * .66); c.stroke();
      }
      c.restore();
    },
    // A plum blossom branch reaching in from a corner of the frame ("tl" or "tr"), with 5-petal flowers.
    blossom: function (c, L, th) {
      var s = L.from === "tr" ? -1 : 1, x0 = s > 0 ? X0 - 20 : X1 + 20, y0 = Y0 + (L.y || 120), col = res(L.c, th), fl = res(L.f, th);
      c.save(); c.translate(x0, y0); c.scale(s, 1); c.strokeStyle = col; c.lineCap = "round";
      var pts = [];
      (function branch(x, y, a, len, wd, d) {
        var x2 = x + Math.cos(a) * len, y2 = y + Math.sin(a) * len, mx = (x + x2) / 2 + Math.sin(a) * len * .12, my = (y + y2) / 2 - Math.cos(a) * len * .12;
        c.lineWidth = wd; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(mx, my, x2, y2); c.stroke();
        pts.push([x2, y2]); if (d > 0 && R() > .2) pts.push([mx, my]);
        if (d > 0) { branch(x2, y2, a + .35 + R() * .3, len * .72, wd * .62, d - 1); branch(x2, y2, a - .45 - R() * .3, len * .6, wd * .6, d - 1); }
      })(0, 0, .28, L.len || 230, 14, 3);
      pts.forEach(function (p, i) {
        var r = 13 + R() * 9, cc = fl[i % fl.length];
        c.fillStyle = cc;
        for (var k = 0; k < 5; k++) { var an = k * TAU / 5 + i; c.beginPath(); c.arc(p[0] + Math.cos(an) * r * .6, p[1] + Math.sin(an) * r * .6, r * .55, 0, TAU); c.fill(); }
        c.fillStyle = "#ffd76a"; c.beginPath(); c.arc(p[0], p[1], r * .22, 0, TAU); c.fill();
      });
      c.restore();
    },
    // Paper grain: many tiny specks.
    grain: function (c, L, th) {
      c.fillStyle = res(L.c, th);
      var n = Math.round(L.n * (X1 - X0) * (Y1 - Y0) / W / H);
      for (var i = 0; i < n; i++) { c.globalAlpha = R() * L.a; c.fillRect(X0 + R() * (X1 - X0), Y0 + R() * (Y1 - Y0), 1 + R() * 2, 1 + R() * 2); }
      c.globalAlpha = 1;
    },
    // Pictures that never move ([name, x, y, width, rotation, alpha]); drawn behind everything else.
    art: function (c, L, th) {
      L.items.forEach(function (it) { spr(c, ART[res(it[0], th)], pinX(it[1], L.pin), pinY(it[2], L.pin), it[3], it[4] || 0, it[5] == null ? 1 : it[5]); });
    },
    ornate: function (c, L, th) {
      var col = res(L.c, th), W = X1 - X0, H = Y1 - Y0;
      c.save(); c.translate(X0, Y0);
      c.strokeStyle = col; c.fillStyle = col;
      c.lineWidth = 3; c.strokeRect(50, 50, W - 100, H - 100);
      c.globalAlpha = .6; c.lineWidth = 1.2; c.strokeRect(68, 68, W - 136, H - 136); c.globalAlpha = 1;
      [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(function (s) {
        var x0 = s[0] > 0 ? 68 : W - 68, y0 = s[1] > 0 ? 68 : H - 68;
        c.save(); c.translate(x0, y0); c.scale(s[0], s[1]); c.lineWidth = 2.4;
        c.beginPath(); c.moveTo(0, 170); c.bezierCurveTo(0, 80, 20, 40, 60, 40); c.bezierCurveTo(100, 40, 100, 90, 70, 92);
        c.bezierCurveTo(48, 94, 46, 66, 64, 64); c.stroke();
        c.beginPath(); c.moveTo(170, 0); c.bezierCurveTo(80, 0, 40, 20, 40, 60); c.bezierCurveTo(40, 100, 90, 100, 92, 70);
        c.bezierCurveTo(94, 48, 66, 46, 64, 64); c.stroke();
        c.beginPath(); c.moveTo(14, 14); c.lineTo(30, 14); c.lineTo(14, 30); c.closePath(); c.fill();
        c.restore();
      });
      [[W / 2, 50], [W / 2, H - 50], [50, H / 2], [W - 50, H / 2]].forEach(function (p) {
        c.save(); c.translate(p[0], p[1]); c.rotate(Math.PI / 4); c.fillRect(-9, -9, 18, 18); c.restore();
      });
      c.lineWidth = 1.4; c.globalAlpha = .8;
      [[W / 2, 92], [W / 2, H - 92]].forEach(function (p) {
        c.beginPath(); c.moveTo(p[0] - 150, p[1]); c.quadraticCurveTo(p[0] - 75, p[1] - 14, p[0], p[1]);
        c.quadraticCurveTo(p[0] + 75, p[1] - 14, p[0] + 150, p[1]); c.stroke();
      });
      c.globalAlpha = 1; c.restore();
    }
  };

  // ------------------------------------------------------------------ the moving parts, drawn every frame
  function particles(L) {
    var out = [];
    for (var i = 0; i < L.n; i++) out.push({x: R(), y: R(), s: .6 + R() * .8, a: R() * 6, w: L.round ? 12 + R() * 12 : 8 + R() * 8, c: i, r: L.round});
    return out;
  }
  // Lanterns and the like hanging on a cord from the top of the screen, swinging gently from where they hang.
  // items: [name, x, y (the picture's middle), width, top (how far above the middle the cord meets it, of the height)]
  function hang(c, L, t, th) {
    L.items.forEach(function (it, i) {
      var img = ART[res(it[0], th)]; if (!img || !img.width) return;
      var x = pinX(it[1], L.pin), len = it[2] - Y0, w = it[3], h = w * img.height / img.width, a = Math.sin(t * .7 + i * 1.7) * L.hang;
      c.save(); c.translate(x, Y0 - 4); c.rotate(a);
      c.strokeStyle = res(L.cord || "@frame", th); c.lineWidth = 2.4; c.globalAlpha = .85;
      c.beginPath(); c.moveTo(0, 0); c.lineTo(0, len - h * (it[4] == null ? .45 : it[4])); c.stroke(); c.globalAlpha = 1;
      if (L.light) {   // a warm light inside that flickers: a wide glow behind, a small bright one in front
        var f = .8 + .2 * Math.sin(t * 3.1 + i * 4) + .06 * Math.sin(t * 9 + i);
        c.globalCompositeOperation = "lighter"; glow(c, 0, len + h * .08, w * 1.5, res(L.light, th), .42 * f); c.globalCompositeOperation = "source-over";
        spr(c, img, 0, len, w, 0);
        c.globalCompositeOperation = "lighter"; glow(c, 0, len + h * .1, w * .5, "#ffe08a", .45 * f); c.globalCompositeOperation = "source-over";
      } else spr(c, img, 0, len, w, 0);
      c.restore();
    });
  }
  var FX = {
    sprites: {
      draw: function (c, L, st, t, th) {
        if (L.hang) return hang(c, L, t, th);
        L.items.forEach(function (it, i) {
          var img = ART[res(it[0], th)], x0 = pinX(it[1], L.pin), x = x0, y = pinY(it[2], L.pin), w = it[3], rot = it[4] || 0, a = 1;
          if (L.bob) { y += Math.sin(t * L.bob[1] + i * 1.9) * L.bob[0]; rot += Math.sin(t * .6 + i) * (L.sway ? .05 : .03); }
          if (L.sway) x += Math.sin(t * .5 + i) * L.sway;
          if (L.rock) rot += Math.sin(t * .55 + i * 1.3) * L.rock;
          if (L.twinkle) a = .72 + .28 * Math.sin(t * 1.6 + i * 1.7);
          if (L.string) wave(c, x0, y + w * L.string.dy, L.string.len, t + i, res(L.string.c, th));
          spr(c, img, x, y, w, rot, a);
        });
      }
    },
    confetti: {
      prep: particles,
      draw: function (c, L, list, t, th, box) {
        var cols = res(L.c, th), y0 = Y0 + L.y0, y1 = Y1 - (H - L.y1), span = y1 - y0, fw = X1 - X0;
        list.forEach(function (p) {
          var y = y0 + ((p.y * span + t * L.v * p.s) % span), f = Math.min(1, (y - y0) / 90, (y1 - y) / 90), x = X0 + p.x * fw + Math.sin(t * p.s + p.a) * 26, e = 1;
          if (box && x > box[0] && x < box[1]) { if (y > box[2] && y < box[3]) return; e = Math.min(1, Math.min(Math.abs(y - box[2]), Math.abs(y - box[3])) / 50); }
          c.save(); c.globalAlpha = Math.max(0, f * .95 * e); c.translate(x, y); c.rotate(p.a + t * p.s * .6); c.scale(1, Math.cos(t * 2.1 * p.s + p.a));
          c.fillStyle = cols[p.c % cols.length];
          if (p.r) { c.beginPath(); c.ellipse(0, 0, p.w, p.w * .62, 0, 0, TAU); c.fill(); } else c.fillRect(-p.w / 2, -p.w * .9, p.w, p.w * 1.8);
          c.restore();
        });
      }
    },
    flames: {
      draw: function (c, L, st, t, th) {
        var col = res(L.c, th);
        L.at.forEach(function (p, i) {
          var x = p[0], y = p[1], f = 1 + Math.sin(t * 11 + i * 2) * .1 + Math.sin(t * 17 + i) * .07, l = Math.sin(t * 7 + i * 1.7) * 2.5;
          c.globalCompositeOperation = "lighter"; glow(c, x, y - 12, 58, col, .42 * f); c.globalCompositeOperation = "source-over";
          [[8, 34, "#ff8a1f"], [5.4, 24, "#ffd94a"], [2.8, 13, "#fffbe6"]].forEach(function (q) {
            var w = q[0], h = q[1]; c.fillStyle = q[2]; c.beginPath(); c.moveTo(x + l, y - h * f);
            c.bezierCurveTo(x + w * .5, y - h * .55, x + w * 1.3, y, x, y + 1); c.bezierCurveTo(x - w * 1.3, y, x - w * .5, y - h * .55, x + l, y - h * f); c.fill();
          });
        });
      }
    },
    fireworks: {
      draw: function (c, L, st, t) {
        L.b.forEach(function (q) {
          var b = {x: q[0], y: q[1], r: q[2], c: q[3], h: q[4], n: q[5]}, a = (t + q[6]) % L.p, Lf = 3.4;
          if (a > Lf) return;
          var k = 1 - Math.exp(-3.1 * a), f = a < 2 ? 1 : 1 - (a - 2) / (Lf - 2);
          c.globalCompositeOperation = "lighter"; glow(c, b.x, b.y, b.r * .6, b.c, .5 * f * Math.min(1, a * 5)); c.lineCap = "round";
          for (var s = 0; s < 3; s++) {
            var r = b.r * (1 - s * .27) * k, tail = r * Math.max(.28, 1 - .75 / (a + .4) * .55);
            for (var i = 0; i < b.n; i++) {
              var j = i * 7.31 + s * 3.7, an = i / b.n * TAU + s * .07 + Math.sin(j) * .03, l = r * (.93 + .08 * Math.sin(j * 3)),
                dx = Math.cos(an), dy = Math.sin(an), g = l * l * .0008 + a * a * 5, X = b.x + dx * l, Y = b.y + dy * l + g;
              c.globalAlpha = f * .28; c.strokeStyle = b.c; c.lineWidth = 1.5; c.beginPath(); c.moveTo(b.x + dx * tail * .35, b.y + dy * tail * .35 + g * .12);
              c.quadraticCurveTo(b.x + dx * l * .68, b.y + dy * l * .68 + g * .45, X, Y); c.stroke();
              c.globalAlpha = f * .8; c.beginPath(); c.moveTo(b.x + dx * l * .72, b.y + dy * l * .72 + g * .5); c.lineTo(X, Y); c.stroke();
              c.globalAlpha = f * (a > 1.5 ? .55 + .45 * Math.sin(t * 19 + j) : 1); c.fillStyle = b.h; c.beginPath(); c.arc(X, Y, 1.9 + Math.sin(j) * .7, 0, TAU); c.fill();
            }
          }
          c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
        });
      }
    },
    digits: {
      draw: function (c, L, st, t, th, box, v) {
        var s = String(v[L.field] || "").replace(/\D/g, "").slice(0, 4), n = s.length;
        if (!n) return;
        var k = Math.min(1, 4 / n), w = L.w * k, gap = L.gap * k;
        for (var i = 0; i < n; i++) {
          var x = 540 + (i - (n - 1) / 2) * gap, y = L.y + [17, -21, 23, -17][i % 4] + Math.sin(t * .9 + i * 1.3) * 13,
            rot = [.07, -.035, .04, -.06][i % 4] + Math.sin(t * .7 + i) * .018;
          if (L.string) wave(c, x + (s[i] === "7" ? -38 * k : 0), y + w * L.string.dy, L.string.len, t + i, res(L.string.c, th));
          spr(c, ART["d" + s[i]], x, y, w, rot);
        }
      }
    },
    twinkle: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n * 2.5; i++) o.push({x: R(), y: R(), r: .6 + R() * 1.8, a: R() * 6, s: .8 + R() * 2}); return o; },
      draw: function (c, L, st, t, th) {
        var fw = X1 - X0, fh = L.y1 - Y0, n = Math.min(st.length, Math.round(L.n * fw * fh / W / L.y1));
        c.fillStyle = res(L.c, th);
        st.slice(0, n).forEach(function (s) { c.globalAlpha = .25 + .6 * Math.abs(Math.sin(t * s.s * .6 + s.a)); c.beginPath(); c.arc(X0 + s.x * fw, Y0 + s.y * fh, s.r, 0, TAU); c.fill(); });
        c.globalAlpha = 1;
      }
    },
    shooting: {
      draw: function (c, L, st, t, th) {
        var n = Math.floor(t / L.p), a = (t - n * L.p) / 1.3;
        if (a > 1) return;
        var x0 = 250 + ((n * 397) % 500), y0 = 90 + ((n * 211) % 260), dx = 1, dy = .42, len = 260, x = x0 + a * 520, y = y0 + a * 520 * dy,
          g = c.createLinearGradient(x, y, x - len * dx, y - len * dy), col = res(L.c, th), f = Math.sin(a * Math.PI);
        g.addColorStop(0, col); g.addColorStop(1, col.slice(0, 7) + "00");
        c.globalAlpha = f; c.strokeStyle = g; c.lineWidth = 3; c.lineCap = "round"; c.beginPath(); c.moveTo(x, y); c.lineTo(x - len * dx, y - len * dy); c.stroke();
        glow(c, x, y, 16, col, f * .9); c.globalAlpha = 1;
      }
    },
    ribbons: {
      draw: function (c, L, st, t, th) {
        var col = res(L.c, th);
        [-1, 1].forEach(function (side) {
          var pts = [];
          for (var i = 0; i <= 70; i++) {
            var u = i / 70, x = side < 0 ? X0 - 20 + u * 200 + Math.sin(u * 5.2) * 70 : X1 + 20 - u * 200 - Math.sin(u * 5.2) * 70,
              y = Y0 - 20 + u * (Y1 - Y0) * .74, wob = Math.sin(u * 6 - t * 1.1 + (side > 0 ? 1.7 : 0)) * 22 * u;
            pts.push([x + wob, y, 30 * (.25 + .75 * Math.abs(Math.cos(u * 7 + t * .7 + side))), Math.cos(u * 7 + t * .7 + side)]);
          }
          for (var j = 0; j < pts.length - 1; j++) {
            var p = pts[j], q = pts[j + 1];
            c.globalAlpha = .75 + .25 * p[3]; c.fillStyle = p[3] > 0 ? col : shade(col, -.28);
            c.beginPath(); c.moveTo(p[0] - p[2], p[1]); c.lineTo(p[0] + p[2], p[1]); c.lineTo(q[0] + q[2], q[1] + 1); c.lineTo(q[0] - q[2], q[1] + 1); c.fill();
          }
          c.globalAlpha = 1;
        });
      }
    },
    // Petals drifting down, turning slowly (calm: no confetti colours, slow), keeping off the words.
    petals: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R(), y: R(), s: .5 + R() * .7, a: R() * 6, w: 14 + R() * 12, c: i}); return o; },
      draw: function (c, L, st, t, th, box) {
        var cols = res(L.c, th), span = Y1 - Y0 + 80, fw = X1 - X0, n = Math.max(L.n, Math.round(L.n * fw * (Y1 - Y0) / W / H));
        while (st.length < n) st.push({x: R(), y: R(), s: .5 + R() * .7, a: R() * 6, w: 14 + R() * 12, c: st.length});
        st.slice(0, n).forEach(function (p) {
          var y = Y0 - 40 + ((p.y * span + t * L.v * p.s) % span), x = p.x * fw + Math.sin(t * .6 * p.s + p.a) * 40 + t * 6 * p.s, e = 1;
          x = X0 + ((x % fw) + fw) % fw;
          if (box && x > box[0] && x < box[1]) { if (y > box[2] && y < box[3]) return; e = Math.min(1, Math.min(Math.abs(y - box[2]), Math.abs(y - box[3])) / 60); }
          c.save(); c.globalAlpha = .85 * e; c.translate(x, y); c.rotate(p.a + t * .5 * p.s); c.scale(1, .55 + .45 * Math.cos(t * 1.2 * p.s + p.a));
          c.fillStyle = cols[p.c % cols.length]; c.beginPath(); c.moveTo(0, -p.w);
          c.bezierCurveTo(p.w * .8, -p.w * .5, p.w * .6, p.w * .6, 0, p.w * .8); c.bezierCurveTo(-p.w * .6, p.w * .6, -p.w * .8, -p.w * .5, 0, -p.w); c.fill();
          c.restore();
        });
      }
    },
    // Small pictures floating up from the bottom of the screen (hearts), swaying, keeping off the words.
    float: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R(), y: R(), s: .6 + R() * .6, a: R() * 6, w: L.size[0] + R() * (L.size[1] - L.size[0]), k: i}); return o; },
      draw: function (c, L, st, t, th, box) {
        var fw = X1 - X0, span = Y1 - Y0 + 160;
        st.forEach(function (p) {
          var y = L.fall ? Y0 - 80 + ((p.y * span + t * L.v * p.s) % span) : Y1 + 80 - ((p.y * span + t * L.v * p.s) % span), x = X0 + p.x * fw + Math.sin(t * .8 * p.s + p.a) * 30, e = 1;
          if (box && x > box[0] - p.w / 2 && x < box[1] + p.w / 2) { if (y > box[2] - p.w / 2 && y < box[3] + p.w / 2) return; e = Math.min(1, Math.min(Math.abs(y - box[2]), Math.abs(y - box[3])) / 80); }
          spr(c, ART[res(L.items[p.k % L.items.length], th)], x, y, p.w, Math.sin(t * .9 * p.s + p.a) * (L.fall ? 1.2 : .2), .9 * e * Math.min(1, L.fall ? (y - Y0 + 80) / 200 : (Y1 + 80 - y) / 200));
        });
      }
    },
    // Snow falling softly across the whole frame.
    snow: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n * 2.5; i++) o.push({x: R(), y: R(), r: 2 + R() * 4.5, s: .5 + R() * .7, a: R() * 6}); return o; },
      draw: function (c, L, st, t, th, box) {
        var fw = X1 - X0, fh = Y1 - Y0 + 40, n = Math.min(st.length, Math.round(L.n * fw * (Y1 - Y0) / W / H));
        c.fillStyle = res(L.c, th);
        st.slice(0, n).forEach(function (p) {
          var y = Y0 - 20 + ((p.y * fh + t * L.v * p.s) % fh), x = X0 + p.x * fw + Math.sin(t * .7 * p.s + p.a) * 28;
          if (box && x > box[0] && x < box[1] && y > box[2] && y < box[3]) return;
          c.globalAlpha = .5 + .4 * p.s / 1.2; c.beginPath(); c.arc(x, y, p.r, 0, TAU); c.fill();
        });
        c.globalAlpha = 1;
      }
    },
    // Steam rising from a cup: soft wisps that curl and fade ([x, y] where it starts).
    steam: {
      draw: function (c, L, st, t, th) {
        var col = res(L.c, th); c.save(); c.strokeStyle = col; c.lineCap = "round"; c.lineWidth = L.w || 10;
        L.at.forEach(function (o, i) {
          for (var k = 0; k < 3; k++) {
            var ph = (t * .22 + k / 3 + i * .17) % 1, y0 = o[1] - ph * 120;
            c.globalAlpha = Math.sin(ph * Math.PI) * (L.a || .35); c.beginPath();
            for (var j = 0; j <= 30; j++) { var u = j / 30, x = o[0] + (k - 1) * 26 + Math.sin(u * 5 + t * 1.3 + k * 2) * 16 * u, y = y0 - u * 170; if (j) c.lineTo(x, y); else c.moveTo(x, y); }
            c.stroke();
          }
        });
        c.restore();
      }
    },
    // Soap bubbles floating up from the bottom of the frame, keeping off the words.
    bubbles: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R(), y: R(), r: 14 + R() * 26, s: .5 + R() * .6, a: R() * 6}); return o; },
      draw: function (c, L, st, t, th, box) {
        var fw = X1 - X0, span = Y1 - Y0 + 120, col = res(L.c, th);
        st.forEach(function (p) {
          var y = Y1 + 60 - ((p.y * span + t * L.v * p.s) % span), x = X0 + p.x * fw + Math.sin(t * .8 * p.s + p.a) * 24;
          if (box && x > box[0] - p.r && x < box[1] + p.r && y > box[2] - p.r && y < box[3] + p.r) return;
          c.globalAlpha = .55; c.strokeStyle = col; c.lineWidth = 2; c.beginPath(); c.arc(x, y, p.r, 0, TAU); c.stroke();
          glow(c, x, y, p.r, col, .18);
          c.globalAlpha = .8; c.fillStyle = "#ffffff"; c.beginPath(); c.ellipse(x - p.r * .35, y - p.r * .4, p.r * .22, p.r * .12, -.6, 0, TAU); c.fill();
        });
        c.globalAlpha = 1;
      }
    },
    // Puffs of coloured powder thrown in the air: each grows, drifts and fades, away from the words.
    powder: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R(), y: R(), ph: i / L.n, k: i, d: (R() - .5) * 2}); return o; },
      draw: function (c, L, st, t, th, box) {
        var fw = X1 - X0, fh = Y1 - Y0, p2 = L.p || 6;
        st.forEach(function (p) {
          var u = (t / p2 + p.ph) % 1, cyc = Math.floor(t / p2 + p.ph), rx = (p.x + cyc * .618) % 1, ry = (p.y + cyc * .382) % 1;
          var x = X0 + 60 + rx * (fw - 120), y = Y0 + 60 + ry * (fh - 120);
          if (box && x > box[0] - 80 && x < box[1] + 80 && y > box[2] - 80 && y < box[3] + 80) y = y < (box[2] + box[3]) / 2 ? box[2] - 120 : box[3] + 140;
          var r = 40 + Math.pow(u, .5) * (L.r || 240), a = Math.sin(Math.min(1, u * 1.3) * Math.PI) * (L.a || .5), col = res(L.c[(p.k + cyc) % L.c.length], th);
          x += p.d * u * 60; y -= u * 40;
          glow(c, x, y, r, col, a);
          glow(c, x + r * .3 * p.d, y + r * .2, r * .6, col, a * .8);
        });
      }
    },
    // Paper planes flying across on a gentle wave, each with a dotted trail.
    fly: {
      draw: function (c, L, st, t, th) {
        var fw = X1 - X0 + 400, col = res(L.c || "#ffffff", th);
        L.items.forEach(function (it, i) {
          var v = it[3] || 70, u = ((t * v + (i + .5) * fw / L.items.length) % fw), x = X0 - 200 + u, yb = it[1], amp = it[4] || 40;
          var y = yb + Math.sin(x / 160 + i) * amp, dy = Math.cos(x / 160 + i) * amp / 160;
          c.fillStyle = col;
          for (var k = 1; k < 14; k++) { var tx = x - k * 26, ty = yb + Math.sin(tx / 160 + i) * amp; c.globalAlpha = (L.a || .5) * (1 - k / 14); c.beginPath(); c.arc(tx - it[2] * .35, ty + it[2] * .08, 3, 0, TAU); c.fill(); }
          c.globalAlpha = 1;
          c.globalAlpha = .16; c.fillStyle = "#1a2540"; c.beginPath(); c.ellipse(x, y + it[2] * .32, it[2] * .34, it[2] * .06, 0, 0, TAU); c.fill(); c.globalAlpha = 1;
          spr(c, ART[res(it[0], th)], x, y, it[2], Math.atan(dy) * .8, 1);
        });
      }
    },
    // Water thrown up in arcs: drops rise, fall back and fade ([x, y, direction] where each splash starts).
    splash: {
      prep: function (L) { var o = []; L.at.forEach(function (a, j) { for (var i = 0; i < (L.n || 22); i++) o.push({j: j, v: (L.v || 300) * (.7 + R() * .6), an: -Math.PI / 2 + a[2] * (.15 + R() * .7), r: 5 + R() * 9, ph: R()}); }); return o; },
      draw: function (c, L, st, t, th) {
        var col = res(L.c, th), p2 = L.p || 2.6;
        st.forEach(function (d) {
          var a = L.at[d.j], u = ((t / p2 + d.ph) % 1) * p2 * .9, x = a[0] + Math.cos(d.an) * d.v * u, y = a[1] + Math.sin(d.an) * d.v * u + 420 * u * u;
          if (y > a[1] + 40) return;
          var al = Math.max(0, 1 - u / (p2 * .9)) * (L.a || .85);
          c.globalAlpha = al; c.fillStyle = col; c.beginPath(); c.ellipse(x, y, d.r * .8, d.r, Math.atan2(Math.sin(d.an) * d.v + 840 * u, Math.cos(d.an) * d.v) - Math.PI / 2, 0, TAU); c.fill();
          c.globalAlpha = al * .9; c.fillStyle = "#ffffff"; c.beginPath(); c.arc(x - d.r * .25, y - d.r * .3, d.r * .28, 0, TAU); c.fill();
        });
        c.globalAlpha = 1;
      }
    },
    // A bonfire: tall flickering tongues of flame with sparks rising ([x, y] base, w wide, h high).
    bonfire: {
      prep: function (L) { var o = []; for (var i = 0; i < (L.n || 26); i++) o.push({x: (R() - .5), v: 60 + R() * 110, ph: R(), r: 2 + R() * 3, d: (R() - .5) * 2}); return o; },
      draw: function (c, L, st, t, th) {
        var x0 = L.x, y0 = L.y, w = L.w || 260, h = L.h || 320;
        c.globalCompositeOperation = "lighter"; glow(c, x0, y0 - h * .35, w * 1.3, "#ff8a1f", .35 + Math.sin(t * 9) * .04); c.globalCompositeOperation = "source-over";
        [[1, "#e2431a", .95], [.78, "#ff8a1f", .95], [.55, "#ffd23f", .95], [.3, "#fff6d0", .9]].forEach(function (lay, li) {
          c.fillStyle = lay[1]; c.globalAlpha = lay[2] * .9; c.shadowColor = lay[1]; c.shadowBlur = 24;
          for (var k = 0; k < 5; k++) {
            var u = (k - 2) / 2, bx = x0 + u * w * .32 * lay[0], hh = h * lay[0] * (1 - Math.abs(u) * .35) * (1 + Math.sin(t * (8 + k) + k * 2 + li) * .09), ww = w * .24 * lay[0], sw = Math.sin(t * 6 + k * 1.7 + li) * ww * .35;
            c.beginPath(); c.moveTo(bx - ww, y0); c.bezierCurveTo(bx - ww * 1.1, y0 - hh * .45, bx + sw - ww * .2, y0 - hh * .7, bx + sw * 1.6, y0 - hh);
            c.bezierCurveTo(bx + sw + ww * .3, y0 - hh * .7, bx + ww * 1.1, y0 - hh * .45, bx + ww, y0); c.closePath(); c.fill();
          }
        });
        c.globalAlpha = 1; c.shadowBlur = 0;
        st.forEach(function (p) {
          var u = (t * .45 + p.ph) % 1, y = y0 - h * .4 - u * p.v * 5, x = x0 + p.x * w * .6 + Math.sin(t * 2 + p.ph * 9) * 18 + p.d * u * 80;
          c.globalAlpha = (1 - u) * .95; c.fillStyle = u < .4 ? "#fff3b0" : "#ffb347"; c.beginPath(); c.arc(x, y, p.r * (1 - u * .5), 0, TAU); c.fill();
        });
        c.globalAlpha = 1;
      }
    },
    // Soft light drifting slowly across the card.
    light: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R() * W, y: R() * H, r: 160 + R() * 220, s: .3 + R() * .4, a: R() * 6}); return o; },
      draw: function (c, L, st, t, th) {
        var col = res(L.c, th);
        st.forEach(function (p) {
          glow(c, p.x + Math.sin(t * .13 * p.s + p.a) * 160, p.y + Math.cos(t * .1 * p.s + p.a) * 110, p.r, col, L.a * (.6 + .4 * Math.sin(t * .4 * p.s + p.a)));
        });
      }
    },
    // A few specks floating up, like dust in the light.
    specks: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: R(), y: R(), r: 1.5 + R() * 3, s: .4 + R() * .8, a: R() * 6}); return o; },
      draw: function (c, L, st, t, th, box) {
        var fh = Y1 - Y0 + 40, fw = X1 - X0;
        c.fillStyle = res(L.c, th);
        st.forEach(function (p) {
          var y = Y1 - ((p.y * fh + t * L.v * p.s) % fh), x = X0 + p.x * fw + Math.sin(t * .5 * p.s + p.a) * 22;
          if (box && x > box[0] && x < box[1] && y > box[2] && y < box[3]) return;
          c.globalAlpha = .25 + .45 * Math.abs(Math.sin(t * .8 * p.s + p.a)); c.beginPath(); c.arc(x, y, p.r, 0, TAU); c.fill();
        });
        c.globalAlpha = 1;
      }
    },
    sparkles: {
      prep: function (L) { var o = []; for (var i = 0; i < L.n; i++) o.push({x: L.box[0] + R() * (L.box[2] - L.box[0]), y: L.box[1] + R() * (L.box[3] - L.box[1]), r: 10 + R() * 14, s: .6 + R() * .9, a: R() * 6}); return o; },
      draw: function (c, L, st, t, th, box) {
        var col = res(L.c, th);
        st.forEach(function (p) {
          if (box && p.x > box[0] && p.x < box[1] && p.y > box[2] && p.y < box[3]) return;
          var k = Math.max(0, Math.sin(t * p.s + p.a)); if (k < .02) return;
          c.globalAlpha = k; c.fillStyle = col; star4(c, p.x, p.y, p.r * k); glow(c, p.x, p.y, p.r * 1.6, col, k * .5);
        });
        c.globalAlpha = 1;
      }
    }
  };
  function shade(hex, k) {
    var n = parseInt(hex.slice(1, 7), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255, f = function (x) { return Math.max(0, Math.min(255, Math.round(k < 0 ? x * (1 + k) : x + (255 - x) * k))); };
    return "#" + ((1 << 24) + (f(r) << 16) + (f(g) << 8) + f(b)).toString(16).slice(1);
  }

  // ------------------------------------------------------------------ the words
  function fit(c, s, key, size, max, italic) {
    do { c.font = font(key, size, italic); } while (c.measureText(s).width > max && (size -= 2) > 20);
    return size;
  }
  function wrap(c, s, max) {
    var out = [];
    s.split("\n").forEach(function (par) {
      var line = "";
      par.split(/\s+/).forEach(function (w) {
        var next = line ? line + " " + w : w;
        if (c.measureText(next).width > max && line) { out.push(line); line = w; } else line = next;
      });
      out.push(line);
    });
    return out;
  }
  // Where each piece of text goes, and the box they fill (the moving parts keep out of it).
  function layout(c, d, v) {
    var T = d.text, ti = T.title, bo = T.body, ops = [], top, bottom, wide = 0;
    var greeting = (v.greeting || "").trim(), maxw = ti.w || 880;
    if (greeting) {
      var size = fit(c, greeting, ti.f, ti.s, maxw), lines = [greeting];
      if (size < ti.s * .62 && greeting.indexOf(" ") > 0) {
        var words = greeting.split(" "), best = 1, diff = 1e9;
        c.font = font(ti.f, ti.s);
        for (var i = 1; i < words.length; i++) {
          var dd = Math.abs(c.measureText(words.slice(0, i).join(" ")).width - c.measureText(words.slice(i).join(" ")).width);
          if (dd < diff) { diff = dd; best = i; }
        }
        lines = [words.slice(0, best).join(" "), words.slice(best).join(" ")];
        size = Math.min(fit(c, lines[0], ti.f, ti.s * .8, maxw), fit(c, lines[1], ti.f, ti.s * .8, maxw));
      }
      lines.forEach(function (s, k) {
        var y = ti.y - (lines.length - 1 - k) * size * 1.08;
        c.font = font(ti.f, size); wide = Math.max(wide, c.measureText(s).width);
        ops.push({kind: "title", text: s, font: font(ti.f, size), y: y, w: c.measureText(s).width});
      });
      top = ti.y - (lines.length - 1) * size * 1.08 - size * .85;
    } else top = bo.y - bo.s;
    var y = bo.y, ms = bo.s, ital = bo.f === "cormorant";
    if (v.sub) {
      var ss = fit(c, v.sub, bo.f, ms * .92, bo.w + 80);
      ops.push({kind: "accent", text: v.sub, font: font(bo.f, ss), y: ti.y + ss * 1.5});
      y += ss * 1.1;
    }
    var fromY = T.from.y, block = [], to = (v.to || "").trim(), msg = (v.message || "").trim(), from = (v.sender || "").trim();
    var room = fromY - y - ms * (from ? 1.2 : 0);
    if (to) {
      var ts = fit(c, "Dear " + to + ",", bo.f, ms, bo.w + 40, ital);
      block.push({kind: "accent", text: "Dear " + to + ",", font: font(bo.f, ts, ital), h: ms * 1.35});
    }
    if (msg) {
      var s = ms, ln, used = to ? ms * 1.35 : 0;
      do { c.font = font(bo.f, s); ln = wrap(c, msg, bo.w); } while ((ln.length * s * 1.28 > Math.min(bo.h, room - used)) && (s -= 2) > 20);
      ln.forEach(function (l) { c.font = font(bo.f, s); wide = Math.max(wide, c.measureText(l).width); block.push({kind: "ink", text: l, font: font(bo.f, s), h: s * 1.28}); });
    }
    var bh = block.reduce(function (a, b) { return a + b.h; }, 0), start = y + Math.max(0, Math.min(bo.h, room) - bh) / 2;
    block.forEach(function (b) { ops.push({kind: b.kind, text: b.text, font: b.font, y: start}); start += b.h; });
    bottom = Math.max(start, y);
    if (from) {
      var fs = fit(c, from, bo.f, ms * .92, bo.w + 40, ital);
      ops.push({kind: "accent", text: from, font: font(bo.f, fs, ital), y: fromY});
      bottom = fromY + 10;
    }
    wide = Math.max(wide, bo.w * .6);
    return {ops: ops, box: [540 - wide / 2 - 30, 540 + wide / 2 + 30, top - 10, bottom + 20]};
  }
  function drawText(c, d, th, L, t) {
    var ti = d.text.title;
    c.textAlign = "center"; c.textBaseline = "alphabetic";
    L.ops.forEach(function (o) {
      c.font = o.font;
      if (o.kind === "title") {
        c.save();
        if (ti.shadow) { c.shadowColor = "#00000088"; c.shadowBlur = 16; c.shadowOffsetY = 4; }
        c.fillStyle = th.title;
        if (ti.shine && th.shine) {
          var g = c.createLinearGradient(540 - o.w / 2, 0, 540 + o.w / 2, 60);
          th.shine.forEach(function (k, i) { g.addColorStop(i / (th.shine.length - 1), k); }); c.fillStyle = g;
        }
        c.fillText(o.text, 540, o.y); c.restore();
        if (ti.shine && th.shine) {
          var k = (t % 5.5) / 1.7;
          if (k < 1) {
            var p = 540 - o.w / 2 - 120 + k * (o.w + 240), s = c.createLinearGradient(p - 90, 0, p + 90, 40);
            s.addColorStop(0, "#ffffff00"); s.addColorStop(.5, "#ffffff"); s.addColorStop(1, "#ffffff00");
            c.save(); c.globalAlpha = th.shine[0] < "#a" ? .55 : 1; c.fillStyle = s; c.fillText(o.text, 540, o.y); c.restore();
          }
        }
      } else {
        c.fillStyle = o.kind === "ink" ? th.ink : th.accent; c.fillText(o.text, 540, o.y);
      }
    });
  }

  // ------------------------------------------------------------------ loading art and fonts
  var loading = {};
  // The pictures a card needs: big numbers (d0 to d9) only for the digits it shows.
  function needed(d, v) {
    var digits = d.fx.filter(function (L) { return L.t === "digits"; }).map(function (L) { return String(v[L.field] || ""); }).join("");
    return d.art.filter(function (n) { return !/^d\d$/.test(n) || digits.indexOf(n.charAt(1)) >= 0; });
  }
  function loadArt(d, v) {
    var names = needed(d, v || {});
    return Promise.all(names.map(function (n) {
      if (ART[n]) return true;
      if (!loading[n]) loading[n] = new Promise(function (ok) {
        var img = new Image(); img.decoding = "async";
        img.onload = function () { ART[n] = img; ok(true); }; img.onerror = function () { ok(false); };
        img.src = (d.urls && d.urls[n]) || ("/assets/images/wish-art/" + n + ".webp");
      });
      return loading[n];
    }));
  }
  function loadFonts(d, v) {
    if (!document.fonts || !document.fonts.load) return Promise.resolve();
    var text = [v.greeting, v.to, v.message, v.sender, v.sub, "Dear ,"].join(" ") || "A";
    var T = d.text, list = [font(T.title.f, 40, false), font(T.body.f, 40, false), font(T.body.f, 40, true)];
    return Promise.all(list.map(function (f) { return document.fonts.load(f, text).catch(function () {}); }));
  }

  // ------------------------------------------------------------------ one poster on a canvas
  function render(c, d, th, v, t, bg, L) {
    c.drawImage(bg, X0, Y0, X1 - X0, Y1 - Y0);
    d.fx.forEach(function (layer, i) { FX[layer.t].draw(c, layer, d._st[i], t, th, L.box, v); });
    drawText(c, d, th, L, t);
  }
  function background(d, th, px, f) {
    f = f || CARD; frame(f);
    var b = document.createElement("canvas"); b.width = px; b.height = Math.round(px * f.fh / f.fw);
    var c = b.getContext("2d"), k = px / f.fw; c.setTransform(k, 0, 0, k, f.ox * k, f.oy * k); seed(7);
    d.bg.forEach(function (layer) { BG[layer.t](c, layer, th); });
    return b;
  }
  function prep(d) {
    if (d._st) return;
    seed(21);
    d._st = d.fx.map(function (layer) { return FX[layer.t].prep ? FX[layer.t].prep(layer) : null; });
  }
  function still() { return !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches); }

  function Poster(canvas, o) {
    this.cv = canvas; this.x = canvas.getContext("2d"); this.d = null; this.th = 0; this.v = {}; this.t = 2.6;
    this.fill = !!o.fill; this.f = CARD;
    this.still = o.still || still(); this.run = !this.still; this.last = 0; this.ready = null;
    var self = this;
    if (window.ResizeObserver) new ResizeObserver(function () { self.size(); }).observe(canvas);
    if (this.fill) window.addEventListener("resize", function () { self.size(); });
    document.addEventListener("visibilitychange", function () { self.last = 0; });
    var loop = function (n) {
      var dt = self.last ? Math.min(.05, (n - self.last) / 1000) : 0; self.last = n;
      if (self.run && self.d && self.L && !document.hidden) { self.t += dt; self.paint(); }
      self.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
  }
  Poster.prototype.theme = function () { var ts = this.d.themes; return ts[this.th] || ts[0]; };
  // The frame for the canvas: the card itself, or (fill) the whole box the page gives the canvas, with the card as
  // big as fits in the middle. When the card would be too small to read (a phone on its side), it keeps a readable
  // width and the canvas grows taller, so the page scrolls.
  Poster.prototype.measure = function () {
    var cw = this.cv.clientWidth || 540, dpr = Math.min(2, window.devicePixelRatio || 1);
    if (!this.fill) return {fw: W, fh: H, ox: 0, oy: 0, px: Math.min(1080, Math.max(320, Math.round(cw * dpr)))};
    var ch = window.innerHeight || this.cv.clientHeight || 800, k = Math.min(cw / W, ch / H);
    if (k * W < 340) k = Math.min(cw, 340) / W;
    var h = Math.max(ch, Math.ceil(H * k));
    if (Math.abs((this.cv.clientHeight || 0) - h) > 1) this.cv.style.setProperty("height", h + "px");
    var fw = cw / k, fh = h / k;
    return {fw: fw, fh: fh, ox: (fw - W) / 2, oy: (fh - H) / 2, px: Math.min(2560, Math.round(cw * dpr))};
  };
  Poster.prototype.size = function () {
    if (!this.d) return;
    var f = this.measure(), same = this.f && f.px === this.cv.width && Math.abs(f.fh - this.f.fh) < .5 && Math.abs(f.fw - this.f.fw) < .5;
    if (!same || !this.bg) {
      this.f = f; this.cv.width = f.px; this.cv.height = Math.round(f.px * f.fh / f.fw);
      this.bg = background(this.d, this.theme(), f.px, f); this.paint();
    }
  };
  Poster.prototype.paint = function () {
    if (!this.d || !this.L || !this.bg) return;
    var c = this.x, f = this.f, k = this.cv.width / f.fw;
    frame(f); c.setTransform(k, 0, 0, k, f.ox * k, f.oy * k); c.clearRect(X0, Y0, f.fw, f.fh);
    render(c, this.d, this.theme(), this.v, this.t, this.bg, this.L);
  };
  // Change any of design, theme and values; resolves once it's drawn.
  Poster.prototype.set = function (o) {
    var self = this, d = o.design || this.d, newDesign = d !== this.d;
    if (o.values) this.v = o.values;
    if (o.theme != null) this.th = o.theme;
    var v = this.v;
    this.ready = Promise.all([loadArt(d, v), loadFonts(d, v)]).then(function () {
      if (v !== self.v && !newDesign) return;   // a newer change is on its way
      prep(d);
      if (newDesign || o.theme != null) self.bg = null;
      self.d = d; self.L = layout(self.x, d, self.v);
      if (newDesign) self.t = 2.6;
      self.size(); self.paint();
    });
    return this.ready;
  };
  Poster.prototype.play = function (on) { this.run = on && !this.still; };
  // The picture to share: 1080 x 1350 PNG, the same drawing as the page.
  Poster.prototype.png = function () {
    var self = this;
    return this.ready.then(function () {
      var cv = document.createElement("canvas"); cv.width = W; cv.height = H;
      var c = cv.getContext("2d"), L = layout(c, self.d, self.v), bg = background(self.d, self.theme(), W);
      frame(CARD); render(c, self.d, self.theme(), self.v, self.t, bg, L);
      return new Promise(function (ok) { cv.toBlob(ok, "image/png"); });
    });
  };
  // The link preview picture: 1200 x 630 JPEG under 300 KB, with the art and the greeting only (no names, no
  // message), the card in the middle so a square crop keeps it, on a soft copy of its own background.
  Poster.prototype.preview = function () {
    var self = this;
    return this.ready.then(function () {
      var d = self.d, th = self.theme(), v = {greeting: self.v.greeting, number: self.v.number, sub: ""};
      var pc = document.createElement("canvas"); pc.width = W; pc.height = H;
      var c = pc.getContext("2d"), L = layout(c, d, v), bg = background(d, th, W);
      frame(CARD); render(c, d, th, v, 2.6, bg, L);
      var out = document.createElement("canvas"); out.width = 1200; out.height = 630;
      var o = out.getContext("2d");
      o.imageSmoothingQuality = "high";
      if (typeof o.filter === "string") { o.filter = "blur(34px)"; o.drawImage(pc, -60, -495, 1320, 1650); o.filter = "none"; }
      else {
        var small = document.createElement("canvas"); small.width = 48; small.height = 60;
        small.getContext("2d").drawImage(pc, 0, 0, 48, 60); o.drawImage(small, 0, -435, 1200, 1500);
      }
      o.fillStyle = th.deep; o.globalAlpha = .35; o.fillRect(0, 0, 1200, 630); o.globalAlpha = 1;
      o.save(); o.shadowColor = "#00000066"; o.shadowBlur = 30; o.shadowOffsetY = 8; o.drawImage(pc, 348, 0, 504, 630); o.restore();
      var q = .88, url = out.toDataURL("image/jpeg", q);
      while (url.length * .75 > 290000 && q > .5) { q -= .08; url = out.toDataURL("image/jpeg", q); }
      return url;
    });
  };

  window.SoftPoster = {
    W: W, H: H, FX: FX, BG: BG,
    create: function (canvas, o) { var p = new Poster(canvas, o || {}); if (o && o.design) p.set(o); return p; },
    // A small still picture of a design (the creator's design and theme choices).
    thumb: function (d, themeIndex, v, px) {
      return Promise.all([loadArt(d, v), loadFonts(d, v)]).then(function () {
        prep(d);
        var th = d.themes[themeIndex] || d.themes[0], cv = document.createElement("canvas"); cv.width = px; cv.height = Math.round(px * 1.25);
        var c = cv.getContext("2d"), bg = background(d, th, px); c.scale(px / W, px / W);
        frame(CARD); render(c, d, th, v, 2.6, bg, layout(c, d, v));
        return cv;
      });
    }
  };
})();
