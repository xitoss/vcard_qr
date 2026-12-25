/*
 * Softcard - a live invitation (/i/<slug>).
 *
 * Scenes: each .sc gets --p (0 to 1) as the guest scrolls; invite.css turns it into movement. Scrolling itself is never
 * changed. Pinned scenes run --p while their stage stays in place; others run it as they come up the screen, or, with
 * data-mode="through", while they pass through it. With "reduce motion" the scenes only fade in.
 *
 * Reply: the Join button opens a form in a dialog. After replying, this browser remembers it (if it may store data).
 */
(function () {
  'use strict';
  var root = document.documentElement;
  var scenes = Array.prototype.slice.call(document.querySelectorAll('.sc'));
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  if (calm || !window.requestAnimationFrame) {
    root.classList.add('iv-calm');
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
        });
      }, { threshold: 0.15 });
      scenes.forEach(function (el) { io.observe(el); });
    } else {
      scenes.forEach(function (el) { el.classList.add('is-in'); });
    }
  } else {
    var last = [], ticking = false;
    var frame = function () {
      ticking = false;
      var vh = window.innerHeight;
      scenes.forEach(function (el, i) {
        var r = el.getBoundingClientRect();
        if (r.bottom < -vh || r.top > 2 * vh) return;          // far away: leave it
        var p;
        if (el.classList.contains('sc-pin')) {
          var stage = el.firstElementChild, span = r.height - (stage ? stage.offsetHeight : vh);
          p = span > 0 ? -r.top / span : 1;
        } else if (el.getAttribute('data-mode') === 'through') {
          p = (vh * 0.72 - r.top) / Math.max(1, r.height * 0.85);
        } else {
          p = (vh - r.top) / (vh * 0.8);
        }
        p = Math.round(Math.min(1, Math.max(0, p)) * 1000) / 1000;
        if (p !== last[i]) {
          last[i] = p;
          el.style.setProperty('--p', p);
        }
      });
    };
    var request = function () {
      if (!ticking) { ticking = true; window.requestAnimationFrame(frame); }
    };
    window.addEventListener('scroll', request, { passive: true });
    window.addEventListener('resize', request);
    frame();
  }

  // -------------------------------------------------------------- reply

  var dialog = document.getElementById('reply-dialog');
  if (!dialog) return;
  var form = document.getElementById('reply-form'), done = document.getElementById('reply-done');
  var send = document.getElementById('reply-send'), general = document.getElementById('reply-error');
  var slug = form.getAttribute('data-slug'), preview = form.hasAttribute('data-preview');
  var joinBtn = document.getElementById('join-button');
  var memoryKey = 'softcard-reply-' + slug;

  function remembered() {
    try { return window.localStorage.getItem(memoryKey); } catch (e) { return null; }
  }
  function remember(value) {
    try { window.localStorage.setItem(memoryKey, value); } catch (e) { /* private mode: fine */ }
  }
  function showReplied() {
    if (joinBtn && remembered() && !preview) joinBtn.textContent = 'Replied ✓';
  }
  showReplied();

  function open() {
    form.hidden = false;
    done.hidden = true;
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
    var name = form.elements.name;
    if (!name.value) name.focus();
  }
  function close() {
    if (typeof dialog.close === 'function') dialog.close();
    else dialog.removeAttribute('open');
  }
  document.querySelectorAll('[data-open-reply]').forEach(function (btn) { btn.addEventListener('click', open); });
  dialog.addEventListener('click', function (e) {
    if (e.target.closest('[data-close]') || e.target === dialog) close();
  });

  var peopleField = document.getElementById('r-people-field');
  function coming() { return (form.querySelector('[name="coming"]:checked') || {}).value !== 'no'; }
  form.addEventListener('change', function (e) {
    if (e.target.name === 'coming') peopleField.hidden = !coming();
  });

  function clear() {
    general.hidden = true;
    form.querySelectorAll('.iv-err').forEach(function (el) { el.hidden = true; el.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
  }
  function fail(message, field) {
    var err = field && document.getElementById('re-' + field), input = field && form.elements[field];
    if (!err || !input || !input.focus) { general.textContent = message; general.hidden = false; return; }
    err.textContent = message;
    err.hidden = false;
    input.setAttribute('aria-invalid', 'true');
    input.focus();
  }
  function finish(yes) {
    form.hidden = true;
    done.hidden = false;
    document.getElementById('reply-done-text').textContent = preview
      ? 'This was only your preview, so nothing was saved.'
      : yes ? 'We can\u2019t wait to see you. Your reply has been sent.' : 'Thank you for letting us know. Your reply has been sent.';
    document.getElementById('reply-done-title').focus();
  }

  form.addEventListener('submit', async function (e) {
    e.preventDefault();
    if (send.disabled) return;
    clear();
    var yes = coming();
    var body = {
      token: form.getAttribute('data-token'), name: form.elements.name.value, coming: yes,
      people: yes ? Number(form.elements.people.value) || 1 : 0, message: form.elements.message.value,
      company_site: form.elements.company_site.value
    };
    if (!body.name.trim()) { fail('Your name is required.', 'name'); return; }
    if (preview) { finish(yes); return; }
    var label = send.textContent;
    send.disabled = true;
    send.textContent = send.getAttribute('data-busy-text') || 'Sending…';
    var res, data = null;
    try {
      res = await fetch(form.getAttribute('data-url'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(body)
      });
      data = await res.json().catch(function () { return null; });
    } catch (err) {
      res = null;
    }
    send.disabled = false;
    send.textContent = label;
    if (!res) { fail('No connection. Check your internet, then try again.'); return; }
    if (!res.ok) { fail((data && data.error) || 'Something went wrong. Please try again.', data && data.field); return; }
    remember(yes ? 'yes' : 'no');
    showReplied();
    finish(yes);
  });
})();
