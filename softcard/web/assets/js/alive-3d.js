/*
 * Softcard - the alive profile's 3D character.
 *
 * alive.js (the public page) and alive-creator.js (the creator) load this module and three.js
 * (assets/vendor/three) with import(), so both keep their ?v=<hash> links, then call
 * start(THREE, box, options). It returns { canvas, go(move, side), update(look), snapshot(), draw(s), stop() }.
 *
 * Moves: 'idle', 'hi' (wave), 'point' (towards the open section), 'nod', 'card' (holds up a contact
 * card), 'thanks' (nod and wave), 'tired' (sits down). Every move also works in a wheelchair.
 *
 * Characters are Kenney "Mini Characters" (CC0, see assets/alive/CREDITS.md). Their colours are
 * baked into the vertices, and _CELL tells which colour area of the original texture a vertex
 * came from, so an area (skin, hair, top, trousers, shoes) can be recoloured. Any head works on any
 * body: the head is bound to the body's bones with the head's own inverse bind matrices.
 *
 * look: { character, gender, head, skin (0-5), hair, hijab (a colour or ''), wheelchair, colour, outfit, shoes }
 */

// Skin tones, lightest first. One setting colours the head, neck and hands together.
export var SKIN_TONES = ['#f6cfae', '#e3a983', '#c98a60', '#a2653f', '#7a4a2e', '#4f2f20'];
// Skin areas on each body (the hands and neck).
var BODY_SKIN = {
  female_a: [63, 61, 60], female_b: [63, 62], female_c: [63], female_d: [63], female_e: [63], female_f: [63, 62],
  male_a: [61, 60], male_b: [63, 62], male_d: [63], male_e: [63], male_f: [63, 62]
};
// The heads for each gender. male_c is left out: its head wears a police cap with a badge.
export var HEADS = {
  male: ['male_d', 'male_a', 'male_b', 'male_e', 'male_f'],
  female: ['female_b', 'female_a', 'female_c', 'female_d', 'female_e', 'female_f']
};
// Colour areas on each head. HAIR (200) is hair that shares its area with the eyes in the pack;
// it is split off when the head loads (splitHair), so it can be recoloured and hidden by the hijab.
var HAIR = 200;
var HEAD = {
  male_a: { skin: 61, hair: [HAIR], mixed: 49 }, male_b: { skin: 63, hair: [59] }, male_d: { skin: 63, hair: [59] },
  male_e: { skin: 63, hair: [61] }, male_f: { skin: 59, hair: [HAIR], mixed: 49 },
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
 * Characters (alive_jobs.py BUILT names the ones that exist). Each has a body model per gender
 * (alive.py MODELS names the same files) and its colour areas:
 *   colour: areas in the profile colour (the tie, a top), outfit: the main clothes, shoes
 *   make(parts): props made from simple shapes (optional)
 *   move(t, o, s): its signature move (optional), o = arm and head angles to change
 */
export var CHARACTERS = {
  general: {
    name: 'General',
    male: { model: 'male_d', colour: [41], outfit: [49], shoes: [] },
    female: { model: 'female_b', colour: [37], outfit: [47], shoes: [49] }
  }
};

export function bodyFor(look) {
  var character = CHARACTERS[look.character] || CHARACTERS.general;
  return character[look.gender === 'female' ? 'female' : 'male'];
}

export async function start(T, box, opts) {
  var still = !!opts.still;
  var look = Object.assign({}, opts.look || {});
  var character = CHARACTERS[look.character] || CHARACTERS.general;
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
  var bone = function (name) { return gltf.scene.getObjectByName(name); };
  var bones = { torso: bone('torso'), head: bone('head'), armL: bone('arm-left'), armR: bone('arm-right') };

  var head = null, headName = '';
  async function setHead(name) {
    if (!HEAD[name] || HEADS[look.gender === 'female' ? 'female' : 'male'].indexOf(name) < 0) name = body.model;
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
    head = mesh;
    headName = name;
  }

  var shapes = helpers(T);
  var chair = wheelchair(shapes);
  root.add(chair);
  var card = contactCard(shapes);
  card.visible = false;
  root.add(card);
  var hijab = null;
  var props = {};
  if (character.make) character.make({ bones: bones, root: root, s: props, shapes: shapes });

  async function apply(next) {
    look = Object.assign(look, next || {});
    if (look.gender && bodyFor(look).model !== body.model) look.gender = body.model.indexOf('female') === 0 ? 'female' : 'male';
    await setHead(look.head || body.model);
    paint(T, [bodyMesh], body, look, BODY_SKIN[body.model], null);
    paint(T, [head], body, look, null, HEAD[headName]);
    // the hijab hides the hair: its triangles are left out, and the cloth goes round the head
    var hairCells = look.hijab ? HEAD[headName].hair : [];
    cut(head, hairCells);
    if (hijab) { hijab.parent.remove(hijab); hijab = null; }
    if (look.hijab) { hijab = wrap(shapes, look.hijab); bones.head.add(hijab); }
    chair.visible = !!look.wheelchair;
    card.children[1].material.color.set(look.colour || '#14b8a6');
  }
  await apply();

  var mixer = new T.AnimationMixer(gltf.scene);
  var clips = {};
  ['idle', 'sit', 'wheelchair-sit'].forEach(function (n) {
    var clip = gltf.animations.find(function (a) { return a.name === n; });
    if (clip) clips[n] = mixer.clipAction(clip);
  });

  // ---- posing: legs and body from the pack's clips, arms and head turned here ----
  var move = 'idle', side = 'right', time = 0, t0 = 0, eased = {}, turned = 0;
  function pose(dt) {
    var seated = move === 'tired';
    var clipName = look.wheelchair ? 'wheelchair-sit' : seated ? 'sit' : 'idle';
    for (var n in clips) if (n === clipName) clips[n].play(); else clips[n].stop();
    mixer.update(still ? 0.5 : dt);

    var t = still ? 0.9 : time - t0;
    var breathe = still ? 0 : Math.sin(time * 2.2) * 0.035;
    var o = {
      l: { x: 0, y: 0, z: -0.85 - breathe }, r: { x: 0, y: 0, z: 0.85 + breathe },
      h: { x: 0, y: still ? 0 : Math.sin(time * 0.7) * 0.12, z: 0 }, turn: 0
    };
    var towards = side === 'left' ? -1 : 1;
    card.visible = move === 'card';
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
      character.move(t, o, props);
    }
    var k = still ? 1 : Math.min(1, dt * 10) || 1;
    [['armL', o.l], ['armR', o.r], ['head', o.h]].forEach(function (pair) {
      var e = eased[pair[0]] || (eased[pair[0]] = { x: pair[1].x, y: pair[1].y, z: pair[1].z });
      ['x', 'y', 'z'].forEach(function (a) { e[a] += (pair[1][a] - e[a]) * k; });
      bones[pair[0]].rotation.set(e.x, e.y, e.z);
    });
    gltf.scene.position.y = look.wheelchair ? 0.1 : seated ? 0.06 : 0;
    turned += (o.turn - turned) * k;
    root.rotation.y = -0.12 + turned;
    if (!still && move !== 'tired' && move !== 'card' && move !== 'point' && t > 4) move = 'idle';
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
    // a 540 x 540 PNG of the character standing, for the still picture (same FRAME)
    snapshot: function () {
      var was = { move: move, still: still };
      move = 'idle';
      still = true;
      renderer.setPixelRatio(1);
      renderer.setSize(540, 540, false);
      frame(540, 540);
      render(0);
      var url = canvas.toDataURL('image/png');
      still = was.still;
      move = was.move;
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
      size();
      return url;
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

// leave out the triangles of some colour areas (hair under a hijab)
function cut(mesh, list) {
  var all = mesh.userData.index, cells = mesh.geometry.attributes._cell;
  if (!list.length) { mesh.geometry.setIndex(Array.prototype.slice.call(all)); return; }
  var out = [];
  for (var i = 0; i < all.length; i += 3) {
    if (list.indexOf(cells.getX(all[i])) < 0) out.push(all[i], all[i + 1], all[i + 2]);
  }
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
      set(body.colour, look.colour);
      set(body.outfit, look.outfit);
      set(body.shoes, look.shoes);
      set(bodySkin, tone);
    }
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
      if (map[k]) {
        var c = new T.Color(map[k]), f = Math.min(1.25, lum(r, g, b) / (mean[k][0] / mean[k][1]));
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
