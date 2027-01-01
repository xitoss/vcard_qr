/*
 * Softcard - the wish card creator (/dashboard/wishes/new and /dashboard/wishes/<code>): choose the occasion, a
 * design and its colours, and write the words, with a moving preview drawn by js/wish-poster.js. Saving sends the
 * details, then the link preview picture (made from the same drawing, with the greeting only). Once it's made, the
 * card can be shared as a link or as a picture (PNG).
 */
(function () {
  'use strict';
  var QC = window.Softcard, SW = window.SoftWish, SP = window.SoftPoster;
  var cfgNode = document.getElementById('wc-config');
  if (!cfgNode) return;
  var cfg = JSON.parse(cfgNode.textContent);
  var saved = cfg.wish;
  var $ = function (id) { return document.getElementById(id); };

  // copy buttons (the link box) and the phone's share menu
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-copy]');
    if (b) QC.copyText(b.getAttribute('data-copy')).then(function () { QC.toast('Link copied.'); });
  });
  var native = $('wc-native');
  if (native && navigator.share) {
    native.hidden = false;
    native.addEventListener('click', function () {
      navigator.share({ title: 'A wish for you', url: $('wc-link').textContent }).catch(function () { /* closed */ });
    });
  }
  if (saved && new URLSearchParams(location.search).get('created') === '1') {
    QC.toast('Your wish card is ready. Send the link or share it as a picture.');
    history.replaceState(null, '', location.pathname);
  }

  var form = $('wc-form');
  var deleteBtn = $('wc-delete');
  if (deleteBtn) {
    var dialog = $('delete-dialog');
    deleteBtn.addEventListener('click', function () { QC.openDialog(dialog); });
    $('delete-confirm').addEventListener('click', function (e) {
      QC.busy(e.currentTarget, async function () {
        try {
          await QC.api('DELETE', '/api/wishes/' + saved.code);
          location.assign('/dashboard/wishes');
        } catch (err) { QC.toast(err.message, 'error'); }
      });
    });
  }
  if (!form) return;              // ended: nothing to change

  var first = (cfg.groups[0] && cfg.groups[0].items[0]) || 'birthday';
  var s = saved ? {
    occasion: saved.occasion, design: saved.design, theme: saved.theme || 0, to: saved.to || '', relation: saved.relation || '',
    greeting: saved.greeting || '', message: saved.message || '', sender: saved.sender || '', number: saved.number ? String(saved.number) : ''
  } : { occasion: null, design: null, theme: 0, to: '', relation: '', greeting: '', message: '', sender: cfg.sender || '', number: '' };
  var greetingDirty = !!saved, messageAuto = saved ? null : '';

  function occ() { return cfg.occasions[s.occasion || first]; }
  function design() { return cfg.designs[s.design] || cfg.designs[occ().designs[0]]; }
  function nth(n) { var v = n % 100; return n + (v >= 11 && v <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' })[n % 10] || 'th'); }
  function autoGreeting() {
    var o = occ(), n = parseInt(s.number, 10) || 0;
    var t = n && o.greeting_number ? o.greeting_number : o.greeting;
    return t.replace('{nth}', n ? nth(n) : '').replace('{years}', n ? n + ' Year' + (n === 1 ? '' : 's') : '');
  }
  function suggestions() {
    var m = occ().messages, list = (s.relation && m[s.relation] ? m[s.relation] : []).concat(m.any || []);
    return list.filter(function (x, i) { return list.indexOf(x) === i; }).slice(0, 3);
  }
  function dateText(iso) {
    if (!iso) return '';
    return new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  }
  function values(forThumb) {
    var o = occ(), n = o.number === 'year' ? (s.number || String(cfg.year)) : (o.number ? s.number : '');
    return {
      greeting: s.greeting.trim() || autoGreeting(), to: forThumb ? '' : s.to.trim(),
      message: s.message.trim() || (forThumb ? '' : (suggestions()[0] || '')), sender: forThumb ? '' : (s.sender.trim() || 'Your Name'), number: n
    };
  }

  // ------------------------------------------------------------------ the occasion picker
  var groupsEl = $('wc-occ-groups'), search = $('wc-occ-search');
  function buildPicker() {
    groupsEl.textContent = '';
    cfg.groups.forEach(function (g) {
      var box = document.createElement('div');
      box.className = 'wc-occ-group';
      box.setAttribute('data-group', g.key);
      var h = document.createElement('h3');
      h.textContent = g.name;
      box.appendChild(h);
      var list = document.createElement('div');
      list.className = 'wc-occ-list';
      g.items.forEach(function (key) {
        var o = cfg.occasions[key], b = document.createElement('button');
        b.type = 'button';
        b.className = 'wc-occ w-colors';
        b.setAttribute('data-occasion', key);
        b.setAttribute('aria-pressed', 'false');
        SW.colours(b, o.swatch);
        b.innerHTML = '<span class="wc-occ-sym">' + SW.symbol(o.symbol) + '</span>';
        var name = document.createElement('span');
        name.className = 'wc-occ-name';
        name.textContent = o.name;
        b.appendChild(name);
        if (o.date) {
          var d = document.createElement('span');
          d.className = 'wc-occ-date';
          d.textContent = dateText(o.date);
          b.appendChild(d);
        }
        list.appendChild(b);
      });
      box.appendChild(list);
      groupsEl.appendChild(box);
    });
  }
  function filter() {
    var terms = search.value.toLowerCase().split(/\s+/).filter(Boolean), any = false, seen = {};
    groupsEl.querySelectorAll('.wc-occ-group').forEach(function (g) {
      var shown = 0;
      g.querySelectorAll('.wc-occ').forEach(function (b) {
        var key = b.getAttribute('data-occasion'), o = cfg.occasions[key];
        var text = (o.name + ' ' + o.words).toLowerCase();
        // while searching, each occasion once (not again under "Coming up")
        var ok = terms.every(function (t) { return text.indexOf(t) >= 0; }) && !(terms.length && seen[key]);
        if (ok && terms.length) seen[key] = true;
        b.hidden = !ok;
        if (ok) shown++;
      });
      g.hidden = !shown;
      if (shown) any = true;
    });
    $('wc-occ-none').hidden = any;
  }
  function showChosen() {
    var chosen = $('wc-occ-chosen'), pick = $('wc-occ-pick'), change = $('wc-occ-change');
    groupsEl.querySelectorAll('.wc-occ').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-occasion') === s.occasion)); });
    if (!s.occasion) { chosen.hidden = true; pick.hidden = false; change.hidden = true; return; }
    var o = occ();
    chosen.textContent = '';
    chosen.className = 'wc-occ-chosen w-colors';
    SW.colours(chosen, o.swatch);
    chosen.innerHTML = '<span class="wc-occ-sym">' + SW.symbol(o.symbol) + '</span>';
    var t = document.createElement('span');
    t.className = 'wc-occ-name';
    t.textContent = o.name + (o.date ? ' · ' + dateText(o.date) : '');
    chosen.appendChild(t);
    chosen.hidden = false;
    pick.hidden = true;
    change.hidden = false;
  }
  function choose(key) {
    var before = s.occasion;
    s.occasion = key;
    var o = occ();
    if (o.designs.indexOf(s.design) < 0) { s.design = o.designs[0]; s.theme = 0; }
    if (!o.number) s.number = '';
    if (!greetingDirty) s.greeting = autoGreeting();
    if (s.message === messageAuto || !s.message) { s.message = suggestions()[0] || ''; messageAuto = s.message; }
    if (before !== key) { fill(); showChosen(); buildDesigns(); preview(); }
  }
  groupsEl.addEventListener('click', function (e) {
    var b = e.target.closest('.wc-occ');
    if (!b) return;
    choose(b.getAttribute('data-occasion'));
    QC.clearErrors(form);
    $('wc-occ-title').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  });
  search.addEventListener('input', filter);
  $('wc-occ-change').addEventListener('click', function () {
    $('wc-occ-pick').hidden = false;
    $('wc-occ-chosen').hidden = true;
    $('wc-occ-change').hidden = true;
    search.focus();
  });

  // ------------------------------------------------------------------ designs and themes
  var designsEl = $('wc-designs'), themesEl = $('wc-themes'), thumbTimer = null, thumbRun = 0;
  function buildDesigns() {
    designsEl.textContent = '';
    occ().designs.forEach(function (key) {
      var d = cfg.designs[key], b = document.createElement('button');
      b.type = 'button';
      b.className = 'wc-design';
      b.setAttribute('role', 'radio');
      b.setAttribute('data-design', key);
      b.setAttribute('aria-checked', String(key === s.design));
      var pic = document.createElement('span');
      pic.className = 'wc-design-pic';
      b.appendChild(pic);
      var name = document.createElement('span');
      name.className = 'wc-design-name';
      name.textContent = d.name;
      b.appendChild(name);
      designsEl.appendChild(b);
    });
    buildThemes();
    thumbs();
  }
  // the small pictures follow the greeting and the chosen colours (a little after typing stops)
  function thumbs() {
    clearTimeout(thumbTimer);
    thumbTimer = setTimeout(function () {
      var run = ++thumbRun, v = values(true);
      designsEl.querySelectorAll('[data-design]').forEach(function (b) {
        var key = b.getAttribute('data-design');
        SP.thumb(cfg.designs[key], key === s.design ? s.theme : 0, v, 240).then(function (cv) {
          if (run !== thumbRun) return;
          var pic = b.querySelector('.wc-design-pic');
          pic.textContent = '';
          pic.appendChild(cv);
        });
      });
    }, 250);
  }
  function buildThemes() {
    themesEl.textContent = '';
    design().themes.forEach(function (th, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'wc-theme';
      b.setAttribute('role', 'radio');
      b.setAttribute('data-theme', String(i));
      b.setAttribute('aria-checked', String(i === s.theme));
      var sw = document.createElement('span');
      sw.className = 'wc-theme-sw';
      sw.setAttribute('aria-hidden', 'true');
      sw.style.setProperty('--t1', th.bg[0]);
      sw.style.setProperty('--t2', th.bg[Math.floor(th.bg.length / 2)]);
      sw.style.setProperty('--t3', th.accent);
      b.appendChild(sw);
      var n = document.createElement('span');
      n.textContent = th.name;
      b.appendChild(n);
      themesEl.appendChild(b);
    });
  }
  designsEl.addEventListener('click', function (e) {
    var b = e.target.closest('[data-design]');
    if (!b || b.getAttribute('data-design') === s.design) return;
    s.design = b.getAttribute('data-design');
    s.theme = 0;
    designsEl.querySelectorAll('[data-design]').forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); });
    buildThemes(); preview(); thumbs();
  });
  themesEl.addEventListener('click', function (e) {
    var b = e.target.closest('[data-theme]');
    if (!b) return;
    s.theme = parseInt(b.getAttribute('data-theme'), 10);
    themesEl.querySelectorAll('[data-theme]').forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); });
    preview(); thumbs();
  });

  // ------------------------------------------------------------------ the words
  var fields = { to: $('f-to'), relation: $('f-relation'), greeting: $('f-greeting'), message: $('f-message'), sender: $('f-sender'), number: $('f-number') };
  var NUMBER = {
    age: ['Age (optional)', 'It goes into the greeting, like "Happy 30th Birthday".'],
    years: ['Years (optional)', 'It goes into the greeting.'],
    year: ['Year', 'The card shows it in big numbers.']
  };
  function fill() {
    var o = occ();
    for (var k in fields) if (fields[k].value !== String(s[k] || '')) fields[k].value = s[k] || '';
    $('wc-count').textContent = s.message.length;
    $('wc-number-box').hidden = !o.number;
    if (o.number) {
      $('wc-number-label').textContent = NUMBER[o.number][0];
      $('h-number').textContent = NUMBER[o.number][1];
      fields.number.placeholder = o.number === 'year' ? String(cfg.year) : '';
    }
    var list = $('wc-suggest');
    list.textContent = '';
    suggestions().forEach(function (text) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button';
      b.className = 'wc-sug';
      b.setAttribute('aria-pressed', String(text === s.message));
      b.textContent = text;
      b.addEventListener('click', function () { s.message = text; messageAuto = text; fill(); preview(); });
      li.appendChild(b);
      list.appendChild(li);
    });
  }
  Object.keys(fields).forEach(function (k) {
    fields[k].addEventListener('input', function () {
      s[k] = fields[k].value;
      if (k === 'greeting') greetingDirty = !!s.greeting.trim();
      if (k === 'number') s.number = s.number.replace(/\D/g, '').slice(0, 4);
      if (k === 'number' && !greetingDirty) s.greeting = autoGreeting();
      if (k === 'relation' && (s.message === messageAuto || !s.message)) { s.message = suggestions()[0] || ''; messageAuto = s.message; }
      if (k === 'message') messageAuto = null;
      fill();
      preview();
      if (k === 'greeting' || k === 'number') thumbs();
    });
  });
  // an emptied greeting goes back to the one made for you
  fields.greeting.addEventListener('blur', function () { if (!s.greeting.trim()) { greetingDirty = false; s.greeting = autoGreeting(); fill(); preview(); thumbs(); } });

  // ------------------------------------------------------------------ the preview
  var poster = SP.create($('wc-preview'), {}), play = $('wc-play');
  function preview() { poster.set({ design: design(), theme: s.theme, values: values(false) }); }
  if (poster.still) play.hidden = true;
  play.addEventListener('click', function () {
    var paused = play.getAttribute('aria-pressed') !== 'true';
    play.setAttribute('aria-pressed', String(paused));
    play.textContent = paused ? 'Play' : 'Pause';
    poster.play(!paused);
  });

  // ------------------------------------------------------------------ share as a picture (once it's made)
  var pictureBtn = $('wc-picture');
  if (pictureBtn) {
    pictureBtn.addEventListener('click', function () {
      QC.busy(pictureBtn, async function () {
        var blob = await poster.png();
        var file = new File([blob], 'wish-card.png', { type: 'image/png' });
        var phone = window.matchMedia && matchMedia('(pointer: coarse)').matches;   // a computer saves it instead
        if (phone && navigator.canShare && navigator.canShare({ files: [file] })) {
          try { await navigator.share({ files: [file], title: 'A wish for you' }); } catch (e) { /* closed */ }
          return;
        }
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'wish-card.png';
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 10000);
        QC.toast('The picture was saved. Send it in any chat.');
      });
    });
  }

  // ------------------------------------------------------------------ saving
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('wc-alert', '');
    if (!s.occasion) { QC.fieldError('wc-occ-search', 'Choose the occasion.', $('e-occasion')); $('wc-occ-title').scrollIntoView({ behavior: 'smooth' }); return; }
    var body = { occasion: s.occasion, design: s.design, theme: s.theme, to: s.to, relation: s.relation,
                 greeting: greetingDirty ? s.greeting : '', message: s.message, sender: s.sender, number: s.number };
    QC.busy($('wc-submit'), async function () {
      var code = saved && saved.code, result;
      try {
        result = code ? await QC.api('PUT', '/api/wishes/' + code, body) : await QC.api('POST', '/api/wishes', body);
        code = result.code;
      } catch (err) {
        if (err.field && fields[err.field]) { QC.fieldError(fields[err.field], err.message); fields[err.field].focus(); }
        else QC.showAlert('wc-alert', err.message);
        return;
      }
      try {
        await QC.api('PUT', '/api/wishes/' + code + '/preview', { jpeg: await poster.preview() });
      } catch (err) { /* the link preview falls back to the design's own picture */ }
      if (!saved) { location.assign(result.page + '?created=1'); return; }
      QC.toast('Saved. The link stays the same.');
    });
  });

  buildPicker();
  filter();
  // ?occasion=deepavali (links from articles) starts with that occasion chosen
  var asked = !saved && new URLSearchParams(location.search).get('occasion');
  if (saved) { showChosen(); } else if (asked && Object.prototype.hasOwnProperty.call(cfg.occasions, asked)) { choose(asked); }
  else { choose(first); s.occasion = null; showChosen(); }
  fill();
  buildDesigns();
  preview();
})();
