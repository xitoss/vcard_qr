/*
 * Softcard admin panel - the article editor (/articles/<id>).
 *
 * The text is Markdown in a plain textarea; the buttons write it. The preview
 * is made by the server, with the same template as the public page. Unsaved
 * text is kept in this browser, because a login ends after 12 hours.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var form = $('article-form'), fields = form.elements, body = $('a-body');
  var base = '/articles/' + form.getAttribute('data-id'), KEY = 'softcard-article-' + form.getAttribute('data-id');
  var NAMES = ['title', 'slug', 'description', 'body', 'cover'];

  // ------------------------------------------------------------ requests
  function post(url, extra) {
    var data = new FormData();
    data.append('csrf', fields.csrf.value);
    Object.keys(extra || {}).forEach(function (k) { data.append(k, extra[k]); });
    return fetch(url, { method: 'POST', body: data }).then(function (r) {
      if (r.redirected || r.status === 403) throw new Error('Your login has ended. Copy your text, then load this page again.');
      if (r.status === 413) throw new Error('This is too large.');
      return r;
    });
  }
  function postJson(url, extra) {
    return post(url, extra).then(function (r) {
      return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'That did not work.'); return d; });
    });
  }

  // ------------------------------------------------------------- preview
  var timer = null, asked = 0;
  function values() { var v = {}; NAMES.forEach(function (n) { v[n] = fields[n].value; }); return v; }
  function preview() {
    var mine = ++asked;
    post('/articles/preview', values()).then(function (r) {
      if (!r.ok) throw new Error('The preview is not available.');
      return r.text();
    }).then(function (html) {
      if (mine !== asked) return;
      $('article-preview').innerHTML = html;             // made by our own template; raw HTML in the text is escaped
      $('preview-status').textContent = '';
    }).catch(function (e) { if (mine === asked) $('preview-status').textContent = e.message; });
  }
  $('article-preview').addEventListener('click', function (e) {
    var a = e.target.closest('a');
    if (!a) return;
    e.preventDefault();
    var href = a.getAttribute('href');
    window.open(href.charAt(0) === '/' ? form.getAttribute('data-site') + href : a.href, '_blank', 'noopener');
  });

  // ------------------------------------------------------ unsaved changes
  var dirty = form.hasAttribute('data-unsaved');
  function keep() { try { localStorage.setItem(KEY, JSON.stringify(values())); } catch (e) { /* storage is full or blocked */ } }
  function forget() { try { localStorage.removeItem(KEY); } catch (e) { /* as above */ } }
  function counts() {
    document.querySelectorAll('[data-count]').forEach(function (el) {
      var input = $(el.getAttribute('data-count')), n = input.value.length;
      el.textContent = 'Now ' + n + '.';
      el.classList.toggle('too-long', n > +input.getAttribute('data-good'));
    });
  }
  function changed() {
    dirty = true;
    clearTimeout(timer);
    timer = setTimeout(function () { keep(); preview(); }, 400);
    counts();
  }
  form.addEventListener('input', function (e) { if (NAMES.indexOf(e.target.name) >= 0) changed(); });
  form.addEventListener('submit', function () { clearTimeout(timer); keep(); dirty = false; });
  window.addEventListener('beforeunload', function (e) { if (dirty) e.preventDefault(); });

  function offerBackup() {
    var kept = null;
    try { kept = JSON.parse(localStorage.getItem(KEY)); } catch (e) { /* as above */ }
    if (!kept || dirty) return;
    // The server trims the text, so compare without the spaces around it.
    var same = NAMES.every(function (n) { return String(kept[n] || '').trim() === fields[n].value.trim(); });
    if (same) return forget();
    $('article-backup').hidden = false;
    $('backup-use').addEventListener('click', function () {
      NAMES.forEach(function (n) { if (typeof kept[n] === 'string') fields[n].value = kept[n]; });
      $('article-backup').hidden = true;
      marks();
      changed();
    });
    $('backup-drop').addEventListener('click', function () { forget(); $('article-backup').hidden = true; });
  }

  // -------------------------------------------------------------- buttons
  function write(text, from, to) {          // replaces the selection; execCommand keeps Ctrl+Z working
    body.focus();
    if (from !== undefined) body.setSelectionRange(from, to);
    if (!document.execCommand('insertText', false, text)) {
      body.setRangeText(text, body.selectionStart, body.selectionEnd, 'end');
      changed();
    }
  }
  function wrap(mark, sample) {
    var v = body.value, from = body.selectionStart, to = body.selectionEnd;
    while (from < to && /\s/.test(v.charAt(from))) from++;          // "** word**" would not be bold
    while (to > from && /\s/.test(v.charAt(to - 1))) to--;
    var text = v.slice(from, to) || sample;
    write(mark + text + mark, from, to);
    body.setSelectionRange(from + mark.length, from + mark.length + text.length);
  }
  function lines(prefix, sample) {          // puts something in front of each selected line
    var v = body.value, from = v.lastIndexOf('\n', body.selectionStart - 1) + 1, to = v.indexOf('\n', body.selectionEnd);
    if (body.selectionStart === 0) from = 0;
    if (to < 0) to = v.length;
    var all = v.slice(from, to).split('\n').filter(function (l) { return l.trim(); });
    if (!all.length) all = [''];
    var text = all.map(function (l, i) { return prefix(i) + (l.replace(/^(#{1,4} |[-*] |\d+\. |> )/, '') || sample); }).join('\n');
    var before = v.slice(0, from), gap = !before || /\n\n$/.test(before) ? '' : '\n';
    write(gap + text, from, to);
  }
  function block(text) {                    // a block of its own, with empty lines around it
    var before = body.value.slice(0, body.selectionStart), after = body.value.slice(body.selectionEnd);
    write((!before || /\n\n$/.test(before) ? '' : /\n$/.test(before) ? '\n' : '\n\n') + text +
      (!after || /^\n\n/.test(after) ? '' : /^\n/.test(after) ? '\n' : '\n\n'));
  }
  var insertNext = false;
  var TOOLS = {
    h2: function () { lines(function () { return '## '; }, 'Heading'); },
    h3: function () { lines(function () { return '### '; }, 'Smaller heading'); },
    ul: function () { lines(function () { return '- '; }, 'First point'); },
    ol: function () { lines(function (i) { return (i + 1) + '. '; }, 'First step'); },
    quote: function () { lines(function () { return '> '; }, 'Quote'); },
    bold: function () { wrap('**', 'important'); },
    italic: function () { wrap('*', 'word'); },
    link: function () {
      var text = body.value.slice(body.selectionStart, body.selectionEnd).trim() || 'text of the link';
      var url = window.prompt('Where should the link lead? For example https://example.com, or /qr/wifi for a page on this site.', 'https://');
      if (!url || url === 'https://') return;
      url = url.trim();
      if (!/^(https?:\/\/|\/|mailto:|tel:)/i.test(url)) url = 'https://' + url;
      write('[' + text + '](' + url.replace(/\s/g, '%20').replace(/\(/g, '%28').replace(/\)/g, '%29') + ')');
    },
    table: function () { block('| Size | Good for |\n| --- | --- |\n| 2 cm | Visiting card |\n| 4 cm | Menu |'); },
    picture: function () { insertNext = true; $('picture-file').click(); },
    upload: function () { insertNext = false; $('picture-file').click(); }
  };
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-tool]');
    if (b) TOOLS[b.getAttribute('data-tool')]();
  });
  body.addEventListener('keydown', function (e) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
    var tool = { b: 'bold', i: 'italic', k: 'link' }[e.key.toLowerCase()];
    if (tool) { e.preventDefault(); TOOLS[tool](); }
  });

  // ------------------------------------------------------------- pictures
  var list = $('article-pictures'), status = $('picture-status');
  function say(text, bad) { status.textContent = text; status.classList.toggle('too-long', !!bad); }
  function marks() {
    list.querySelectorAll('[data-picture]').forEach(function (li) {
      li.querySelector('[data-do="cover"]').setAttribute('aria-pressed', li.getAttribute('data-picture') === fields.cover.value ? 'true' : 'false');
    });
  }
  function insert(name) {
    var alt = window.prompt('Describe the picture for people who can\'t see it:', '');
    if (alt === null) return;
    var caption = window.prompt('Text below the picture (you can leave this empty):', '') || '';
    block('![' + alt.replace(/[\[\]\\]/g, '') + '](/articles/media/' + name + '.webp' +
      (caption ? ' "' + caption.replace(/["\\]/g, '\'') + '"' : '') + ')');
  }
  $('picture-file').addEventListener('change', function () {
    var file = this.files[0], input = this;
    if (!file) return;
    if (file.size > +form.getAttribute('data-picture-max')) { input.value = ''; say('The file is too large. Choose one under 12 MB.', true); return; }
    say('Uploading…');
    postJson(base + '/pictures', { picture: file }).then(function (d) {
      var li = $('picture-tpl').content.firstElementChild.cloneNode(true);
      li.setAttribute('data-picture', d.name);
      li.querySelector('img').src = '/articles/media/' + d.name + '.jpg';
      list.appendChild(li);
      say('Uploaded.');
      if (insertNext) insert(d.name);
    }).catch(function (e) { say(e.message, true); }).then(function () { input.value = ''; });
  });
  list.addEventListener('click', function (e) {
    var b = e.target.closest('[data-do]');
    if (!b) return;
    var li = b.closest('[data-picture]'), name = li.getAttribute('data-picture'), what = b.getAttribute('data-do');
    if (what === 'insert') insert(name);
    if (what === 'cover') { fields.cover.value = fields.cover.value === name ? '' : name; marks(); changed(); }
    if (what === 'delete') {
      if (fields.cover.value === name || body.value.indexOf(name) >= 0) { say('Take the picture out of the article first.', true); return; }
      if (!window.confirm('Delete this picture?')) return;
      postJson(base + '/pictures/' + name + '/delete').then(function () { li.remove(); say(''); }).catch(function (x) { say(x.message, true); });
    }
  });

  offerBackup();
  marks();
  counts();
})();
