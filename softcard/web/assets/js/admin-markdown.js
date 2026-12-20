/*
 * Softcard admin panel - the buttons that write Markdown into a textarea, for
 * articles and emails: [data-tool] buttons, and Ctrl+B, Ctrl+I, Ctrl+K.
 *
 * markdownTools(body, changed, more): `changed` is called after a change,
 * `more(block)` returns further tools.
 */
window.markdownTools = function (body, changed, more) {
  'use strict';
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
    }
  };
  if (more) Object.assign(TOOLS, more(block));
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-tool]');
    if (b) TOOLS[b.getAttribute('data-tool')]();
  });
  body.addEventListener('keydown', function (e) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
    var tool = { b: 'bold', i: 'italic', k: 'link' }[e.key.toLowerCase()];
    if (tool) { e.preventDefault(); TOOLS[tool](); }
  });
  return { block: block };
};
