/*
 * Softcard - the alive profile creator (/dashboard/animated-profile/<code>), with a live 3D preview.
 * Three tabs: Details (one group at a time: basics, contact, about, the lists), Character, and Page
 * (theme, sections, greeting, link). One Save button sends everything.
 *
 * Rules (plan W.3):
 *   - Male or female: nothing is chosen at first, and it's never guessed.
 *   - "Surprise me" changes only the face, hair and colours, never gender, job, skin tone, hijab, seat, glasses,
 *     beard or hearing aids.
 *   - Changing the job keeps the face, hair, skin tone, hijab, seat, glasses, beard and hearing aids.
 *   - Changing gender keeps the job, skin tone, seat, glasses, hearing aids and outfit colour.
 * Save sends the details and choices, then a still picture of the character (shown before the 3D loads).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var cfg = JSON.parse(document.getElementById('ac-config').textContent);
  var $ = function (id) { return document.getElementById(id); };
  var reduced = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var HIJAB_COLOURS = ['#e4d6f7', '#1f2937', '#f5f0e6', '#0f766e', '#be123c', '#1d4ed8', '#b45309', '#6b7280'];

  var look = Object.assign({ skin: 2, hair: '', outfit: '', hijab: '', wheelchair: false, seat: '', glasses: '', beard: '', hearing: false }, cfg.look || {});
  if (!look.seat && look.wheelchair) look.seat = 'wheelchair';   // saved before the seat choice
  var SEAT_NAMES = [['', 'Standing'], ['wheelchair', 'Wheelchair'], ['sofa', 'Sofa'], ['office', 'Office chair'], ['beanbag', 'Bean bag']];
  var GLASSES_NAMES = [['', 'None'], ['glasses', 'Glasses'], ['sunglasses', 'Sunglasses']];
  var BEARD_NAMES = [['', 'None'], ['short', 'Short'], ['full', 'Full']];
  var choices = Object.assign({}, cfg.choices);
  var jobQuery = '';
  var T = null, A = null, character = null, starting = null;

  function full() {
    return Object.assign({}, look, { character: showing(), theme: choices.theme, colour: cfg.colours[choices.accent] || '#0f766e' });
  }
  // the character the 3D shows: the chosen one when it's built, else its group's first one, else General
  function showing() {
    return cfg.shown[choices.character] || 'general';
  }
  function greetingText() {
    var name = $('d-name').value.trim() || 'Your Name';
    return choices.greeting || ('Hi, I\'m ' + name + '. This is my profile. Would you like to know more about me?');
  }
  function initialsOf(name) {
    var p = String(name || '').trim().split(/\s+/).filter(Boolean);
    return p.length ? (p[0][0] + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase() : '?';
  }
  function say(text) { $('ac-say').textContent = text; }
  function fieldErr(field, message) {
    var el = document.querySelector('[data-error="' + field + '"]');
    if (!el) { QC.toast(message, 'error'); return; }
    el.textContent = message;
    el.hidden = false;
    var input = $('d-' + field);
    if (input) input.setAttribute('aria-invalid', 'true');
  }

  // ---- the link preview picture (WhatsApp, social media): the character waving in its theme, and the name ----
  function previewPicture() {
    var W = 1200, H = 630, c = document.createElement('canvas');
    c.width = W; c.height = H;
    var g = c.getContext('2d'), theme = A.THEMES[choices.theme] || A.THEMES.simple, back = theme.back, dark = !!theme.dark;
    var grad = g.createLinearGradient(0, 0, 0, H);
    back.forEach(function (colour, i) { grad.addColorStop(i / (back.length - 1), colour); });
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);
    g.drawImage(character.snapshot({ width: 600, height: 630, move: 'hi', canvas: true }), 0, 0);
    var accent = cfg.colours[choices.accent] || '#0f766e', x = 640, maxW = W - x - 60;
    var name = $('d-name').value.trim() || 'Your Name', title = $('ac-job-title').value.trim();
    var font = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';
    var size = 76;
    g.font = '800 ' + size + 'px ' + font;
    while (size > 40 && g.measureText(name).width > maxW) { size -= 4; g.font = '800 ' + size + 'px ' + font; }
    g.fillStyle = dark ? '#f8fafc' : '#0b1220';
    g.textBaseline = 'alphabetic';
    var y = title ? 300 : 330;
    g.fillText(name, x, y, maxW);
    if (title) {
      g.font = '600 36px ' + font;
      g.fillStyle = dark ? '#cbd5e1' : accent;
      g.fillText(title, x, y + 58, maxW);
    }
    g.fillStyle = accent;
    g.beginPath();
    g.arc(x + 14, 478, 14, 0, Math.PI * 2);
    g.fill();
    g.font = '600 28px ' + font;
    g.fillStyle = dark ? '#e2e8f0' : '#334155';
    g.fillText('Meet my Animated Profile', x + 42, 488, maxW - 42);
    return c.toDataURL('image/jpeg', 0.88);
  }

  // ---- the preview ----
  function load3d() {
    if (!T) {
      return Promise.all([import(cfg.three), import(cfg.scene)]).then(function (m) { T = m[0]; A = m[1]; });
    }
    return Promise.resolve();
  }
  function restart(first) {
    if (!look.gender) return;
    if (character) { character.stop(); character = null; }
    $('ac-wait').textContent = 'Loading your character…';
    $('ac-wait').hidden = false;
    var mine = starting = load3d().then(function () {
      return A.start(T, $('ac-stage'), { look: full(), urls: cfg.models, still: reduced });
    }).then(function (c) {
      if (mine !== starting) { c.stop(); return; }
      character = c;
      $('ac-stage').appendChild(c.canvas);
      c.canvas.classList.add('is-on');
      $('ac-wait').hidden = true;
      $('ac-surprise').disabled = false;
      $('ac-wave').disabled = false;
      c.go(first || 'hi');
      if (first !== 'work') say(greetingText());
      drawSwatches();
    }).catch(function () {
      $('ac-wait').textContent = 'This browser can\'t show the 3D preview. Your choices are still saved, and visitors with 3D will see them.';
      drawSwatches();
    });
  }
  var timer = 0;
  function refresh() {
    clearTimeout(timer);
    timer = setTimeout(function () { if (character) character.update(full()); }, 60);
    drawSwatches();
  }

  // ---- swatches: small buttons, one chosen ----
  function swatches(box, values, current, label, pick, colourOf) {
    box.textContent = '';
    values.forEach(function (value, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'ac-swatch' + (colourOf ? '' : ' ac-swatch-text');
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String(value === current));
      b.setAttribute('aria-label', label(value, i));
      if (colourOf) b.style.setProperty('--c', colourOf(value));
      else b.textContent = String(i + 1);
      b.addEventListener('click', function () { pick(value); refresh(); });
      box.appendChild(b);
    });
  }
  // a row of named choices, one chosen (seat, glasses, beard)
  function options(box, list, current, pick) {
    box.textContent = '';
    list.forEach(function (o) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'ac-chip';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String(o[0] === (current || '')));
      b.textContent = o[1];
      b.addEventListener('click', function () { pick(o[0]); refresh(); });
      box.appendChild(b);
    });
  }
  function drawSwatches() {
    var heads = cfg.heads[look.gender] || [];
    $('ac-heads').closest('.card-body').classList.toggle('is-off', !look.gender);
    swatches($('ac-heads'), heads, look.head, function (v, i) { return 'Face ' + (i + 1); }, function (v) { look.head = v; });
    var tones = A ? A.SKIN_TONES : ['#f6cfae', '#e3a983', '#c98a60', '#a2653f', '#7a4a2e', '#4f2f20'];
    swatches($('ac-skin'), [0, 1, 2, 3, 4, 5], look.skin, function (v) { return 'Skin tone ' + (v + 1); }, function (v) { look.skin = v; }, function (v) { return tones[v]; });
    var hair = [''].concat(A ? A.HAIR_COLOURS : []);
    swatches($('ac-hair'), hair, look.hair || '', function (v) { return v ? 'Hair colour ' + v : 'Natural hair colour'; }, function (v) { look.hair = v; },
      function (v) { return v || 'linear-gradient(135deg, #fff 45%, #94a3b8 50%, #fff 55%)'; });
    var outfit = [''].concat(A ? A.OUTFIT_COLOURS : []);
    swatches($('ac-outfit'), outfit, look.outfit || '', function (v) { return v ? 'Outfit colour ' + v : 'The outfit\'s own colour'; }, function (v) { look.outfit = v; },
      function (v) { return v || 'linear-gradient(135deg, #fff 45%, #94a3b8 50%, #fff 55%)'; });
    swatches($('ac-accent'), Object.keys(cfg.colours), choices.accent, function (v) { return 'Accent ' + v; }, function (v) { choices.accent = v; },
      function (v) { return cfg.colours[v]; });
    swatches($('ac-hijab-colours'), HIJAB_COLOURS, look.hijab, function (v) { return 'Hijab colour ' + v; }, function (v) { look.hijab = v; },
      function (v) { return v; });
    $('ac-hijab-box').hidden = look.gender !== 'female';
    $('ac-hijab').checked = !!look.hijab;
    $('ac-hijab-colours-box').hidden = !look.hijab;
    options($('ac-seat'), SEAT_NAMES, look.seat, function (v) { look.seat = v; look.wheelchair = v === 'wheelchair'; });
    options($('ac-glasses'), GLASSES_NAMES, look.glasses, function (v) { look.glasses = v; });
    options($('ac-beard'), BEARD_NAMES, look.beard, function (v) { look.beard = v; });
    $('ac-beard-box').hidden = look.gender !== 'male';
    $('ac-hearing').checked = !!look.hearing;
    Array.prototype.forEach.call(document.querySelectorAll('[data-gender]'), function (b) {
      b.setAttribute('aria-checked', String(b.getAttribute('data-gender') === look.gender));
    });
  }

  // ---- 1. gender: keeps the job, skin tone, wheelchair and outfit colour ----
  Array.prototype.forEach.call(document.querySelectorAll('[data-gender]'), function (b) {
    b.addEventListener('click', function () {
      var g = b.getAttribute('data-gender');
      if (g === look.gender) return;
      look.gender = g;
      look.head = cfg.heads[g][0];
      if (g !== 'female') look.hijab = '';
      if (g !== 'male') look.beard = '';
      look.hair = '';
      drawSwatches();
      restart();
    });
  });

  // ---- 2. job: search, or type your own; keeps the face, hair, skin tone, hijab and wheelchair ----
  var search = $('ac-job-search'), results = $('ac-results'), searchTimer = 0;
  function characterLabel() {
    var id = choices.character, now = showing();
    $('ac-character').textContent = 'Character: ' + cfg.names[id] +
      (now === id ? '' : ' (until it\'s ready, ' + cfg.names[now] + ' introduces you)');
  }
  characterLabel();
  // a new job: a different character starts again, the same one shows its move
  // the theme follows the job's suggestion until the owner chooses one
  var themeChosen = false;
  function pickCharacter(id) {
    var was = showing();
    choices.character = id;
    characterLabel();
    setTheme(themeChosen ? choices.theme : cfg.theme_for[id] || 'simple');
    if (showing() !== was) restart('work');
    else if (character) character.go('work');
  }
  // "Browse all jobs": every character under its group; typing narrows it
  var browse = $('ac-browse'), toggle = $('ac-browse-toggle'), note = $('ac-browse-note');
  cfg.groups.forEach(function (group) {
    var box = document.createElement('div'), h = document.createElement('h3'), ul = document.createElement('ul');
    box.className = 'ac-browse-group';
    h.textContent = group[0];
    group[1].forEach(function (id) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button';
      b.className = 'ac-chip';
      b.setAttribute('data-character', id);
      b.textContent = cfg.names[id];
      b.addEventListener('click', function () {
        // after a search with no match, the owner's own words stay the job title
        if (jobQuery) { if (!$('ac-job-title').value.trim()) $('ac-job-title').value = jobQuery; }
        else $('ac-job-title').value = cfg.names[id];
        results.hidden = true;
        search.value = '';
        openBrowse(false);
        pickCharacter(id);
      });
      li.appendChild(b);
      ul.appendChild(li);
    });
    box.appendChild(h);
    box.appendChild(ul);
    $('ac-browse-groups').appendChild(box);
  });
  function markBrowse() {
    Array.prototype.forEach.call(browse.querySelectorAll('[data-character]'), function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-character') === choices.character));
    });
  }
  // show the characters that match the words or the search results; all of them when none do
  function filterBrowse(q, ids) {
    q = (q || '').toLowerCase();
    var any = false;
    Array.prototype.forEach.call(browse.querySelectorAll('.ac-browse-group'), function (box) {
      var groupHit = q.length >= 2 && box.firstChild.textContent.toLowerCase().indexOf(q) >= 0, shown = 0;
      Array.prototype.forEach.call(box.querySelectorAll('[data-character]'), function (b) {
        var id = b.getAttribute('data-character');
        var on = q.length < 2 || groupHit || b.textContent.toLowerCase().indexOf(q) >= 0 || (ids && ids.indexOf(id) >= 0);
        b.parentNode.hidden = !on;
        if (on) shown++;
      });
      box.hidden = !shown;
      if (shown) any = true;
    });
    if (!any) filterBrowse('', null);
  }
  function openBrowse(open, text) {
    browse.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? 'Hide the list' : 'Browse all jobs';
    note.hidden = !text;
    note.textContent = text || '';
    if (open) markBrowse();
  }
  toggle.addEventListener('click', function () {
    var open = browse.hidden;
    if (open) filterBrowse(search.value.trim(), null);
    openBrowse(open);
  });
  search.addEventListener('input', function () {
    clearTimeout(searchTimer);
    var q = search.value.trim();
    if (q.length < 2) { results.hidden = true; filterBrowse('', null); return; }
    searchTimer = setTimeout(function () {
      QC.api('GET', '/api/alive/jobs?q=' + encodeURIComponent(q)).then(function (res) {
        results.textContent = '';
        jobQuery = '';
        if (!res.jobs.length) {
          var li = document.createElement('li'), keep = document.createElement('button');
          li.className = 'ac-none';
          li.appendChild(document.createTextNode('No match for \u201c' + q + '\u201d. Until you pick a character, General introduces you, and we\'ll add this job soon.'));
          keep.type = 'button';
          keep.className = 'ac-keep';
          keep.textContent = 'Keep \u201c' + q + '\u201d as your job title and pick a similar character';
          keep.addEventListener('click', function () {
            $('ac-job-title').value = q;
            results.hidden = true;
            filterBrowse('', null);
            openBrowse(true, 'Your job title stays \u201c' + q + '\u201d. Pick the character closest to your job.');
            browse.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
          });
          li.appendChild(keep);
          results.appendChild(li);
          jobQuery = q;
          pickCharacter('general');
          if (!$('ac-job-title').value.trim()) $('ac-job-title').value = q;
        }
        res.jobs.forEach(function (j) {
          var li = document.createElement('li'), b = document.createElement('button');
          b.type = 'button';
          b.innerHTML = '<b></b><span></span>';
          b.querySelector('b').textContent = j.title;
          b.querySelector('span').textContent = j.character_name + ' · ' + j.group_name;
          b.addEventListener('click', function () {
            $('ac-job-title').value = j.title;
            results.hidden = true;
            search.value = '';
            pickCharacter(j.character);
          });
          li.appendChild(b);
          results.appendChild(li);
        });
        results.hidden = false;
        if (!browse.hidden) filterBrowse(q, res.jobs.map(function (j) { return j.character; }));
      }).catch(function () { results.hidden = true; });
    }, 220);
  });

  // ---- 3. face and hair ----
  $('ac-hijab').addEventListener('change', function () { look.hijab = this.checked ? (look.hijab || HIJAB_COLOURS[0]) : ''; refresh(); });
  $('ac-hearing').addEventListener('change', function () { look.hearing = this.checked; refresh(); });
  $('ac-surprise').addEventListener('click', function () {
    var any = function (list) { return list[Math.floor(Math.random() * list.length)]; };
    look.head = any(cfg.heads[look.gender]);
    look.hair = any(A.HAIR_COLOURS);
    look.outfit = any(A.OUTFIT_COLOURS);
    choices.accent = any(Object.keys(cfg.colours));
    refresh();
    if (character) character.go('thanks');
  });
  $('ac-wave').addEventListener('click', function () { if (character) character.go('hi'); say(greetingText()); });
  if ($('ac-match')) $('ac-match').addEventListener('click', function () { if (cfg.source_accent) { choices.accent = cfg.source_accent; refresh(); } });

  // ---- Details ----
  function fillDetails(d) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-detail]'), function (el) { el.value = d[el.getAttribute('data-detail')] || ''; });
  }
  fillDetails(cfg.details);
  $('ac-job-title').value = choices.job_title || '';
  if ($('ac-copy')) $('ac-copy').addEventListener('click', function () {
    var button = this;
    QC.busy(button, async function () {
      try {
        var res = await QC.api('POST', '/api/alive/' + cfg.code + '/copy', { from: $('ac-copy-from').value });
        fillDetails(res.details);
        cfg.source_accent = res.accent;
        content = res.content;
        images = { photo: image(res.photo), logo: image(res.logo) };
        cfg.initials = initialsOf(res.details.name);
        drawEditors();
        QC.toast('Copied your details, photo and logo again.');
      } catch (err) { QC.toast(err.message, 'error'); }
    });
  });

  // ---- Page: theme ----
  Object.keys(cfg.themes).forEach(function (key) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'ac-theme';
    b.setAttribute('role', 'radio');
    b.setAttribute('data-theme', key);
    b.innerHTML = '<span class="ac-theme-pic"></span><span></span>';
    b.lastChild.textContent = cfg.themes[key];
    b.addEventListener('click', function () { themeChosen = true; setTheme(key); });
    $('ac-themes').appendChild(b);
  });
  function setTheme(key) {
    choices.theme = key;
    Array.prototype.forEach.call(document.querySelectorAll('[data-theme]'), function (b) {
      b.setAttribute('aria-checked', String(b.getAttribute('data-theme') === key));
    });
    $('ac-preview').className = 'ac-preview theme-' + key;
    var hint = cfg.theme_for[choices.character] || 'simple';
    $('ac-theme-hint').textContent = 'Suggested for your job: ' + cfg.themes[hint] + '. Any theme works with any character.';
    refresh();
  }
  setTheme(cfg.themes[choices.theme] ? choices.theme : 'simple');
  // ---- Details: the groups and their editors; Page: the sections visitors can open ----
  var labels = {};
  cfg.sections.forEach(function (s) { labels[s.key] = s.label; });
  var order = (choices.sections || []).slice();
  cfg.sections.forEach(function (s) { if (order.indexOf(s.key) < 0) order.push(s.key); });
  var shown = {};
  (choices.sections || []).forEach(function (k) { shown[k] = true; });
  var content = JSON.parse(JSON.stringify(cfg.content));
  function image(src) { return { src: src || '', upload: null, remove: false, busy: false }; }
  var images = { photo: image(cfg.photo), logo: image(cfg.logo) };
  var NAMES = { experience: ['position', 'positions'], education: ['school', 'schools'], projects: ['project', 'projects'],
    certifications: ['certification', 'certifications'], languages: ['language', 'languages'], links: ['link', 'links'], skills: ['skill', 'skills'] };
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // the groups in the Details menu, and where each page section is filled in
  var MENU = [['basics', 'Basics', 'id-card'], ['contact', 'Contact', 'phone'], ['about', 'About me', 'info'], ['experience', 'Experience', 'briefcase'],
    ['education', 'Education', 'graduation'], ['skills', 'Skills', 'star'], ['projects', 'Projects', 'folder'],
    ['certifications', 'Certifications', 'award'], ['languages', 'Languages', 'languages'], ['links', 'Links', 'link']];
  var PANE_OF = { photo: 'basics', work: 'basics', contact: 'contact', about: 'about' };
  var BASICS = ['name', 'job_title', 'org', 'department', 'bio', 'photo', 'logo'];
  var CONTACT = ['phone', 'email', 'website', 'street', 'city', 'postal_code', 'region', 'country', 'blood_group'];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function svg(name) {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    s.setAttribute('class', 'i i-sm');
    s.setAttribute('aria-hidden', 'true');
    u.setAttribute('href', '/assets/images/icons.svg#' + name);
    s.appendChild(u);
    return s;
  }
  function errorBox(field) {
    var e = el('p', 'field-error');
    e.setAttribute('data-error', field);
    e.hidden = true;
    return e;
  }
  function filled(item) {
    return Object.keys(item).some(function (k) { return typeof item[k] === 'string' && item[k].trim(); });
  }
  function imageSrc(kind) { var m = images[kind]; return m.upload ? m.upload.dataUrl : (m.remove ? '' : m.src); }
  function val(id) { return ($(id) && $(id).value.trim()) || ''; }
  function count(key) {
    return (content[key] || []).filter(function (x) { return key === 'skills' ? String(x).trim() : filled(x); }).length;
  }
  function short(text) { return text.length > 50 ? text.slice(0, 50) + '…' : text; }
  // what a page section holds, in short (the Page tab), or '' when it's empty
  function summary(key) {
    if (key === 'photo') return imageSrc('photo') ? 'Your photo' : 'Your initials (no photo)';
    if (key === 'about') return short(val('d-about') || val('d-bio'));
    if (key === 'contact') {
      return [['d-phone', 'phone'], ['d-email', 'email'], ['d-website', 'website']].filter(function (p) { return val(p[0]); })
        .map(function (p) { return p[1]; }).join(', ');
    }
    if (key === 'work') return [val('ac-job-title'), val('d-org')].filter(Boolean).join(' · ');
    var n = count(key);
    return n ? n + ' ' + NAMES[key][n === 1 ? 0 : 1] : '';
  }
  // the small text under each Details menu item
  function menuNote(key) {
    if (key === 'basics') return val('d-name') || 'Name, photo, logo';
    if (key === 'contact') return summary('contact') || 'Empty';
    if (key === 'about') return val('d-about') ? 'Written' : 'Empty';
    var n = count(key);
    return n ? n + ' ' + NAMES[key][n === 1 ? 0 : 1] : 'Empty';
  }
  function refreshNotes() {
    MENU.forEach(function (m) { var n = document.querySelector('[data-note="' + m[0] + '"]'); if (n) n.textContent = menuNote(m[0]); });
    order.forEach(function (k) {
      var s = document.querySelector('[data-summary="' + k + '"]');
      if (s) { var t = summary(k); s.textContent = t || 'Empty, so visitors don\'t see it'; s.classList.toggle('is-empty', !t); }
    });
  }

  // ---- the three tabs ----
  var TABS = ['details', 'character', 'page'];
  function showTab(name, focus) {
    TABS.forEach(function (t) {
      var on = t === name, tab = $('ac-tab-' + t);
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
      $('ac-p-' + t).hidden = !on;
    });
    if (focus) $('ac-tab-' + name).focus();
    try { history.replaceState(null, '', '#' + name); } catch (e) { /* not needed */ }
  }
  TABS.forEach(function (t, i) {
    var tab = $('ac-tab-' + t);
    tab.addEventListener('click', function () { showTab(t); });
    tab.addEventListener('keydown', function (e) {
      var to = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : null;
      if (to === null) return;
      e.preventDefault();
      showTab(TABS[(to + TABS.length) % TABS.length], true);
    });
  });

  // ---- the Details menu: one group at a time ----
  function showPane(key, focus) {
    Array.prototype.forEach.call(document.querySelectorAll('.ac-pane'), function (p) { p.hidden = p.getAttribute('data-pane') !== key; });
    Array.prototype.forEach.call(document.querySelectorAll('[data-menu]'), function (b) {
      if (b.getAttribute('data-menu') === key) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    if (focus) { var h = $('ac-h-' + key); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } }
  }
  MENU.forEach(function (m) {
    var li = el('li'), b = el('button', 'ac-menu-item');
    b.type = 'button';
    b.setAttribute('data-menu', m[0]);
    b.appendChild(svg(m[2]));
    var t = el('span', 'ac-menu-text');
    t.appendChild(el('b', '', m[1]));
    var note = el('small', '', '');
    note.setAttribute('data-note', m[0]);
    t.appendChild(note);
    b.appendChild(t);
    var dot = el('span', 'ac-menu-dot');
    dot.setAttribute('aria-hidden', 'true');
    b.appendChild(dot);
    b.addEventListener('click', function () { showPane(m[0], true); });
    li.appendChild(b);
    $('ac-menu').appendChild(li);
  });
  function goTo(key) {           // from a page section in the Page tab to where it's filled in
    showTab('details');
    showPane(PANE_OF[key] || key, true);
    $('ac-p-details').scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
  }

  // ---- the editors ----
  function input(kind, value, limit, label) {
    var e;
    if (kind === 'multiline') { e = el('textarea', 'textarea'); e.rows = 3; }
    else { e = el('input', 'input'); e.type = kind === 'url' ? 'url' : 'text'; e.autocomplete = 'off'; }
    if (kind === 'url') e.placeholder = 'https://';
    if (kind === 'year') { e.inputMode = 'numeric'; e.maxLength = 4; e.placeholder = 'Year'; }
    else if (limit) e.maxLength = limit;
    e.value = value || '';
    e.setAttribute('aria-label', label);
    return e;
  }
  function itemEditor(section, spec, item, i, box) {
    var list = content[section], card = el('fieldset', 'ac-item');
    var head = el('div', 'ac-item-head');
    head.appendChild(el('legend', '', spec.item + ' ' + (i + 1)));
    var remove = el('button', 'btn btn-sm btn-ghost', 'Remove');
    remove.type = 'button';
    remove.setAttribute('aria-label', 'Remove ' + spec.item.toLowerCase() + ' ' + (i + 1));
    remove.addEventListener('click', function () { list.splice(i, 1); listEditor(section, box); changed(); });
    head.appendChild(remove);
    card.appendChild(head);
    var grid = el('div', 'ac-item-grid');
    spec.fields.forEach(function (f) {
      var key = f[0], kind = f[1], label = f[2] + (f[4] ? '' : ' (optional)'), id = 'ac-' + section + '-' + i + '-' + key;
      var field = el('div', 'field' + (kind === 'multiline' ? ' ac-wide' : ''));
      if (kind === 'bool') {
        var check = el('label', 'check'), tick = el('input');
        tick.type = 'checkbox';
        tick.checked = !!item[key];
        tick.addEventListener('change', function () { item[key] = tick.checked; listEditor(section, box); });
        check.appendChild(tick);
        check.appendChild(el('span', '', f[2]));
        field.appendChild(check);
      } else {
        var lab = el('label', '', label);
        lab.htmlFor = id;
        field.appendChild(lab);
        var control;
        if (kind === 'period') {
          control = el('div', 'ac-period');
          var m = /^(\d{4})(?:-(\d{2}))?$/.exec(item[key] || '') || [], month = el('select', 'select'), year = input('year', m[1], 4, f[2] + ' year');
          month.id = id;
          month.setAttribute('aria-label', f[2] + ' month');
          [''].concat(MONTHS).forEach(function (name, n) {
            var o = el('option', '', name || 'Month');
            o.value = n ? (n < 10 ? '0' : '') + n : '';
            month.appendChild(o);
          });
          month.value = m[2] || '';
          var both = function () { item[key] = year.value.trim() ? year.value.trim() + (month.value ? '-' + month.value : '') : ''; };
          month.addEventListener('change', both);
          year.addEventListener('input', both);
          if (key === 'end' && item.current) { month.disabled = year.disabled = true; }
          control.appendChild(month);
          control.appendChild(year);
        } else if (kind === 'choice') {
          control = el('select', 'select');
          control.id = id;
          [''].concat(cfg.levels).forEach(function (name) { var o = el('option', '', name || 'Choose a level'); o.value = name; control.appendChild(o); });
          control.value = item[key] || '';
          control.addEventListener('change', function () { item[key] = control.value; });
        } else {
          control = input(kind, item[key], f[3], f[2]);
          control.id = id;
          control.addEventListener('input', function () { item[key] = control.value; refreshNotes(); });
        }
        field.appendChild(control);
      }
      field.appendChild(errorBox(section + '.' + i + '.' + key));
      grid.appendChild(field);
    });
    card.appendChild(grid);
    return card;
  }
  function listEditor(section, box) {
    var spec = cfg.lists[section], list = content[section];
    box.textContent = '';
    if (!list.length) box.appendChild(el('p', 'help ac-empty', 'Nothing here yet, so visitors don\'t see this section. Add your first ' + NAMES[section][0] + '.'));
    list.forEach(function (item, i) { box.appendChild(itemEditor(section, spec, item, i, box)); });
    var add = el('button', 'btn btn-sm', '+ Add ' + NAMES[section][0]);
    add.type = 'button';
    add.disabled = list.length >= spec.max;
    add.addEventListener('click', function () {
      var item = {};
      spec.fields.forEach(function (f) { item[f[0]] = f[1] === 'bool' ? false : ''; });
      list.push(item);
      listEditor(section, box);
      changed();
      var first = box.querySelectorAll('.ac-item')[list.length - 1].querySelector('input, select, textarea');
      if (first) first.focus();
    });
    var foot = el('div', 'ac-item-foot');
    foot.appendChild(add);
    foot.appendChild(el('span', 'help', list.length + ' of ' + spec.max));
    box.appendChild(foot);
    box.appendChild(errorBox(section));
  }
  function skillsEditor(box) {
    box.textContent = '';
    var tags = el('div', 'tags'), add = el('input');
    content.skills.forEach(function (skill, i) {
      var tag = el('span', 'tag'), x = el('button', '', '×');
      tag.appendChild(el('span', '', skill));
      x.type = 'button';
      x.setAttribute('aria-label', 'Remove ' + skill);
      x.addEventListener('click', function () { content.skills.splice(i, 1); skillsEditor(box); changed(); box.querySelector('input').focus(); });
      tag.appendChild(x);
      tags.appendChild(tag);
    });
    add.type = 'text';
    add.id = 'ac-skill-add';
    add.maxLength = 40;
    add.autocomplete = 'off';
    add.placeholder = content.skills.length ? 'Add another skill' : 'For example: Project management';
    add.setAttribute('aria-label', 'Add a skill');
    add.disabled = content.skills.length >= cfg.skills_max;
    var take = function () {
      var more = false;
      add.value.split(',').forEach(function (raw) {
        var s = raw.replace(/\s+/g, ' ').trim();
        if (s && content.skills.length < cfg.skills_max && !content.skills.some(function (k) { return k.toLowerCase() === s.toLowerCase(); })) {
          content.skills.push(s); more = true;
        }
      });
      add.value = '';
      if (more) { skillsEditor(box); changed(); box.querySelector('input').focus(); }
    };
    add.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); take(); }
      else if (e.key === 'Backspace' && !add.value && content.skills.length) { content.skills.pop(); skillsEditor(box); changed(); box.querySelector('input').focus(); }
    });
    add.addEventListener('blur', function () { if (add.value.trim()) take(); });
    tags.appendChild(add);
    tags.addEventListener('click', function (e) { if (e.target === tags) add.focus(); });
    box.appendChild(tags);
    box.appendChild(el('p', 'help', 'Press Enter after each skill. ' + content.skills.length + ' of ' + cfg.skills_max + '.'));
    box.appendChild(errorBox('skills'));
  }
  // the photo or the company logo: a picture, Upload or Change, and Remove
  function imageEditor(kind, box) {
    var m = images[kind], logo = kind === 'logo', src = imageSrc(kind), word = logo ? 'logo' : 'photo';
    box.textContent = '';
    box.appendChild(el('p', 'ac-label', logo ? 'Company logo' : 'Photo'));
    var row = el('div', 'ac-photo'), pic = el('div', logo ? 'ac-logo-pic' : 'ac-photo-pic');
    if (src) { var img = el('img'); img.src = src; img.alt = logo ? 'Your company logo' : 'Your photo'; pic.appendChild(img); }
    else pic.textContent = logo ? 'No logo' : (cfg.initials && cfg.initials !== '?' ? cfg.initials : '?');
    row.appendChild(pic);
    var buttons = el('div', 'ac-photo-buttons'), file = el('input'), choose = el('label', 'btn btn-sm', m.busy ? 'Preparing…' : (src ? 'Change' : 'Upload'));
    file.type = 'file';
    file.accept = 'image/jpeg,image/png,image/webp';
    file.id = 'ac-' + kind + '-file';
    file.className = 'visually-hidden';
    choose.htmlFor = file.id;
    file.addEventListener('change', async function () {
      var f = file.files && file.files[0];
      if (!f || m.busy) return;
      m.busy = true;
      imageEditor(kind, box);
      try {
        m.upload = logo ? await QC.image.processLogo(f, 400) : await QC.image.processPhoto(f);
        m.remove = false;
        changed();
      } catch (err) { QC.toast(err.message || 'This ' + word + ' can\'t be used.', 'error'); }
      m.busy = false;
      imageEditor(kind, box);
    });
    buttons.appendChild(file);
    buttons.appendChild(choose);
    if (src) {
      var remove = el('button', 'btn btn-sm btn-ghost', 'Remove');
      remove.type = 'button';
      remove.setAttribute('aria-label', 'Remove the ' + word);
      remove.addEventListener('click', function () { m.upload = null; m.remove = true; imageEditor(kind, box); changed(); });
      buttons.appendChild(remove);
    }
    row.appendChild(buttons);
    box.appendChild(row);
    box.appendChild(el('p', 'help', logo ? 'On your visiting card and with your work. A PNG with a clear background looks best.'
      : 'A square photo of your face works best.'));
    box.appendChild(errorBox(kind));
  }
  function drawEditors() {
    imageEditor('photo', $('ac-photo-box'));
    imageEditor('logo', $('ac-logo-box'));
    Object.keys(cfg.lists).forEach(function (k) { listEditor(k, $('ac-ed-' + k)); });
    skillsEditor($('ac-ed-skills'));
    refreshNotes();
  }

  // ---- the Page tab: which sections visitors can open, and their order ----
  function drawSections() {
    var list = $('ac-sections');
    list.textContent = '';
    order.forEach(function (key, i) {
      var li = el('li', 'ac-sec'), check = el('label', 'check ac-sec-name'), box = el('input'), text = el('span');
      box.type = 'checkbox';
      box.checked = !!shown[key];
      box.addEventListener('change', function () { shown[key] = box.checked; changed(); });
      text.appendChild(el('b', '', labels[key]));
      var sum = el('small', 'ac-sum');
      sum.setAttribute('data-summary', key);
      text.appendChild(sum);
      check.appendChild(box);
      check.appendChild(text);
      li.appendChild(check);
      var tools = el('span', 'ac-move');
      var edit = el('button', 'btn btn-sm btn-ghost', 'Edit');
      edit.type = 'button';
      edit.setAttribute('aria-label', 'Edit ' + labels[key] + ' in Details');
      edit.addEventListener('click', function () { goTo(key); });
      var up = el('button', 'btn btn-sm btn-ghost btn-icon', '↑'), down = el('button', 'btn btn-sm btn-ghost btn-icon', '↓');
      up.type = down.type = 'button';
      up.setAttribute('data-up', '');
      down.setAttribute('data-down', '');
      up.setAttribute('aria-label', 'Move ' + labels[key] + ' up');
      down.setAttribute('aria-label', 'Move ' + labels[key] + ' down');
      up.disabled = i === 0;
      down.disabled = i === order.length - 1;
      up.addEventListener('click', function () { order.splice(i - 1, 0, order.splice(i, 1)[0]); drawSections(); changed(); list.children[i - 1].querySelector('[data-up]').focus(); });
      down.addEventListener('click', function () { order.splice(i + 1, 0, order.splice(i, 1)[0]); drawSections(); changed(); list.children[i + 1].querySelector('[data-down]').focus(); });
      tools.appendChild(edit);
      tools.appendChild(up);
      tools.appendChild(down);
      li.appendChild(tools);
      list.appendChild(li);
    });
    refreshNotes();
  }
  drawSections();
  drawEditors();
  $('ac-greeting').value = choices.greeting || '';
  $('ac-listed').checked = !!choices.listed;

  // ---- unsaved changes ----
  var dirty = false;
  function changed() {
    dirty = true;
    $('ac-dirty').hidden = false;
    refreshNotes();
  }
  document.querySelector('.ac-choices').addEventListener('input', function (e) {
    if (e.target.id !== 'ac-job-search' && e.target.id !== 'ac-address' && e.target.id !== 'ac-skill-add' && e.target.type !== 'file') changed();
  });
  document.querySelector('.ac-choices').addEventListener('change', function (e) {
    if (e.target.tagName === 'SELECT' && e.target.id !== 'ac-copy-from') changed();
  });
  document.querySelector('.ac').addEventListener('click', function (e) {
    if (e.target.closest('.ac-swatch, [data-gender], .ac-theme, .ac-results button, #ac-surprise, #ac-match')) changed();
  });
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  // a save error: show the tab and the group it's in, with a red dot in the menu
  function openFor(field) {
    var key = String(field || '').split('.')[0];
    if (key === 'gender') { showTab('character'); return; }
    if (['greeting', 'sections', 'address', 'listed', 'theme'].indexOf(key) >= 0) { showTab('page'); return; }
    var group = BASICS.indexOf(key) >= 0 ? 'basics' : CONTACT.indexOf(key) >= 0 ? 'contact' : key;
    var item = document.querySelector('[data-menu="' + group + '"]');
    if (!item) return;
    showTab('details');
    showPane(group);
    item.classList.add('has-error');
  }
  function clearDots() {
    Array.prototype.forEach.call(document.querySelectorAll('.ac-menu-item.has-error'), function (b) { b.classList.remove('has-error'); });
  }

  // first: the Page tab for #link (from the share page) or #page; the Character tab until male or female is chosen
  var start = location.hash.replace('#', '');
  showPane('basics');
  showTab(start === 'link' ? 'page' : TABS.indexOf(start) >= 0 ? start : look.gender ? 'details' : 'character');
  if (start === 'link') setTimeout(function () { $('link').scrollIntoView({ block: 'start' }); }, 0);

  // ---- Page: link and own address ----
  $('ac-address').value = cfg.address;
  $('ac-address-remove').hidden = !cfg.address;
  $('ac-link-copy').addEventListener('click', function () {
    QC.copyText($('ac-link').textContent.trim()).then(function (ok) { QC.toast(ok ? 'Link copied.' : 'Could not copy the link.', ok ? '' : 'error'); });
  });
  function setLink(link) {
    $('ac-link').textContent = link;
    $('ac-link').href = link;
  }
  $('ac-address-save').addEventListener('click', function () {
    var button = this;
    QC.busy(button, async function () {
      QC.clearErrors(document);
      try {
        var res = await QC.api('PUT', '/api/alive/' + cfg.code + '/address', { address: $('ac-address').value });
        $('ac-address').value = res.address;
        $('ac-address-remove').hidden = false;
        setLink(res.link);
        QC.toast('Your Animated Profile now has its own address.');
      } catch (err) { fieldErr(err.field || 'address', err.message); }
    });
  });
  $('ac-address-remove').addEventListener('click', function () {
    var button = this;
    QC.busy(button, async function () {
      try {
        await QC.api('DELETE', '/api/alive/' + cfg.code + '/address');
        $('ac-address').value = '';
        button.hidden = true;
        setLink(location.origin + '/a/' + cfg.code);
      } catch (err) { QC.toast(err.message, 'error'); }
    });
  });

  // ---- save ----
  $('ac-save').addEventListener('click', function () {
    var button = this, error = $('ac-error');
    QC.busy(button, async function () {
      QC.clearErrors(document);
      clearDots();
      error.hidden = true;
      if (!look.gender) {
        openFor('gender');
        fieldErr('gender', 'Choose male or female.');
        $('ac-h-gender').scrollIntoView({ block: 'center' });
        return;
      }
      if (images.photo.busy || images.logo.busy) { QC.toast('Please wait until the picture is ready.', 'error'); return; }
      var details = {};
      Array.prototype.forEach.call(document.querySelectorAll('[data-detail]'), function (el) { details[el.getAttribute('data-detail')] = el.value; });
      choices.job_title = $('ac-job-title').value;
      choices.greeting = $('ac-greeting').value;
      choices.listed = $('ac-listed').checked;
      choices.sections = order.filter(function (k) { return shown[k]; });
      try {
        var body = { details: details, content: content, look: full(), choices: choices, job_query: jobQuery };
        if (images.photo.upload) body.photo = images.photo.upload.base64;
        else if (images.photo.remove) body.remove_photo = true;
        if (images.logo.upload) body.logo = images.logo.upload.dataUrl;
        else if (images.logo.remove) body.remove_logo = true;
        var res = await QC.api('PUT', '/api/alive/' + cfg.code, body);
        images = { photo: image(res.photo), logo: image(res.logo) };
        cfg.initials = initialsOf(details.name);
        imageEditor('photo', $('ac-photo-box'));
        imageEditor('logo', $('ac-logo-box'));
        dirty = false;
        $('ac-dirty').hidden = true;
        if (character) {
          try { await QC.api('PUT', '/api/alive/' + cfg.code + '/still', { png: character.snapshot() }); } catch (e) { /* the sample picture stays */ }
          try { await QC.api('PUT', '/api/alive/' + cfg.code + '/preview', { jpeg: previewPicture() }); } catch (e) { /* the still picture is used */ }
          character.go('thanks');
        }
        say('Saved! ' + greetingText());
        QC.toast('Saved. Your Animated Profile is up to date.');
        setLink(res.link);
      } catch (err) {
        openFor(err.field);
        if (err.field && document.querySelector('[data-error="' + err.field + '"]')) {
          fieldErr(err.field, err.message);
          var box = document.querySelector('[data-error="' + err.field + '"]');
          (box.closest('.field') || box).scrollIntoView({ block: 'center' });
        } else { error.textContent = err.message; error.hidden = false; }
      }
    });
  });

  drawSwatches();
  if (look.gender) restart();
  else load3d().then(drawSwatches, function () {});
})();
