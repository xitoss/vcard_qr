/*
 * Softcard - Share page, NFC card tab: writes the profile's permanent link to an NFC card.
 * Web NFC (NDEFReader) is only in Chrome on Android; elsewhere the page shows the other ways.
 * The card is never locked (no makeReadOnly), so it can be written again.
 */
(function () {
  'use strict';
  var panel = document.getElementById('panel-nfc');
  if (!panel) return;
  var url = panel.getAttribute('data-url');
  var box = document.getElementById('nfc-write-box'), write = document.getElementById('nfc-write');
  var cancel = document.getElementById('nfc-cancel'), wait = document.getElementById('nfc-wait');
  var status = document.getElementById('nfc-status'), none = document.getElementById('nfc-no-write');
  if (!('NDEFReader' in window) || !window.isSecureContext) return;
  box.hidden = false;
  none.hidden = true;

  var stop = null;
  function show(kind, text) {
    status.className = 'alert ' + (kind === 'ok' ? 'alert-ok' : 'alert-error');
    status.textContent = text;
    status.hidden = !text;
  }
  function busy(on) {
    write.hidden = on;
    cancel.hidden = !on;
    wait.hidden = !on;
  }
  function message(err) {
    var name = err && err.name;
    if (name === 'AbortError') return '';
    if (name === 'NotAllowedError') return 'The phone didn\'t allow NFC. Allow it for this site in Chrome\'s settings, check that NFC is on in the phone\'s settings, and try again.';
    if (name === 'NotSupportedError') return 'This phone can\'t write NFC cards. Check that NFC is on in the phone\'s settings, or use another way below.';
    if (name === 'NetworkError') return 'The card moved away too soon, or it can\'t be written (it may be locked). Hold it still and try again.';
    return 'The card couldn\'t be written. Hold it still against the back of the phone and try again, or try another card.';
  }

  write.addEventListener('click', function () {
    show('', '');
    var ctrl = new AbortController();
    stop = ctrl;
    busy(true);
    var timer = setTimeout(function () { ctrl.abort(); show('error', 'No card was found in time. Press the button again and hold the card to the back of the phone.'); }, 60000);
    new window.NDEFReader().write({ records: [{ recordType: 'url', data: url }] }, { signal: ctrl.signal, overwrite: true })
      .then(function () { show('ok', 'Done. Tap the card on a phone to try it: it opens this profile.'); },
            function (err) { var m = message(err); if (m) show('error', m); })
      .then(function () { clearTimeout(timer); stop = null; busy(false); });
  });
  cancel.addEventListener('click', function () { if (stop) stop.abort(); });
})();
