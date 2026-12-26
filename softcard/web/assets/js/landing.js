/*
 * Softcard - the landing page comes alive as you scroll.
 *
 * Elements with data-rv fade and rise into view once; the children of a
 * data-rv-group follow one after another (--i). The hero animation is pure
 * CSS (landing.css). With "reduce motion", nothing moves and all is shown.
 */
(function () {
  'use strict';
  var root = document.documentElement;
  if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  var items = [];
  document.querySelectorAll('[data-rv]').forEach(function (el) { items.push(el); });
  document.querySelectorAll('[data-rv-group]').forEach(function (group) {
    Array.prototype.forEach.call(group.children, function (child, i) {
      child.setAttribute('data-rv', '');
      child.style.setProperty('--i', Math.min(i, 8));
      items.push(child);
    });
  });
  root.classList.add('lp-js');

  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-in');
      seen.unobserve(e.target);
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
  items.forEach(function (el) { seen.observe(el); });

  // The hero story pauses while it is off screen (saves battery) or the tab is hidden.
  var hero = document.querySelector('.hs-wrap');
  if (hero) {
    new IntersectionObserver(function (entries) {
      hero.classList.toggle('is-off', !entries[0].isIntersecting);
    }).observe(hero);
  }
})();
