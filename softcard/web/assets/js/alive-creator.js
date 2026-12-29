/*
 * Softcard - the alive profile creator (/dashboard/animated-profile/<code>), with a live 3D preview.
 *
 * Rules (plan W.3):
 *   - Male or female: nothing is chosen at first, and it's never guessed.
 *   - "Surprise me" changes only the face, hair and colours, never gender, job, skin tone, hijab or wheelchair.
 *   - Changing the job keeps the face, hair, skin tone, hijab and wheelchair.
 *   - Changing gender keeps the job, skin tone, wheelchair and outfit colour.
 * Save sends the details and choices, then a still picture of the character (shown before the 3D loads).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var cfg = JSON.parse(document.getElementById('ac-config').textContent);
  var $ = function (id) { return document.getElementById(id); };
  var reduced = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var HIJAB_COLOURS = ['#e4d6f7', '#1f2937', '#f5f0e6', '#0f766e', '#be123c', '#1d4ed8', '#b45309', '#6b7280'];

  var look = Object.assign({ skin: 2, hair: '', outfit: '', hijab: '', wheelchair: false }, cfg.look || {});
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
    $('ac-wheelchair').checked = !!look.wheelchair;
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
  search.addEventListener('input', function () {
    clearTimeout(searchTimer);
    var q = search.value.trim();
    if (q.length < 2) { results.hidden = true; return; }
    searchTimer = setTimeout(function () {
      QC.api('GET', '/api/alive/jobs?q=' + encodeURIComponent(q)).then(function (res) {
        results.textContent = '';
        jobQuery = '';
        if (!res.jobs.length) {
          var li = document.createElement('li');
          li.className = 'ac-none';
          li.textContent = 'No match. General will introduce you, and we\'ll add this job soon.';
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
      }).catch(function () { results.hidden = true; });
    }, 220);
  });

  // ---- 3. face and hair ----
  $('ac-hijab').addEventListener('change', function () { look.hijab = this.checked ? (look.hijab || HIJAB_COLOURS[0]) : ''; refresh(); });
  $('ac-wheelchair').addEventListener('change', function () { look.wheelchair = this.checked; refresh(); });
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

  // ---- 5. details ----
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
        about = res.details.about || '';
        photo = { src: res.photo, upload: null, remove: false, busy: false };
        cfg.initials = initialsOf(res.details.name);
        drawSections();
        QC.toast('Copied the details, photo and sections again.');
      } catch (err) { QC.toast(err.message, 'error'); }
    });
  });

  // ---- 6. theme, sections, greeting ----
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
  // Each section row: show it or not, its order, what it holds, and an editor under it.
  // The lists, skills, about and photo are saved with the rest; contact and work come from step 5.
  var labels = {};
  cfg.sections.forEach(function (s) { labels[s.key] = s.label; });
  var order = (choices.sections || []).slice();
  cfg.sections.forEach(function (s) { if (order.indexOf(s.key) < 0) order.push(s.key); });
  var shown = {};
  (choices.sections || []).forEach(function (k) { shown[k] = true; });
  var content = JSON.parse(JSON.stringify(cfg.content));
  var about = cfg.details.about || '';
  var photo = { src: cfg.photo, upload: null, remove: false, busy: false };
  var opened = {};
  var NAMES = { experience: ['position', 'positions'], education: ['school', 'schools'], projects: ['project', 'projects'],
    certifications: ['certification', 'certifications'], languages: ['language', 'languages'], links: ['link', 'links'], skills: ['skill', 'skills'] };
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var EMPTY = 'Empty, so visitors don\'t see it';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function filled(item) {
    return Object.keys(item).some(function (k) { return typeof item[k] === 'string' && item[k].trim(); });
  }
  function photoSrc() { return photo.upload ? photo.upload.dataUrl : (photo.remove ? '' : photo.src); }
  function summary(key) {
    var v = function (id) { return ($(id) && $(id).value.trim()) || ''; };
    if (key === 'photo') return photoSrc() ? 'Your photo' : 'No photo, so your initials show';
    if (key === 'about') return about.trim() ? about.trim().slice(0, 60) + (about.trim().length > 60 ? '…' : '') : EMPTY;
    if (key === 'contact') {
      var c = [['d-phone', 'phone'], ['d-email', 'email'], ['d-website', 'website']].filter(function (p) { return v(p[0]); })
        .map(function (p) { return p[1]; });
      return c.length ? 'Your ' + c.join(', ') + ', from step 5' : EMPTY;
    }
    if (key === 'work') return v('ac-job-title') || v('d-org') ? [v('ac-job-title'), v('d-org')].filter(Boolean).join(' · ') + ', from step 5' : EMPTY;
    var n = (content[key] || []).filter(function (x) { return key === 'skills' ? String(x).trim() : filled(x); }).length;
    return n ? n + ' ' + NAMES[key][n === 1 ? 0 : 1] : EMPTY;
  }
  function refreshSummary(key) {
    var s = document.querySelector('[data-summary="' + key + '"]');
    if (s) s.textContent = summary(key);
  }
  function refreshAll() { order.forEach(refreshSummary); }
  ['d-phone', 'd-email', 'd-website', 'd-org', 'ac-job-title'].forEach(function (id) {
    if ($(id)) $(id).addEventListener('input', function () { refreshSummary('contact'); refreshSummary('work'); });
  });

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
    remove.addEventListener('click', function () { list.splice(i, 1); listEditor(section, box); refreshSummary(section); });
    head.appendChild(remove);
    card.appendChild(head);
    var grid = el('div', 'ac-item-grid');
    spec.fields.forEach(function (f) {
      var key = f[0], kind = f[1], label = f[2] + (f[4] ? '' : ' (optional)'), id = 'ac-' + section + '-' + i + '-' + key;
      var field = el('div', 'field' + (kind === 'multiline' ? ' ac-wide' : ''));
      if (kind === 'bool') {
        var check = el('label', 'check'), box2 = el('input');
        box2.type = 'checkbox';
        box2.checked = !!item[key];
        box2.addEventListener('change', function () { item[key] = box2.checked; listEditor(section, box); });
        check.appendChild(box2);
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
          control.addEventListener('input', function () { item[key] = control.value; refreshSummary(section); });
        }
        field.appendChild(control);
      }
      var err = el('p', 'field-error');
      err.setAttribute('data-error', section + '.' + i + '.' + key);
      err.hidden = true;
      field.appendChild(err);
      grid.appendChild(field);
    });
    card.appendChild(grid);
    return card;
  }
  function listEditor(section, box) {
    var spec = cfg.lists[section], list = content[section];
    box.textContent = '';
    list.forEach(function (item, i) { box.appendChild(itemEditor(section, spec, item, i, box)); });
    var add = el('button', 'btn btn-sm', '+ Add ' + NAMES[section][0]);
    add.type = 'button';
    add.disabled = list.length >= spec.max;
    add.addEventListener('click', function () {
      var item = {};
      spec.fields.forEach(function (f) { item[f[0]] = f[1] === 'bool' ? false : ''; });
      list.push(item);
      listEditor(section, box);
      var first = box.querySelectorAll('.ac-item')[list.length - 1].querySelector('input, select, textarea');
      if (first) first.focus();
    });
    var foot = el('div', 'ac-item-foot');
    foot.appendChild(add);
    foot.appendChild(el('span', 'help', list.length + ' of ' + spec.max));
    box.appendChild(foot);
    var err = el('p', 'field-error');
    err.setAttribute('data-error', section);
    err.hidden = true;
    box.appendChild(err);
  }
  function skillsEditor(box) {
    box.textContent = '';
    var tags = el('div', 'tags'), add = el('input');
    content.skills.forEach(function (skill, i) {
      var tag = el('span', 'tag'), x = el('button', '', '×');
      tag.appendChild(el('span', '', skill));
      x.type = 'button';
      x.setAttribute('aria-label', 'Remove ' + skill);
      x.addEventListener('click', function () { content.skills.splice(i, 1); skillsEditor(box); refreshSummary('skills'); box.querySelector('input').focus(); });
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
      var changed = false;
      add.value.split(',').forEach(function (raw) {
        var s = raw.replace(/\s+/g, ' ').trim();
        if (s && content.skills.length < cfg.skills_max && !content.skills.some(function (k) { return k.toLowerCase() === s.toLowerCase(); })) {
          content.skills.push(s); changed = true;
        }
      });
      add.value = '';
      if (changed) { skillsEditor(box); refreshSummary('skills'); box.querySelector('input').focus(); }
    };
    add.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); take(); }
      else if (e.key === 'Backspace' && !add.value && content.skills.length) { content.skills.pop(); skillsEditor(box); refreshSummary('skills'); box.querySelector('input').focus(); }
    });
    add.addEventListener('blur', function () { if (add.value.trim()) take(); });
    tags.appendChild(add);
    tags.addEventListener('click', function (e) { if (e.target === tags) add.focus(); });
    box.appendChild(tags);
    box.appendChild(el('p', 'help', 'Press Enter after each skill. ' + content.skills.length + ' of ' + cfg.skills_max + '.'));
    var err = el('p', 'field-error');
    err.setAttribute('data-error', 'skills');
    err.hidden = true;
    box.appendChild(err);
  }
  function photoEditor(box) {
    box.textContent = '';
    var row = el('div', 'ac-photo'), pic = el('div', 'ac-photo-pic'), src = photoSrc();
    if (src) { var img = el('img'); img.src = src; img.alt = 'Your photo'; pic.appendChild(img); }
    else pic.textContent = cfg.initials && cfg.initials !== '?' ? cfg.initials : '?';
    row.appendChild(pic);
    var buttons = el('div', 'ac-photo-buttons'), file = el('input'), choose = el('label', 'btn btn-sm', src ? 'Change photo' : 'Upload photo');
    file.type = 'file';
    file.accept = 'image/jpeg,image/png,image/webp';
    file.id = 'ac-photo-file';
    file.className = 'visually-hidden';
    choose.htmlFor = file.id;
    file.addEventListener('change', async function () {
      var f = file.files && file.files[0];
      if (!f || photo.busy) return;
      photo.busy = true;
      choose.textContent = 'Preparing…';
      try {
        photo.upload = await QC.image.processPhoto(f);
        photo.remove = false;
      } catch (err) { QC.toast(err.message || 'This photo can\'t be used.', 'error'); }
      photo.busy = false;
      photoEditor(box);
      refreshSummary('photo');
    });
    buttons.appendChild(file);
    buttons.appendChild(choose);
    if (src) {
      var remove = el('button', 'btn btn-sm btn-ghost', 'Remove');
      remove.type = 'button';
      remove.addEventListener('click', function () { photo.upload = null; photo.remove = true; photoEditor(box); refreshSummary('photo'); });
      buttons.appendChild(remove);
    }
    row.appendChild(buttons);
    box.appendChild(row);
    box.appendChild(el('p', 'help', 'A square photo of your face works best. It shows on your page and your visiting card. Saved when you click Save.'));
    var err = el('p', 'field-error');
    err.setAttribute('data-error', 'photo');
    err.hidden = true;
    box.appendChild(err);
  }
  function aboutEditor(box) {
    box.textContent = '';
    var lab = el('label', '', 'About you, in more detail');
    lab.htmlFor = 'ac-about';
    var t = el('textarea', 'textarea');
    t.id = 'ac-about';
    t.rows = 6;
    t.maxLength = 3000;
    t.value = about;
    t.addEventListener('input', function () { about = t.value; refreshSummary('about'); });
    var field = el('div', 'field');
    field.appendChild(lab);
    field.appendChild(t);
    field.appendChild(el('p', 'help', 'Shown when a visitor opens About me. The short bio in step 5 is what your character reads out.'));
    var err = el('p', 'field-error');
    err.setAttribute('data-error', 'about');
    err.hidden = true;
    field.appendChild(err);
    box.appendChild(field);
  }
  function stepFive(box, what) {
    box.textContent = '';
    var p = el('p', 'help', what + ' come from step 5, Your details. ');
    var go = el('button', 'btn btn-sm btn-ghost', 'Go to your details');
    go.type = 'button';
    go.addEventListener('click', function () {
      $('ac-h-details').scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
      var first = $(what === 'Your job title and company' ? 'ac-job-title' : 'd-phone');
      if (first) first.focus({ preventScroll: true });
    });
    p.appendChild(go);
    box.appendChild(p);
  }
  function editor(key, box) {
    if (key === 'photo') photoEditor(box);
    else if (key === 'about') aboutEditor(box);
    else if (key === 'contact') stepFive(box, 'Your phone, email and website');
    else if (key === 'work') stepFive(box, 'Your job title and company');
    else if (key === 'skills') skillsEditor(box);
    else listEditor(key, box);
  }

  function drawSections() {
    var list = $('ac-sections');
    list.textContent = '';
    order.forEach(function (key, i) {
      var li = el('li', 'ac-sec' + (opened[key] ? ' is-open' : ''));
      var row = el('div', 'ac-sec-row');
      var check = el('label', 'check ac-sec-name'), box = el('input'), text = el('span');
      box.type = 'checkbox';
      box.checked = !!shown[key];
      box.setAttribute('aria-label', 'Show ' + labels[key]);
      box.addEventListener('change', function () { shown[key] = box.checked; });
      text.appendChild(el('b', '', labels[key]));
      var sum = el('small', 'ac-sum', summary(key));
      sum.setAttribute('data-summary', key);
      text.appendChild(sum);
      check.appendChild(box);
      check.appendChild(text);
      row.appendChild(check);
      var tools = el('span', 'ac-move');
      var edit = el('button', 'btn btn-sm', opened[key] ? 'Done' : 'Edit');
      edit.type = 'button';
      edit.setAttribute('aria-expanded', String(!!opened[key]));
      edit.setAttribute('aria-controls', 'ac-ed-' + key);
      edit.setAttribute('aria-label', (opened[key] ? 'Close ' : 'Edit ') + labels[key]);
      edit.addEventListener('click', function () {
        opened[key] = !opened[key];
        drawSections();
        var again = document.querySelector('[aria-controls="ac-ed-' + key + '"]');
        if (again) again.focus();
      });
      var up = el('button', 'btn btn-sm btn-ghost btn-icon', '↑'), down = el('button', 'btn btn-sm btn-ghost btn-icon', '↓');
      up.type = down.type = 'button';
      up.setAttribute('aria-label', 'Move ' + labels[key] + ' up');
      down.setAttribute('aria-label', 'Move ' + labels[key] + ' down');
      up.disabled = i === 0;
      down.disabled = i === order.length - 1;
      up.addEventListener('click', function () { order.splice(i - 1, 0, order.splice(i, 1)[0]); drawSections(); list.children[i - 1].querySelector('[aria-label^="Move"]').focus(); });
      down.addEventListener('click', function () { order.splice(i + 1, 0, order.splice(i, 1)[0]); drawSections(); list.children[i + 1].querySelector('[aria-label$="down"]').focus(); });
      tools.appendChild(edit);
      tools.appendChild(up);
      tools.appendChild(down);
      row.appendChild(tools);
      li.appendChild(row);
      var panel = el('div', 'ac-sec-edit');
      panel.id = 'ac-ed-' + key;
      panel.hidden = !opened[key];
      if (opened[key]) editor(key, panel);
      li.appendChild(panel);
      list.appendChild(li);
    });
  }
  drawSections();
  // a save error in a section: open it, then show the message there
  function openFor(field) {
    var key = String(field || '').split('.')[0];
    if (order.indexOf(key) < 0 || key === 'contact' || key === 'work') return;
    if (!opened[key]) { opened[key] = true; drawSections(); }
    var box = document.querySelector('[data-error="' + field + '"]');
    if (box) box.closest('.field, .ac-sec-edit').scrollIntoView({ block: 'center' });
  }
  $('ac-greeting').value = choices.greeting || '';
  $('ac-listed').checked = !!choices.listed;

  // ---- 7. link and own address ----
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
      error.hidden = true;
      if (!look.gender) {
        fieldErr('gender', 'Choose male or female.');
        $('ac-h-gender').scrollIntoView({ block: 'center' });
        return;
      }
      if (photo.busy) { QC.toast('Please wait until the photo is ready.', 'error'); return; }
      var details = {};
      Array.prototype.forEach.call(document.querySelectorAll('[data-detail]'), function (el) { details[el.getAttribute('data-detail')] = el.value; });
      details.about = about;
      choices.job_title = $('ac-job-title').value;
      choices.greeting = $('ac-greeting').value;
      choices.listed = $('ac-listed').checked;
      choices.sections = order.filter(function (k) { return shown[k]; });
      try {
        var body = { details: details, content: content, look: full(), choices: choices, job_query: jobQuery };
        if (photo.upload) body.photo = photo.upload.base64;
        else if (photo.remove) body.remove_photo = true;
        var res = await QC.api('PUT', '/api/alive/' + cfg.code, body);
        photo = { src: res.photo, upload: null, remove: false, busy: false };
        cfg.initials = initialsOf(details.name);
        drawSections();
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
        if (err.field && document.querySelector('[data-error="' + err.field + '"]')) fieldErr(err.field, err.message);
        else { error.textContent = err.message; error.hidden = false; }
      }
    });
  });

  drawSwatches();
  if (look.gender) restart();
  else load3d().then(drawSwatches, function () {});
})();
