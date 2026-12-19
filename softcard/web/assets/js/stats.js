/*
 * Softcard - charts on the statistics page (/dashboard/p/<slug>/stats, Premium).
 * One column per day. Hover, tap or the arrow keys show a day's number; the
 * table on the page has the same numbers.
 * Data: [{day: "2026-12-19", views: 3, saves: 1}], or null for days before counting began.
 */
(function () {
  'use strict';
  var source = document.getElementById('stats-data');
  if (!source) return;
  var days = JSON.parse(source.textContent);
  var NS = 'http://www.w3.org/2000/svg';
  var HEIGHT = 210, TOP = 22, BOTTOM = 26, RIGHT = 4;

  function el(name, attrs, parent, text) {
    var node = document.createElementNS(NS, name);
    Object.keys(attrs).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    if (text !== undefined) node.textContent = text;
    if (parent) parent.appendChild(node);
    return node;
  }
  function date(day, options) {
    return new Date(day + 'T00:00:00Z').toLocaleDateString('en-GB', Object.assign({ timeZone: 'UTC' }, options));
  }
  function number(n) { return n.toLocaleString('en-US'); }

  /** Whole-number steps of 1, 2 or 5 x 10^n, at most four of them. */
  function step(max) {
    var s = 1;
    for (var i = 0; max / s > 4; i++) s = s * (i % 3 === 1 ? 2.5 : 2);
    return s;
  }

  function Chart(box) {
    var key = box.getAttribute('data-chart');
    var values = days.map(function (d) { return d[key]; });
    var max = Math.max.apply(null, values);
    var s = step(max), top = Math.ceil(max / s) * s;
    var last = days.length - 1, active = -1;
    var tip = document.createElement('div');
    tip.className = 'chart-tip';
    tip.setAttribute('role', 'status');
    tip.hidden = true;
    var svg = null, columns = [], middle = [];

    function text(i) { return values[i] === null ? 'Not counted yet' : number(values[i]); }

    function show(i) {
      if (active >= 0 && columns[active]) columns[active].classList.remove('is-active');
      active = i;
      tip.hidden = i < 0;
      if (i < 0) return;
      if (columns[i]) columns[i].classList.add('is-active');
      tip.textContent = '';
      var strong = document.createElement('strong');
      strong.textContent = text(i);
      var label = document.createElement('span');
      label.textContent = date(days[i].day, { weekday: 'short', day: 'numeric', month: 'short' }) + (i === last ? ', so far' : '');
      tip.appendChild(strong);
      tip.appendChild(label);
      var half = tip.offsetWidth / 2;
      tip.style.left = Math.max(half, Math.min(box.clientWidth - half, middle[i])) + 'px';
    }

    function draw() {
      var width = box.clientWidth;
      if (!width) return;
      if (svg) svg.remove();
      columns = []; middle = [];
      var left = number(top).length * 7.5 + 10;
      var plot = HEIGHT - TOP - BOTTOM, slot = (width - left - RIGHT) / days.length;
      var bar = Math.min(24, Math.max(3, slot - Math.max(2, slot * 0.25)));
      var y = function (v) { return TOP + plot - plot * v / top; };
      svg = el('svg', { width: width, height: HEIGHT, tabindex: 0, role: 'img', 'aria-label':
        box.getAttribute('data-title') + ', last ' + days.length + ' days. Highest: ' + number(max) + '. Use the arrow keys to read each day.' });
      for (var v = 0; v <= top; v += s) {
        el('line', { x1: left, x2: width - RIGHT, y1: y(v), y2: y(v), class: v ? 'chart-grid' : 'chart-base' }, svg);
        el('text', { x: left - 8, y: y(v) + 4, class: 'chart-text', 'text-anchor': 'end' }, svg, number(v));
      }
      var every = width < 520 ? 7 : 4, marked = false;
      days.forEach(function (d, i) {
        var x = left + slot * i + (slot - bar) / 2, value = values[i];
        middle.push(x + bar / 2);
        if (value) {
          var h = Math.max(2, plot * value / top), r = Math.min(4, bar / 2, h), y0 = TOP + plot;
          columns.push(el('path', { class: 'chart-bar', d: 'M' + x + ' ' + y0 + 'v' + (r - h) + 'q0 ' + -r + ' ' + r + ' ' + -r +
            'h' + (bar - 2 * r) + 'q' + r + ' 0 ' + r + ' ' + r + 'v' + (h - r) + 'z' }, svg));
          if (value === max && !marked) {                  // only the highest day has its number on it
            marked = true;
            el('text', { x: Math.min(width - 12, middle[i]), y: y(value) - 7, class: 'chart-text chart-max', 'text-anchor': 'middle' }, svg, number(value));
          }
        } else columns.push(null);
        if ((last - i) % every === 0) {
          el('text', { x: middle[i], y: HEIGHT - 6, class: 'chart-text', 'text-anchor': i === last ? 'end' : 'middle',
                       dx: i === last ? bar / 2 : 0 }, svg, i === last ? 'Today' : date(d.day, { day: 'numeric', month: 'short' }));
        }
      });
      function at(e) {
        var i = Math.floor((e.clientX - svg.getBoundingClientRect().left - left) / slot);
        show(Math.max(0, Math.min(last, i)));
      }
      svg.addEventListener('pointermove', at);
      svg.addEventListener('pointerdown', at);
      svg.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') show(-1); });
      svg.addEventListener('focus', function () { if (active < 0 && svg.matches(':focus-visible')) show(last); });
      svg.addEventListener('blur', function () { show(-1); });
      svg.addEventListener('keydown', function (e) {
        var i = { ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: last }[e.key];
        if (e.key === 'Escape') show(-1);
        if (i === undefined) return;
        e.preventDefault();
        show(Math.max(0, Math.min(last, i)));
      });
      box.insertBefore(svg, tip);
      show(-1);
    }

    box.appendChild(tip);
    draw();
    var drawn = box.clientWidth;
    new ResizeObserver(function () {
      if (box.clientWidth !== drawn) { drawn = box.clientWidth; draw(); }
    }).observe(box);
  }

  document.querySelectorAll('[data-chart]').forEach(Chart);
})();
