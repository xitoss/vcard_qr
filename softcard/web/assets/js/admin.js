/* Softcard admin panel: confirmations, the mobile menu and the two-step sign-in QR code. No inline scripts (CSP). */
(function () {
  'use strict';

  // Phones show each table row as a card: every cell gets the name of its column (see admin.css).
  document.querySelectorAll('table.table').forEach(function (table) {
    var names = [].map.call(table.querySelectorAll('thead th'), function (th) { return th.textContent.trim(); });
    if (!names.length) return;
    table.querySelectorAll('tbody tr').forEach(function (row) {
      var col = 0;
      [].forEach.call(row.children, function (cell) {
        if (!cell.hasAttribute('data-label') && names[col]) cell.setAttribute('data-label', names[col]);
        col += cell.colSpan || 1;
      });
    });
  });

  document.addEventListener('submit', function (event) {
    var button = event.submitter;
    var message = (button && button.getAttribute('data-confirm')) ||
      event.target.getAttribute('data-confirm');
    if (message && !window.confirm(message)) event.preventDefault();
  });

  // The menu groups (People, Content, Settings). Wide screens: one small menu at a time,
  // closed by a click elsewhere or Escape. Phones: all groups shown open, as headings.
  var groups = [].slice.call(document.querySelectorAll('[data-nav-group]'));
  var phone = window.matchMedia('(max-width: 820px)');
  function closeGroups(except) {
    groups.forEach(function (g) { if (g !== except) g.open = false; });
  }
  function fitGroups() {
    groups.forEach(function (g) { g.open = phone.matches; });
  }
  groups.forEach(function (g) {
    g.addEventListener('toggle', function () { if (g.open && !phone.matches) closeGroups(g); });
  });
  document.addEventListener('click', function (event) {
    if (!phone.matches && !event.target.closest('[data-nav-group]')) closeGroups();
  });
  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Escape' || phone.matches) return;
    var open = groups.filter(function (g) { return g.open; })[0];
    if (open) { open.open = false; open.querySelector('summary').focus(); }
  });
  if (phone.addEventListener) phone.addEventListener('change', fitGroups);
  fitGroups();

  var toggle = document.querySelector('[data-nav-toggle]');
  if (toggle) {
    var nav = document.getElementById(toggle.getAttribute('aria-controls'));
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // File inputs with a size limit (the sponsor logo): say so before uploading.
  document.querySelectorAll('input[type="file"][data-max-bytes]').forEach(function (input) {
    input.addEventListener('change', function () {
      var file = input.files && input.files[0];
      var max = parseInt(input.getAttribute('data-max-bytes'), 10);
      input.setCustomValidity(file && file.size > max ? input.getAttribute('data-too-large') : '');
      if (file && file.size > max) input.reportValidity();
    });
  });

  // Recovery codes: copy them, or download them as a text file.
  var codeList = document.getElementById('tf-code-list');
  if (codeList) {
    var codesText = function () {
      var codes = [].map.call(codeList.querySelectorAll('li'), function (li) { return li.textContent.trim(); });
      return 'Softcard Admin recovery codes\n' + codes.join('\n') + '\n\nEach code works once.\n';
    };
    document.querySelectorAll('[data-codes]').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (btn.getAttribute('data-codes') === 'copy') {
          try { await navigator.clipboard.writeText(codesText()); btn.textContent = 'Copied'; }
          catch (e) {                       // no clipboard access: select the codes for Ctrl+C
            var range = document.createRange();
            range.selectNodeContents(codeList);
            getSelection().removeAllRanges();
            getSelection().addRange(range);
          }
          return;
        }
        var a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([codesText()], { type: 'text/plain' }));
        a.download = 'softcard-admin-recovery-codes.txt';
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      });
    });
  }

  // Two-step sign-in setup: the QR code for the authenticator app. qr.js is loaded on that
  // page only, after this file, so this waits until every script has run.
  document.addEventListener('DOMContentLoaded', function () {
    var qr = window.Softcard && window.Softcard.qr;
    document.querySelectorAll('[data-otpauth]').forEach(function (el) {
      if (!qr) return;
      try { el.innerHTML = qr.toSvg(qr.create(el.getAttribute('data-otpauth'), 'M'), { inline: true }); }
      catch (e) { el.textContent = ''; }
    });
  });
})();
