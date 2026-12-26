/*
 * Softcard - the landing page: the cover animation, and sections that come
 * alive as you scroll.
 *
 * Cover: one step every 4 seconds. The stage gets .cv-s1 ... .cv-s6 and CSS
 * plays that step (landing.css); .cv-hold freezes it while the mouse is over
 * it, after the pause button, or while it is off screen. The bars jump to a
 * step. With "reduce motion", step 6 stands still.
 *
 * Scroll: elements with data-rv fade and rise into view once; the children of
 * a data-rv-group follow one after another (--i).
 */
(function () {
  'use strict';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

  var stage = document.getElementById('stage');
  if (stage) {
    var STEP_MS = 4000, TICK_MS = 100;
    var bars = Array.prototype.slice.call(stage.querySelectorAll('.cv-bar'));
    var pause = document.getElementById('stage-pause');
    var icon = pause.querySelector('path');
    var step = 1, elapsed = 0, hover = false, paused = false, away = false;

    var draw = function () {
      var shown = reduce.matches ? 6 : step;
      stage.className = 'cv-stage cv-s' + shown + (hover || paused || away ? ' cv-hold' : '');
      bars.forEach(function (b, i) {
        b.className = 'cv-bar' + (i + 1 < shown ? ' cv-done' : i + 1 === shown ? ' cv-on' : '');
      });
      pause.setAttribute('aria-label', paused ? 'Play the animation' : 'Pause the animation');
      icon.setAttribute('d', paused ? 'M4 2l10 6-10 6z' : 'M3 2h4v12H3zM9 2h4v12H9z');
    };
    setInterval(function () {
      if (reduce.matches || hover || paused || away) return;
      elapsed += TICK_MS;
      if (elapsed >= STEP_MS) { elapsed = 0; step = (step % 6) + 1; draw(); }
    }, TICK_MS);
    stage.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { hover = true; draw(); } });
    stage.addEventListener('pointerleave', function () { hover = false; draw(); });
    pause.addEventListener('click', function () { paused = !paused; draw(); });
    bars.forEach(function (b) {
      b.addEventListener('click', function () { step = Number(b.getAttribute('data-step')); elapsed = 0; draw(); });
    });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (e) { away = !e[e.length - 1].isIntersecting; draw(); }, { threshold: 0.15 }).observe(stage);
    }
    if (reduce.addEventListener) reduce.addEventListener('change', draw);
    draw();
  }

  if (!('IntersectionObserver' in window) || reduce.matches) return;
  var items = [];
  document.querySelectorAll('[data-rv]').forEach(function (el) { items.push(el); });
  document.querySelectorAll('[data-rv-group]').forEach(function (group) {
    Array.prototype.forEach.call(group.children, function (child, i) {
      child.setAttribute('data-rv', '');
      child.style.setProperty('--i', Math.min(i, 8));
      items.push(child);
    });
  });
  document.documentElement.classList.add('lp-js');

  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-in');
      seen.unobserve(e.target);
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
  items.forEach(function (el) { seen.observe(el); });
})();
