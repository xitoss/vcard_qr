/*
 * Softcard - the alive profile page (/sample, later /a/<id>).
 *
 * The name, Save contact, Plain view, the menu and a still picture work before any 3D. After the page
 * has loaded, three.js and alive-3d.js are loaded with import() and the 3D character is swapped in,
 * in the same box. The still picture stays when WebGL is missing, the 3D takes more than 5 seconds,
 * or it runs below 25 frames a second.
 *
 * Test switches in the address: ?fps=0 skips the frame rate check, ?capture draws the still picture
 * (window.aliveStill = PNG data URL) for assets/alive/still/.
 */
(function () {
  'use strict';

  var dataEl = document.getElementById('alive-data');
  if (!dataEl) return;
  var data = JSON.parse(dataEl.textContent);
  var lines = data.lines || {};
  var query = new URLSearchParams(location.search);
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  var stage = document.getElementById('alive-stage');
  var stillImg = document.getElementById('alive-still');
  var sayText = document.getElementById('alive-say-text');
  var sayLive = document.getElementById('alive-say-live');
  var panel = document.getElementById('alive-panel');
  var panelTitle = document.getElementById('alive-panel-title');
  var chips = Array.prototype.slice.call(document.querySelectorAll('[data-open]'));
  var sections = Array.prototype.slice.call(document.querySelectorAll('.alive-section'));
  var character = null, opener = null, opened = 0;

  // ---- what the character says ----
  function greeting() {
    var h = new Date().getHours();
    return h >= 5 && h < 12 ? 'Good morning' : h >= 12 && h < 18 ? 'Good afternoon' : 'Good evening';
  }
  var last = {};
  function pick(moment) {
    var list = lines[moment] || [];
    if (!list.length) return '';
    var i = Math.floor(Math.random() * list.length);
    if (list.length > 1 && i === last[moment]) i = (i + 1) % list.length;
    last[moment] = i;
    return list[i].replace(/\{greet\}/g, greeting());
  }
  var typer = 0;
  function say(text) {
    if (!text) return;
    clearInterval(typer);
    sayLive.textContent = text;
    if (still) { sayText.textContent = text; return; }
    var i = 0;
    sayText.textContent = '';
    typer = setInterval(function () {
      sayText.textContent = text.slice(0, ++i);
      if (i >= text.length) clearInterval(typer);
    }, 22);
  }
  // a tap on the speech box shows all of it at once
  document.getElementById('alive-say').addEventListener('click', function () {
    clearInterval(typer);
    sayText.textContent = sayLive.textContent;
  });

  // The panel opens on the right (side by side) or from the bottom (phone), so the character points right.
  function go(move) {
    if (character) character.go(move, 'right');
  }

  // ---- the menu and the panel ----
  function open(chip) {
    var key = chip.getAttribute('data-open');
    opener = chip;
    opened++;
    chips.forEach(function (c) { c.setAttribute('aria-expanded', String(c === chip)); });
    sections.forEach(function (s) { s.hidden = s.getAttribute('data-section') !== key; });
    var shown = sections.filter(function (s) { return !s.hidden; })[0];
    panelTitle.textContent = shown ? shown.getAttribute('data-label') : '';
    panel.hidden = false;
    panel.querySelector('.alive-panel-body').scrollTop = 0;
    document.body.classList.add('alive-open');
    panelTitle.focus({ preventScroll: true });
    say(pick(key));
    go(chip.getAttribute('data-move') || 'point');
  }
  function close() {
    if (panel.hidden) return;
    panel.hidden = true;
    document.body.classList.remove('alive-open');
    chips.forEach(function (c) { c.setAttribute('aria-expanded', 'false'); });
    if (opener) opener.focus({ preventScroll: true });
    say(pick('menu'));
    go('idle');
  }
  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      if (chip.getAttribute('aria-expanded') === 'true') close(); else open(chip);
    });
  });
  document.getElementById('alive-close').addEventListener('click', close);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
  Array.prototype.forEach.call(document.querySelectorAll('[data-save]'), function (a) {
    a.addEventListener('click', function () { say(pick('saved')); go('thanks'); });
  });

  // ---- greeting, and a nudge after 20 seconds with nothing opened ----
  var seenKey = 'alive-seen:' + (data.key || location.pathname), back = false;
  try { back = !!localStorage.getItem(seenKey); localStorage.setItem(seenKey, '1'); } catch (e) { /* private mode */ }
  say(pick(back ? 'back' : 'greet'));
  setTimeout(function () { if (!opened) { say(pick('nudge')); go('nod'); } }, 20000);

  // ---- the 3D character ----
  function keepStill(reason) {
    if (character) { character.stop(); character = null; }
    stage.classList.remove('is-3d');
    stage.setAttribute('data-still', reason);
  }
  function load3d() {
    var capture = query.has('capture');
    var done = false;
    var timer = setTimeout(function () { if (!done) { done = true; keepStill('slow'); } }, capture ? 60000 : 5000);
    Promise.all([import(data.three), import(data.scene)]).then(function (mods) {
      return mods[1].start(mods[0], stage, {
        model: data.model, look: data.look, still: still || capture,
        capture: capture ? { width: 540, height: 540 } : null,
        onSlow: query.get('fps') === '0' ? null : function () { keepStill('fps'); }
      });
    }).then(function (c) {
      if (done) { c.stop(); return; }
      done = true;
      clearTimeout(timer);
      character = c;
      stage.appendChild(c.canvas);
      if (capture) {
        c.go('idle');
        window.aliveStill = c.canvas.toDataURL('image/png');
        return;
      }
      // swap in on the next frame, so the canvas has its first picture before it shows
      requestAnimationFrame(function () { stage.classList.add('is-3d'); });
      go(back ? 'thanks' : 'hi');
      window.aliveCharacter = c;
    }).catch(function () {
      if (!done) { done = true; clearTimeout(timer); keepStill('error'); }
    });
  }
  if (document.readyState === 'complete') setTimeout(load3d, 0);
  else window.addEventListener('load', function () { setTimeout(load3d, 0); });
  // the still picture must not be dragged like an image
  if (stillImg) stillImg.addEventListener('dragstart', function (e) { e.preventDefault(); });
})();
