/*
 * Softcard - the page a wish card's link opens (/w/<code>): the moving poster, at once, filling the screen.
 * The words are also in the page as text (#wish-text) for screen readers and for browsers without scripts.
 * js/wish-poster.js draws it; it pauses when the tab is hidden and stays still with "reduce motion".
 */
(function () {
  'use strict';
  var node = document.getElementById('wish-data'), canvas = document.getElementById('wish-canvas');
  if (!node || !canvas || !window.SoftPoster) return;
  var w = JSON.parse(node.textContent);
  document.documentElement.classList.add('wish-js');
  var poster = window.SoftPoster.create(canvas, { design: w.design, theme: w.theme, values: w.values, fill: true });
  poster.ready.then(function () { canvas.classList.add('is-ready'); });
})();
