/*
 * Softcard - the wish card creator (/dashboard/wishes/new and /dashboard/wishes/<code>): choose the occasion,
 * the name, the words, a photo and the look, with a live preview drawn by js/wish.js. Saving sends the details,
 * then the photo (if it changed), then the link preview picture made on a canvas.
 */
(function () {
  'use strict';
  var QC = window.Softcard, SW = window.SoftWish;
  var cfgNode = document.getElementById('wc-config');
  if (!cfgNode) return;
  var cfg = JSON.parse(cfgNode.textContent);
  var saved = cfg.wish;
  var $ = function (id) { return document.getElementById(id); };

  // copy buttons (the link box)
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
    QC.toast('Your wish card is ready. Send it with the link.');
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
    occasion: saved.occasion, to: saved.to || '', relation: saved.relation || '', greeting: saved.greeting || '',
    message: saved.message || '', sender: saved.sender || '', number: saved.number || '', palette: saved.palette,
    cover: saved.cover || 'own', photo: saved.photo || ''
  } : { occasion: null, to: '', relation: '', greeting: '', message: '', sender: cfg.sender || '', number: '', palette: '', cover: 'own', photo: '' };
  var greetingDirty = !!saved, messageAuto = saved ? null : '', photoData = null, photoChanged = false;

  function occ() { return cfg.occasions[s.occasion || first]; }
  function nth(n) { var v = n % 100; return n + (v >= 11 && v <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' })[n % 10] || 'th'); }
  function autoGreeting() {
    var o = occ(), n = parseInt(s.number, 10) || 0;
    var t = n && o.greeting_number ? o.greeting_number : o.greeting;
    return t.replace('{name}', s.to || 'Your Name').replace('{nth}', n ? nth(n) : '').replace('{years}', n ? n + ' year' + (n === 1 ? '' : 's') : '');
  }
  function suggestions() {
    var m = occ().messages;
    return (s.relation && m[s.relation] ? m[s.relation] : []).concat(m.any || []);
  }
  function dateText(iso) {
    if (!iso) return '';
    var d = new Date(iso + 'T12:00:00');
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  }
  function colours(node, p) {
    ['bg', 'bg2', 'ink', 'a1', 'a2', 'a3', 'paper'].forEach(function (k) { node.style.setProperty('--w-' + k, p[k]); });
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
        var o = cfg.occasions[key];
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'wc-occ w-colors';
        b.setAttribute('data-occasion', key);
        b.setAttribute('aria-pressed', 'false');
        colours(b, cfg.palettes[o.palettes[0]]);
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
    colours(chosen, cfg.palettes[s.palette] || cfg.palettes[o.palettes[0]]);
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
    if (o.palettes.indexOf(s.palette) < 0) s.palette = o.palettes[0];
    if (!o.number) s.number = '';
    if (!greetingDirty) s.greeting = autoGreeting();
    if (s.message === messageAuto || !s.message) { s.message = suggestions()[0] || ''; messageAuto = s.message; }
    if (before !== key) { fill(); showChosen(); preview(true); }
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

  // ------------------------------------------------------------------ the fields
  var fields = { to: $('f-to'), relation: $('f-relation'), greeting: $('f-greeting'), message: $('f-message'), sender: $('f-sender'), number: $('f-number') };
  function fill() {
    var o = occ();
    for (var k in fields) if (fields[k].value !== String(s[k] || '')) fields[k].value = s[k] || '';
    $('wc-count').textContent = s.message.length;
    $('wc-number-box').hidden = !o.number;
    $('wc-number-label').textContent = o.number === 'age' ? 'Age (optional)' : 'Years (optional)';
    $('wc-cover-own').textContent = { gift: 'A gift box', heart: 'A heart', lantern: 'A lantern', diya: 'An oil lamp', envelope: 'A sealed envelope' }[o.cover] || "The occasion's own";
    // suggested messages
    var list = $('wc-suggest');
    list.textContent = '';
    suggestions().forEach(function (text) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button';
      b.className = 'wc-sug';
      b.setAttribute('aria-pressed', String(text === s.message));
      b.textContent = text;
      b.addEventListener('click', function () { s.message = text; messageAuto = text; fill(); preview(false); });
      li.appendChild(b);
      list.appendChild(li);
    });
    // palettes
    var pals = $('wc-palettes');
    pals.textContent = '';
    o.palettes.forEach(function (key) {
      var p = cfg.palettes[key], b = document.createElement('button');
      b.type = 'button';
      b.className = 'wc-pal';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String(key === s.palette));
      b.setAttribute('data-palette', key);
      colours(b, p);
      b.innerHTML = '<span class="wc-pal-dots" aria-hidden="true"><i class="d0"></i><i class="d1"></i><i class="d2"></i></span>';
      var n = document.createElement('span');
      n.textContent = p.name;
      b.appendChild(n);
      pals.appendChild(b);
    });
    document.querySelectorAll('[data-cover]').forEach(function (b) { b.setAttribute('aria-checked', String(b.getAttribute('data-cover') === s.cover)); });
  }
  $('wc-palettes').addEventListener('click', function (e) {
    var b = e.target.closest('[data-palette]');
    if (!b) return;
    s.palette = b.getAttribute('data-palette');
    fill(); showChosen(); preview(false);
  });
  document.querySelectorAll('[data-cover]').forEach(function (b) {
    b.addEventListener('click', function () { s.cover = b.getAttribute('data-cover'); fill(); preview(true); });
  });
  Object.keys(fields).forEach(function (k) {
    fields[k].addEventListener('input', function () {
      s[k] = fields[k].value;
      if (k === 'greeting') greetingDirty = !!s.greeting.trim();
      if (k === 'number') s.number = s.number.replace(/\D/g, '').slice(0, 3);
      if ((k === 'to' || k === 'number') && !greetingDirty) s.greeting = autoGreeting();
      if (k === 'relation' && (s.message === messageAuto || !s.message)) { s.message = suggestions()[0] || ''; messageAuto = s.message; }
      if (k === 'message') messageAuto = null;
      fill();
      preview(false);
    });
  });
  // an emptied greeting goes back to the one made for you
  fields.greeting.addEventListener('blur', function () { if (!s.greeting.trim()) { greetingDirty = false; s.greeting = autoGreeting(); fill(); preview(false); } });

  // ------------------------------------------------------------------ the photo
  var img = $('wc-photo-img');
  function showPhoto() {
    var src = photoData || s.photo;
    img.hidden = !src;
    if (src) img.src = src;
    $('wc-photo-remove').hidden = !src;
    $('wc-photo-label').textContent = src ? 'Choose another' : 'Choose a photo';
  }
  function shrink(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file), pic = new Image();
      pic.onload = function () {
        var scale = Math.min(1, 1600 / Math.max(pic.naturalWidth, pic.naturalHeight));
        var c = document.createElement('canvas');
        c.width = Math.round(pic.naturalWidth * scale); c.height = Math.round(pic.naturalHeight * scale);
        c.getContext('2d').drawImage(pic, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        var q = 0.86, out = c.toDataURL('image/jpeg', q);
        while (out.length > 900000 && q > 0.4) { q -= 0.12; out = c.toDataURL('image/jpeg', q); }
        resolve(out);
      };
      pic.onerror = function () { URL.revokeObjectURL(url); reject(new Error('This photo could not be read. Try a PNG, JPG or WebP picture.')); };
      pic.src = url;
    });
  }
  $('wc-photo-file').addEventListener('change', function (e) {
    var file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    QC.clearErrors(form);
    shrink(file).then(function (data) { photoData = data; photoChanged = true; showPhoto(); preview(false); },
      function (err) { QC.fieldError('wc-photo-file', err.message, $('e-photo')); });
  });
  $('wc-photo-remove').addEventListener('click', function () { photoData = null; s.photo = ''; photoChanged = true; showPhoto(); preview(false); });

  // ------------------------------------------------------------------ the preview
  var box = $('wc-preview'), timer = null, player = null;
  function data() {
    var o = occ();
    return {
      scene: o.scene, symbol: o.symbol, cover: s.cover === 'envelope' ? 'envelope' : o.cover, title: o.title,
      palette: cfg.palettes[s.palette] || cfg.palettes[o.palettes[0]], to: s.to.trim() || 'Your Name',
      greeting: s.greeting.trim() || autoGreeting(), message: s.message.trim() || (suggestions()[0] || ''),
      sender: s.sender.trim() || 'Your Name', number: o.number ? s.number : '', photo: photoData || s.photo
    };
  }
  function preview(fromCover) {
    clearTimeout(timer);
    timer = setTimeout(function () {
      player = SW.render(box, data(), { preview: true, open: !fromCover });
    }, fromCover ? 0 : 120);
  }
  $('wc-play').addEventListener('click', function () {
    player = SW.render(box, data(), { preview: true });
    setTimeout(function () { if (player) player.open(); }, 700);
  });

  // ------------------------------------------------------------------ saving
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    QC.clearErrors(form);
    QC.showAlert('wc-alert', '');
    if (!s.occasion) { QC.fieldError('wc-occ-search', 'Choose the occasion.', $('e-occasion')); $('wc-occ-title').scrollIntoView({ behavior: 'smooth' }); return; }
    var body = { occasion: s.occasion, to: s.to, relation: s.relation, greeting: greetingDirty ? s.greeting : '', message: s.message,
                 sender: s.sender, number: s.number, palette: s.palette, cover: s.cover };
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
        if (photoChanged) {
          var r = await QC.api('PUT', '/api/wishes/' + code + '/photo', { photo: photoData || '' });
          s.photo = r.photo; photoData = null; photoChanged = false;
        }
      } catch (err) {
        QC.toast('Saved, but the photo was not: ' + err.message, 'error');
      }
      try {
        var d = data();
        d.to = s.to.trim();
        await QC.api('PUT', '/api/wishes/' + code + '/preview', { jpeg: await SW.picture(d) });
      } catch (err) { /* the link preview falls back to the occasion's picture */ }
      if (!saved) { location.assign(result.page + '?created=1'); return; }
      QC.toast('Saved. The link stays the same.');
    });
  });

  buildPicker();
  filter();
  if (saved) { showChosen(); } else { choose(first); s.occasion = null; showChosen(); }
  fill();
  showPhoto();
  preview(false);
})();
