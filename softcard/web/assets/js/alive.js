/*
 * Softcard - the alive profile page (/sample, later /a/<id>).
 *
 * Two states on <body>:
 *   is-home    the character big and greeting; the options come in beside it
 *   is-detail  a chosen section on the main screen. The character moves to the top-left corner
 *              (tap it to go back) and the options fly into the round button at the bottom right.
 *              The button opens them again as a menu, with "Back to the start".
 *
 * The name, Save contact, Plain view, the options and a still picture work before any 3D. After the
 * page has loaded, three.js and alive-3d.js are loaded with import() and the 3D character is swapped
 * in, in the same box. The still picture stays when WebGL is missing, the 3D takes more than
 * 5 seconds, or it runs below 25 frames a second.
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
  var $ = function (id) { return document.getElementById(id); };
  var all = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var body = document.body, stage = $('alive-stage'), stillImg = $('alive-still'), corner = $('alive-corner');
  var intro = $('alive-intro'), options = $('alive-options'), detail = $('alive-detail'), bar = $('alive-bar');
  var say_ = $('alive-say'), sayText = $('alive-say-text'), sayLive = $('alive-say-live');
  var fab = $('alive-fab'), menu = $('alive-menu'), scrim = $('alive-scrim');
  var sheets = all('.alive-sheet');
  var character = null, opened = 0, current = null, busy = false;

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
  say_.addEventListener('click', function () {
    clearInterval(typer);
    sayText.textContent = sayLive.textContent;
  });
  function go(move) { if (character) character.go(move, 'right'); }

  // ---- the character in the corner: one transform from its big box to the round corner button ----
  function placeCorner() {
    var w = stage.offsetWidth, h = stage.offsetHeight, size = corner.offsetWidth;
    if (!w || !h) return;
    var s = size / Math.min(w, h);
    stage.style.setProperty('--s', String(s));
    stage.style.setProperty('--r', (Math.min(w, h) / 2) + 'px');
    stage.style.setProperty('--tx', (corner.offsetLeft + size / 2 - w * s / 2) + 'px');
    stage.style.setProperty('--ty', (corner.offsetTop + size / 2 - h * s / 2) + 'px');
  }
  window.addEventListener('resize', placeCorner);

  function later(ms, fn) { if (still) fn(); else setTimeout(fn, ms); }
  function mark(key) {
    all('[data-open]', menu).forEach(function (b) { b.setAttribute('aria-current', String(b.getAttribute('data-open') === key)); });
  }
  function showSheet(key) {
    sheets.forEach(function (s) { s.hidden = s.getAttribute('data-section') !== key; });
    var sheet = sheets.filter(function (s) { return !s.hidden; })[0];
    window.scrollTo(0, 0);
    if (sheet) sheet.querySelector('h2').focus({ preventScroll: true });
  }

  // ---- home -> a section: the options fly into the round button, the character goes to the corner ----
  // statistics for the owner: which sections visitors open (once each per page view, only numbers)
  var counted = {};
  function countOpen(key) {
    if (counted[key] || !data.open || data.mode !== 'live') return;
    counted[key] = true;
    fetch(data.open, { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ section: key }), keepalive: true }).catch(function () { /* only a number */ });
  }
  function open(button) {
    if (busy) return;
    var key = button.getAttribute('data-open');
    countOpen(key);
    opened++;
    current = key;
    mark(key);
    say(pick(key));
    go(button.getAttribute('data-move') || 'point');
    if (body.classList.contains('is-detail')) {
      closeMenu(false);
      later(180, function () { showSheet(key); });
      return;
    }
    busy = true;
    placeCorner();
    var fx = window.innerWidth - 52, fy = window.innerHeight - 52;
    all('li', options).forEach(function (li, i) {
      var r = li.getBoundingClientRect();
      li.style.setProperty('--fx', (fx - r.left - r.width / 2) + 'px');
      li.style.setProperty('--fy', (fy - r.top - r.height / 2) + 'px');
      li.style.transitionDelay = (i * 0.025) + 's';
      li.classList.add('is-flying');
    });
    intro.classList.add('is-leaving');
    body.classList.remove('is-home');
    body.classList.add('is-detail');
    bar.appendChild(say_);
    corner.tabIndex = 0;
    later(520, function () {
      intro.hidden = true;
      intro.classList.remove('is-leaving');
      all('li', options).forEach(function (li) { li.classList.remove('is-flying'); li.style.transitionDelay = ''; });
      detail.hidden = false;
      fab.hidden = false;
      showSheet(key);
      busy = false;
    });
  }

  // ---- back to the start: the character big again, the options come in again ----
  function home() {
    if (busy || !body.classList.contains('is-detail')) return;
    closeMenu(false);
    busy = true;
    detail.hidden = true;
    fab.hidden = true;
    body.classList.remove('is-detail');
    body.classList.add('is-home');
    corner.tabIndex = -1;
    options.parentNode.insertBefore(say_, options);
    window.scrollTo(0, 0);
    intro.hidden = false;
    say(pick('menu'));
    go('hi');
    later(300, function () {
      busy = false;
      var first = options.querySelector('button');
      if (first) first.focus({ preventScroll: true });
    });
  }

  // ---- the round button opens into the menu, and folds back ----
  var menuTimer = 0;
  function openMenu() {
    clearTimeout(menuTimer);
    menu.hidden = false;
    scrim.hidden = false;
    fab.classList.add('is-hidden');
    fab.setAttribute('aria-expanded', 'true');
    void menu.offsetWidth;   // start the opening transition from the folded state
    menu.classList.add('is-open');
    var first = menu.querySelector('button');
    if (first) first.focus({ preventScroll: true });
  }
  function closeMenu(focusButton) {
    if (menu.hidden) return;
    menu.classList.remove('is-open');
    scrim.hidden = true;
    fab.classList.remove('is-hidden');
    fab.setAttribute('aria-expanded', 'false');
    menuTimer = setTimeout(function () { menu.hidden = true; }, still ? 0 : 380);
    if (focusButton) fab.focus({ preventScroll: true });
  }

  all('[data-open]').forEach(function (b) { b.addEventListener('click', function () { open(b); }); });
  all('[data-home]').forEach(function (b) { b.addEventListener('click', home); });
  corner.addEventListener('click', home);
  fab.addEventListener('click', openMenu);
  scrim.addEventListener('click', function () { closeMenu(true); });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (!menu.hidden) closeMenu(true); else home();
  });
  all('[data-save]').forEach(function (a) {
    a.addEventListener('click', function () { say(pick('saved')); go('thanks'); });
  });
  // share: the phone's share sheet, or copy the link where there is none
  all('[data-share]').forEach(function (b) {
    b.addEventListener('click', function () {
      var url = location.origin + location.pathname, title = document.title;
      if (navigator.share) { navigator.share({ title: title, url: url }).catch(function () { /* closed */ }); return; }
      var done = function () { say('Link copied. Send it to anyone!'); go('thanks'); };
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { say(url); });
      else say(url);
    });
  });

  // ---- greeting, and a nudge after 20 seconds with nothing opened ----
  var seenKey = 'alive-seen:' + (data.key || location.pathname), back = false;
  try { back = !!localStorage.getItem(seenKey); localStorage.setItem(seenKey, '1'); } catch (e) { /* private mode */ }
  var tired = data.mode === 'tired';
  say(pick(back && !tired && !data.thanks && lines.back ? 'back' : 'greet'));
  // after the greeting the character shows its signature move once (its job), and again with the nudge
  if (!tired) setTimeout(function () { if (!opened) go('work'); }, 4200);
  if (!tired) setTimeout(function () { if (!opened) { say(pick('nudge')); go('work'); } }, 20000);

  // ---- out of energy: "Wish me luck", counted once per visitor per day ----
  var wishButton = $('alive-wish');
  if (wishButton) wishButton.addEventListener('click', function () {
    wishButton.disabled = true;
    fetch(data.wish, { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: '{}' })
      .catch(function () { return null; })
      .then(function () {
        say(pick('wished'));
        go('thanks');
        wishButton.querySelector('span').textContent = 'Thank you!';
        setTimeout(function () { go('tired'); }, 2600);
      });
  });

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
      go(tired ? 'tired' : back ? 'thanks' : 'hi');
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
