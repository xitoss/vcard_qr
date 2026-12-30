/*
 * Softcard - the alive profile's 3D character.
 *
 * alive.js (the public page) and alive-creator.js (the creator) load this module and three.js
 * (assets/vendor/three) with import(), so both keep their ?v=<hash> links, then call
 * start(THREE, box, options). It returns { canvas, go(move, side), update(look), snapshot(o), draw(s), stop() }.
 *
 * Moves: 'idle', 'hi' (wave), 'point' (towards the open section), 'nod', 'card' (holds up a contact
 * card), 'thanks' (nod and wave), 'tired' (sits down), 'work' (the character's signature move, with
 * its prop). Every move also works in a wheelchair.
 *
 * Characters are Kenney "Mini Characters" (CC0, see assets/alive/CREDITS.md). Their colours are
 * baked into the vertices, and _CELL tells which colour area of the original texture a vertex
 * came from, so an area (skin, hair, top, trousers, shoes) can be recoloured. Any head works on any
 * body: the head is bound to the body's bones with the head's own inverse bind matrices.
 *
 * look: { character, gender, head, skin (0-5), hair, hijab (a colour or ''), seat ('' standing, or SEATS; the older
 *         wheelchair: true is the wheelchair), glasses, beard (male), hearing, colour, outfit, theme }
 */

// Skin tones, lightest first. One setting colours the head, neck and hands together.
export var SKIN_TONES = ['#f6cfae', '#e3a983', '#c98a60', '#a2653f', '#7a4a2e', '#4f2f20'];
// Skin areas on each body (the hands and neck).
var BODY_SKIN = {
  female_a: [63, 61, 60], female_b: [63, 62], female_c: [63], female_d: [63], female_e: [], female_f: [63, 62],
  male_a: [61, 60], male_b: [63, 62], male_c: [63], male_d: [63], male_e: [], male_f: [63, 62]
};
// The heads for each gender. male_c is left out: its head wears a police cap with a badge.
export var HEADS = {
  male: ['male_d', 'male_a', 'male_b', 'male_e', 'male_f'],
  female: ['female_b', 'female_a', 'female_c', 'female_d', 'female_e', 'female_f']
};
// Colour areas on each head. HAIR (200) is hair that shares its area with the eyes in the pack;
// it is split off when the head loads (splitHair), so it can be recoloured and hidden by the hijab.
var HAIR = 200;
// Three faces come with glasses (glasses: frame and lenses) or a beard (beard: the hair area below the eyes) in the
// pack. They are left out, so the Glasses and Beard choices work the same on every face (alive.py OWN_EXTRAS keeps
// them on for looks saved before those choices).
var BEARD = 201;
var HEAD = {
  male_a: { skin: 61, hair: [HAIR], mixed: 49, glasses: [55, 57] }, male_b: { skin: 63, hair: [59], beard: 59, earpiece: [55] },
  male_d: { skin: 63, hair: [59] }, male_e: { skin: 63, hair: [61], glasses: [55, 57] }, male_f: { skin: 59, hair: [HAIR], mixed: 49 },
  female_a: { skin: 61, hair: [HAIR], mixed: 49 }, female_b: { skin: 63, hair: [59], band: [37] },
  female_c: { skin: 59, hair: [51], band: [41] }, female_d: { skin: 63, hair: [59, 57] },
  female_e: { skin: 63, hair: [HAIR], mixed: 49 }, female_f: { skin: 63, hair: [61, 59], band: [47] }
};
export var HAIR_COLOURS = ['#2b211d', '#4a3426', '#7a4b2a', '#b5813f', '#d9b36c', '#8a8f99', '#a8402e'];
export var OUTFIT_COLOURS = ['#2b3445', '#1f2937', '#3f4c6b', '#5b4636', '#4b5d3a', '#6b2737', '#e5e7eb'];

// The frame the camera keeps the character in, in model units (a character is about 0.75 tall).
// The still picture is drawn with the same frame, so swapping it for the 3D doesn't move anything.
export var FRAME = { width: 0.9, height: 0.94, centre: 0.39 };

/*
 * Outfits: the body model per gender, and how its colour areas are painted. An area is a number
 * (the whole area) or 'area:t', 'area:a', 'area:l' (only its part on the torso, the arms or the legs).
 *   colour: in the profile colour   outfit: in the outfit colour (the character's own when none is chosen)
 *   fixed: { area: colour }         skin: more areas in the skin tone (hands)
 * alive.py OUTFIT_MODELS names the same model files.
 */
var WHITE = '#f4f6f8', DARK = '#2b2f3a', HIVIS = '#ff7a1a', SLATE = '#3b4252';
export var OUTFITS = {
  suit: {
    male: { model: 'male_d', colour: [41], outfit: [49], fixed: { 57: WHITE } },
    female: { model: 'female_d', colour: [57], outfit: [51], fixed: { 49: DARK } }
  },
  smart: {
    male: { model: 'male_d', colour: [41], outfit: [49] },
    female: { model: 'female_b', colour: [37], outfit: [47] }
  },
  casual: {
    male: { model: 'male_a', colour: [35], outfit: [43] },
    // hide: the pack's female_a has gauntlets (43 on the arms) and blades (55) on its forearms
    female: { model: 'female_a', colour: [47], outfit: [43], hide: [55, '43:a'] }
  },
  coat: {
    male: { model: 'male_e', colour: ['37:t'], outfit: ['37:l', '57:l'], skin: ['49:a'], fixed: { 57: WHITE } },
    female: { model: 'female_e', colour: ['55:t'], outfit: [49], skin: ['43:a'], fixed: { 57: WHITE, '57:l': DARK } }
  },
  hivis: {
    male: { model: 'male_e', outfit: ['57:t', '57:a'], fixed: { '37:t': HIVIS, '37:l': SLATE, '57:l': SLATE } },
    female: { model: 'female_f', outfit: [49], fixed: { 37: HIVIS, 43: SLATE } }
  },
  sport: {
    male: { model: 'male_b', colour: [41], outfit: [43], fixed: { '59:l': WHITE } },
    female: { model: 'female_b', colour: [37], outfit: [47], fixed: { 49: WHITE } }
  },
  chef: {
    male: { model: 'male_e', outfit: ['37:l', '57:l'], skin: ['49:a'], fixed: { 57: WHITE, '37:t': WHITE } },
    female: { model: 'female_e', outfit: [49], skin: ['43:a'], fixed: { 57: WHITE, '55:t': WHITE, '57:l': DARK } }
  },
  overalls: {
    male: { model: 'male_f', colour: [35], outfit: [49, '51:t'] },
    female: { model: 'female_f', colour: [49], outfit: [37, 43] }
  },
  uniform: {
    male: { model: 'male_c', outfit: [43, 37] },
    female: { model: 'female_d', outfit: [51], fixed: { 57: WHITE, 49: DARK } }
  },
  apron: {
    male: { model: 'male_b', outfit: [41], fixed: { 43: SLATE } },
    female: { model: 'female_b', outfit: [37], fixed: { 47: SLATE } }
  }
};

/*
 * Characters (alive_jobs.py BUILT names the ones that exist; the others show their group's first one).
 *   outfit, tint (the outfit colour when none is chosen), pose ('hold': both hands in front, 'left':
 *   the left hand carries something), hat(s) / hood, make(p) (props from simple shapes),
 *   move(t, o, s) (the signature move, 'work'), rest(s) (props back in place)
 * p = { s: shapes, bones, root, props }; o = the arm and head angles, turn and jump, to change.
 * A prop part with userData.colour follows the profile colour.
 */
export var POSES = {
  hold: { l: { x: 0, y: -1.12, z: -0.1 }, r: { x: 0, y: 1.12, z: 0.1 } },
  left: { l: { x: 0, y: -0.55, z: -0.12 } },
  guitar: { l: { x: 0, y: -1.0, z: 0.25 }, r: { x: 0, y: 0.9, z: 0.25 } },
  right: { r: { x: 0, y: 1.1, z: 0.1 } }
};
function wave(t, o) { o.r = { x: 0, y: 0.12, z: -0.62 - Math.sin(t * 9) * 0.28 }; o.h.z = 0.08; }
function nod(t, o) { o.h.x = Math.max(0, Math.sin(t * 5)) * 0.2; }
function thumbs(t, o) { o.r = { x: 0, y: 1.0, z: -0.55 - Math.abs(Math.sin(t * 3)) * 0.08 }; o.h.z = -0.06; }
function typing(t, o) { o.l.x = Math.sin(t * 16) * 0.12; o.r.x = Math.cos(t * 16) * 0.12; o.h.x = 0.14; }

// ---- shapes that several characters use ----
function laptop(s, screen) {
  var g = s.group(), lid = s.group();
  s.add(g, s.box(0.27, 0.014, 0.18), '#c9ced9');
  s.add(lid, s.box(0.27, 0.18, 0.012), '#dfe3ea', 0, 0.09, 0);
  g.userData.screen = s.add(lid, s.box(0.24, 0.15, 0.004), screen, 0, 0.09, 0.008);
  lid.position.z = -0.09; lid.rotation.x = -0.25; g.add(lid);
  return g;
}
function hardHat(s) {
  var g = s.group();
  s.add(g, s.box(0.4, 0.15, 0.39, 0.07), '#ffd21f', 0, 0.315, 0);
  s.add(g, s.box(0.43, 0.022, 0.47, 0.011), '#ffd21f', 0, 0.255, 0.03);
  s.add(g, s.box(0.06, 0.155, 0.395, 0.03), '#f0b800', 0, 0.325, 0);
  return g;
}
function chefHat(s) {
  var g = s.group();
  s.add(g, s.cylinder(0.2, 0.2, 0.08, 28), WHITE, 0, 0.29, 0);
  s.add(g, s.ball(0.17), WHITE, 0, 0.37, 0).scale.set(1.22, 0.55, 1.22);
  return g;
}
function apron(s, p) {
  var a = s.add(p.bones.torso, s.box(0.24, 0.3, 0.012, 0.01), DARK, 0, -0.03, 0.128);
  a.userData.colour = true;
  s.add(a, s.box(0.12, 0.06, 0.006, 0.004), '#ffffff', 0, -0.06, 0.008).material.opacity = 0.25;
  return a;
}
function held(g, p, at) {     // in the left hand, tilted towards the visitor
  g.position.set(at || 0.2, 0.03, 0.09); g.rotation.set(-0.2, -0.1, 0.2);
  p.bones.armL.add(g);
}
// "OPEN" on a sign, drawn once on a small canvas
function sign(T, text, colour) {
  var c = document.createElement('canvas');
  c.width = 256; c.height = 128;
  var g = c.getContext('2d');
  g.fillStyle = colour; g.fillRect(0, 0, 256, 128);
  g.fillStyle = '#ffffff'; g.font = 'bold 60px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(text, 128, 68);
  var t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  return t;
}

// ---- W7: more shared shapes and moves ----
function handshake(t, o) { o.r = { x: Math.sin(t * 8) * 0.16, y: 1.3, z: 0 }; o.turn = 0.2; }
function checks(t, o) { o.l = { x: 0, y: -0.75, z: 0.02 }; o.h.y = 0.3; o.h.x = 0.12 + Math.sin(t * 5) * 0.09; }
function pointBoard(t, o) { o.r = { x: 0, y: 1.25 + Math.sin(t * 4) * 0.08, z: -0.15 }; o.h.y = 0.25; o.turn = 0.12; }
function sketch(t, o) { o.r = { x: Math.sin(t * 6) * 0.25, y: 1.0 + Math.cos(t * 6) * 0.2, z: -0.25 }; o.h.y = -0.15; }
function raiseHand(t, o) { o.r = { x: 0, y: 0, z: -2.5 - Math.sin(t * 7) * 0.1 }; o.jump = Math.abs(Math.sin(t * 7)) * 0.02; o.h.z = 0.06; }
function salute(t, o) { o.r = { x: 0, y: 0.12, z: -0.9 - Math.max(0, Math.sin(t * 1.5)) * 0.06 }; o.h.x = -0.04; o.h.z = 0.04; o.h.y = 0; }
function showWay(t, o) { o.r = { x: 0, y: 0.45, z: -0.15 }; o.turn = -0.35; o.h.y = -0.35 + Math.sin(t * 2) * 0.05; }
function handOnHeart(t, o) { o.r = { x: 0, y: 1.4, z: -0.3 }; o.h.x = 0.1; o.h.z = 0.1 + Math.sin(t * 2) * 0.04; }
function flourish(t, o) { o.r = { x: Math.sin(t * 4) * 0.3, y: 1.0, z: -0.6 - Math.abs(Math.sin(t * 4)) * 0.3 }; o.h.z = Math.sin(t * 4) * 0.08; o.turn = 0.1; }
function useTool(t, o) {
  var k = t % 3;
  if (k < 2) { o.r = { x: Math.sin(t * 8) * 0.3, y: 1.1, z: -0.1 }; o.h.x = 0.15; }
  else thumbs(t, o);
}
function pointChart(t, o, s) {
  o.r = { x: 0, y: 0.2, z: -0.25 }; o.h.y = -0.25; o.turn = -0.15;
  s.chart.visible = true;
  s.bars.forEach(function (b, i) { var k = Math.min(1, Math.max(0.05, t * 1.4 - i * 0.3)) * (1 + i * 0.6); b.scale.y = k; b.position.y = 0.05 * k; });
}
// lifts a prop held in front up to the visitor
function showUp(name, y) {
  return function (t, o, s) { var k = Math.max(0, Math.sin(t * 2.4)); s[name].position.y = y + k * 0.1; o.l.x = -k * 0.3; o.r.x = -k * 0.3; o.h.x = -k * 0.1; };
}
// holds a prop out towards the visitor
function serve(name) {
  return function (t, o, s) { var k = Math.max(0, Math.sin(t * 2)); s[name].position.z = 0.3 + k * 0.08; s[name].position.y = 0.02 + k * 0.05; o.l.x = o.r.x = -k * 0.35; o.turn = 0.1; nod(t, o); };
}
function tablet(s, screen) {
  var g = s.group();
  s.add(g, s.box(0.2, 0.14, 0.012, 0.01), DARK);
  g.userData.screen = s.add(g, s.box(0.18, 0.12, 0.004), screen, 0, 0, 0.007);
  return g;
}
function clipboard(s) {
  var g = s.group();
  s.add(g, s.box(0.16, 0.21, 0.014), '#c98544');
  s.add(g, s.box(0.135, 0.175, 0.006), '#ffffff', 0, -0.006, 0.009);
  s.add(g, s.box(0.06, 0.024, 0.018), '#8d95a5', 0, 0.095, 0.008);
  [0.05, 0.02, -0.01, -0.04].forEach(function (y, i) { s.add(g, s.box(i % 2 ? 0.07 : 0.095, 0.008, 0.004), '#9fb1c4', i % 2 ? -0.012 : 0, y, 0.013); });
  return g;
}
function notepad(s) {
  var g = s.group();
  s.add(g, s.box(0.1, 0.14, 0.012, 0.004), '#f8fafc');
  s.add(g, s.box(0.1, 0.012, 0.016, 0.004), '#1f2937', 0, 0.07, 0);
  for (var i = 0; i < 4; i++) s.add(g, s.box(0.07, 0.004, 0.002), '#94a3b8', 0, 0.035 - i * 0.025, 0.007);
  return g;
}
function pen(p, colour) { p.s.add(p.bones.armR, p.s.cylinder(0.006, 0.003, 0.12, 8), colour || '#1f2937', -0.24, 0, 0.04, 0, 0, 1.2); }
function notebook(p) {
  var s = p.s, g = s.group();
  s.add(g, s.box(0.14, 0.19, 0.016, 0.004), '#7c2d12');
  s.add(g, s.box(0.13, 0.18, 0.012, 0.003), '#fbf6ea', 0.006, 0, 0.004);
  for (var i = 0; i < 5; i++) s.add(g, s.box(0.09, 0.004, 0.002), '#b8c2d3', 0.01, 0.05 - i * 0.025, 0.011);
  held(g, p, 0.21);
  pen(p);
}
function board(p) {
  var s = p.s, b = s.group(), w = '#f4fff9';
  s.add(b, s.box(0.24, 0.17, 0.016, 0.006), '#a86b32');
  s.add(b, s.box(0.215, 0.145, 0.006), '#ffffff', 0, 0, 0.007);
  s.add(b, s.box(0.12, 0.012, 0.004), '#2563eb', -0.03, 0.04, 0.011);
  s.add(b, s.box(0.16, 0.008, 0.004), '#94a3b8', 0, 0.01, 0.011);
  s.add(b, s.box(0.1, 0.008, 0.004), '#94a3b8', -0.03, -0.015, 0.011);
  p.props.dot = s.add(b, s.ball(0.014), '#f59e0b', 0.07, -0.04, 0.012);
  held(b, p, 0.22);
  return w;
}
function pointer(p, len) { p.s.add(p.bones.armR, p.s.cylinder(0.006, 0.009, len, 10), '#1f2937', -0.27, 0, 0.05, 0, 0, 1.35); }
function wrench(p, colour, pipe) {
  var s = p.s, g = s.group();
  s.add(g, s.box(0.16, 0.022, 0.012, 0.005), colour, -0.06, 0, 0);
  if (pipe) {
    s.add(g, s.box(0.05, 0.03, 0.02, 0.006), '#4b5563', -0.15, 0.012, 0);
    s.add(g, s.box(0.012, 0.04, 0.02, 0.004), '#4b5563', -0.17, 0.035, 0);
  } else {
    s.add(g, s.ring(0.022, 0.009), colour, -0.155, 0, 0);
    s.add(g, s.box(0.02, 0.02, 0.014), '#f8fafc', -0.175, 0, 0).visible = false;
  }
  g.position.set(-0.25, 0, 0.04);
  p.bones.armR.add(g);
}
function brush(p, colour, soft) {
  var s = p.s, g = s.group();
  s.add(g, s.cylinder(0.006, 0.005, 0.14, 8), soft ? '#111827' : '#c2410c', 0, 0, 0, 0, 0, Math.PI / 2);
  s.add(g, s.cylinder(0.007, soft ? 0.016 : 0.009, 0.03, 10), soft ? '#f5d0a9' : colour, -0.085, 0, 0, 0, 0, -Math.PI / 2);
  if (soft) s.add(g, s.ball(0.016), colour, -0.1, 0, 0).scale.set(1.4, 1, 1);
  g.position.set(-0.25, 0, 0.04);
  p.bones.armR.add(g);
}
function mic(p, colour) {
  var s = p.s, g = s.group();
  s.add(g, s.cylinder(0.012, 0.009, 0.12, 12), DARK, 0, 0, 0, 0, 0, Math.PI / 2);
  s.add(g, s.ball(0.034), colour, -0.08, 0, 0);
  g.position.set(-0.26, 0, 0.06);
  p.bones.armR.add(g);
}
function parcel(p, z, size) {
  var s = p.s, g = s.group(), w = size || 0.2;
  s.add(g, s.box(w, w * 0.75, w * 0.8, 0.01), '#c98544');
  s.add(g, s.box(w + 0.003, w * 0.12, w * 0.8 + 0.003, 0.002), '#e7c08a');
  s.add(g, s.box(w * 0.4, w * 0.25, 0.002), '#ffffff', w * 0.15, -w * 0.15, w * 0.4 + 0.002);
  g.position.set(0, 0.02, z);
  p.bones.torso.add(g); p.props.box = g;
}
function radio(p) {
  var s = p.s, torso = p.bones.torso;
  s.add(torso, s.box(0.05, 0.08, 0.025, 0.008), '#111827', -0.075, 0.08, 0.13);
  s.add(torso, s.cylinder(0.005, 0.005, 0.05, 6), '#111827', -0.09, 0.14, 0.13);
}
function chart(p) {
  var s = p.s, g = s.group();
  p.props.bars = ['#5eead4', '#2dd4bf', '#0d9488'].map(function (col, i) { return s.add(g, s.box(0.04, 0.1, 0.02, 0.006), col, i * 0.055, 0.05, 0); });
  g.position.set(-0.4, 0.5, 0.05); g.visible = false;
  p.root.add(g); p.props.chart = g;
}
// hats: a plain peaked cap (no badge), a fire helmet, a graduation cap
function cap(colour, peak, band) {
  return function (s) {
    var g = s.group();
    s.add(g, s.cylinder(0.215, 0.205, 0.1, 28), colour, 0, 0.3, 0);
    s.add(g, s.cylinder(0.235, 0.215, 0.04, 28), colour, 0, 0.365, -0.01).scale.z = 1.05;
    s.add(g, s.cylinder(0.217, 0.217, 0.028, 28), band || peak, 0, 0.265, 0);
    s.add(g, s.box(0.3, 0.018, 0.13, 0.008), peak, 0, 0.258, 0.2, 0.25);
    return g;
  };
}
function helmet(s) {
  var g = s.group();
  s.add(g, s.ball(0.235), '#dc2626', 0, 0.285, 0).scale.set(1.08, 0.7, 1.08);
  s.add(g, s.cylinder(0.26, 0.26, 0.016, 32), '#dc2626', 0, 0.265, -0.03).scale.z = 1.1;
  s.add(g, s.box(0.05, 0.08, 0.02, 0.006), '#facc15', 0, 0.33, 0.2, -0.4);
  return g;
}
function mortarboard(s) {
  var g = s.group();
  s.add(g, s.cylinder(0.2, 0.2, 0.08, 28), '#111827', 0, 0.3, 0);
  s.add(g, s.box(0.44, 0.02, 0.44, 0.004), '#111827', 0, 0.35, 0, 0, Math.PI / 4);
  s.add(g, s.ball(0.016), '#f2c14e', 0, 0.365, 0);
  s.add(g, s.cylinder(0.004, 0.004, 0.14, 6), '#f2c14e', 0.15, 0.3, 0.05);
  s.add(g, s.cylinder(0.012, 0.008, 0.035, 8), '#f2c14e', 0.15, 0.22, 0.05);
  return g;
}

export var CHARACTERS = {
  general: { outfit: 'smart', move: wave },

  manager: {
    outfit: 'suit', tint: '#2c3a5e',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.21, 0.15, 0.06, 0.015), '#8a4b22');
      s.add(g, s.box(0.215, 0.016, 0.064), '#5e3013', 0, 0.02, 0);
      s.add(g, s.box(0.03, 0.03, 0.07), '#f2c14e', 0, 0.02, 0);
      s.add(g, s.ring(0.033, 0.008), '#5e3013', 0, 0.09, 0);
      g.position.set(0.2, -0.1, 0.045); g.rotation.set(0, 0.5, 0.45);
      p.bones.armL.add(g);
    },
    // a handshake toward the visitor
    move: function (t, o) { o.r = { x: Math.sin(t * 8) * 0.16, y: 1.3, z: 0 }; o.turn = 0.2; }
  },

  developer: {
    outfit: 'casual', tint: '#3f4c6b', pose: 'hold',
    make: function (p) {
      var s = p.s, g = laptop(s, '#1f3b5c'), sc = g.userData.screen;
      s.add(sc, s.box(0.12, 0.012, 0.002), '#5eead4', -0.03, 0.03, 0.003);
      s.add(sc, s.box(0.16, 0.012, 0.002), '#93c5fd', 0, 0, 0.003);
      s.add(sc, s.box(0.09, 0.012, 0.002), '#fda4af', -0.04, -0.03, 0.003);
      g.position.set(0, -0.005, 0.27);
      p.bones.torso.add(g);
    },
    move: typing
  },

  hacker: {
    outfit: 'casual', tint: '#2c3142', pose: 'hold', hood: true,
    make: function (p) {
      var s = p.s, T = s.T, g = laptop(s, '#10261b'), sh = s.group(), shape = new T.Shape();
      shape.moveTo(0, 0.05); shape.quadraticCurveTo(0.04, 0.045, 0.045, 0.03); shape.lineTo(0.04, -0.01);
      shape.quadraticCurveTo(0.03, -0.04, 0, -0.055); shape.quadraticCurveTo(-0.03, -0.04, -0.04, -0.01);
      shape.lineTo(-0.045, 0.03); shape.quadraticCurveTo(-0.04, 0.045, 0, 0.05);
      p.props.shield = s.add(sh, new T.ExtrudeGeometry(shape, { depth: 0.006, bevelEnabled: false }), '#35d07f');
      s.add(sh, s.box(0.008, 0.024, 0.004), '#ffffff', -0.009, -0.006, 0.008, 0, 0, 0.75);
      s.add(sh, s.box(0.008, 0.042, 0.004), '#ffffff', 0.009, 0, 0.008, 0, 0, -0.6);
      sh.position.z = 0.003; g.userData.screen.add(sh);
      g.position.set(0, -0.005, 0.27);
      p.bones.torso.add(g);
    },
    move: function (t, o, s) {
      typing(t, o);
      s.shield.material.emissive.set('#35d07f').multiplyScalar(0.4 + Math.sin(t * 5) * 0.4);
    },
    rest: function (s) { s.shield.material.emissive.set(0); }
  },

  accountant: {
    outfit: 'suit', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, c = s.group();
      s.add(c, s.box(0.1, 0.15, 0.02, 0.008), '#3a3f4b');
      s.add(c, s.box(0.08, 0.035, 0.006), '#b7e4c7', 0, 0.045, 0.011);
      for (var i = 0; i < 9; i++) s.add(c, s.box(0.018, 0.016, 0.006), i === 8 ? '#f59e0b' : '#e5e7eb', (i % 3 - 1) * 0.025, -0.005 - Math.floor(i / 3) * 0.022, 0.011);
      held(c, p);
      // the rising chart beside the shoulder: three bars that grow
      var chart = s.group();
      p.props.bars = ['#5eead4', '#2dd4bf', '#0d9488'].map(function (col, i) { return s.add(chart, s.box(0.04, 0.1, 0.02, 0.006), col, i * 0.055, 0.05, 0); });
      chart.position.set(-0.4, 0.5, 0.05); chart.visible = false;
      p.root.add(chart); p.props.chart = chart;
    },
    // points up at a rising chart
    move: function (t, o, s) {
      o.r = { x: 0, y: 0.2, z: -0.25 }; o.h.y = -0.25; o.turn = -0.15;
      s.chart.visible = true;
      s.bars.forEach(function (b, i) { var k = Math.min(1, Math.max(0.05, t * 1.4 - i * 0.3)) * (1 + i * 0.6); b.scale.y = k; b.position.y = 0.05 * k; });
    },
    rest: function (s) { s.chart.visible = false; }
  },

  lawyer: {
    outfit: 'suit', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group(), cover = s.group();
      s.add(g, s.box(0.15, 0.025, 0.2, 0.006), '#7f1d1d');
      s.add(g, s.box(0.135, 0.02, 0.19, 0.003), '#fbf6ea', 0, 0.008, 0);
      s.add(cover, s.box(0.15, 0.008, 0.2, 0.004), '#7f1d1d', 0.075, 0, 0);
      s.add(cover, s.box(0.05, 0.002, 0.05), '#f2c14e', 0.075, 0.005, 0);
      cover.position.set(-0.075, 0.016, 0); g.add(cover); p.props.cover = cover;
      g.position.set(0, 0.03, 0.27); g.rotation.x = 0.5;
      p.bones.torso.add(g);
    },
    // opens the law book
    move: function (t, o, s) { s.cover.rotation.z = Math.min(1, t * 1.2) * 2.6; o.h.x = 0.2; },
    rest: function (s) { s.cover.rotation.z = 0; }
  },

  doctor: {
    outfit: 'coat', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, torso = p.bones.torso, g = s.group();
      s.add(torso, s.ring(0.1, 0.011), DARK, 0, 0.155, 0.03, Math.PI / 2 - 0.25);
      s.add(torso, s.cylinder(0.0085, 0.0085, 0.1, 8), DARK, 0.055, 0.095, 0.13);
      s.add(torso, s.cylinder(0.024, 0.024, 0.014), '#c9ced9', 0.055, 0.045, 0.134, Math.PI / 2);
      s.add(g, s.box(0.16, 0.21, 0.014), '#c98544');
      s.add(g, s.box(0.135, 0.175, 0.006), '#ffffff', 0, -0.006, 0.009);
      s.add(g, s.box(0.06, 0.024, 0.018), '#8d95a5', 0, 0.095, 0.008);
      [0.05, 0.02, -0.01, -0.04].forEach(function (y, i) { s.add(g, s.box(i % 2 ? 0.07 : 0.095, 0.008, 0.004), i ? '#9fb1c4' : '#e23b3b', i % 2 ? -0.012 : 0, y, 0.013); });
      held(g, p);
    },
    // checks the clipboard and nods
    move: function (t, o) { o.l = { x: 0, y: -0.75, z: 0.02 }; o.h.y = 0.3; o.h.x = 0.12 + Math.sin(t * 5) * 0.09; }
  },

  teacher: {
    outfit: 'smart', tint: '#3f4c6b', pose: 'left',
    make: function (p) {
      var s = p.s, b = s.group(), w = '#f4fff9';
      s.add(b, s.box(0.24, 0.17, 0.016, 0.006), '#a86b32');
      s.add(b, s.box(0.215, 0.145, 0.006), '#1f5c4a', 0, 0, 0.007);
      s.add(b, s.box(0.07, 0.01, 0.004), w, -0.05, 0.035, 0.011);
      s.add(b, s.box(0.01, 0.07, 0.004), w, -0.05, 0.035, 0.011);
      s.add(b, s.box(0.06, 0.01, 0.004), w, 0.05, 0.045, 0.011);
      s.add(b, s.box(0.06, 0.01, 0.004), w, 0.05, 0.025, 0.011);
      s.add(b, s.box(0.16, 0.008, 0.004), w, 0, -0.03, 0.011);
      held(b, p, 0.22);
      s.add(p.bones.armR, s.cylinder(0.006, 0.009, 0.28, 10), '#a86b32', -0.27, 0, 0.05, 0, 0, 1.35);
    },
    // points at the small board
    move: function (t, o) { o.r = { x: 0, y: 1.25 + Math.sin(t * 4) * 0.08, z: -0.15 }; o.h.y = 0.25; o.turn = 0.12; }
  },

  tutor: {
    outfit: 'casual', tint: '#4b5d3a', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      var side = function (x) {
        var h = s.group();
        s.add(h, s.box(0.12, 0.17, 0.008, 0.003), '#2563c9', 0.06 * x, 0, 0);
        s.add(h, s.box(0.11, 0.16, 0.012, 0.003), '#fbf6ea', 0.058 * x, 0, 0.008);
        for (var i = 0; i < 4; i++) s.add(h, s.box(0.075, 0.006, 0.002), '#b8c2d3', 0.058 * x, 0.05 - i * 0.03, 0.015);
        h.rotation.y = -0.25 * x; g.add(h);
        return h;
      };
      side(-1); p.props.page = side(1);
      g.position.set(0, 0.05, 0.27); g.rotation.x = -0.6;
      p.bones.torso.add(g);
    },
    // reads, turns a page and nods
    move: function (t, o, s) { s.page.rotation.y = -0.25 - Math.max(0, Math.sin(t * 1.6)) * 2.6; nod(t, o); o.h.x += 0.15; },
    rest: function (s) { s.page.rotation.y = -0.25; }
  },

  engineer: {
    outfit: 'hivis', tint: '#e5e7eb', pose: 'hold', hat: hardHat,
    make: function (p) {
      var s = p.s, g = s.group(), w = '#dbe9ff';
      s.add(g, s.box(0.32, 0.19, 0.008, 0.004), '#2563c9');
      [[0, -0.06, 0.24, 0.006], [-0.09, -0.02, 0.006, 0.085], [0.09, -0.02, 0.006, 0.085], [0, 0.022, 0.186, 0.006]].forEach(function (q) {
        s.add(g, s.box(q[2], q[3], 0.004, 0.001), w, q[0], q[1], 0.006);
      });
      [-0.163, 0.163].forEach(function (x) { s.add(g, s.cylinder(0.013, 0.013, 0.195), '#3b7be0', x, 0, 0); });
      g.position.set(0, 0.06, 0.29); g.rotation.x = -0.25;
      p.bones.torso.add(g); p.props.plan = g;
    },
    // unrolls the blueprint and shows it
    move: function (t, o, s) { s.plan.scale.x = 0.2 + 0.8 * Math.min(1, t * 1.2); o.h.x = 0.1; o.h.z = Math.sin(t * 3) * 0.06; },
    rest: function (s) { s.plan.scale.x = 1; }
  },

  agent: {
    outfit: 'suit', tint: '#3f4c6b',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.ring(0.022, 0.005), '#c9ced9');
      [0, 1].forEach(function (i) {
        var k = s.group(), c = i ? '#f2c14e' : '#c9ced9';
        s.add(k, s.cylinder(0.014, 0.014, 0.008), c, 0, 0, 0, Math.PI / 2);
        s.add(k, s.box(0.01, 0.05, 0.006), c, 0, -0.035, 0);
        k.position.set(i ? 0.012 : -0.012, -0.03, 0); k.rotation.z = i ? -0.3 : 0.3; g.add(k);
      });
      s.add(g, s.box(0.05, 0.035, 0.006, 0.004), '#ef4444', 0, 0.04, 0);
      g.position.set(-0.24, -0.02, 0.03);
      p.bones.armR.add(g); p.props.keys = g;
    },
    // holds out the keys to the visitor
    move: function (t, o, s) { o.r = { x: 0, y: 1.2, z: -0.1 }; s.keys.rotation.z = Math.sin(t * 10) * 0.25; o.turn = 0.15; },
    rest: function (s) { s.keys.rotation.z = 0; }
  },

  salesperson: {
    outfit: 'suit', tint: '#1e3a5f', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.07, 0.13, 0.012, 0.01), '#1f2430');
      s.add(g, s.box(0.06, 0.11, 0.004), '#60a5fa', 0, 0, 0.007);
      held(g, p, 0.21);
    },
    move: thumbs
  },

  designer: {
    outfit: 'casual', tint: '#5b4636', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.2, 0.14, 0.012, 0.01), DARK);
      s.add(g, s.box(0.18, 0.12, 0.004), '#f8fafc', 0, 0, 0.007);
      s.add(g, s.ring(0.03, 0.006), '#f472b6', -0.03, 0.01, 0.01);
      s.add(g, s.box(0.06, 0.008, 0.004), '#60a5fa', 0.04, -0.02, 0.01, 0, 0, 0.5);
      held(g, p, 0.22);
      s.add(p.bones.armR, s.cylinder(0.006, 0.003, 0.12, 8), '#f472b6', -0.24, 0, 0.04, 0, 0, 1.2);
    },
    // sketches in the air
    move: function (t, o) { o.r = { x: Math.sin(t * 6) * 0.25, y: 1.0 + Math.cos(t * 6) * 0.2, z: -0.25 }; o.h.y = -0.15; }
  },

  photographer: {
    outfit: 'casual', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.16, 0.1, 0.07, 0.012), '#1f2430');
      s.add(g, s.cylinder(0.035, 0.035, 0.06, 24), '#3a3f4b', 0, 0, 0.06, Math.PI / 2);
      s.add(g, s.cylinder(0.026, 0.026, 0.004, 24), '#7dd3fc', 0, 0, 0.092, Math.PI / 2);
      s.add(g, s.box(0.035, 0.02, 0.04, 0.004), '#3a3f4b', -0.045, 0.06, 0);
      p.props.flash = s.add(g, s.box(0.03, 0.015, 0.01, 0.003), '#f8fafc', 0.05, 0.035, 0.036);
      g.position.set(0, 0.08, 0.26);
      p.bones.torso.add(g); p.props.cam = g;
    },
    // aims the camera and takes a picture: a small flash
    move: function (t, o, s) {
      var k = t % 1.6;
      o.l.x = -0.35; o.r.x = -0.35; s.cam.position.y = 0.08 + Math.min(1, t * 2) * 0.1;
      s.flash.material.emissive.set(k > 1.1 && k < 1.25 ? '#ffffff' : '#000000');
    },
    rest: function (s) { s.cam.position.y = 0.08; s.flash.material.emissive.set(0); }
  },

  guitarist: {
    outfit: 'casual', tint: '#1f2937',
    make: function (p) {
      var s = p.s, g = s.group(), wood = '#c2410c';
      s.add(g, s.cylinder(0.085, 0.085, 0.04, 28), wood, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.07, 0.07, 0.04, 28), wood, 0.09, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.025, 0.025, 0.042, 20), '#1f1a17', 0.03, 0, 0.002, Math.PI / 2);
      s.add(g, s.box(0.26, 0.03, 0.02), '#5b3a1e', 0.26, 0, 0.005);
      s.add(g, s.box(0.05, 0.04, 0.02, 0.006), '#3a2614', 0.41, 0, 0.005);
      for (var i = 0; i < 3; i++) s.add(g, s.box(0.34, 0.002, 0.002), '#e5e7eb', 0.22, (i - 1) * 0.008, 0.024);
      g.position.set(-0.02, 0.02, 0.16); g.rotation.z = 0.45;
      p.bones.torso.add(g);
    },
    pose: 'guitar',
    // a short performance, no sound
    move: function (t, o) { o.r.x = Math.sin(t * 14) * 0.18; o.h.x = Math.abs(Math.sin(t * 5)) * 0.15; o.h.z = Math.sin(t * 2.5) * 0.1; }
  },

  footballer: {
    outfit: 'sport', tint: '#f4f6f8',
    make: function (p) {
      var s = p.s, T = s.T, b = s.group(), v = new T.IcosahedronGeometry(1).attributes.position, seen = {};
      s.add(b, s.ball(0.07), '#ffffff');
      for (var i = 0; i < v.count; i++) {
        var q = new T.Vector3().fromBufferAttribute(v, i), k = q.toArray().map(function (n) { return n.toFixed(2); }).join();
        if (seen[k]) continue;
        seen[k] = 1;
        var m = s.add(b, s.cylinder(0.025, 0.025, 0.005, 5), '#1d1a2b');
        m.position.copy(q).multiplyScalar(0.069);
        m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), q);
      }
      b.position.set(-0.3, 0.07, 0.17);
      p.root.add(b); p.props.ball = b;
    },
    // keeps the ball up
    move: function (t, o, s) {
      var h = Math.abs(Math.sin(t * 4.5));
      s.ball.position.y = 0.07 + h * 0.2; s.ball.rotation.x = t * 3; o.h.x = 0.1 - h * 0.15; o.h.y = -0.3;
    },
    rest: function (s) { s.ball.position.y = 0.07; }
  },

  chess: {
    outfit: 'smart', tint: '#27406e', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.36, 0.022, 0.26), '#6b4226');
      for (var i = 0; i < 8; i++) for (var j = 0; j < 8; j++) s.add(g, new s.T.BoxGeometry(0.041, 0.006, 0.029), (i + j) % 2 ? '#7d4f2c' : '#f6e6c8', (i - 3.5) * 0.041, 0.013, (j - 3.5) * 0.029);
      var piece = function (i, j, c, h) {
        var q = s.group();
        s.add(q, s.cylinder(0.012, 0.016, 0.012), c, 0, 0.006);
        s.add(q, s.cylinder(0.006, 0.011, h), c, 0, h / 2 + 0.01);
        s.add(q, s.ball(0.011), c, 0, h + 0.016);
        q.position.set((i - 3.5) * 0.041, 0.016, (j - 3.5) * 0.029); g.add(q);
        return q;
      };
      [0, 2, 3, 5, 7].forEach(function (i) { piece(i, 1, '#2a1c16', 0.03); });
      [1, 2, 4, 6].forEach(function (i) { piece(i, 6, '#fffaf0', 0.03); });
      piece(4, 0, '#2a1c16', 0.055); piece(3, 7, '#fffaf0', 0.055);
      p.props.piece = piece(5, 5, '#e23b3b', 0.045);
      g.position.set(0, 0.03, 0.32); g.rotation.x = 0.3;
      p.bones.torso.add(g);
    },
    // moves a piece
    move: function (t, o, s) {
      var k = (Math.sin(t * 2.2 - 1.5) + 1) / 2;
      s.piece.position.y = 0.016 + Math.sin(k * Math.PI) * 0.07; s.piece.position.z = (1.5 - k * 2) * 0.029;
      o.r.x = -Math.sin(k * Math.PI) * 0.35; o.h.x = 0.18;
    },
    rest: function (s) { s.piece.position.set(1.5 * 0.041, 0.016, 1.5 * 0.029); }
  },

  chef: {
    outfit: 'chef', tint: DARK, hat: chefHat, pose: 'hold',
    make: function (p) {
      var s = p.s, pan = s.group(), egg = s.group();
      s.add(p.bones.torso, s.box(0.16, 0.04, 0.03, 0.012), DARK, 0, 0.17, 0.1).userData.colour = true;
      s.add(pan, s.cylinder(0.08, 0.07, 0.025, 28), DARK);
      s.add(pan, s.box(0.14, 0.014, 0.022, 0.006), '#3a2614', 0.15, 0.004, 0);
      s.add(egg, s.cylinder(0.05, 0.05, 0.008, 24), '#ffffff');
      s.add(egg, s.ball(0.02), '#fbbf24', 0, 0.006, 0);
      egg.position.y = 0.016; pan.add(egg); p.props.egg = egg;
      pan.position.set(-0.06, 0.03, 0.3);
      p.bones.torso.add(pan); p.props.pan = pan;
    },
    // flips what's in the pan
    move: function (t, o, s) {
      var k = Math.min(1, (t % 1.4) / 1.4 * 1.4);
      s.pan.position.y = 0.03 + Math.sin(k * Math.PI) * 0.03; o.l.x = o.r.x = -Math.sin(k * Math.PI) * 0.15; o.h.x = -0.1;
      s.egg.position.y = 0.016 + Math.sin(k * Math.PI) * 0.16; s.egg.rotation.z = k * Math.PI * 2;
    },
    rest: function (s) { s.egg.position.y = 0.016; s.egg.rotation.z = 0; }
  },

  farmer: {
    outfit: 'overalls', tint: '#3f5f8f', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.12, 0.1, 0.09, 24), '#b7793b');
      s.add(g, s.cylinder(0.122, 0.122, 0.012, 24), '#8a5a2b', 0, 0.045, 0);
      [['#ef4444', -0.04, 0.02], ['#f97316', 0.04, -0.02], ['#22c55e', 0, 0.045], ['#ef4444', 0.05, 0.04]].forEach(function (v) {
        s.add(g, s.ball(0.035), v[0], v[1], 0.06, v[2]);
      });
      s.add(g, new s.T.TorusGeometry(0.11, 0.008, 8, 24, Math.PI), '#8a5a2b', 0, 0.05, 0, 0, Math.PI / 2, 0);
      g.position.set(0, -0.04, 0.27);
      p.bones.torso.add(g); p.props.basket = g;
    },
    // lifts the basket to show the harvest
    move: function (t, o, s) {
      var k = Math.max(0, Math.sin(t * 2.4));
      s.basket.position.y = -0.04 + k * 0.1; o.l.x = -k * 0.3; o.r.x = -k * 0.3; o.h.x = -k * 0.1;
    },
    rest: function (s) { s.basket.position.y = -0.04; }
  },

  uni_student: {
    outfit: 'casual', tint: '#2d3a66', pose: 'left',
    make: function (p) {
      var s = p.s, bag = s.group(), b = s.group();
      s.add(bag, s.box(0.25, 0.27, 0.12, 0.05), '#2f6fdb', 0, 0.1, -0.17);
      s.add(bag, s.box(0.18, 0.11, 0.05, 0.02), '#1f4fa8', 0, 0.05, -0.24);
      [-0.075, 0.075].forEach(function (x) { s.add(bag, s.box(0.03, 0.19, 0.02), '#1f4fa8', x, 0.07, 0.125); });
      p.bones.torso.add(bag);
      s.add(b, s.box(0.13, 0.035, 0.17), '#19a69a');
      s.add(b, s.box(0.12, 0.03, 0.16), '#fff4dc', 0, 0.033, 0);
      s.add(b, s.box(0.13, 0.02, 0.17), '#e2543f', 0, 0.058, 0);
      b.position.set(0.185, 0, 0.07);
      p.bones.armL.add(b);
    },
    // raises a hand
    move: function (t, o) { o.r = { x: 0, y: 0, z: -2.5 - Math.sin(t * 7) * 0.1 }; o.jump = Math.abs(Math.sin(t * 7)) * 0.02; o.h.z = 0.06; }
  },

  gamer: {
    outfit: 'casual', tint: '#4a3f8f', pose: 'hold',
    make: function (p) {
      var s = p.s, head = p.bones.head, g = s.group();
      s.add(head, new s.T.TorusGeometry(0.21, 0.016, 10, 28, Math.PI), '#22212b', 0, 0.16, 0).scale.y = 1.1;
      [-1, 1].forEach(function (x) {
        s.add(head, s.cylinder(0.06, 0.06, 0.045), '#22212b', x * 0.21, 0.13, 0, 0, 0, Math.PI / 2);
        s.add(head, s.cylinder(0.04, 0.04, 0.05), '#38e0c8', x * 0.215, 0.13, 0, 0, 0, Math.PI / 2);
      });
      s.add(g, s.box(0.19, 0.075, 0.045, 0.02), '#ffffff');
      [-1, 1].forEach(function (x) { s.add(g, s.box(0.06, 0.1, 0.045, 0.02), '#ffffff', x * 0.085, -0.025, 0, 0, 0, x * 0.3); });
      s.add(g, s.box(0.036, 0.011, 0.01), '#22212b', -0.06, 0.01, 0.024);
      s.add(g, s.box(0.011, 0.036, 0.01), '#22212b', -0.06, 0.01, 0.024);
      [['#ff5fa2', 0.05, 0.01], ['#38e0c8', 0.07, 0.01], ['#ffc93c', 0.06, 0.022], ['#5b8cff', 0.06, -0.002]].forEach(function (b) {
        s.add(g, s.ball(0.0075), b[0], b[1], b[2], 0.024);
      });
      g.position.set(0, 0.055, 0.3);
      p.bones.torso.add(g); p.props.pad = g;
    },
    // plays, then celebrates a win
    move: function (t, o, s) {
      var k = t % 3, play = k < 2.2;
      s.pad.rotation.z = play ? Math.sin(t * 6) * 0.25 : 0; o.h.z = play ? Math.sin(t * 6) * 0.1 : 0;
      o.jump = play ? 0 : Math.sin((k - 2.2) / 0.8 * Math.PI) * 0.1;
    },
    rest: function (s) { s.pad.rotation.z = 0; }
  },

  electrician: {
    outfit: 'overalls', tint: '#1e3a5f', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.018, 0.018, 0.09, 12), '#facc15', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.005, 0.003, 0.08, 8), '#c9ced9', -0.08, 0, 0, 0, 0, Math.PI / 2);
      p.props.tip = s.add(g, s.ball(0.008), '#ef4444', 0.05, 0, 0);
      g.position.set(-0.24, 0, 0.04);
      p.bones.armR.add(g);
    },
    // tests, then a thumbs up
    move: function (t, o, s) {
      var k = t % 3;
      if (k < 1.8) { o.r = { x: 0, y: 1.1, z: -0.05 }; o.h.x = 0.12; s.tip.material.emissive.set(k % 0.4 < 0.2 ? '#ef4444' : '#000000'); }
      else { thumbs(t, o); s.tip.material.emissive.set(0); }
    },
    rest: function (s) { s.tip.material.emissive.set(0); }
  },

  driver: {
    outfit: 'smart', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.ring(0.11, 0.016), '#22212b');
      s.add(g, s.cylinder(0.03, 0.03, 0.03, 20), '#3a3f4b', 0, 0, 0, Math.PI / 2);
      [0, 2.1, 4.2].forEach(function (a) { s.add(g, s.box(0.1, 0.014, 0.01), '#3a3f4b', Math.cos(a) * 0.05, Math.sin(a) * 0.05, 0, 0, 0, a); });
      g.position.set(0, 0.06, 0.28);
      p.bones.torso.add(g); p.props.wheel = g;
    },
    // turns the wheel
    move: function (t, o, s) { var a = Math.sin(t * 2.2) * 0.8; s.wheel.rotation.z = a; o.l.x = a * 0.2; o.r.x = -a * 0.2; o.h.z = -a * 0.08; },
    rest: function (s) { s.wheel.rotation.z = 0; }
  },

  hairdresser: {
    outfit: 'apron', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group(), comb = s.group();
      apron(s, p);
      var blade = function (r) {
        var b = s.group();
        s.add(b, s.box(0.1, 0.012, 0.004, 0.002), '#d1d5db', -0.05, 0, 0);
        s.add(b, s.ring(0.016, 0.004), '#ef4444', 0.02, r * 0.012, 0);
        g.add(b);
        return b;
      };
      p.props.a = blade(1); p.props.b = blade(-1);
      g.position.set(-0.27, 0.02, 0); g.rotation.z = -1.2;
      p.bones.armR.add(g);
      s.add(comb, s.box(0.1, 0.014, 0.005), '#111827');
      for (var i = 0; i < 9; i++) s.add(comb, s.box(0.004, 0.02, 0.004), '#111827', -0.04 + i * 0.01, -0.016, 0);
      comb.position.set(0.25, 0.03, 0); comb.rotation.z = 1.3;
      p.bones.armL.add(comb);
    },
    // snips with a flourish
    move: function (t, o, s) {
      var c = Math.abs(Math.sin(t * 10)) * 0.35;
      s.a.rotation.z = c; s.b.rotation.z = -c;
      o.r = { x: Math.sin(t * 3) * 0.2, y: 1.0, z: -0.45 }; o.h.z = Math.sin(t * 3) * 0.08;
    },
    rest: function (s) { s.a.rotation.z = 0; s.b.rotation.z = 0; }
  },

  shop_owner: {
    outfit: 'apron', tint: '#7c2d12', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      apron(s, p);
      [['OPEN', '#16a34a', 0.006], ['CLOSED', '#dc2626', -0.006]].forEach(function (side, i) {
        var m = s.add(g, new s.T.PlaneGeometry(0.22, 0.11), '#ffffff', 0, 0, side[2], 0, i ? Math.PI : 0, 0);
        m.material.map = sign(s.T, side[0], side[1]);
      });
      s.add(g, s.box(0.235, 0.125, 0.008, 0.006), '#8a5a2b');
      s.add(g, s.cylinder(0.003, 0.003, 0.12, 6), '#9ca3af', -0.07, 0.11, 0, 0, 0, -0.5);
      s.add(g, s.cylinder(0.003, 0.003, 0.12, 6), '#9ca3af', 0.07, 0.11, 0, 0, 0, 0.5);
      g.position.set(0, 0.08, 0.27);
      p.bones.torso.add(g); p.props.sign = g;
    },
    // turns the sign around
    move: function (t, o, s) { var k = t % 3.2; s.sign.rotation.y = k < 1.6 ? Math.min(1, k * 1.5) * Math.PI * 2 : 0; nod(t, o); },
    rest: function (s) { s.sign.rotation.y = 0; }
  },

  civil_servant: {
    outfit: 'smart', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.17, 0.22, 0.02, 0.004), '#1d4ed8');
      s.add(g, s.box(0.15, 0.2, 0.012, 0.002), '#ffffff', 0.006, 0.008, 0.006);
      s.add(g, s.box(0.17, 0.22, 0.004, 0.002), '#2563eb', 0, 0, 0.014);
      held(g, p);
    },
    move: function (t, o) { nod(t, o); o.h.y = 0.12; }
  },

  scientist: {
    outfit: 'coat', tint: '#334155', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group(), glass = function (m) { m.material.transparent = true; m.material.opacity = 0.5; return m; };
      glass(s.add(g, s.cylinder(0.025, 0.07, 0.11, 24), '#e0f2fe', 0, 0.055, 0));
      glass(s.add(g, s.cylinder(0.022, 0.022, 0.05, 16), '#e0f2fe', 0, 0.13, 0));
      s.add(g, s.cylinder(0.05, 0.066, 0.05, 24), '#a855f7', 0, 0.026, 0);
      p.props.bubble = s.add(g, s.ball(0.012), '#d8b4fe', 0, 0.07, 0);
      g.position.set(0, -0.02, 0.27);
      p.bones.torso.add(g); p.props.flask = g;
      glass(s.add(p.bones.head, s.box(0.3, 0.06, 0.02, 0.012), '#bae6fd', 0, 0.1, 0.205));    // safety glasses
    },
    // looks closely at the flask
    move: function (t, o, s) {
      var k = Math.min(1, t * 1.5);
      s.flask.position.y = -0.02 + k * 0.12; o.l.x = -k * 0.4; o.r.x = -k * 0.4;
      o.h.x = 0.15; o.h.z = Math.sin(t * 2) * 0.1; s.bubble.position.y = 0.04 + (t * 0.08) % 0.08;
    },
    rest: function (s) { s.flask.position.y = -0.02; s.bubble.position.y = 0.07; }
  },

  tour_guide: {
    outfit: 'casual', tint: '#4b5d3a', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.006, 0.006, 0.34, 8), '#8a5a2b', 0, 0.12, 0);
      var flag = s.add(g, s.box(0.12, 0.08, 0.004, 0.002), DARK, -0.06, 0.25, 0);
      flag.userData.colour = true;
      g.position.set(-0.24, 0, 0);
      p.bones.armR.add(g); p.props.flag = flag;
    },
    // shows the way
    move: function (t, o, s) { o.r = { x: 0, y: 0.45, z: -0.15 }; o.turn = -0.35; o.h.y = -0.35; s.flag.rotation.y = Math.sin(t * 6) * 0.3; },
    rest: function (s) { s.flag.rotation.y = 0; }
  },

  volunteer: {
    outfit: 'casual', tint: '#4b5d3a', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group(), heart = new s.T.Shape();
      heart.moveTo(0, -0.05); heart.bezierCurveTo(-0.07, -0.005, -0.055, 0.05, 0, 0.022);
      heart.bezierCurveTo(0.055, 0.05, 0.07, -0.005, 0, -0.05);
      s.add(g, s.box(0.16, 0.14, 0.01, 0.01), '#ffffff');
      s.add(g, new s.T.ExtrudeGeometry(heart, { depth: 0.008, bevelEnabled: false }), '#ef4444', 0, 0.005, 0.005);
      held(g, p, 0.21);
    },
    // a hand on the heart
    move: function (t, o) { o.r = { x: 0, y: 1.4, z: -0.3 }; o.h.x = 0.1; o.h.z = 0.1 + Math.sin(t * 2) * 0.04; }
  },

  homemaker: {
    outfit: 'casual', tint: '#5b4636', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.14, 0.1, 0.12, 0.006), '#fef3c7', 0, 0.05, 0);
      s.add(g, new s.T.CylinderGeometry(0.1, 0.1, 0.16, 3), '#dc2626', 0, 0.125, 0, 0, 0, Math.PI / 2).scale.set(0.7, 1, 1);
      s.add(g, s.box(0.035, 0.06, 0.004), '#92400e', 0, 0.03, 0.062);
      s.add(g, s.box(0.03, 0.03, 0.004), '#7dd3fc', 0.045, 0.06, 0.062);
      g.position.set(0, 0, 0.27);
      p.bones.torso.add(g); p.props.house = g;
    },
    // shows the house with a friendly nod
    move: function (t, o, s) { s.house.position.y = Math.max(0, Math.sin(t * 2)) * 0.06; nod(t, o); },
    rest: function (s) { s.house.position.y = 0; }
  },
  // ---------------- W7: the other 61 characters ----------------

  founder: {
    outfit: 'smart', tint: '#334155', pose: 'left',
    make: function (p) { held(tablet(p.s, '#0f766e'), p, 0.21); },
    move: handshake
  },

  admin_hr: {
    outfit: 'smart', tint: '#4b5563', pose: 'left',
    make: function (p) { held(clipboard(p.s), p); },
    move: handshake
  },

  data_ai: {
    outfit: 'smart', tint: '#27406e', pose: 'hold',
    make: function (p) {
      var s = p.s, g = tablet(s, '#0b1220'), sc = g.userData.screen;
      p.props.bars = [0.05, 0.08, 0.06, 0.1].map(function (h, i) { return s.add(sc, s.box(0.022, h, 0.003, 0.002), i === 3 ? '#f59e0b' : '#5eead4', -0.06 + i * 0.04, -0.035 + h / 2, 0.003); });
      s.add(sc, s.box(0.15, 0.004, 0.002), '#94a3b8', 0, -0.037, 0.003);
      g.position.set(0, 0.05, 0.27); g.rotation.x = -0.35;
      p.bones.torso.add(g);
    },
    // taps the screen, and the chart moves
    move: function (t, o, s) {
      typing(t, o);
      s.bars.forEach(function (b, i) { b.scale.y = 0.7 + Math.abs(Math.sin(t * 3 + i)) * 0.5; });
    },
    rest: function (s) { s.bars.forEach(function (b) { b.scale.y = 1; }); }
  },

  it_support: {
    outfit: 'casual', tint: '#334155', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.ring(0.06, 0.009), '#2563eb', 0, 0, 0, 0, 0.3);
      s.add(g, s.ring(0.05, 0.009), '#2563eb', 0.01, 0, 0.01, 0, -0.2);
      var plug = s.group();
      s.add(plug, s.box(0.03, 0.045, 0.022, 0.005), '#e5e7eb');
      s.add(plug, s.box(0.02, 0.012, 0.016, 0.002), '#facc15', 0, 0.028, 0);
      plug.position.set(0.09, 0.03, 0.02); g.add(plug); p.props.plug = plug;
      g.position.set(0, 0.02, 0.28);
      p.bones.torso.add(g);
    },
    // plugs the cable in and taps
    move: function (t, o, s) { typing(t, o); s.plug.position.y = 0.03 + Math.abs(Math.sin(t * 3)) * 0.03; },
    rest: function (s) { s.plug.position.y = 0.03; }
  },

  banker: {
    outfit: 'suit', tint: '#1e3a5f', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.17, 0.22, 0.02, 0.004), '#0f766e');
      s.add(g, s.box(0.15, 0.2, 0.012, 0.002), '#ffffff', 0.006, 0.008, 0.006);
      s.add(g, s.box(0.17, 0.22, 0.004, 0.002), '#14b8a6', 0, 0, 0.014);
      held(g, p);
      chart(p);
    },
    move: pointChart,
    rest: function (s) { s.chart.visible = false; }
  },

  judge: {
    outfit: 'suit', tint: '#111827', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group(), block = s.group();
      s.add(g, s.cylinder(0.009, 0.009, 0.16, 10), '#7c4a21', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.026, 0.026, 0.07, 16), '#5e3013', -0.08, 0, 0);
      s.add(g, s.cylinder(0.028, 0.028, 0.012, 16), '#f2c14e', -0.08, 0.03, 0);
      s.add(g, s.cylinder(0.028, 0.028, 0.012, 16), '#f2c14e', -0.08, -0.03, 0);
      g.position.set(-0.27, 0, 0.04);
      p.bones.armR.add(g); p.props.gavel = g;
      s.add(block, s.cylinder(0.06, 0.065, 0.03, 24), '#5e3013');
      block.position.set(0.2, 0.03, 0.09);
      p.bones.armL.add(block);
    },
    // taps the gavel
    move: function (t, o) { var k = Math.abs(Math.sin(t * 5)); o.r = { x: 0, y: 1.1, z: -0.2 - k * 0.4 }; o.h.x = 0.15; }
  },

  notary: {
    outfit: 'suit', tint: '#334155', pose: 'hold',
    make: function (p) {
      var s = p.s, paper = s.group(), stamp = s.group();
      s.add(paper, s.box(0.2, 0.006, 0.26, 0.002), '#fbf6ea');
      for (var i = 0; i < 5; i++) s.add(paper, s.box(0.13, 0.002, 0.008), '#b8c2d3', -0.01, 0.004, -0.09 + i * 0.03);
      p.props.mark = s.add(paper, s.cylinder(0.03, 0.03, 0.002, 24), '#dc2626', 0.04, 0.004, 0.08);
      p.props.mark.visible = false;
      paper.position.set(0, -0.02, 0.29);
      p.bones.torso.add(paper);
      s.add(stamp, s.cylinder(0.014, 0.018, 0.07, 12), '#3a2614', 0, 0.05, 0);
      s.add(stamp, s.ball(0.022), '#3a2614', 0, 0.09, 0);
      s.add(stamp, s.cylinder(0.034, 0.034, 0.02, 20), '#1f2937', 0, 0.01, 0);
      stamp.position.set(0.04, 0.02, 0.37);
      p.bones.torso.add(stamp); p.props.stamp = stamp;
    },
    // stamps the paper
    move: function (t, o, s) {
      var k = Math.abs(Math.sin(t * 3));
      s.stamp.position.y = 0.0 + k * 0.08; o.r.x = -k * 0.25; o.h.x = 0.25;
      if (t > 0.6) s.mark.visible = true;
    },
    rest: function (s) { s.stamp.position.y = 0.02; s.mark.visible = false; }
  },

  nurse: {
    outfit: 'uniform', tint: '#5eb5c9', pose: 'left',
    make: function (p) { held(clipboard(p.s), p); },
    move: checks
  },

  dentist: {
    outfit: 'coat', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.1, 0.07, 0.07, 0.03), '#ffffff', 0, 0.03, 0);
      [-1, 1].forEach(function (x) { s.add(g, s.cylinder(0.016, 0.008, 0.06, 10), '#ffffff', x * 0.025, -0.025, 0, 0, 0, x * 0.15); });
      s.add(g, s.ball(0.012), '#7dd3fc', 0.025, 0.05, 0.03);
      g.scale.setScalar(1.45);
      held(g, p, 0.22);
    },
    move: checks
  },

  pharmacist: {
    outfit: 'coat', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.04, 0.04, 0.1, 20), '#f97316', 0, 0, 0).material.opacity = 1;
      s.add(g, s.cylinder(0.043, 0.043, 0.03, 20), '#ffffff', 0, 0.065, 0);
      s.add(g, s.box(0.065, 0.05, 0.004, 0.002), '#ffffff', 0, -0.005, 0.04);
      s.add(g, s.box(0.012, 0.03, 0.002), '#16a34a', 0, -0.005, 0.043);
      s.add(g, s.box(0.03, 0.012, 0.002), '#16a34a', 0, -0.005, 0.043);
      held(g, p, 0.22);
    },
    move: checks
  },

  vet: {
    outfit: 'coat', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group(), cat = s.group();
      s.add(g, s.box(0.22, 0.15, 0.15, 0.03), '#60a5fa', 0, -0.1, 0);
      s.add(g, s.box(0.004, 0.11, 0.12), '#1f2937', 0.112, -0.1, 0);
      for (var i = 0; i < 4; i++) s.add(g, s.box(0.008, 0.11, 0.006), '#e5e7eb', 0.115, -0.1, -0.045 + i * 0.03);
      s.add(g, s.box(0.08, 0.014, 0.02, 0.006), '#1f2937', 0, 0.005, 0);
      s.add(cat, s.ball(0.04), '#f59e0b');
      [-1, 1].forEach(function (x) { s.add(cat, new s.T.ConeGeometry(0.016, 0.03, 4), '#f59e0b', x * 0.022, 0.04, 0); });
      [-1, 1].forEach(function (x) { s.add(cat, s.ball(0.006), '#111827', x * 0.014, 0.008, 0.036); });
      cat.position.set(0.06, -0.02, 0); g.add(cat); p.props.cat = cat;
      g.position.set(0.24, -0.02, 0.06); g.rotation.set(0, -0.2, 0.85);
      p.bones.armL.add(g);
    },
    // the pet looks out, and a nod
    move: function (t, o, s) { checks(t, o); s.cat.position.y = -0.02 + Math.max(0, Math.sin(t * 2)) * 0.03; },
    rest: function (s) { s.cat.position.y = -0.02; }
  },

  therapist: {
    outfit: 'smart', tint: '#5b4636', pose: 'left',
    make: function (p) { notebook(p); },
    // listens, writes and nods
    move: function (t, o) { nod(t, o); o.r = { x: Math.sin(t * 9) * 0.06, y: 1.05, z: -0.05 }; o.h.y = 0.2; }
  },

  lecturer: {
    outfit: 'suit', tint: '#1f2937', pose: 'left',
    make: function (p) { board(p); pointer(p, 0.24); },
    move: pointBoard
  },

  trainer: {
    outfit: 'smart', tint: '#0f766e', pose: 'left',
    make: function (p) {
      var s = p.s, m = s.group();
      board(p);
      s.add(m, s.cylinder(0.012, 0.012, 0.09, 12), '#ffffff', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(m, s.cylinder(0.013, 0.013, 0.03, 12), '#2563eb', 0.05, 0, 0, 0, 0, Math.PI / 2);
      m.position.set(-0.26, 0, 0.04);
      p.bones.armR.add(m);
    },
    move: pointBoard
  },

  architect: {
    outfit: 'smart', tint: '#374151', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.24, 0.016, 0.18, 0.004), '#d6d3d1');
      [[-0.06, 0.08, -0.03, 0.06], [0.02, 0.13, 0, 0.05], [0.08, 0.06, 0.04, 0.05]].forEach(function (b) {
        s.add(g, s.box(b[3], b[1], b[3], 0.004), '#ffffff', b[0], b[1] / 2 + 0.008, b[2]);
        for (var i = 1; i < 4; i++) s.add(g, s.box(b[3] * 0.7, 0.006, 0.002), '#93c5fd', b[0], b[1] * i / 4, b[2] + b[3] / 2 + 0.001);
      });
      s.add(g, s.ball(0.025), '#22c55e', -0.08, 0.03, 0.06);
      g.position.set(0, -0.02, 0.28);
      p.bones.torso.add(g); p.props.model = g;
    },
    move: showUp('model', -0.02),
    rest: function (s) { s.model.position.y = -0.02; }
  },

  factory_worker: {
    outfit: 'hivis', tint: '#e5e7eb', pose: 'right', hat: hardHat,
    make: function (p) { wrench(p, '#9ca3af'); },
    move: function (t, o) { var k = Math.max(0, Math.sin(t * 2.5)); o.r = { x: 0, y: 0.9 + k * 0.3, z: -0.4 - k * 0.5 }; o.h.y = 0.2; o.h.x = -k * 0.08; }
  },

  interior: {
    outfit: 'smart', tint: '#7c2d12',
    make: function (p) {
      var s = p.s, g = s.group();
      ['#ef4444', '#f59e0b', '#84cc16', '#06b6d4', '#8b5cf6'].forEach(function (c, i) {
        s.add(g, s.box(0.035, 0.13, 0.004, 0.003), c, 0, 0.055, i * 0.005, 0, 0, (i - 2) * 0.28);
      });
      s.add(g, s.cylinder(0.008, 0.008, 0.03, 10), '#1f2937', 0, 0, 0.01, Math.PI / 2);
      g.position.set(-0.25, 0, 0.04);
      p.bones.armR.add(g); p.props.fan = g;
    },
    // holds out the colour samples, fanning them
    move: function (t, o, s) { o.r = { x: 0, y: 1.2, z: -0.1 }; o.turn = 0.15; s.fan.rotation.x = Math.sin(t * 4) * 0.3; },
    rest: function (s) { s.fan.rotation.x = 0; }
  },

  marketer: {
    outfit: 'smart', tint: '#be123c', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, new s.T.CylinderGeometry(0.05, 0.02, 0.15, 20, 1, true), '#f97316', 0, 0, 0, 0, 0, Math.PI / 2).material.side = 2;
      s.add(g, s.cylinder(0.052, 0.052, 0.012, 20), '#ffffff', -0.075, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.box(0.02, 0.05, 0.02, 0.006), '#1f2937', 0.04, -0.035, 0);
      held(g, p, 0.22);
    },
    move: thumbs
  },

  artist: {
    outfit: 'apron', tint: '#1f2937', pose: 'left',
    make: function (p) {
      var s = p.s, pal = s.group();
      apron(s, p);
      s.add(pal, s.cylinder(0.08, 0.08, 0.008, 24), '#d6a46a', 0, 0, 0, Math.PI / 2);
      ['#ef4444', '#3b82f6', '#facc15', '#22c55e'].forEach(function (c, i) { s.add(pal, s.ball(0.013), c, Math.cos(i * 1.2) * 0.045, Math.sin(i * 1.2) * 0.045, 0.006); });
      held(pal, p, 0.22);
      brush(p, '#ef4444');
    },
    move: sketch
  },

  writer: {
    outfit: 'smart', tint: '#4b5563', pose: 'left',
    make: function (p) { notebook(p); },
    move: sketch
  },

  tailor: {
    outfit: 'smart', tint: '#6b2e83',
    make: function (p) {
      var s = p.s, torso = p.bones.torso;
      [-1, 1].forEach(function (x) { s.add(torso, s.box(0.03, 0.3, 0.006, 0.002), '#facc15', x * 0.06, 0.03, 0.135, 0, 0, x * 0.08); });
      s.add(torso, s.box(0.2, 0.03, 0.006, 0.002), '#facc15', 0, 0.2, 0.06, 1.2);
      for (var i = 0; i < 8; i++) s.add(torso, s.box(0.012, 0.002, 0.002), '#1f2937', -0.06, -0.08 + i * 0.03, 0.14);
      var sc = s.group();
      s.add(sc, s.box(0.08, 0.01, 0.004, 0.002), '#d1d5db', -0.04, 0, 0);
      s.add(sc, s.ring(0.014, 0.004), '#1f2937', 0.014, 0.01, 0);
      s.add(sc, s.ring(0.014, 0.004), '#1f2937', 0.014, -0.01, 0);
      sc.position.set(-0.26, 0, 0.03);
      p.bones.armR.add(sc);
    },
    move: sketch
  },

  videographer: {
    outfit: 'casual', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.12, 0.1, 0.2, 0.015), '#1f2430');
      s.add(g, s.cylinder(0.035, 0.04, 0.06, 20), '#3a3f4b', 0, 0, 0.13, Math.PI / 2);
      s.add(g, s.cylinder(0.03, 0.03, 0.004, 20), '#7dd3fc', 0, 0, 0.162, Math.PI / 2);
      s.add(g, s.box(0.03, 0.05, 0.08, 0.006), '#3a3f4b', 0.075, 0.01, -0.02);
      p.props.rec = s.add(g, s.ball(0.009), '#ef4444', -0.04, 0.055, 0.06);
      g.position.set(0, 0.1, 0.24);
      p.bones.torso.add(g);
    },
    // films, with the red light on
    move: function (t, o, s) {
      o.l.x = -0.4; o.r.x = -0.4; o.turn = Math.sin(t * 1.2) * 0.25; o.h.y = Math.sin(t * 1.2) * 0.2;
      s.rec.material.emissive.set(t % 1 < 0.5 ? '#ef4444' : '#000000');
    },
    rest: function (s) { s.rec.material.emissive.set(0); }
  },

  journalist: {
    outfit: 'smart', tint: '#334155', pose: 'left',
    make: function (p) {
      var s = p.s;
      held(notepad(s), p, 0.21);
      mic(p, '#1f2937');
    },
    // holds the microphone out to the visitor
    move: function (t, o) { o.r = { x: 0, y: 1.3, z: -0.05 + Math.sin(t * 3) * 0.04 }; o.turn = 0.18; o.h.x = 0.05; nod(t, o); }
  },

  singer: {
    outfit: 'smart', tint: '#7c3aed',
    make: function (p) { mic(p, '#c9ced9'); },
    // sings into the microphone, no sound
    move: function (t, o) {
      o.r = { x: 0, y: 1.25, z: -0.55 }; o.l = { x: 0, y: -0.3, z: 0.4 + Math.sin(t * 3) * 0.2 };
      o.h.z = Math.sin(t * 2.5) * 0.12; o.h.x = -0.1; o.jump = Math.abs(Math.sin(t * 5)) * 0.015;
    }
  },

  dj: {
    outfit: 'casual', tint: '#111827',
    make: function (p) {
      var s = p.s, head = p.bones.head, deck = s.group();
      s.add(head, new s.T.TorusGeometry(0.21, 0.016, 10, 28, Math.PI), '#111827', 0, 0.16, 0).scale.y = 1.1;
      [-1, 1].forEach(function (x) {
        s.add(head, s.cylinder(0.065, 0.065, 0.05), '#111827', x * 0.215, 0.12, 0, 0, 0, Math.PI / 2);
        s.add(head, s.cylinder(0.045, 0.045, 0.055), '#a855f7', x * 0.22, 0.12, 0, 0, 0, Math.PI / 2);
      });
      s.add(deck, s.box(0.34, 0.05, 0.18, 0.01), '#1f2937');
      p.props.disc = s.add(deck, s.cylinder(0.065, 0.065, 0.008, 28), '#0b0b0f', -0.08, 0.03, 0);
      s.add(p.props.disc, s.cylinder(0.02, 0.02, 0.009, 16), '#a855f7');
      s.add(deck, s.cylinder(0.05, 0.05, 0.008, 28), '#0b0b0f', 0.09, 0.03, 0);
      deck.position.set(0, -0.14, 0.33);
      p.bones.torso.add(deck);
    },
    // spins the record and bobs to the beat
    move: function (t, o, s) {
      s.disc.rotation.y = t * 6; o.r = { x: -0.5, y: 1.0, z: -0.1 }; o.l = { x: 0, y: -0.5, z: -0.9 - Math.abs(Math.sin(t * 6)) * 0.3 };
      o.h.x = Math.abs(Math.sin(t * 6)) * 0.18; o.jump = Math.abs(Math.sin(t * 6)) * 0.01;
    }
  },

  performer: {
    outfit: 'casual', tint: '#be185d',
    make: function (p) {
      var s = p.s, beam = s.add(p.root, new s.T.CylinderGeometry(0.06, 0.42, 1.6, 32, 1, true), '#fff7c2', 0, 0.8, 0);
      beam.material.transparent = true; beam.material.opacity = 0.18; beam.material.depthWrite = false; beam.castShadow = false;
      beam.visible = false; p.props.beam = beam;
    },
    // a short dance in a spotlight
    move: function (t, o, s) {
      s.beam.visible = true;
      var k = Math.sin(t * 5);
      o.l = { x: 0, y: -0.2, z: 1.6 + k * 0.4 }; o.r = { x: 0, y: 0.2, z: -1.6 + k * 0.4 };
      o.turn = k * 0.3; o.jump = Math.abs(k) * 0.03; o.h.z = k * 0.1;
    },
    rest: function (s) { s.beam.visible = false; }
  },

  cricketer: {
    outfit: 'sport', tint: '#f4f6f8',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.32, 0.05, 0.022, 0.01), '#e9c98e', -0.16, 0, 0);
      s.add(g, s.cylinder(0.013, 0.013, 0.12, 10), '#1f2937', 0.04, 0, 0, 0, 0, Math.PI / 2);
      g.position.set(-0.27, 0, 0.04); g.rotation.z = -1.5;
      p.bones.armR.add(g);
    },
    // swings the bat
    move: function (t, o) { var k = Math.sin(t * 3); o.r = { x: k * 0.6, y: 0.6 + k * 0.4, z: -0.3 }; o.turn = -k * 0.3; o.h.y = 0.3; }
  },

  badminton: {
    outfit: 'sport', tint: '#f4f6f8',
    make: function (p) {
      var s = p.s, g = s.group(), sh = s.group();
      s.add(g, s.cylinder(0.006, 0.006, 0.2, 8), '#9ca3af', -0.1, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.012, 0.012, 0.08, 10), '#1f2937', 0.02, 0, 0, 0, 0, Math.PI / 2);
      var head = s.add(g, s.ring(0.08, 0.009), '#0f766e', -0.27, 0, 0);
      head.scale.set(1.3, 1, 1);
      g.position.set(-0.26, 0, 0.06); g.rotation.z = -0.5;
      p.bones.armR.add(g);
      s.add(sh, new s.T.ConeGeometry(0.025, 0.05, 12, 1, true), '#ffffff', 0, 0.025, 0, Math.PI).material.side = 2;
      s.add(sh, s.ball(0.01), '#f59e0b');
      sh.position.set(-0.42, 0.9, 0.25); sh.visible = false;
      p.root.add(sh); p.props.shuttle = sh;
    },
    // hits the shuttle up and up
    move: function (t, o, s) {
      var k = (t * 1.2) % 1;
      s.shuttle.visible = true; s.shuttle.position.y = 0.85 + Math.sin(k * Math.PI) * 0.22;
      o.r = { x: 0, y: 0.2, z: -0.6 - Math.max(0, Math.cos(k * Math.PI * 2)) * 0.35 }; o.h.x = -0.15;
    },
    rest: function (s) { s.shuttle.visible = false; }
  },

  gym_coach: {
    outfit: 'sport', tint: '#111827',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.01, 0.01, 0.16, 10), '#9ca3af', 0, 0, 0, Math.PI / 2);
      [-1, 1].forEach(function (z) { s.add(g, s.cylinder(0.04, 0.04, 0.03, 16), '#1f2937', 0, 0, z * 0.07, Math.PI / 2); });
      g.position.set(-0.26, 0, 0.03);
      p.bones.armR.add(g);
    },
    // curls the dumbbell
    move: function (t, o) { var k = Math.abs(Math.sin(t * 3)); o.r = { x: 0, y: 0.3 + k * 1.0, z: 0.3 - k * 0.8 }; o.h.y = 0.25; o.h.x = 0.1; }
  },

  martial_artist: {
    outfit: 'sport', tint: '#f4f6f8',
    make: function (p) {
      var s = p.s, torso = p.bones.torso;
      s.add(torso, s.box(0.29, 0.035, 0.2, 0.012), '#111827', 0, -0.1, 0.01);
      [-1, 1].forEach(function (x) { s.add(torso, s.box(0.025, 0.09, 0.006, 0.003), '#111827', x * 0.02, -0.15, 0.115, 0, 0, x * 0.25); });
    },
    // punches, left and right
    move: function (t, o) {
      var k = Math.sin(t * 6);
      o.l = { x: 0, y: -1.3 - Math.max(0, -k) * 0.3, z: -0.1 }; o.r = { x: 0, y: 1.3 + Math.max(0, k) * 0.3, z: 0.1 };
      o.turn = k * 0.15; o.h.x = 0.05;
    }
  },

  runner: {
    outfit: 'sport', tint: '#2563eb',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.035, 0.035, 0.016, 24), '#e5e7eb', 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.028, 0.028, 0.018, 24), '#ffffff', 0, 0, 0.002, Math.PI / 2);
      s.add(g, s.box(0.012, 0.016, 0.012, 0.003), '#ef4444', 0, 0.042, 0);
      p.props.hand = s.add(g, s.box(0.003, 0.024, 0.003), '#111827', 0, 0.01, 0.013);
      g.position.set(-0.25, 0, 0.04);
      p.bones.armR.add(g);
    },
    // runs on the spot and checks the time
    move: function (t, o, s) {
      var k = Math.sin(t * 9);
      o.l = { x: k * 0.6, y: -0.3, z: -0.5 }; o.r = { x: 0, y: 1.2, z: -0.6 }; o.jump = Math.abs(k) * 0.03; o.h.x = 0.15;
      s.hand.rotation.z = -t * 2;
    }
  },

  baker: {
    outfit: 'chef', tint: DARK, hat: chefHat, pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.3, 0.014, 0.2, 0.004), '#9ca3af');
      [[-0.08, -0.04], [0.06, -0.05], [-0.02, 0.05], [0.09, 0.05]].forEach(function (b, i) {
        var bun = s.add(g, s.ball(0.045), i % 2 ? '#d97706' : '#b45309', b[0], 0.03, b[1]);
        bun.scale.set(1.3, 0.6, 1);
      });
      g.position.set(0, 0.0, 0.3);
      p.bones.torso.add(g); p.props.tray = g;
    },
    move: serve('tray'),
    rest: function (s) { s.tray.position.set(0, 0, 0.3); }
  },

  barista: {
    outfit: 'apron', tint: '#1f2937', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      apron(s, p);
      s.add(g, s.cylinder(0.04, 0.032, 0.08, 20), '#ffffff', 0, 0.04, 0);
      s.add(g, s.cylinder(0.042, 0.042, 0.014, 20), '#7c4a21', 0, 0.084, 0);
      s.add(g, s.cylinder(0.041, 0.035, 0.03, 20), DARK, 0, 0.035, 0).userData.colour = true;
      var steam = s.group();
      [0, 1, 2].forEach(function (i) { var b = s.add(steam, s.ball(0.008), '#ffffff', (i - 1) * 0.01, i * 0.016, 0); b.material.transparent = true; b.material.opacity = 0.4; b.castShadow = false; });
      steam.position.y = 0.11; steam.visible = false; g.add(steam); p.props.steam = steam;
      g.position.set(0, 0.0, 0.3);
      p.bones.torso.add(g); p.props.tray = g;
    },
    move: function (t, o, s) { serve('tray')(t, o, s); s.steam.visible = true; s.steam.position.y = 0.11 + (t * 0.05) % 0.04; },
    rest: function (s) { s.tray.position.set(0, 0, 0.3); s.steam.visible = false; }
  },

  waiter: {
    outfit: 'apron', tint: '#111827', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      apron(s, p);
      s.add(g, s.cylinder(0.12, 0.12, 0.01, 28), '#d1d5db');
      s.add(g, s.cylinder(0.03, 0.025, 0.1, 16), '#ffffff', -0.04, 0.055, 0).material.transparent = true;
      s.add(g, s.cylinder(0.026, 0.022, 0.06, 16), '#f59e0b', -0.04, 0.035, 0);
      s.add(g, s.cylinder(0.04, 0.02, 0.05, 16), '#ffffff', 0.05, 0.03, 0.01);
      g.position.set(0.24, 0.03, 0.06);
      p.bones.armL.add(g); p.props.tray = g;
    },
    // carries the tray up on one hand and offers it
    move: function (t, o, s) { o.l = { x: 0, y: -1.4, z: -0.5 }; s.tray.rotation.z = 0.85; o.turn = 0.15 + Math.sin(t * 2) * 0.05; nod(t, o); },
    rest: function (s) { s.tray.rotation.z = 0; }
  },

  gardener: {
    outfit: 'overalls', tint: '#4b5d3a', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.08, 0.06, 0.09, 20), '#c2410c', 0, 0.045, 0);
      s.add(g, s.cylinder(0.075, 0.075, 0.01, 20), '#5b3a1e', 0, 0.088, 0);
      s.add(g, s.cylinder(0.006, 0.006, 0.09, 8), '#15803d', 0, 0.13, 0);
      [[-0.04, 0.14, 0.7], [0.04, 0.16, -0.7], [0, 0.19, 0]].forEach(function (l) { s.add(g, s.ball(0.035), '#22c55e', l[0], l[1], 0, 0, 0, l[2]).scale.set(1, 0.5, 0.7); });
      s.add(g, s.ball(0.02), '#f472b6', 0, 0.2, 0.02);
      g.position.set(0, -0.06, 0.27);
      p.bones.torso.add(g); p.props.model = g;
    },
    move: showUp('model', -0.06),
    rest: function (s) { s.model.position.y = -0.06; }
  },

  fisherman: {
    outfit: 'overalls', tint: '#1e3a5f', pose: 'hold',
    make: function (p) {
      var s = p.s, g = s.group(), fish = s.group();
      s.add(g, s.ring(0.09, 0.008), '#8a5a2b', 0, 0, 0, Math.PI / 2);
      for (var i = 0; i < 6; i++) s.add(g, s.cylinder(0.002, 0.002, 0.18, 4), '#e5e7eb', 0, 0, 0, 0, i * Math.PI / 6, Math.PI / 2);
      s.add(fish, s.ball(0.04), '#60a5fa').scale.set(1.6, 0.8, 0.5);
      s.add(fish, new s.T.ConeGeometry(0.03, 0.04, 3), '#3b82f6', -0.07, 0, 0, 0, 0, Math.PI / 2);
      s.add(fish, s.ball(0.006), '#111827', 0.045, 0.01, 0.02);
      fish.position.y = 0.03; g.add(fish);
      g.position.set(0, -0.02, 0.3);
      p.bones.torso.add(g); p.props.model = g;
    },
    move: showUp('model', -0.02),
    rest: function (s) { s.model.position.y = -0.02; }
  },

  school_student: {
    outfit: 'uniform', tint: '#ffffff', pose: 'left',
    make: function (p) {
      var s = p.s, b = s.group();
      s.add(b, s.box(0.13, 0.035, 0.17), '#2563eb');
      s.add(b, s.box(0.12, 0.03, 0.16), '#fff4dc', 0, 0.033, 0);
      s.add(b, s.box(0.13, 0.02, 0.17), '#f59e0b', 0, 0.058, 0);
      b.position.set(0.185, 0, 0.07);
      p.bones.armL.add(b);
    },
    move: raiseHand
  },

  graduate: {
    outfit: 'smart', tint: '#111827', pose: 'left', hat: mortarboard,
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.022, 0.022, 0.2, 16), '#fbf6ea', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.024, 0.024, 0.02, 16), '#dc2626', 0, 0, 0, 0, 0, Math.PI / 2);
      held(g, p, 0.22);
    },
    // throws the cap up and catches it
    move: function (t, o, s) {
      var k = (t % 2.4) / 2.4, up = k < 0.6 ? Math.sin(k / 0.6 * Math.PI) : 0;
      s.hat.position.y = up * 0.45; s.hat.rotation.y = up * Math.PI * 2;
      o.r = { x: 0, y: 0.1, z: -2.2 - up * 0.3 }; o.h.x = -0.25 * up; o.jump = up * 0.04;
    },
    rest: function (s) { s.hat.position.y = 0; s.hat.rotation.y = 0; }
  },

  streamer: {
    outfit: 'casual', tint: '#4c1d95', pose: 'hold',
    make: function (p) {
      var s = p.s, head = p.bones.head;
      s.add(head, new s.T.TorusGeometry(0.21, 0.016, 10, 28, Math.PI), '#22212b', 0, 0.16, 0).scale.y = 1.1;
      [-1, 1].forEach(function (x) {
        s.add(head, s.cylinder(0.06, 0.06, 0.045), '#22212b', x * 0.21, 0.13, 0, 0, 0, Math.PI / 2);
        s.add(head, s.cylinder(0.04, 0.04, 0.05), '#f472b6', x * 0.215, 0.13, 0, 0, 0, Math.PI / 2);
      });
      s.add(head, s.cylinder(0.006, 0.006, 0.16, 8), '#22212b', 0.17, 0.05, 0.1, 1.3, 0, 0.4);
      s.add(head, s.ball(0.016), '#22212b', 0.1, 0.03, 0.18);
      var g = tablet(s, '#1e1b4b');
      [['#f472b6', -0.05], ['#38e0c8', 0], ['#ffc93c', 0.05]].forEach(function (b) { s.add(g.userData.screen, s.ball(0.012), b[0], b[1], 0, 0.004); });
      g.position.set(0, 0.04, 0.27); g.rotation.x = -0.35;
      p.bones.torso.add(g);
    },
    // plays, then waves to the chat
    move: function (t, o) { var k = t % 3; if (k < 2) typing(t, o); else { wave(t, o); o.jump = Math.sin((k - 2) * Math.PI) * 0.05; } }
  },

  creator: {
    outfit: 'casual', tint: '#0f766e', pose: 'right',
    make: function (p) {
      var s = p.s, light = s.group();
      s.add(light, s.cylinder(0.006, 0.01, 0.68, 8), '#1f2937', 0, 0.34, 0);
      [0, 2.1, 4.2].forEach(function (a) { s.add(light, s.cylinder(0.005, 0.005, 0.2, 6), '#1f2937', Math.cos(a) * 0.07, 0.03, Math.sin(a) * 0.07, Math.sin(a) * 0.9, 0, -Math.cos(a) * 0.9); });
      p.props.ring = s.add(light, s.ring(0.12, 0.014), '#fefce8', 0, 0.75, 0);
      s.add(light, s.box(0.06, 0.1, 0.008, 0.008), '#111827', 0, 0.75, 0);
      light.position.set(0.36, 0, -0.1); light.rotation.y = -0.4;
      p.root.add(light);
      var ph = s.group();
      s.add(ph, s.box(0.07, 0.13, 0.012, 0.01), '#1f2430');
      s.add(ph, s.box(0.06, 0.11, 0.004), '#f9a8d4', 0, 0, -0.007);
      ph.position.set(-0.25, 0, 0.04); ph.rotation.y = Math.PI;
      p.bones.armR.add(ph);
    },
    // a selfie video, then a happy jump
    move: function (t, o, s) {
      var k = t % 3;
      s.ring.material.emissive.set('#fef9c3').multiplyScalar(0.6);
      o.r = { x: 0, y: 1.0, z: -0.9 }; o.h.y = -0.2;
      if (k > 2) { o.jump = Math.sin((k - 2) * Math.PI) * 0.06; o.l = { x: 0, y: 0, z: 1.8 }; }
    },
    rest: function (s) { s.ring.material.emissive.set(0); }
  },

  plumber: {
    outfit: 'overalls', tint: '#1d4ed8', pose: 'right',
    make: function (p) { wrench(p, '#dc2626', true); },
    move: useTool
  },

  mechanic: {
    outfit: 'overalls', tint: '#374151', pose: 'right',
    make: function (p) {
      wrench(p, '#9ca3af');
      p.s.add(p.bones.torso, p.s.box(0.06, 0.04, 0.006, 0.006), '#111827', -0.07, 0.02, 0.135).material.opacity = 1;
    },
    move: useTool
  },

  carpenter: {
    outfit: 'overalls', tint: '#92400e', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.18, 0.024, 0.024, 0.008), '#c2410c', -0.07, 0, 0);
      s.add(g, s.box(0.03, 0.1, 0.035, 0.006), '#4b5563', -0.17, 0.02, 0);
      s.add(g, s.box(0.02, 0.04, 0.03, 0.004), '#4b5563', -0.17, -0.05, 0, 0, 0, 0.4);
      g.position.set(-0.25, 0, 0.04);
      p.bones.armR.add(g);
      s.add(p.bones.torso, s.cylinder(0.008, 0.008, 0.1, 8), '#facc15', 0.08, 0.17, 0.12, 0, 0, 0.3);
    },
    // hammers, then a thumbs up
    move: function (t, o) {
      var k = t % 3;
      if (k < 2) { var h = Math.abs(Math.sin(t * 7)); o.r = { x: 0, y: 1.0, z: -0.1 - h * 0.6 }; o.h.x = 0.2; }
      else thumbs(t, o);
    }
  },

  cleaner: {
    outfit: 'overalls', tint: '#0e7490', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.008, 0.008, 0.7, 8), '#cbd5e1', 0, -0.2, 0);
      var head = s.group();
      s.add(head, s.box(0.16, 0.03, 0.05, 0.01), '#1f2937');
      for (var i = 0; i < 7; i++) s.add(head, s.cylinder(0.008, 0.006, 0.07, 6), '#e5e7eb', -0.06 + i * 0.02, -0.045, 0);
      head.position.y = -0.56; g.add(head);
      g.position.set(-0.24, 0, 0.05); g.rotation.z = 1.4;
      p.bones.armR.add(g); p.props.mop = g;
    },
    // mops, then a thumbs up
    move: function (t, o) {
      var k = t % 3;
      if (k < 2) { o.r = { x: Math.sin(t * 5) * 0.35, y: 0.5, z: 0.1 }; o.turn = Math.sin(t * 5) * 0.1; o.h.x = 0.2; }
      else thumbs(t, o);
    }
  },

  rider: {
    outfit: 'casual', tint: '#16a34a', pose: 'hold',
    make: function (p) { parcel(p, 0.3); },
    move: serve('box'),
    rest: function (s) { s.box.position.set(0, 0.02, 0.3); }
  },

  warehouse: {
    outfit: 'hivis', tint: '#e5e7eb', pose: 'hold', hat: hardHat,
    make: function (p) { parcel(p, 0.34, 0.26); },
    move: serve('box'),
    rest: function (s) { s.box.position.set(0, 0.02, 0.34); }
  },

  makeup: {
    outfit: 'apron', tint: '#9d174d', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      apron(s, p);
      s.add(g, s.box(0.15, 0.012, 0.09, 0.006), '#111827');
      ['#f9a8d4', '#fb7185', '#fdba74', '#c4b5fd', '#a16207', '#fde68a'].forEach(function (c, i) {
        s.add(g, s.cylinder(0.016, 0.016, 0.006, 16), c, -0.045 + (i % 3) * 0.045, 0.008, i < 3 ? -0.02 : 0.02);
      });
      g.rotation.x = 1.3; held(g, p, 0.22);
      brush(p, '#f9a8d4', true);
    },
    move: flourish
  },

  spa: {
    outfit: 'uniform', tint: '#ccfbf1', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      [0, 1, 2].forEach(function (i) { s.add(g, s.box(0.16, 0.03, 0.1, 0.014), ['#ffffff', '#99f6e4', '#ffffff'][i], 0, i * 0.03, 0); });
      s.add(g, s.ball(0.018), '#f472b6', 0.03, 0.1, 0.02);
      s.add(g, s.ball(0.014), '#22c55e', 0.05, 0.095, 0.0);
      g.position.set(0.21, 0.05, 0.08);
      p.bones.armL.add(g);
    },
    move: flourish
  },

  online_seller: {
    outfit: 'casual', tint: '#0f766e', pose: 'left',
    make: function (p) {
      var s = p.s, box = s.group(), ph = s.group();
      s.add(box, s.box(0.16, 0.12, 0.13, 0.008), '#c98544');
      s.add(box, s.box(0.163, 0.022, 0.132, 0.002), '#e7c08a', 0, 0.035, 0);
      s.add(box, s.box(0.06, 0.04, 0.002), '#ffffff', 0.03, -0.02, 0.066);
      held(box, p, 0.23);
      s.add(ph, s.box(0.07, 0.13, 0.012, 0.01), '#1f2430');
      s.add(ph, s.box(0.06, 0.11, 0.004), '#86efac', 0, 0, 0.007);
      ph.position.set(-0.24, 0, 0.05);
      p.bones.armR.add(ph);
    },
    // shows the parcel and the phone
    move: function (t, o) { o.l = { x: 0, y: -1.0 - Math.max(0, Math.sin(t * 2)) * 0.2, z: -0.3 }; o.r = { x: 0, y: 1.0, z: -0.3 }; nod(t, o); }
  },

  police: {
    outfit: 'uniform', tint: '#1e3a8a', hat: cap('#1e293b', '#111827'),
    make: function (p) { radio(p); },
    move: salute
  },

  firefighter: {
    outfit: 'uniform', tint: '#374151', hat: helmet, pose: 'left',
    make: function (p) {
      var s = p.s, torso = p.bones.torso, g = s.group();
      [-0.07, 0.07].forEach(function (y) { s.add(torso, s.box(0.29, 0.02, 0.2, 0.006), '#facc15', 0, y - 0.03, 0.012); });
      s.add(g, s.cylinder(0.06, 0.06, 0.05, 20), '#dc2626', 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.025, 0.025, 0.052, 16), '#9ca3af', 0, 0, 0, Math.PI / 2);
      held(g, p, 0.22);
    },
    move: salute
  },

  military: {
    outfit: 'uniform', tint: '#4d5d3a', hat: cap('#3f4b2e', '#2f3822'),
    move: salute
  },

  security: {
    outfit: 'uniform', tint: '#111827', pose: 'right', hat: cap('#111827', '#0b0b0f'),
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.018, 0.016, 0.14, 12), '#1f2937', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.cylinder(0.026, 0.02, 0.04, 16), '#374151', -0.08, 0, 0, 0, 0, Math.PI / 2);
      p.props.lens = s.add(g, s.cylinder(0.021, 0.021, 0.004, 16), '#fef9c3', -0.1, 0, 0, 0, 0, Math.PI / 2);
      g.position.set(-0.25, 0, 0.04);
      p.bones.armR.add(g);
      radio(p);
    },
    // a salute, then the torch on
    move: function (t, o, s) {
      var k = t % 3.5;
      if (k < 2) salute(t, o); else { o.r = { x: 0, y: 1.2, z: -0.2 }; s.lens.material.emissive.set('#fef08a'); }
    },
    rest: function (s) { s.lens.material.emissive.set(0); }
  },

  researcher: {
    outfit: 'smart', tint: '#374151', pose: 'right',
    make: function (p) {
      var s = p.s, g = s.group(), glass = s.add(g, s.cylinder(0.045, 0.045, 0.004, 28), '#bae6fd', -0.16, 0, 0, Math.PI / 2);
      glass.material.transparent = true; glass.material.opacity = 0.45;
      s.add(g, s.ring(0.047, 0.008), '#1f2937', -0.16, 0, 0);
      s.add(g, s.cylinder(0.01, 0.012, 0.1, 10), '#7c4a21', -0.06, 0, 0, 0, 0, Math.PI / 2);
      g.position.set(-0.24, 0, 0.04);
      p.bones.armR.add(g);
    },
    // looks closely through the glass
    move: function (t, o) { o.r = { x: -0.2, y: 1.35, z: -0.75 + Math.sin(t * 2) * 0.08 }; o.h.x = 0.12; o.h.z = Math.sin(t * 2) * 0.08; o.turn = 0.1; }
  },

  pilot: {
    outfit: 'uniform', tint: '#1e293b', pose: 'right', hat: cap('#111827', '#0b0b0f', '#f2c14e'),
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.018, 0.012, 0.2, 12), '#f8fafc', 0, 0, 0, 0, 0, Math.PI / 2);
      s.add(g, s.box(0.05, 0.006, 0.22, 0.003), '#94a3b8', 0.01, 0, 0);
      s.add(g, s.box(0.03, 0.005, 0.09, 0.002), '#94a3b8', 0.09, 0, 0);
      s.add(g, s.box(0.03, 0.05, 0.005, 0.002), '#2563eb', 0.09, 0.025, 0);
      g.position.set(-0.27, 0.0, 0.05); g.rotation.set(0, 0, -1.3);
      p.bones.armR.add(g); p.props.plane = g;
    },
    // flies the model plane and shows the way
    move: function (t, o, s) { o.r = { x: Math.sin(t * 2) * 0.2, y: 0.6, z: -1.2 + Math.sin(t * 3) * 0.2 }; o.turn = -0.25; o.h.y = -0.3; s.plane.rotation.x = Math.sin(t * 3) * 0.4; },
    rest: function (s) { s.plane.rotation.x = 0; }
  },

  cabin_crew: {
    outfit: 'uniform', tint: '#7f1d1d', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.24, 0.34, 0.12, 0.03), '#1e3a8a', 0, 0.21, 0);
      s.add(g, s.box(0.2, 0.004, 0.121, 0.001), '#2b4aa3', 0, 0.21, 0);
      s.add(g, s.cylinder(0.006, 0.006, 0.22, 6), '#9ca3af', -0.05, 0.49, 0);
      s.add(g, s.cylinder(0.006, 0.006, 0.22, 6), '#9ca3af', 0.05, 0.49, 0);
      s.add(g, s.box(0.12, 0.018, 0.02, 0.008), '#1f2937', 0, 0.6, 0);
      [-0.08, 0.08].forEach(function (x) { s.add(g, s.cylinder(0.02, 0.02, 0.02, 12), '#111827', x, 0.03, 0.05, 0, 0, Math.PI / 2); });
      g.position.set(0.42, 0, 0.05); g.rotation.y = -0.3;
      p.root.add(g);
      s.add(p.bones.head, s.box(0.18, 0.035, 0.012, 0.006), '#dc2626', 0, -0.06, 0.18).visible = false;
    },
    move: showWay
  },

  hotel: {
    outfit: 'uniform', tint: '#7c2d12', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.07, 0.07, 0.012, 24), '#3a2614');
      var bell = s.add(g, s.ball(0.055), '#f2c14e', 0, 0.01, 0);
      bell.scale.y = 0.75;
      s.add(g, s.cylinder(0.006, 0.006, 0.03, 8), '#f2c14e', 0, 0.06, 0);
      s.add(g, s.ball(0.012), '#f2c14e', 0, 0.08, 0);
      g.position.set(0.22, 0.06, 0.09); g.rotation.z = 0.85;
      p.bones.armL.add(g); p.props.bell = bell;
    },
    move: function (t, o, s) { showWay(t, o); s.bell.scale.x = s.bell.scale.z = 1 + Math.max(0, Math.sin(t * 20)) * 0.04 * (t % 2 < 0.4 ? 1 : 0); }
  },

  charity: {
    outfit: 'smart', tint: '#be123c', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group(), heart = new s.T.Shape();
      s.add(g, s.box(0.16, 0.16, 0.12, 0.012), '#f59e0b');
      s.add(g, s.box(0.08, 0.01, 0.02, 0.003), '#111827', 0, 0.08, 0);
      heart.moveTo(0, -0.03); heart.bezierCurveTo(-0.045, 0, -0.035, 0.032, 0, 0.014);
      heart.bezierCurveTo(0.035, 0.032, 0.045, 0, 0, -0.03);
      s.add(g, new s.T.ExtrudeGeometry(heart, { depth: 0.004, bevelEnabled: false }), '#ffffff', 0, 0, 0.061);
      held(g, p, 0.23);
    },
    move: handOnHeart
  },

  religious: {
    outfit: 'smart', tint: '#3f3f46', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.13, 0.18, 0.035, 0.006), '#14532d');
      s.add(g, s.box(0.12, 0.17, 0.03, 0.004), '#fbf6ea', 0.006, 0, 0);
      held(g, p, 0.21);
    },
    move: handOnHeart
  },

  retired: {
    outfit: 'smart', tint: '#6b7280', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.cylinder(0.06, 0.06, 0.008, 24), '#ffffff');
      s.add(g, s.cylinder(0.035, 0.028, 0.045, 20), '#ffffff', 0, 0.026, 0);
      s.add(g, s.cylinder(0.033, 0.033, 0.004, 20), '#a16207', 0, 0.046, 0);
      s.add(g, s.ring(0.013, 0.004), '#ffffff', 0.04, 0.028, 0);
      g.position.set(0.22, 0.05, 0.09); g.rotation.z = 0.85;
      p.bones.armL.add(g); p.props.cup = g;
    },
    // a sip of tea and a friendly nod
    move: function (t, o) { var k = Math.max(0, Math.sin(t * 1.6)); o.l = { x: 0, y: -0.9 - k * 0.5, z: -0.3 - k * 0.5 }; nod(t, o); }
  },

  job_seeker: {
    outfit: 'smart', tint: '#1e3a5f', pose: 'left',
    make: function (p) {
      var s = p.s, g = s.group();
      s.add(g, s.box(0.15, 0.2, 0.004, 0.002), '#ffffff');
      s.add(g, s.box(0.035, 0.035, 0.002), '#93c5fd', -0.045, 0.065, 0.003);
      s.add(g, s.box(0.06, 0.008, 0.002), '#1f2937', 0.025, 0.075, 0.003);
      s.add(g, s.box(0.05, 0.006, 0.002), '#94a3b8', 0.02, 0.055, 0.003);
      for (var i = 0; i < 5; i++) s.add(g, s.box(0.11, 0.005, 0.002), '#cbd5e1', 0, 0.015 - i * 0.022, 0.003);
      g.scale.setScalar(1.3); held(g, p, 0.21); p.props.cv = g;
    },
    // holds out the CV with a friendly nod
    move: function (t, o) { o.l = { x: 0, y: -1.1 - Math.max(0, Math.sin(t * 2)) * 0.15, z: -0.25 }; nod(t, o); o.turn = 0.1; }
  }
};

export function characterOf(look) { return CHARACTERS[look.character] || CHARACTERS.general; }
export function bodyFor(look) { return OUTFITS[characterOf(look).outfit][look.gender === 'female' ? 'female' : 'male']; }

export async function start(T, box, opts) {
  var still = !!opts.still;
  var look = Object.assign({}, opts.look || {});
  var character = characterOf(look);
  var body = bodyFor(look);
  var base = opts.models || '/assets/alive/chars/';   // the folder of the .glb files (with ?v= from opts.model)

  var renderer;
  try {
    renderer = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: !!opts.capture });
  } catch (e) {
    throw new Error('no-webgl');
  }
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.setPixelRatio(Math.min(opts.capture ? 1 : 2, window.devicePixelRatio || 1));
  renderer.setClearColor(0x000000, 0);

  var scene = new T.Scene();
  var camera = new T.PerspectiveCamera(24, 1, 0.05, 30);
  scene.add(new T.HemisphereLight('#ffffff', '#c9b8a8', 2.1));
  var sun = new T.DirectionalLight('#fff6e6', 2.3);
  sun.position.set(1.6, 2.6, 2.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -1.1, right: 1.1, top: 1.3, bottom: -0.6, near: 0.5, far: 8 });
  sun.shadow.radius = 5;
  sun.shadow.bias = -0.0008;
  sun.shadow.normalBias = 0.01;
  scene.add(sun);

  var floor = new T.Mesh(new T.PlaneGeometry(12, 12), new T.ShadowMaterial({ opacity: 0.2 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  var disc = new T.Mesh(new T.CircleGeometry(0.5, 64), new T.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.35, depthWrite: false }));
  disc.rotation.x = -Math.PI / 2;
  disc.position.y = -0.002;
  disc.renderOrder = -1;
  scene.add(disc);
  var plainFloor = disc.material, place = null, placeName = '';
  // the theme: its floor and the things around the character (THEMES)
  function setTheme(name) {
    if (!THEMES[name]) name = 'simple';
    if (name === placeName) return;
    var theme = THEMES[name];
    if (place) { scene.remove(place); place = null; }
    disc.material = name === 'simple' ? plainFloor : softDisc(T, theme.floor[0], theme.floor[1]);
    disc.scale.setScalar(theme.floor[2] / 0.5);
    if (theme.make) { place = theme.make(shapes, look); scene.add(place); }
    placeName = name;
  }

  // ---- loading models: each file once ----
  var files = {};
  function model(name) {
    var url = (opts.urls && opts.urls[name]) || (name === body.model && opts.model) || base + name + '.glb';
    if (!files[url]) files[url] = new T.GLTFLoader().loadAsync(url);
    return files[url];
  }
  function prepare(m) {
    m.frustumCulled = false;
    m.castShadow = true;
    m.material = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.8 });
    // a plain copy of the baked colours (the loader may hand them over interleaved or shared)
    m.geometry = m.geometry.clone();
    var from = m.geometry.attributes.color, baked = new Float32Array(from.count * 3);
    for (var i = 0; i < from.count; i++) {
      baked[i * 3] = from.getX(i); baked[i * 3 + 1] = from.getY(i); baked[i * 3 + 2] = from.getZ(i);
    }
    m.geometry.setAttribute('color', new T.BufferAttribute(baked.slice(), 3));
    m.userData.baked = baked;
    m.userData.index = m.geometry.index.array.slice();
    // which part each vertex moves with (its strongest bone): torso, arms or legs (paint: 'area:t/a/l')
    var joints = m.geometry.attributes.skinIndex, weights = m.geometry.attributes.skinWeight;
    if (!joints) return;
    var names = m.skeleton.bones.map(function (b) { return b.name; }), part = new Uint8Array(joints.count);
    for (i = 0; i < joints.count; i++) {
      var best = 0;
      for (var j = 1; j < 4; j++) if (weights.getComponent(i, j) > weights.getComponent(i, best)) best = j;
      var n = names[joints.getComponent(i, best)] || '';
      part[i] = n.indexOf('leg') === 0 ? 2 : n.indexOf('arm') === 0 ? 1 : 0;
    }
    m.userData.part = part;
  }

  // ---- the character ----
  var gltf = await model(body.model);
  var root = new T.Group();
  root.add(gltf.scene);
  scene.add(root);
  var bodyMesh = null, ownHead = null;
  gltf.scene.traverse(function (m) {
    if (!m.isMesh) return;
    prepare(m);
    if (m.name.indexOf('head') === 0) ownHead = m; else bodyMesh = m;
  });
  if (body.hide && bodyMesh) leaveOut(bodyMesh, body.hide);
  var bone = function (name) { return gltf.scene.getObjectByName(name); };
  var bones = { torso: bone('torso'), head: bone('head'), armL: bone('arm-left'), armR: bone('arm-right') };

  var head = null, headName = '';
  async function setHead(name) {
    var allowed = HEADS[look.gender === 'female' ? 'female' : 'male'];
    if (allowed.indexOf(name) < 0) name = allowed[0];
    if (name === headName) return;
    var mesh;
    if (name === body.model) {
      mesh = ownHead;
    } else {
      var other = await model(name), from = null;
      other.scene.traverse(function (m) { if (m.isMesh && m.name.indexOf('head') === 0) from = m; });
      mesh = from.clone();
      prepare(mesh);
      // bind the other head to this body's bones, with the head's own inverse bind matrices
      var names = from.skeleton.bones.map(function (b) { return b.name; });
      var skeleton = new T.Skeleton(names.map(function (n) { return gltf.scene.getObjectByName(n); }),
        from.skeleton.boneInverses.map(function (m) { return m.clone(); }));
      mesh.bind(skeleton, from.bindMatrix);
      ownHead.parent.add(mesh);
    }
    if (head && head !== ownHead) head.parent.remove(head);
    ownHead.visible = mesh === ownHead;
    splitHair(mesh, HEAD[name]);
    trimOwn(mesh, HEAD[name]);
    head = mesh;
    headName = name;
  }

  var shapes = helpers(T);
  var seat = null, seatKind = '', extras = null;
  var card = contactCard(shapes);
  card.visible = false;
  root.add(card);
  var hijab = null;
  var props = {};
  if (character.make) character.make({ s: shapes, bones: bones, root: root, props: props });
  var hat = character.hat ? character.hat(shapes) : null;
  if (hat) { bones.head.add(hat); props.hat = hat; }
  var coloured = [];
  root.traverse(function (m) { if (m.userData.colour) coloured.push(m); });

  async function apply(next) {
    look = Object.assign(look, next || {});
    if (look.gender && bodyFor(look).model !== body.model) look.gender = body.model.indexOf('female') === 0 ? 'female' : 'male';
    await setHead(look.head || '');
    setTheme(look.theme);
    var dressed = Object.assign({}, look, { outfit: look.outfit || character.tint || '' });
    paint(T, [bodyMesh], body, dressed, BODY_SKIN[body.model].concat(body.skin || []), null);
    paint(T, [head], body, dressed, null, HEAD[headName]);
    // the hijab (or a hood) hides the hair: its triangles are left out, and the cloth goes round the head.
    // A hat only hides the hair above the face.
    var cloth = look.hijab || (character.hood ? dressed.outfit : '');
    cut(head, cloth || hat ? HEAD[headName].hair : [], cloth ? 0 : HAT_LINE, HEAD[headName].skin);
    if (hijab) { hijab.parent.remove(hijab); hijab = null; }
    if (cloth) { hijab = wrap(shapes, cloth); bones.head.add(hijab); }
    // the seat (or none: standing), and glasses, a beard and hearing aids on the head
    var colour = look.colour || '#14b8a6';
    if (seatOf(look) !== seatKind) {
      if (seat) root.remove(seat);
      seatKind = seatOf(look);
      seat = seatKind ? makeSeat(shapes, seatKind) : null;
      if (seat) root.add(seat);
    }
    if (seat) seat.traverse(function (m) { if (m.userData.colour) m.material.color.set(colour); });
    if (extras) bones.head.remove(extras);
    extras = shapes.group();
    if (GLASSES.indexOf(look.glasses) >= 0) extras.add(glasses(shapes, look.glasses));
    if (look.gender !== 'female' && BEARDS.indexOf(look.beard) >= 0) extras.add(beard(shapes, look.beard, look.hair || naturalHair(T, head, HEAD[headName])));
    if (look.hearing && !cloth) extras.add(hearingAids(shapes));
    bones.head.add(extras);
    card.children[1].material.color.set(colour);
    coloured.forEach(function (m) { m.material.color.set(colour); });
  }
  await apply();

  var mixer = new T.AnimationMixer(gltf.scene);
  var clips = {};
  ['idle', 'sit', 'wheelchair-sit'].forEach(function (n) {
    var clip = gltf.animations.find(function (a) { return a.name === n; });
    if (clip) clips[n] = mixer.clipAction(clip);
  });

  // ---- posing: legs and body from the pack's clips, arms and head turned here ----
  var move = 'idle', side = 'right', time = 0, t0 = 0, eased = {}, turned = 0, worked = false;
  function pose(dt) {
    var seated = move === 'tired';
    var sitting = !!seatOf(look);
    var clipName = sitting ? 'wheelchair-sit' : seated ? 'sit' : 'idle';
    for (var n in clips) if (n === clipName) clips[n].play(); else clips[n].stop();
    mixer.update(still ? 0.5 : dt);

    var t = still ? 0.9 : time - t0;
    var breathe = still ? 0 : Math.sin(time * 2.2) * 0.035;
    var o = {
      l: { x: 0, y: 0, z: -0.85 - breathe }, r: { x: 0, y: 0, z: 0.85 + breathe },
      h: { x: 0, y: still ? 0 : Math.sin(time * 0.7) * 0.12, z: 0 }, turn: 0
    };
    var held = POSES[character.pose];
    if (held && move !== 'tired') {
      if (held.l) o.l = Object.assign({}, held.l);
      if (held.r) o.r = Object.assign({}, held.r);
    }
    o.jump = 0;
    var towards = side === 'left' ? -1 : 1;
    card.visible = move === 'card';
    if (move !== 'work' && character.rest && worked) { character.rest(props); worked = false; }
    if (move === 'hi' || (move === 'thanks' && t > 1.2)) {
      o.r = { x: 0, y: 0.12, z: -0.62 - (still ? 0.15 : Math.sin(t * 9) * 0.28) };
      o.h.z = 0.08;
    } else if (move === 'thanks') {
      o.h.x = still ? 0.2 : Math.abs(Math.sin(t * 6)) * 0.3;
    } else if (move === 'nod') {
      o.h.x = still ? 0.15 : Math.max(0, Math.sin(t * 5)) * 0.22 * Math.max(0, 1 - t / 2.4);
      o.h.y = 0.18 * towards;
    } else if (move === 'point') {
      // the arm on the side of the open section, straight out and a little up
      if (towards > 0) o.l = { x: 0, y: -0.25, z: 0.55 + (still ? 0 : Math.sin(t * 4) * 0.05) };
      else o.r = { x: 0, y: 0.25, z: -0.55 - (still ? 0 : Math.sin(t * 4) * 0.05) };
      o.h.y = 0.3 * towards;
      o.turn = 0.28 * towards;
    } else if (move === 'card') {
      // the right hand holds the card up beside the body, facing the visitor
      o.r = { x: 0, y: 0.1, z: -0.35 };
      o.h = { x: 0.06, y: -0.25, z: 0 };
      card.position.y = 0.42 + (still ? 0 : Math.sin(t * 3) * 0.008);
    } else if (move === 'tired') {
      o.h = { x: 0.38 + breathe, y: 0, z: 0.08 };
      o.l = { x: 0, y: -0.3, z: -0.75 };
      o.r = { x: 0, y: 0.3, z: 0.75 };
    } else if (move === 'work' && character.move) {
      character.move(still ? 0.9 : t, o, props);
      worked = true;
    }
    var k = still ? 1 : Math.min(1, dt * 10) || 1;
    [['armL', o.l], ['armR', o.r], ['head', o.h]].forEach(function (pair) {
      var e = eased[pair[0]] || (eased[pair[0]] = { x: pair[1].x, y: pair[1].y, z: pair[1].z });
      ['x', 'y', 'z'].forEach(function (a) { e[a] += (pair[1][a] - e[a]) * k; });
      bones[pair[0]].rotation.set(e.x, e.y, e.z);
    });
    gltf.scene.position.y = (sitting ? 0.1 : seated ? 0.06 : 0) + (still || sitting ? 0 : o.jump);
    turned += (o.turn - turned) * k;
    root.rotation.y = -0.12 + turned;
    if (!still && move !== 'tired' && move !== 'card' && move !== 'point' && t > (move === 'work' ? 6 : 4)) move = 'idle';
  }

  // ---- framing: the FRAME rectangle fitted inside the box, like CSS object-fit: contain ----
  function frame(w, h) {
    var aspect = w / h;
    var visible = aspect > FRAME.width / FRAME.height ? FRAME.height : FRAME.width / aspect;
    var distance = visible / (2 * Math.tan(camera.fov * Math.PI / 360));
    camera.aspect = aspect;
    camera.position.set(0, FRAME.centre + distance * 0.08, distance);
    camera.lookAt(0, FRAME.centre, 0);
    camera.updateProjectionMatrix();
  }
  var width = 0, height = 0;
  function size() {
    width = opts.capture ? opts.capture.width : box.clientWidth;
    height = opts.capture ? opts.capture.height : box.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    frame(width, height);
    render(0);
  }
  function render(dt) {
    time += dt;
    pose(dt);
    renderer.render(scene, camera);
  }

  var canvas = renderer.domElement;
  canvas.className = 'alive-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  var resize = window.ResizeObserver ? new ResizeObserver(size) : null;
  if (resize) resize.observe(box);
  size();

  // ---- the loop: paused when the tab is hidden; with "reduce motion" it only draws after a change ----
  var clock = new T.Clock(), running = false, frames = 0, counted = 0;
  function tick() {
    var dt = Math.min(0.05, clock.getDelta());
    render(dt);
    if (opts.onSlow && counted < 3) {
      counted += dt;
      frames++;
      if (counted >= 3 && frames / counted < 25) opts.onSlow();
    }
  }
  function run(on) {
    if (on === running || opts.capture) return;
    running = on;
    clock.getDelta();
    renderer.setAnimationLoop(on ? tick : null);
  }
  function visibility() { run(!document.hidden && !still); }
  document.addEventListener('visibilitychange', visibility);
  visibility();

  return {
    canvas: canvas,
    go: function (next, where) {
      move = next || 'idle';
      side = where || side;
      t0 = time;
      if (still) render(0);
    },
    // the creator's live preview: change the look without loading the page again
    update: function (next) {
      return apply(next).then(function () { render(0); });
    },
    // A picture of the character, by default a 540 x 540 PNG standing, for the still picture (same FRAME).
    // o: { width, height, move (a pose, e.g. 'hi'), bare (only the character: no floor or theme), canvas
    // (return a copy on a canvas instead of a data URL) }. Used for the visiting card and the link preview.
    snapshot: function (o) {
      o = o || {};
      var w = o.width || 540, h = o.height || 540;
      var was = { move: move, still: still, t0: t0 }, hidden = [disc, floor, place].filter(Boolean);
      move = o.move || 'idle';
      still = true;
      if (o.bare) hidden.forEach(function (m) { m.visible = false; });
      renderer.setPixelRatio(1);
      renderer.setSize(w, h, false);
      frame(w, h);
      render(0);
      var out;
      if (o.canvas) {
        out = document.createElement('canvas');
        out.width = w; out.height = h;
        out.getContext('2d').drawImage(canvas, 0, 0);
      } else {
        out = canvas.toDataURL('image/png');
      }
      hidden.forEach(function (m) { m.visible = true; });
      still = was.still; move = was.move; t0 = was.t0;
      renderer.setPixelRatio(Math.min(opts.capture ? 1 : 2, window.devicePixelRatio || 1));
      size();
      return out;
    },
    draw: function (seconds) {
      for (var i = 0; i < Math.round(seconds / 0.04); i++) render(0.04);
    },
    stop: function () {
      run(false);
      document.removeEventListener('visibilitychange', visibility);
      if (resize) resize.disconnect();
      renderer.dispose();
      if (canvas.parentNode) canvas.parentNode.removeChild(canvas);
    }
  };
}

// ---- themes: where the character stands (alive.py THEMES; the page background is in alive.css) ----
// floor: the soft round floor under the character. Everything else is made from simple shapes, kept
// behind and beside the character, so it never covers it. back: the page background, top to bottom
// (the same as alive.css), for pictures drawn in the browser: the visiting card and the link preview.
export var THEMES = {
  simple: { floor: ['#ffffff', 0.35, 0.5], back: ['#eef9f6', '#d5f0ea', '#c4e8df'] },
  office: { floor: ['#d9b98f', 0.75, 0.62], back: ['#f8f2ea', '#efe4d6', '#e2d0ba'], make: office },
  park: { floor: ['#8cc36b', 0.8, 0.75], back: ['#d8eefa', '#e6f5ee', '#cbe6bd'], make: park },
  terminal: { floor: ['#334155', 0.85, 0.62], back: ['#0b1220', '#111827', '#1e293b'], make: terminal, dark: true },
  space: { floor: ['#94a3b8', 0.9, 0.72], back: ['#0b1026', '#1e1b4b', '#312e81'], make: space, dark: true },
  lab: { floor: ['#e2e8f0', 0.9, 0.62], back: ['#f8fafc', '#e0f2fe', '#dbeafe'], make: lab },
  stadium: { floor: ['#4caf50', 0.85, 1.1], back: ['#bfdbfe', '#dbeafe', '#86c98a'], make: stadium },
  classroom: { floor: ['#c9a47a', 0.75, 0.62], back: ['#fdf6e3', '#f5ecd7', '#e7d5b5'], make: classroom },
  kitchen: { floor: ['#cbd5e1', 0.85, 0.62], back: ['#f8fafc', '#eef2f7', '#dbe3ec'], make: kitchen },
  workshop: { floor: ['#a8865c', 0.8, 0.65], back: ['#f3ece3', '#e7dccd', '#cdb89c'], make: workshop },
  studio: { floor: ['#4b5563', 0.55, 0.62], back: ['#f5f3ff', '#ede9fe', '#ddd6fe'], make: studio }
};
// a round soft-edged floor: the colour fades out towards the edge
function softDisc(T, colour, opacity) {
  var c = document.createElement('canvas');
  c.width = c.height = 128;
  var g = c.getContext('2d'), grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(255,255,255,1)'); grad.addColorStop(0.6, 'rgba(255,255,255,0.85)'); grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad; g.fillRect(0, 0, 128, 128);
  return new T.MeshBasicMaterial({ color: colour, transparent: true, opacity: opacity, depthWrite: false, alphaMap: new T.CanvasTexture(c) });
}
function office(s) {
  var g = s.group(), T = s.T;
  // the window on the wall behind, with the sky in it
  var w = s.group();
  s.add(w, s.box(0.62, 0.5, 0.03, 0.01), '#f8f4ee');
  s.add(w, s.box(0.56, 0.44, 0.012), '#bfe3f5', 0, 0, 0.012);
  s.add(w, s.box(0.56, 0.018, 0.02), '#f8f4ee', 0, 0, 0.018);
  s.add(w, s.box(0.018, 0.44, 0.02), '#f8f4ee', 0, 0, 0.018);
  s.add(w, s.box(0.68, 0.03, 0.08, 0.008), '#efe6d8', 0, -0.26, 0.03);
  s.add(w, s.ball(0.05), '#ffffff', -0.15, 0.1, 0.014).scale.set(1.6, 0.6, 0.2);
  s.add(w, s.ball(0.04), '#ffffff', 0.14, -0.08, 0.014).scale.set(1.8, 0.6, 0.2);
  w.position.set(-0.5, 0.66, -1.1);
  g.add(w);
  // the desk with a screen, a lamp and a mug
  var d = s.group(), wood = '#b98a5e';
  s.add(d, s.box(0.62, 0.03, 0.3, 0.01), wood, 0, 0.36, 0);
  [-0.28, 0.28].forEach(function (x) { s.add(d, s.box(0.03, 0.36, 0.26, 0.006), '#9c7148', x, 0.18, 0); });
  s.add(d, s.box(0.22, 0.14, 0.012, 0.006), '#2b2f3a', 0.06, 0.48, -0.06);
  s.add(d, s.box(0.2, 0.12, 0.004), '#9ad0ec', 0.06, 0.48, -0.053);
  s.add(d, s.box(0.02, 0.06, 0.02), '#2b2f3a', 0.06, 0.4, -0.07);
  s.add(d, s.cylinder(0.022, 0.02, 0.05, 16), '#ffffff', -0.2, 0.4, 0.05);
  s.add(d, s.cylinder(0.04, 0.05, 0.012, 16), '#334155', -0.17, 0.381, -0.08);
  s.add(d, s.cylinder(0.006, 0.006, 0.16, 8), '#334155', -0.17, 0.46, -0.08, 0, 0, 0.25);
  s.add(d, s.cylinder(0.02, 0.05, 0.05, 16), '#f59e0b', -0.2, 0.54, -0.08, 0, 0, -0.5);
  d.position.set(0.62, 0, -0.62); d.rotation.y = -0.35;
  g.add(d);
  // the plant in a pot
  var p = s.group();
  s.add(p, s.cylinder(0.075, 0.06, 0.13, 20), '#e2725b', 0, 0.065, 0);
  s.add(p, s.cylinder(0.078, 0.078, 0.02, 20), '#c95f49', 0, 0.13, 0);
  [[0, 0.26, 0, 0.09], [-0.05, 0.2, 0.03, 0.07], [0.055, 0.21, -0.02, 0.07], [0.01, 0.33, 0.01, 0.06]].forEach(function (b) {
    s.add(p, new T.IcosahedronGeometry(b[3], 0), '#3f9b5a', b[0], b[1], b[2]);
  });
  p.position.set(-0.5, 0, -0.3);
  g.add(p);
  return g;
}
function park(s) {
  var g = s.group(), T = s.T;
  // the path from the back to the front, fading at both ends
  var c = document.createElement('canvas');
  c.width = 16; c.height = 128;
  var x = c.getContext('2d'), grad = x.createLinearGradient(0, 0, 0, 128);
  grad.addColorStop(0, 'rgba(255,255,255,0)'); grad.addColorStop(0.25, 'rgba(255,255,255,1)');
  grad.addColorStop(0.8, 'rgba(255,255,255,1)'); grad.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = grad; x.fillRect(0, 0, 16, 128);
  var path = new T.Mesh(new T.PlaneGeometry(0.46, 3), new T.MeshBasicMaterial({ color: '#eadcb8', transparent: true, depthWrite: false, alphaMap: new T.CanvasTexture(c) }));
  path.rotation.x = -Math.PI / 2; path.position.set(0, 0.001, -1.1);    // drawn after the grass
  g.add(path);
  // trees
  [[-0.7, -0.9, 1], [0.78, -1.35, 1.15], [-0.25, -2.1, 0.9]].forEach(function (t) {
    var tree = s.group();
    s.add(tree, s.cylinder(0.035, 0.05, 0.4, 10), '#8a5a2b', 0, 0.2, 0);
    [[0, 0.5, 0, 0.2], [-0.12, 0.42, 0.04, 0.14], [0.13, 0.44, -0.02, 0.15], [0.02, 0.64, 0.02, 0.13]].forEach(function (b) {
      s.add(tree, new T.IcosahedronGeometry(b[3], 1), '#4f9d4a', b[0], b[1], b[2]);
    });
    tree.position.set(t[0], 0, t[1]); tree.scale.setScalar(t[2]);
    g.add(tree);
  });
  // a bench
  var b = s.group(), wood = '#b5733b', iron = '#3a3f4b';
  s.add(b, s.box(0.5, 0.025, 0.12, 0.006), wood, 0, 0.17, 0);
  s.add(b, s.box(0.5, 0.06, 0.02, 0.006), wood, 0, 0.27, -0.06);
  [-0.21, 0.21].forEach(function (x) {
    s.add(b, s.box(0.02, 0.17, 0.1), iron, x, 0.085, 0);
    s.add(b, s.box(0.02, 0.14, 0.02), iron, x, 0.24, -0.06);
  });
  b.position.set(0.55, 0, -0.55); b.rotation.y = -0.4;
  g.add(b);
  // bushes and flowers
  [[-0.45, -0.35, 0.09], [0.38, 0.05, 0.06]].forEach(function (q) { s.add(g, s.ball(q[2]), '#5aa84f', q[0], q[2] * 0.6, q[1]).scale.y = 0.75; });
  [[-0.36, -0.22, '#f472b6'], [-0.52, -0.25, '#facc15'], [0.45, 0.12, '#f87171']].forEach(function (f) { s.add(g, s.ball(0.022), f[2], f[0], 0.1, f[1]); });
  return g;
}

// a thing that shines (screens, neon, flames): it keeps its colour in the dark
function glow(m, colour, strength) {
  m.material.emissive.set(colour);
  m.material.emissiveIntensity = strength == null ? 0.9 : strength;
  m.castShadow = false;
  return m;
}
// a fixed scatter of numbers between 0 and 1 (the same picture every time)
function scatter(n, seed) {
  var out = [], x = seed || 7;
  for (var i = 0; i < n; i++) { x = (x * 9301 + 49297) % 233280; out.push(x / 233280); }
  return out;
}
// a flat shape on the ground, drawn after the floor
function onGround(s, geometry, colour, x, z, ry) {
  var m = new s.T.Mesh(geometry, new s.T.MeshBasicMaterial({ color: colour, depthWrite: false }));
  m.rotation.set(-Math.PI / 2, 0, ry || 0);
  m.position.set(x || 0, 0.001, z || 0);
  return m;
}
function terminal(s) {
  var g = s.group();
  // the desk with two screens full of code, a keyboard and a mug
  var d = s.group(), dark = '#1f2633', code = ['#22c55e', '#4ade80', '#38bdf8', '#a3e635', '#22c55e', '#f472b6', '#4ade80'];
  s.add(d, s.box(0.66, 0.03, 0.3, 0.01), '#2a3140', 0, 0.36, 0);
  [-0.3, 0.3].forEach(function (x) { s.add(d, s.box(0.03, 0.36, 0.26, 0.006), '#151a23', x, 0.18, 0); });
  [[-0.1, 0.25], [0.17, -0.25]].forEach(function (m, n) {
    var screen = s.group();
    s.add(screen, s.box(0.24, 0.16, 0.012, 0.006), '#0b0f17', 0, 0, 0);
    glow(s.add(screen, s.box(0.222, 0.142, 0.003), '#05080d', 0, 0, 0.007), '#04110a', 1);
    var r = scatter(7, 11 + n);
    for (var i = 0; i < 7; i++) {
      var w = 0.05 + r[i] * 0.12;
      glow(s.add(screen, s.box(w, 0.008, 0.002, 0.001), code[(i + n) % code.length], -0.095 + w / 2 + (i % 3) * 0.012, 0.055 - i * 0.017, 0.0095), code[(i + n) % code.length]);
    }
    s.add(screen, s.box(0.02, 0.06, 0.02), '#0b0f17', 0, -0.1, -0.01);
    screen.position.set(m[0], 0.5, -0.06); screen.rotation.y = m[1];
    d.add(screen);
  });
  s.add(d, s.box(0.2, 0.012, 0.07, 0.004), dark, 0.02, 0.383, 0.07);
  glow(s.add(d, s.box(0.18, 0.003, 0.05, 0.001), '#0ea5e9', 0.02, 0.39, 0.07), '#0369a1', 0.6);
  s.add(d, s.cylinder(0.022, 0.02, 0.05, 16), '#e2e8f0', -0.24, 0.4, 0.05);
  d.position.set(0.62, 0, -0.62); d.rotation.y = -0.35;
  g.add(d);
  // a server rack with blinking lights on the left
  var rack = s.group();
  s.add(rack, s.box(0.26, 0.78, 0.22, 0.01), '#161b24', 0, 0.39, 0);
  for (var i = 0; i < 7; i++) {
    s.add(rack, s.box(0.22, 0.06, 0.005, 0.003), '#252c3a', 0, 0.12 + i * 0.09, 0.111);
    glow(s.add(rack, s.ball(0.008), i % 3 ? '#22c55e' : '#38bdf8', -0.08, 0.12 + i * 0.09, 0.116), i % 3 ? '#22c55e' : '#38bdf8', 1.4);
    glow(s.add(rack, s.ball(0.008), i % 2 ? '#f59e0b' : '#22c55e', -0.055, 0.12 + i * 0.09, 0.116), i % 2 ? '#f59e0b' : '#22c55e', 1.4);
  }
  rack.position.set(-0.62, 0, -0.55); rack.rotation.y = 0.35;
  g.add(rack);
  // a neon line on the wall behind
  glow(s.add(g, s.box(1.0, 0.018, 0.018, 0.008), '#22d3ee', 0, 1.0, -1.4), '#22d3ee', 1.6);
  glow(s.add(g, s.box(0.6, 0.012, 0.012, 0.005), '#a855f7', 0.15, 0.94, -1.38), '#a855f7', 1.6);
  return g;
}
function space(s) {
  var g = s.group(), T = s.T;
  // stars far behind, a planet with a ring and a moon
  var r = scatter(90, 3);
  for (var i = 0; i < 30; i++) {
    glow(s.add(g, s.ball(0.006 + r[i + 60] * 0.008), '#ffffff', -1.8 + r[i] * 3.6, 0.25 + r[i + 30] * 1.5, -2.6 - r[i + 60] * 0.6), '#ffffff', 1);
  }
  var planet = s.group();
  s.add(planet, s.ball(0.2), '#f59e0b');
  s.add(planet, s.ring(0.3, 0.018), '#fcd34d', 0, 0, 0, Math.PI / 2.4, 0, 0.3);
  planet.position.set(-0.72, 0.82, -1.7);
  g.add(planet);
  glow(s.add(g, s.ball(0.07), '#e2e8f0', 0.85, 1.25, -1.9), '#94a3b8', 0.4);
  // a small rocket on the right
  var rk = s.group();
  s.add(rk, s.cylinder(0.07, 0.07, 0.32, 24), '#f8fafc', 0, 0.26, 0);
  s.add(rk, s.cylinder(0, 0.07, 0.14, 24), '#ef4444', 0, 0.49, 0);
  s.add(rk, s.ball(0.03), '#38bdf8', 0, 0.32, 0.062);
  [0, 2.094, 4.189].forEach(function (a) {
    var fin = s.add(rk, s.box(0.012, 0.11, 0.08, 0.004), '#ef4444', Math.sin(a) * 0.075, 0.13, Math.cos(a) * 0.075);
    fin.rotation.y = a;
  });
  glow(s.add(rk, s.cylinder(0.05, 0.015, 0.1, 16), '#fb923c', 0, 0.06, 0), '#f97316', 1.4);
  rk.position.set(0.66, 0, -0.62); rk.rotation.z = -0.08;
  g.add(rk);
  // craters on the moon-rock floor
  [[-0.42, -0.25, 0.07], [0.32, 0.12, 0.05], [-0.1, -0.55, 0.05]].forEach(function (c) {
    g.add(onGround(s, new T.CircleGeometry(c[2], 24), '#7c8798', c[0], c[1]));
  });
  return g;
}
function lab(s) {
  var g = s.group();
  // the lab bench with flasks and a microscope
  var b = s.group();
  s.add(b, s.box(0.66, 0.03, 0.3, 0.008), '#f1f5f9', 0, 0.36, 0);
  s.add(b, s.box(0.62, 0.34, 0.26, 0.01), '#cbd5e1', 0, 0.17, 0);
  s.add(b, s.box(0.005, 0.28, 0.005), '#94a3b8', 0, 0.17, 0.131);
  [['#22c55e', -0.22, 0.045, 0.1], ['#3b82f6', -0.12, 0.035, 0.13], ['#ec4899', -0.02, 0.04, 0.09]].forEach(function (f) {
    var flask = s.group();
    var glass = s.add(flask, s.ball(f[2]), '#e0f2fe', 0, f[2], 0);
    glass.material.transparent = true; glass.material.opacity = 0.45;
    glow(s.add(flask, s.ball(f[2] * 0.78), f[0], 0, f[2] * 0.8, 0), f[0], 0.35).scale.y = 0.7;
    var neck = s.add(flask, s.cylinder(0.012, 0.012, f[3], 12), '#e0f2fe', 0, f[2] * 1.8 + f[3] / 2, 0);
    neck.material.transparent = true; neck.material.opacity = 0.5;
    flask.position.set(f[1], 0.375, 0.02);
    b.add(flask);
  });
  var m = s.group(), metal = '#475569';
  s.add(m, s.box(0.09, 0.015, 0.08, 0.004), metal, 0, 0.008, 0);
  s.add(m, s.box(0.018, 0.14, 0.018, 0.004), metal, 0, 0.08, -0.03);
  s.add(m, s.cylinder(0.018, 0.022, 0.09, 16), '#1e293b', 0, 0.15, 0.0, -0.5);
  s.add(m, s.box(0.06, 0.008, 0.05, 0.002), '#94a3b8', 0, 0.06, 0.005);
  m.position.set(0.18, 0.375, 0);
  b.add(m);
  b.position.set(0.62, 0, -0.62); b.rotation.y = -0.35;
  g.add(b);
  // a shelf of jars on the wall, and a poster of a molecule
  var sh = s.group();
  s.add(sh, s.box(0.56, 0.02, 0.12, 0.005), '#e2e8f0', 0, 0, 0);
  [['#fde68a', -0.2], ['#bbf7d0', -0.08], ['#bfdbfe', 0.04], ['#fbcfe8', 0.16]].forEach(function (j) {
    s.add(sh, s.cylinder(0.035, 0.035, 0.09, 16), j[0], j[1], 0.055, 0);
    s.add(sh, s.cylinder(0.037, 0.037, 0.02, 16), '#64748b', j[1], 0.11, 0);
  });
  sh.position.set(-0.5, 0.68, -1.1);
  g.add(sh);
  var mol = s.group();
  [[0, 0, '#0ea5e9'], [0.09, 0.06, '#f43f5e'], [-0.09, 0.06, '#f43f5e'], [0, -0.1, '#22c55e']].forEach(function (a) { s.add(mol, s.ball(0.03), a[2], a[0], a[1], 0); });
  [[0.045, 0.03, -0.6], [-0.045, 0.03, 0.6], [0, -0.05, 0]].forEach(function (l) { s.add(mol, s.cylinder(0.007, 0.007, 0.1, 8), '#94a3b8', l[0], l[1], -0.01, 0, 0, Math.PI / 2 + l[2] - (l[2] ? 0 : Math.PI / 2)); });
  mol.position.set(0.3, 0.84, -1.3);
  g.add(mol);
  return g;
}
function classroom(s) {
  var g = s.group();
  // the chalkboard on the wall, with a sum, a few letters and the chalk tray
  var b = s.group();
  s.add(b, s.box(0.78, 0.46, 0.03, 0.01), '#a16207');
  s.add(b, s.box(0.72, 0.4, 0.012), '#1f4d3a', 0, 0, 0.012);
  [[-0.22, 0.1, 0.16], [-0.06, 0.1, 0.06], [0.12, 0.1, 0.2], [-0.18, -0.02, 0.24], [0.1, -0.02, 0.12], [-0.1, -0.12, 0.3]].forEach(function (l) {
    s.add(b, s.box(l[2], 0.014, 0.004), '#e5e7eb', l[0], l[1], 0.02);
  });
  s.add(b, s.ring(0.04, 0.006), '#fde68a', 0.24, -0.12, 0.02);
  s.add(b, s.box(0.7, 0.02, 0.05, 0.004), '#a16207', 0, -0.22, 0.03);
  s.add(b, s.box(0.05, 0.012, 0.012, 0.004), '#ffffff', -0.2, -0.205, 0.04);
  b.position.set(-0.42, 0.72, -1.15);
  g.add(b);
  // the teacher's desk with books, an apple and a globe
  var d = s.group(), wood = '#c08a4f';
  s.add(d, s.box(0.6, 0.03, 0.3, 0.01), wood, 0, 0.36, 0);
  s.add(d, s.box(0.56, 0.3, 0.02, 0.006), '#a8743e', 0, 0.2, 0.13);
  [-0.27, 0.27].forEach(function (x) { s.add(d, s.box(0.03, 0.36, 0.26, 0.006), '#a8743e', x, 0.18, 0); });
  [['#2563eb', 0.4], ['#dc2626', 0.43], ['#16a34a', 0.46]].forEach(function (k, i) { s.add(d, s.box(0.16 - i * 0.015, 0.028, 0.11, 0.004), k[0], -0.16, k[1] - 0.025, 0, 0, 0.1 - i * 0.08); });
  s.add(d, s.ball(0.032), '#ef4444', 0.0, 0.41, 0.02);
  s.add(d, s.cylinder(0.003, 0.003, 0.02, 6), '#78350f', 0.0, 0.445, 0.02);
  var globe = s.group();
  s.add(globe, s.cylinder(0.035, 0.045, 0.015, 16), '#78350f', 0, 0.008, 0);
  s.add(globe, s.cylinder(0.005, 0.005, 0.06, 6), '#78350f', 0, 0.04, 0);
  s.add(globe, s.ball(0.06), '#38bdf8', 0, 0.12, 0);
  s.add(globe, s.ball(0.035), '#4ade80', 0.03, 0.14, 0.03).scale.set(1, 0.7, 0.5);
  s.add(globe, s.ring(0.066, 0.004), '#a16207', 0, 0.12, 0, 0, 0, 0.4);
  globe.position.set(0.17, 0.375, 0);
  d.add(globe);
  d.position.set(0.62, 0, -0.62); d.rotation.y = -0.35;
  g.add(d);
  return g;
}
function kitchen(s) {
  var g = s.group();
  // tiles on the wall behind, and a shelf of jars and plates
  var w = s.group();
  for (var r = 0; r < 3; r++) for (var c = 0; c < 6; c++) s.add(w, s.box(0.1, 0.1, 0.01, 0.006), (r + c) % 2 ? '#ffffff' : '#e0f2fe', -0.27 + c * 0.108, r * 0.108, 0);
  w.position.set(-0.42, 0.42, -1.2);
  g.add(w);
  var sh = s.group();
  s.add(sh, s.box(0.6, 0.02, 0.12, 0.005), '#b98a5e', 0, 0, 0);
  [['#fde68a', -0.22], ['#fecaca', -0.12], ['#bbf7d0', -0.02]].forEach(function (j) {
    s.add(sh, s.cylinder(0.035, 0.035, 0.08, 16), j[0], j[1], 0.05, 0);
    s.add(sh, s.cylinder(0.037, 0.037, 0.02, 16), '#b98a5e', j[1], 0.1, 0);
  });
  [0.1, 0.17].forEach(function (x) { s.add(sh, s.cylinder(0.06, 0.06, 0.01, 24), '#f8fafc', x, 0.065, -0.02, Math.PI / 2 - 0.15); });
  sh.position.set(-0.42, 0.84, -1.15);
  g.add(sh);
  // the counter with a stove, a pot and a pan
  var k = s.group();
  s.add(k, s.box(0.66, 0.03, 0.3, 0.008), '#e5e7eb', 0, 0.37, 0);
  s.add(k, s.box(0.62, 0.35, 0.26, 0.01), '#f1f5f9', 0, 0.18, 0);
  [-0.15, 0.15].forEach(function (x) { s.add(k, s.box(0.26, 0.28, 0.01, 0.006), '#cbd5e1', x, 0.18, 0.131); s.add(k, s.box(0.05, 0.012, 0.012, 0.004), '#64748b', x, 0.3, 0.14); });
  [-0.12, 0.12].forEach(function (x) { s.add(k, s.ring(0.05, 0.007), '#334155', x, 0.39, 0, Math.PI / 2); });
  s.add(k, s.cylinder(0.06, 0.055, 0.08, 20), '#94a3b8', -0.12, 0.43, 0);
  s.add(k, s.cylinder(0.063, 0.063, 0.01, 20), '#64748b', -0.12, 0.475, 0);
  s.add(k, s.ball(0.01), '#1f2937', -0.12, 0.485, 0);
  s.add(k, s.cylinder(0.065, 0.06, 0.02, 20), '#1f2937', 0.12, 0.4, 0);
  s.add(k, s.box(0.12, 0.012, 0.02, 0.004), '#1f2937', 0.24, 0.405, 0.03, 0, -0.3);
  k.position.set(0.62, 0, -0.62); k.rotation.y = -0.35;
  g.add(k);
  return g;
}
function workshop(s) {
  var g = s.group();
  // a pegboard of tools on the wall
  var p = s.group(), steel = '#64748b';
  s.add(p, s.box(0.7, 0.46, 0.02, 0.006), '#d6b48a');
  for (var r = 0; r < 4; r++) for (var c = 0; c < 7; c++) s.add(p, s.ball(0.006), '#a8865c', -0.3 + c * 0.1, -0.17 + r * 0.11, 0.012);
  // a hammer, a wrench, a saw and a screwdriver
  s.add(p, s.box(0.02, 0.2, 0.012, 0.004), '#92400e', -0.24, -0.02, 0.02);
  s.add(p, s.box(0.1, 0.035, 0.02, 0.006), steel, -0.24, 0.09, 0.022);
  s.add(p, s.box(0.02, 0.2, 0.01, 0.004), steel, -0.1, 0, 0.02);
  s.add(p, s.ring(0.025, 0.008), steel, -0.1, 0.11, 0.02);
  s.add(p, s.box(0.13, 0.16, 0.006, 0.004), '#cbd5e1', 0.07, -0.02, 0.02, 0, 0, 0.08);
  s.add(p, s.box(0.04, 0.06, 0.016, 0.006), '#dc2626', 0.02, 0.09, 0.022);
  s.add(p, s.box(0.022, 0.07, 0.018, 0.006), '#facc15', 0.24, 0.06, 0.022);
  s.add(p, s.box(0.006, 0.1, 0.006), steel, 0.24, -0.03, 0.022);
  p.position.set(-0.42, 0.7, -1.15);
  g.add(p);
  // the workbench with a toolbox and a few planks
  var b = s.group(), wood = '#b07a45';
  s.add(b, s.box(0.66, 0.045, 0.3, 0.008), wood, 0, 0.36, 0);
  [-0.29, 0.29].forEach(function (x) { [-0.11, 0.11].forEach(function (z) { s.add(b, s.box(0.04, 0.34, 0.04, 0.006), '#8a5a2b', x, 0.17, z); }); });
  s.add(b, s.box(0.6, 0.02, 0.24, 0.006), '#8a5a2b', 0, 0.1, 0);
  var box = s.group();
  s.add(box, s.box(0.2, 0.09, 0.1, 0.01), '#dc2626', 0, 0.045, 0).userData.colour = true;
  s.add(box, s.box(0.1, 0.012, 0.02, 0.004), '#1f2937', 0, 0.11, 0);
  [-0.045, 0.045].forEach(function (x) { s.add(box, s.box(0.012, 0.03, 0.012, 0.003), '#1f2937', x, 0.095, 0); });
  box.position.set(-0.14, 0.385, 0);
  b.add(box);
  [0, 1].forEach(function (i) { s.add(b, s.box(0.28, 0.02, 0.06, 0.004), i ? '#e2b77d' : '#d4a56a', 0.15, 0.393 + i * 0.02, 0.02 - i * 0.02, 0, 0.1 * i); });
  b.position.set(0.62, 0, -0.62); b.rotation.y = -0.35;
  g.add(b);
  return g;
}
function studio(s, look) {
  var g = s.group(), accent = (look && look.colour) || '#7c3aed';
  // soft panels on the wall, in the owner's colour and grey
  var w = s.group();
  for (var r = 0; r < 2; r++) for (var c = 0; c < 3; c++) {
    var tile = s.add(w, s.box(0.2, 0.2, 0.04, 0.03), (r + c) % 2 ? '#e5e7eb' : accent, -0.22 + c * 0.22, r * 0.22, 0);
    if (!((r + c) % 2)) tile.userData.colour = true;
  }
  w.position.set(-0.45, 0.62, -1.2);
  g.add(w);
  // a big light on a stand, on the left
  var l = s.group(), dark = '#1f2937';
  s.add(l, s.cylinder(0.006, 0.01, 0.62, 8), dark, 0, 0.31, 0);
  [0, 2.1, 4.2].forEach(function (a) { s.add(l, s.cylinder(0.005, 0.005, 0.2, 6), dark, Math.cos(a) * 0.07, 0.03, Math.sin(a) * 0.07, Math.sin(a) * 0.9, 0, -Math.cos(a) * 0.9); });
  s.add(l, s.box(0.2, 0.16, 0.06, 0.01), dark, 0, 0.7, 0, 0.2);
  glow(s.add(l, s.box(0.18, 0.14, 0.01), '#fffbeb', 0, 0.705, 0.035, 0.2), '#fef3c7', 0.7);
  l.position.set(-0.75, 0, -0.55); l.rotation.y = 0.5;
  g.add(l);
  // a speaker and a microphone stand, on the right
  var r2 = s.group();
  s.add(r2, s.box(0.24, 0.42, 0.2, 0.02), '#111827', 0, 0.21, 0);
  s.add(r2, s.cylinder(0.075, 0.075, 0.01, 24), '#374151', 0, 0.14, 0.101, Math.PI / 2);
  s.add(r2, s.cylinder(0.03, 0.03, 0.012, 20), '#6b7280', 0, 0.14, 0.104, Math.PI / 2);
  s.add(r2, s.cylinder(0.04, 0.04, 0.01, 20), '#374151', 0, 0.32, 0.101, Math.PI / 2);
  s.add(r2, s.cylinder(0.006, 0.006, 0.62, 8), dark, 0.24, 0.31, 0.04);
  s.add(r2, s.cylinder(0.05, 0.05, 0.01, 16), dark, 0.24, 0.005, 0.04);
  s.add(r2, s.cylinder(0.018, 0.014, 0.07, 12), '#9ca3af', 0.24, 0.66, 0.06, -0.5);
  r2.position.set(0.62, 0, -0.62); r2.rotation.y = -0.35;
  g.add(r2);
  return g;
}
function stadium(s, look) {
  var g = s.group(), T = s.T, seat = (look && look.colour) || '#1d4ed8';
  // pitch lines: the halfway line, the centre circle and the spot
  g.add(onGround(s, new T.PlaneGeometry(3.2, 0.025), '#f8fafc', 0, -0.35));
  g.add(onGround(s, new T.RingGeometry(0.42, 0.445, 48), '#f8fafc', 0, -0.35));
  g.add(onGround(s, new T.CircleGeometry(0.025, 16), '#f8fafc', 0, -0.35));
  // the goal on the left, at an angle
  var goal = s.group(), white = '#f8fafc';
  [-0.32, 0.32].forEach(function (x) { s.add(goal, s.cylinder(0.014, 0.014, 0.4, 10), white, x, 0.2, 0); });
  s.add(goal, s.cylinder(0.014, 0.014, 0.66, 10), white, 0, 0.4, 0, 0, 0, Math.PI / 2);
  var net = s.add(goal, s.box(0.64, 0.38, 0.2, 0.01), '#e2e8f0', 0, 0.19, -0.11);
  net.material.transparent = true; net.material.opacity = 0.35; net.castShadow = false;
  goal.position.set(-0.7, 0, -0.85); goal.rotation.y = 0.5;
  g.add(goal);
  // the stands far behind, in the owner's colour, with floodlights
  for (var i = 0; i < 4; i++) {
    s.add(g, s.box(2.7, 0.12, 0.3, 0.04), i % 2 ? seat : '#cbd5e1', 0, 0.06 + i * 0.12, -2.6 - i * 0.3);
  }
  [-1.2, 1.2].forEach(function (x) {
    s.add(g, s.cylinder(0.018, 0.024, 1.5, 10), '#64748b', x, 0.75, -2.4);
    glow(s.add(g, s.box(0.24, 0.1, 0.04, 0.008), '#fef9c3', x, 1.5, -2.38), '#fef08a', 1.2);
  });
  return g;
}

// ---- hair that shares its colour area with the eyes: the eyes and mouth sit flat on the front of
// the face, in its lower half; everything else in that area is hair (the fringe, the back, a bun) ----
function splitHair(mesh, info) {
  if (!info.mixed || mesh.userData.split) return;
  var p = mesh.geometry.attributes.position, cells = mesh.geometry.attributes._cell;
  var front = -9, top = -9, bottom = 9;
  for (var i = 0; i < p.count; i++) {
    if (cells.getX(i) !== info.skin) continue;
    front = Math.max(front, p.getZ(i)); top = Math.max(top, p.getY(i)); bottom = Math.min(bottom, p.getY(i));
  }
  var eyesTop = bottom + (top - bottom) * 0.55;
  for (i = 0; i < p.count; i++) {
    if (cells.getX(i) === info.mixed && (p.getZ(i) < front - 0.05 || p.getY(i) > eyesTop)) cells.setX(i, HAIR);
  }
  mesh.userData.split = true;
}

// leave out the triangles of some colour areas (hair under a hijab). With line, only the ones that
// reach above that height of the face (0 = its bottom, 1 = its top): hair under a hat.
var HAT_LINE = 0.93;
function cut(mesh, list, line, skin) {
  var all = mesh.userData.index, cells = mesh.geometry.attributes._cell, p = mesh.geometry.attributes.position;
  if (!list.length) { mesh.geometry.setIndex(Array.prototype.slice.call(all)); return; }
  var top = -9, bottom = 9, i;
  for (i = 0; i < p.count; i++) if (cells.getX(i) === skin) { top = Math.max(top, p.getY(i)); bottom = Math.min(bottom, p.getY(i)); }
  var limit = line ? bottom + (top - bottom) * line : -9;
  var out = [];
  for (i = 0; i < all.length; i += 3) {
    var hidden = list.indexOf(cells.getX(all[i])) >= 0 &&
      (p.getY(all[i]) > limit || p.getY(all[i + 1]) > limit || p.getY(all[i + 2]) > limit);
    if (!hidden) out.push(all[i], all[i + 1], all[i + 2]);
  }
  mesh.geometry.setIndex(out);
}

// the face's own hair colour (the average of its hair area), for a beard when no hair colour is chosen
function naturalHair(T, mesh, info) {
  var cells = mesh.geometry.attributes._cell, baked = mesh.userData.baked, sum = [0, 0, 0], n = 0;
  for (var i = 0; i < cells.count; i++) {
    if ((info.hair || []).indexOf(cells.getX(i)) < 0) continue;
    sum[0] += baked[i * 3]; sum[1] += baked[i * 3 + 1]; sum[2] += baked[i * 3 + 2]; n++;
  }
  return n ? new T.Color().setRGB(sum[0] / n, sum[1] / n, sum[2] / n) : '#3a2a22';
}
// the pack's own glasses and beard (HEAD glasses, beard) are left out, once per head mesh
function trimOwn(mesh, info) {
  if (mesh.userData.trimmed) return;
  mesh.userData.trimmed = true;
  var gone = (info.glasses || []).concat(info.earpiece || []);
  if (info.beard != null) {
    // area 49 is the eyes and the mouth: the beard is the hair below its middle, on the front of the head
    var p = mesh.geometry.attributes.position, cells = mesh.geometry.attributes._cell, top = -9, bottom = 9, i;
    for (i = 0; i < p.count; i++) if (cells.getX(i) === 49) { top = Math.max(top, p.getY(i)); bottom = Math.min(bottom, p.getY(i)); }
    var line = (top + bottom) / 2;
    for (i = 0; i < p.count; i++) if (cells.getX(i) === info.beard && p.getY(i) < line && p.getZ(i) > 0) cells.setX(i, BEARD);
    gone.push(BEARD);
  }
  if (gone.length) leaveOut(mesh, gone);
}
// leave out for good the triangles of colour areas a body shouldn't show ('area' or 'area:t/a/l', as in paint)
function leaveOut(mesh, list) {
  var all = mesh.userData.index, cells = mesh.geometry.attributes._cell, part = mesh.userData.part, out = [];
  for (var i = 0; i < all.length; i += 3) {
    var v = all[i], k = cells.getX(v);
    if (list.indexOf(k) >= 0 || (part && list.indexOf(k + ':' + 'tal'[part[v]]) >= 0)) continue;
    out.push(all[i], all[i + 1], all[i + 2]);
  }
  mesh.userData.index = new all.constructor(out);
  mesh.geometry.setIndex(out);
}

// ---- recolouring by colour area ----
function lum(r, g, b) { return r * 0.3 + g * 0.6 + b * 0.1; }
function paint(T, meshes, body, look, bodySkin, headInfo) {
  meshes.forEach(function (m) {
    var colour = m.geometry.attributes.color, cells = m.geometry.attributes._cell, baked = m.userData.baked;
    var map = {};
    var set = function (list, c) { if (c) (list || []).forEach(function (k) { map[k] = c; }); };
    var tone = look.skin != null && look.skin !== '' ? SKIN_TONES[look.skin] : null;
    if (headInfo) {
      set([headInfo.skin], tone);
      set(headInfo.hair, look.hair);
      set(headInfo.band, look.colour);
    } else {
      for (var area in body.fixed || {}) map[area] = body.fixed[area];
      set(body.colour, look.colour);
      set(body.outfit, look.outfit);
      set(bodySkin, tone);
    }
    // 'area:t/a/l' (only on the torso, arms or legs) wins over the whole area
    var part = m.userData.part, letters = 'tal';
    var colourOf = function (i, k) { return (part && map[k + ':' + letters[part[i]]]) || map[k]; };
    // keep the shading of each area: scale the new colour by how light each vertex was
    var mean = {}, i, k;
    for (i = 0; i < cells.count; i++) {
      k = cells.getX(i);
      var s = mean[k] || (mean[k] = [0, 0]);
      s[0] += lum(baked[i * 3], baked[i * 3 + 1], baked[i * 3 + 2]);
      s[1]++;
    }
    for (i = 0; i < cells.count; i++) {
      k = cells.getX(i);
      var r = baked[i * 3], g = baked[i * 3 + 1], b = baked[i * 3 + 2];
      var want = colourOf(i, k);
      if (want) {
        var c = new T.Color(want), f = Math.min(1.25, lum(r, g, b) / (mean[k][0] / mean[k][1]));
        r = c.r * f; g = c.g * f; b = c.b * f;
      }
      colour.setXYZ(i, r, g, b);
    }
    colour.needsUpdate = true;
  });
}

// cloth around the head with an opening for the face (the hijab), on the head bone
function wrap(s, colour) {
  var T = s.T, g = s.group(), w = 0.395, h = 0.41, fw = 0.325, fh = 0.29, fy = 0.012, back = 0.31;
  var shape = rounded(new T.Shape(), -w / 2, -0.045, w, h, 0.17);
  shape.holes.push(rounded(new T.Path(), -fw / 2, fy, fw, fh, 0.14));
  s.add(g, new T.ExtrudeGeometry(shape, { depth: 0.05, bevelEnabled: true, bevelSize: 0.006, bevelThickness: 0.008, bevelSegments: 3, curveSegments: 12 }), colour, 0, 0, 0.1);
  s.add(g, s.box(w + 0.012, h + 0.012, back, 0.15), colour, 0, h / 2 - 0.045, -0.04);
  var drape = s.add(g, s.cylinder(0.14, 0.215, 0.13, 28), colour, 0, -0.055, 0.02);
  drape.scale.z = 0.86;
  return g;
}
function rounded(o, x, y, w, h, r) {
  o.moveTo(x + r, y); o.lineTo(x + w - r, y); o.quadraticCurveTo(x + w, y, x + w, y + r);
  o.lineTo(x + w, y + h - r); o.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  o.lineTo(x + r, y + h); o.quadraticCurveTo(x, y + h, x, y + h - r);
  o.lineTo(x, y + r); o.quadraticCurveTo(x, y, x + r, y);
  return o;
}

// ---- props from simple shapes (model units) ----
function helpers(T) {
  var add = function (parent, geometry, colour, x, y, z, rx, ry, rz) {
    var m = new T.Mesh(geometry, new T.MeshStandardMaterial({ color: colour, roughness: 0.75 }));
    m.position.set(x || 0, y || 0, z || 0);
    m.rotation.set(rx || 0, ry || 0, rz || 0);
    m.castShadow = true;
    parent.add(m);
    return m;
  };
  return {
    T: T,
    add: add,
    group: function () { return new T.Group(); },
    box: function (w, h, d, r) { r = r || 0.01; return new T.RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)); },
    cylinder: function (a, b, h, s) { return new T.CylinderGeometry(a, b, h, s || 20); },
    ring: function (r, t) { return new T.TorusGeometry(r, t, 10, 36); },
    ball: function (r) { return new T.SphereGeometry(r, 24, 16); }
  };
}

// ---- seats: the character sits in the wheelchair pose on each (the seat's top is at the wheelchair's height) ----
export var SEATS = ['wheelchair', 'sofa', 'office', 'beanbag'];
function seatOf(look) { return SEATS.indexOf(look.seat) >= 0 ? look.seat : look.wheelchair ? 'wheelchair' : ''; }
function makeSeat(s, kind) {
  if (kind === 'wheelchair') return wheelchair(s);
  var g = s.group();
  if (kind === 'sofa') {
    var wood = '#7c5a3a';
    s.add(g, s.box(0.66, 0.08, 0.34, 0.02), '#e5e7eb', 0, 0.07, -0.04).userData.colour = true;
    s.add(g, s.box(0.27, 0.045, 0.28, 0.02), '#f8fafc', -0.14, 0.13, -0.02);
    s.add(g, s.box(0.27, 0.045, 0.28, 0.02), '#f8fafc', 0.14, 0.13, -0.02);
    s.add(g, s.box(0.66, 0.26, 0.09, 0.03), '#e5e7eb', 0, 0.24, -0.19).userData.colour = true;
    [-1, 1].forEach(function (x) {
      s.add(g, s.box(0.07, 0.2, 0.34, 0.03), '#e5e7eb', x * 0.33, 0.15, -0.04).userData.colour = true;
      [-0.17, 0.09].forEach(function (z) { s.add(g, s.box(0.03, 0.04, 0.03, 0.006), wood, x * 0.3, 0.02, z); });
    });
  } else if (kind === 'office') {
    var dark = '#2b2f3a', metal = '#9aa3b2';
    s.add(g, s.box(0.3, 0.04, 0.28, 0.02), dark, 0, 0.125, -0.02);
    s.add(g, s.box(0.4, 0.42, 0.05, 0.05), dark, 0, 0.42, -0.2);
    s.add(g, s.box(0.04, 0.12, 0.02, 0.006), metal, 0, 0.17, -0.18);
    s.add(g, s.cylinder(0.016, 0.016, 0.08, 12), metal, 0, 0.07, -0.02);
    for (var i = 0; i < 5; i++) {
      var a = i * Math.PI * 2 / 5 + 0.3, leg = s.group();
      s.add(leg, s.box(0.15, 0.016, 0.022, 0.006), dark, 0.075, 0, 0);
      s.add(leg, s.ball(0.016), dark, 0.15, -0.012, 0);
      leg.position.set(0, 0.028, -0.02); leg.rotation.y = a;
      g.add(leg);
    }
    [-1, 1].forEach(function (x) {
      s.add(g, s.box(0.02, 0.1, 0.02, 0.006), metal, x * 0.2, 0.19, -0.04);
      s.add(g, s.box(0.04, 0.022, 0.16, 0.008), dark, x * 0.2, 0.245, -0.02);
    });
  } else if (kind === 'beanbag') {
    s.add(g, s.ball(0.26), '#e5e7eb', 0, 0.035, -0.02).scale.set(1.15, 0.42, 1.05);
    s.add(g, s.ball(0.22), '#e5e7eb', 0, 0.2, -0.18).scale.set(1.45, 1.05, 0.6);
    g.children.forEach(function (m) { m.userData.colour = true; });
  }
  return g;
}

// ---- things on the head: glasses, a beard, hearing aids (on the head bone, like the hats) ----
export var GLASSES = ['glasses', 'sunglasses'];
export var BEARDS = ['short', 'full'];
var FACE = { eyes: 0.165, front: 0.162, ear: 0.205 };
function glasses(s, kind) {
  var g = s.group(), frame = kind === 'sunglasses' ? '#111827' : '#1f2937';
  [-1, 1].forEach(function (x) {
    s.add(g, s.box(0.105, 0.075, 0.01, 0.014), frame, x * 0.075, 0, 0);
    var lens = s.add(g, s.box(0.085, 0.055, 0.012, 0.01), kind === 'sunglasses' ? '#0f172a' : '#e0f2fe', x * 0.075, 0, 0.002);
    if (kind !== 'sunglasses') { lens.material.transparent = true; lens.material.opacity = 0.35; }
    else { lens.material.roughness = 0.25; lens.material.metalness = 0.3; }
    s.add(g, s.box(0.01, 0.012, 0.17, 0.004), frame, x * 0.152, 0.012, -0.085);
  });
  s.add(g, s.box(0.04, 0.012, 0.01, 0.004), frame, 0, 0.012, 0);
  g.position.set(0, FACE.eyes, FACE.front + 0.008);
  return g;
}
function beard(s, kind, colour) {
  var g = s.group(), full = kind === 'full';
  s.add(g, s.box(0.3, full ? 0.075 : 0.04, 0.03, 0.012), colour, 0, full ? 0.035 : 0.02, FACE.front);
  [-1, 1].forEach(function (x) { s.add(g, s.box(0.035, full ? 0.13 : 0.1, 0.03, 0.01), colour, x * 0.145, full ? 0.08 : 0.07, FACE.front - 0.005); });
  if (full) s.add(g, s.box(0.1, 0.022, 0.025, 0.008), colour, 0, 0.098, FACE.front + 0.004);
  return g;
}
function hearingAids(s) {
  var g = s.group();
  [-1, 1].forEach(function (x) {
    s.add(g, s.box(0.022, 0.06, 0.03, 0.01), '#7c8aa0', x * (FACE.ear - 0.002), 0.185, -0.07, 0.3);
    s.add(g, s.cylinder(0.004, 0.004, 0.05, 6), '#5b677a', x * (FACE.ear + 0.002), 0.165, -0.04, 1.2);
  });
  return g;
}

function wheelchair(s) {
  var g = s.group(), dark = '#2b2f3a', metal = '#aab2c0', seat = '#d43d51';
  s.add(g, s.box(0.3, 0.03, 0.26), seat, 0, 0.13, -0.02);
  s.add(g, s.box(0.3, 0.2, 0.03), seat, 0, 0.24, -0.17);
  [-1, 1].forEach(function (x) {
    s.add(g, s.ring(0.135, 0.013), dark, x * 0.185, 0.135, -0.04, 0, Math.PI / 2);
    for (var i = 0; i < 4; i++) s.add(g, s.cylinder(0.003, 0.003, 0.26, 6), metal, x * 0.185, 0.135, -0.04, i * Math.PI / 4);
    s.add(g, s.ring(0.035, 0.01), dark, x * 0.13, 0.04, 0.19, 0, Math.PI / 2);
    s.add(g, s.box(0.018, 0.018, 0.2), metal, x * 0.14, 0.1, 0.1, 0.35);
    s.add(g, s.cylinder(0.011, 0.011, 0.07), dark, x * 0.13, 0.335, -0.2, 1.3);
  });
  s.add(g, s.box(0.24, 0.014, 0.09), metal, 0, 0.03, 0.25);
  return g;
}

// A small contact card held up in the right hand, with a stripe in the profile colour.
function contactCard(s, colour) {
  colour = colour || '#14b8a6';
  var g = s.group();
  s.add(g, s.box(0.17, 0.11, 0.008, 0.008), '#ffffff');
  s.add(g, s.box(0.17, 0.025, 0.01, 0.004), colour, 0, 0.042, 0);
  s.add(g, s.ball(0.016), '#cbd5e1', -0.05, -0.005, 0.006);
  s.add(g, s.box(0.07, 0.008, 0.004), '#94a3b8', 0.03, 0.005, 0.006);
  s.add(g, s.box(0.05, 0.008, 0.004), '#cbd5e1', 0.02, -0.02, 0.006);
  g.position.set(-0.27, 0.42, 0.08);
  g.rotation.set(0, 0.12, 0.08);
  g.scale.setScalar(1.5);
  return g;
}
