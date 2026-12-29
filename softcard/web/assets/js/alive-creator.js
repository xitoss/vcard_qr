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
        QC.toast('Copied the details again.');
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
  var labels = {};
  cfg.sections.forEach(function (s) { labels[s.key] = s.label; });
  var order = (choices.sections || []).slice();
  cfg.sections.forEach(function (s) { if (order.indexOf(s.key) < 0) order.push(s.key); });
  var shown = {};
  (choices.sections || []).forEach(function (k) { shown[k] = true; });
  function drawSections() {
    var list = $('ac-sections');
    list.textContent = '';
    order.forEach(function (key, i) {
      var li = document.createElement('li');
      li.innerHTML = '<label class="check"><input type="checkbox"> <span></span></label><span class="ac-move">' +
        '<button type="button" class="btn btn-sm btn-ghost btn-icon" data-up>↑</button><button type="button" class="btn btn-sm btn-ghost btn-icon" data-down>↓</button></span>';
      li.querySelector('span').textContent = labels[key];
      var box = li.querySelector('input');
      box.checked = !!shown[key];
      box.addEventListener('change', function () { shown[key] = box.checked; });
      var up = li.querySelector('[data-up]'), down = li.querySelector('[data-down]');
      up.setAttribute('aria-label', 'Move ' + labels[key] + ' up');
      down.setAttribute('aria-label', 'Move ' + labels[key] + ' down');
      up.disabled = i === 0;
      down.disabled = i === order.length - 1;
      up.addEventListener('click', function () { order.splice(i - 1, 0, order.splice(i, 1)[0]); drawSections(); list.children[i - 1].querySelector('[data-up]').focus(); });
      down.addEventListener('click', function () { order.splice(i + 1, 0, order.splice(i, 1)[0]); drawSections(); list.children[i + 1].querySelector('[data-down]').focus(); });
      list.appendChild(li);
    });
  }
  drawSections();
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
      var details = {};
      Array.prototype.forEach.call(document.querySelectorAll('[data-detail]'), function (el) { details[el.getAttribute('data-detail')] = el.value; });
      choices.job_title = $('ac-job-title').value;
      choices.greeting = $('ac-greeting').value;
      choices.listed = $('ac-listed').checked;
      choices.sections = order.filter(function (k) { return shown[k]; });
      try {
        var res = await QC.api('PUT', '/api/alive/' + cfg.code, { details: details, look: full(), choices: choices, job_query: jobQuery });
        if (character) {
          try { await QC.api('PUT', '/api/alive/' + cfg.code + '/still', { png: character.snapshot() }); } catch (e) { /* the sample picture stays */ }
          try { await QC.api('PUT', '/api/alive/' + cfg.code + '/preview', { jpeg: previewPicture() }); } catch (e) { /* the still picture is used */ }
          character.go('thanks');
        }
        say('Saved! ' + greetingText());
        QC.toast('Saved. Your Animated Profile is up to date.');
        setLink(res.link);
      } catch (err) {
        if (err.field && document.querySelector('[data-error="' + err.field + '"]')) fieldErr(err.field, err.message);
        else { error.textContent = err.message; error.hidden = false; }
      }
    });
  });

  drawSwatches();
  if (look.gender) restart();
  else load3d().then(drawSwatches, function () {});
})();
