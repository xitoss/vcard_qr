/*
 * Softcard - the small picture of each wish card occasion (the creator's occasion picker and the list of wish cards).
 * SoftWish.symbol(name) -> SVG markup. Its colours are CSS variables (--w-a1, --w-a2, --w-a3, --w-paper) that
 * SoftWish.colours(element, swatch) sets from the occasion's design (wish_designs.swatch).
 */
(function (root) {
  'use strict';
  function svg(viewBox, inner, cls) {
    return '<svg class="' + (cls || '') + '" viewBox="' + viewBox + '" aria-hidden="true" focusable="false">' + inner + '</svg>';
  }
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
  function colours(node, s) { for (var k in s) node.style.setProperty('--w-' + k, s[k]); }
  root.SoftWish = { symbol: symbol, colours: colours };
})(window);
