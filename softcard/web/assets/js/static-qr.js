/*
 * Softcard - static QR code generator (/qr, and one page per type: /qr/wifi ...).
 *
 * Everything happens in the browser: the content is encoded directly in the
 * QR code and nothing is sent to the server. Each type turns its form into
 * the text format phones understand (URL, mailto:, tel:, SMSTO:, vCard,
 * MECARD:, geo:, WIFI:, VEVENT, bitcoin:). Premium accounts can also design
 * the code (colours, shapes, logo); the design is not saved, so choosing another
 * type keeps this page open and only loads the other type's text.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var S = QC.qrStyle;
  var $ = function (id) { return document.getElementById(id); };
  var cfg = JSON.parse($('sq-data').textContent);

  var PHONE_RE = /^\+?[0-9 ().\-]+$/;
  var EMAIL_RE = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;
  var URL_RE = /^https?:\/\/[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}(?::[0-9]{1,5})?(?:[/?#]\S*)?$/;
  var BTC_RE = /^(bc1[02-9ac-hj-np-z]{11,87}|[13][1-9A-HJ-NP-Za-km-z]{25,34}|tb1[02-9ac-hj-np-z]{11,87})$/;

  var TITLES = cfg.titles;

  function Invalid(field, message) { this.field = field; this.message = message; }

  function clean(v) { return String(v || '').replace(/\s+/g, ' ').trim(); }
  function phone(field, v, required) {
    v = clean(v);
    if (!v) { if (required) throw new Invalid(field, 'Enter a phone number.'); return ''; }
    var digits = (v.match(/[0-9]/g) || []).length;
    if (!PHONE_RE.test(v)) throw new Invalid(field, 'Use digits, spaces, a leading + and ( ) - . only.');
    if (digits < 3 || digits > 15) throw new Invalid(field, 'A phone number has up to 15 digits.');
    return v.replace(/[^0-9+]/g, '');
  }
  function email(field, v, required) {
    v = clean(v);
    if (!v) { if (required) throw new Invalid(field, 'Enter an email address.'); return ''; }
    if (!EMAIL_RE.test(v)) throw new Invalid(field, 'Enter a valid email, for example name@company.com.');
    return v;
  }
  function url(field, v, required) {
    v = clean(v);
    if (!v) { if (required) throw new Invalid(field, 'Enter a web address.'); return ''; }
    if (!/^https?:\/\//i.test(v)) v = 'https://' + v;
    if (!URL_RE.test(v)) throw new Invalid(field, 'Enter a valid web address, for example www.example.com.');
    return v;
  }
  function required(field, v, message) {
    if (!String(v || '').trim()) throw new Invalid(field, message);
    return String(v).trim();
  }
  // vCard escaping (RFC 2426) and MeCard / Wi-Fi escaping (\ ; , : and ")
  function vesc(v) { return v.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/;/g, '\\;').replace(/,/g, '\\,'); }
  function mesc(v) { return v.replace(/([\\;,:"])/g, '\\$1'); }
  function icsDate(v) { return v.replace(/[-:]/g, '').slice(0, 13) + '00'; }   // 2026-12-06T10:30 -> 20261206T103000

  var BUILD = {
    url: function (v) { return url('url', v.url, true); },
    text: function (v) { return required('text', v.text, 'Enter some text.'); },
    email: function (v) {
      var to = email('to', v.to, true), q = [];
      if (clean(v.subject)) q.push('subject=' + encodeURIComponent(clean(v.subject)));
      if (String(v.body || '').trim()) q.push('body=' + encodeURIComponent(v.body.trim()));
      return 'mailto:' + to + (q.length ? '?' + q.join('&') : '');
    },
    phone: function (v) { return 'tel:' + phone('number', v.number, true); },
    sms: function (v) { return 'SMSTO:' + phone('number', v.number, true) + ':' + String(v.message || '').trim(); },
    whatsapp: function (v) {
      var n = phone('number', v.number, true);
      if (/^00/.test(n)) n = n.slice(2);
      n = n.replace(/\+/g, '');
      if (n.charAt(0) === '0') throw new Invalid('number', 'Start with the country code, for example +880 17… instead of 017….');
      if (n.length < 8) throw new Invalid('number', 'Enter the whole number with its country code.');
      var text = String(v.message || '').trim();
      return 'https://wa.me/' + n + (text ? '?text=' + encodeURIComponent(text) : '');
    },
    vcard: function (v) {
      var name = required('name', clean(v.name), 'Enter a name.');
      var parts = name.split(' '), family = parts.length > 1 ? parts.pop() : '', given = parts.join(' ');
      var lines = ['BEGIN:VCARD', 'VERSION:3.0', 'N:' + vesc(family) + ';' + vesc(given) + ';;;', 'FN:' + vesc(name)];
      if (clean(v.org)) lines.push('ORG:' + vesc(clean(v.org)));
      if (clean(v.title)) lines.push('TITLE:' + vesc(clean(v.title)));
      var tel = phone('phone', v.phone, false); if (tel) lines.push('TEL;TYPE=CELL:' + tel);
      var mail = email('email', v.email, false); if (mail) lines.push('EMAIL;TYPE=INTERNET:' + mail);
      var site = url('website', v.website, false); if (site) lines.push('URL:' + site);
      if (clean(v.address)) lines.push('ADR;TYPE=WORK:;;' + vesc(clean(v.address)) + ';;;;');
      lines.push('END:VCARD');
      return lines.join('\r\n');
    },
    mecard: function (v) {
      var out = 'MECARD:N:' + mesc(required('name', clean(v.name), 'Enter a name.')) + ';';
      var tel = phone('phone', v.phone, false); if (tel) out += 'TEL:' + tel + ';';
      var mail = email('email', v.email, false); if (mail) out += 'EMAIL:' + mesc(mail) + ';';
      var site = url('website', v.website, false); if (site) out += 'URL:' + mesc(site) + ';';
      if (clean(v.address)) out += 'ADR:' + mesc(clean(v.address)) + ';';
      if (clean(v.note)) out += 'NOTE:' + mesc(clean(v.note)) + ';';
      return out + ';';
    },
    location: function (v) {
      var lat = clean(v.lat), lng = clean(v.lng);
      var both = /^(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)$/.exec(lat);
      if (both) { lat = both[1]; lng = both[2]; }
      if (!/^-?\d+(\.\d+)?$/.test(lat) || Math.abs(+lat) > 90) throw new Invalid('lat', 'Latitude is a number from -90 to 90.');
      if (!/^-?\d+(\.\d+)?$/.test(lng) || Math.abs(+lng) > 180) throw new Invalid('lng', 'Longitude is a number from -180 to 180.');
      return 'geo:' + lat + ',' + lng;
    },
    facebook: function (v) {
      var x = required('url', clean(v.url), 'Enter a Facebook page, profile or username.');
      if (!/facebook\.com|fb\.com|fb\.me/i.test(x)) {
        if (!/^[A-Za-z0-9.]{3,80}$/.test(x)) throw new Invalid('url', 'Enter a facebook.com link or a username.');
        x = 'https://www.facebook.com/' + x;
      }
      return url('url', x, true);
    },
    twitter: function (v) {
      if (document.querySelector('[name="tw-mode"]:checked').value === 'post') {
        return 'https://x.com/intent/tweet?text=' + encodeURIComponent(required('text', v.text, 'Write the post text.'));
      }
      var user = clean(v.user).replace(/^@/, '').replace(/^https?:\/\/(www\.)?(x|twitter)\.com\//i, '').replace(/\/.*$/, '');
      if (!/^[A-Za-z0-9_]{1,15}$/.test(user)) throw new Invalid('user', 'Enter a username: letters, numbers and _ only, up to 15.');
      return 'https://x.com/' + user;
    },
    youtube: function (v) {
      var x = url('url', v.url, true);
      if (!/^https?:\/\/((www|m|music)\.)?(youtube\.com|youtu\.be)\//i.test(x)) {
        throw new Invalid('url', 'Enter a youtube.com or youtu.be link.');
      }
      return x;
    },
    wifi: function (v) {
      var ssid = required('ssid', v.ssid, 'Enter the network name.');
      var sec = v.security, pass = String(v.password || '');
      if (sec !== 'nopass' && !pass) throw new Invalid('password', 'Enter the password, or choose "None" for an open network.');
      if (sec === 'WPA' && pass.length < 8) throw new Invalid('password', 'A WPA password has at least 8 characters.');
      return 'WIFI:T:' + sec + ';S:' + mesc(ssid) + ';' + (sec !== 'nopass' ? 'P:' + mesc(pass) + ';' : '') +
        (v.hidden ? 'H:true;' : '') + ';';
    },
    event: function (v) {
      var title = required('title', clean(v.title), 'Enter a title.');
      var start = required('start', v.start, 'Choose when the event starts.');
      if (v.end && v.end <= start) throw new Invalid('end', 'The end is before the start.');
      var lines = ['BEGIN:VEVENT', 'SUMMARY:' + vesc(title), 'DTSTART:' + icsDate(start)];
      if (v.end) lines.push('DTEND:' + icsDate(v.end));
      if (clean(v.location)) lines.push('LOCATION:' + vesc(clean(v.location)));
      if (String(v.description || '').trim()) lines.push('DESCRIPTION:' + vesc(v.description.trim()));
      lines.push('END:VEVENT');
      return lines.join('\r\n');
    },
    bitcoin: function (v) {
      var addr = clean(v.address);
      if (!BTC_RE.test(addr)) throw new Invalid('address', 'This doesn\'t look like a Bitcoin address.');
      var q = [];
      if (clean(v.amount)) {
        if (!/^\d+(\.\d{1,8})?$/.test(clean(v.amount)) || +v.amount <= 0) throw new Invalid('amount', 'Enter an amount like 0.001 (up to 8 decimals).');
        q.push('amount=' + clean(v.amount));
      }
      if (clean(v.label)) q.push('label=' + encodeURIComponent(clean(v.label)));
      if (clean(v.message)) q.push('message=' + encodeURIComponent(clean(v.message)));
      return 'bitcoin:' + addr + (q.length ? '?' + q.join('&') : '');
    }
  };

  // Files offered next to the QR code for some types.
  var FILES = {
    vcard: { label: 'Download contact file (.vcf)', name: function (v) { return QC.fileSlug(v.name) + '.vcf'; },
             mime: 'text/vcard', body: function (t) { return t + '\r\n'; } },
    event: { label: 'Download calendar file (.ics)', name: function (v) { return QC.fileSlug(v.title) + '.ics'; },
             mime: 'text/calendar', body: function (t) {
               return 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Softcard//Static QR//EN\r\n' +
                 t.replace('BEGIN:VEVENT\r\n', 'BEGIN:VEVENT\r\nUID:' + Date.now() + '@softcard.online\r\nDTSTAMP:' +
                   new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z\r\n') + '\r\nEND:VCALENDAR\r\n';
             } }
  };

  var type = 'url';
  var design = S.normalize({});
  var current = null;      // {text, name, values}
  var touched = {};        // fields the user has edited (errors show only for those)

  function panel() { return document.querySelector('[data-panel="' + type + '"]'); }

  function values() {
    var v = {};
    panel().querySelectorAll('[data-f]').forEach(function (el) {
      v[el.getAttribute('data-f')] = el.type === 'checkbox' ? el.checked : el.value;
    });
    return v;
  }

  function showError(field, message) {
    panel().querySelectorAll('[data-error]').forEach(function (el) {
      var key = el.getAttribute('data-error');
      var input = panel().querySelector('[data-f="' + key + '"]');
      var on = key === field && message;
      el.hidden = !on;
      el.textContent = on ? message : '';
      if (input) { if (on) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid'); }
    });
  }

  function setButtons(on) {
    $('sq-png').disabled = $('sq-svg').disabled = !on;
    var file = FILES[type];
    $('sq-file').hidden = !file;
    if (file) { $('sq-file').textContent = file.label; $('sq-file').disabled = !on; }
  }

  function empty() {
    current = null;
    $('sq-preview').innerHTML = '';
    $('sq-preview').appendChild(emptyTpl.content.cloneNode(true));
    $('sq-bytes').textContent = '';
    setButtons(false);
  }

  function level(text) { return new TextEncoder().encode(text).length < 120 ? 'Q' : 'M'; }

  function update() {
    $('sq-error').hidden = true;
    var v = values(), text;
    try {
      text = BUILD[type](v);
      showError(null);
    } catch (e) {
      if (!(e instanceof Invalid)) throw e;
      showError(touched[type + '.' + e.field] ? e.field : null, e.message);
      empty();
      return;
    }
    try {
      $('sq-preview').innerHTML = S.svg(text, design, { inline: true, level: level(text) });
    } catch (e) {
      $('sq-error').textContent = 'There is too much text for one QR code. Shorten some fields.';
      $('sq-error').hidden = false;
      empty();
      return;
    }
    current = { text: text, values: v, name: (TITLES[type] + ' ' + (v.name || v.title || v.ssid || '')).trim() };
    $('sq-bytes').textContent = new TextEncoder().encode(text).length + ' bytes';
    setButtons(true);
  }

  function link(test) { return Array.prototype.filter.call(document.querySelectorAll('.sq-type'), test)[0]; }

  function selectType(t) {
    type = t;
    document.querySelectorAll('.sq-type').forEach(function (b) { 
      if (b.getAttribute('data-type') === t) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    document.querySelectorAll('[data-panel]').forEach(function (p) { p.hidden = p.getAttribute('data-panel') !== t; });
    $('sq-form-title').textContent = TITLES[t];
    $('sq-kind').textContent = TITLES[t];
    if (t === 'twitter') twitterMode();
    update();
  }

  // The text around the tool belongs to the page's address: take it from that page.
  var path = location.pathname;
  function showPage() {
    path = location.pathname;
    var mine = path, a = link(function (b) { return b.pathname === mine; });
    // Pages with and without an ad script are never mixed: what is typed on the
    // Wi-Fi and contact pages stays out of its reach (ads.py).
    if (a && a.hasAttribute('data-banner') !== cfg.banner) { location.reload(); return; }
    selectType(a ? a.getAttribute('data-type') : 'url');
    fetch(mine).then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); }).then(function (html) {
      if (mine !== path) return;                       // another type was chosen meanwhile
      var doc = new DOMParser().parseFromString(html, 'text/html');
      ['sq-head', 'sq-guide'].forEach(function (id) { $(id).innerHTML = doc.getElementById(id).innerHTML; });
      document.title = doc.title;
    }).catch(function () { if (mine === path) location.reload(); });
  }

  function twitterMode() {
    var post = document.querySelector('[name="tw-mode"]:checked').value === 'post';
    $('twitter-user').closest('.field').hidden = post;
    $('twitter-text').closest('.field').hidden = !post;
  }

  var emptyTpl = document.createElement('template');
  emptyTpl.innerHTML = $('sq-empty').outerHTML;

  var timer = null;
  $('sq-form').addEventListener('input', function (e) {
    var key = e.target.getAttribute('data-f');
    if (key) touched[type + '.' + key] = true;
    if (e.target.name === 'tw-mode') twitterMode();
    clearTimeout(timer);
    timer = setTimeout(update, 120);
  });
  $('sq-form').addEventListener('change', function (e) { if (e.target.name === 'tw-mode') { twitterMode(); update(); } });
  $('sq-form').addEventListener('submit', function (e) { e.preventDefault(); });
  document.querySelectorAll('.sq-type').forEach(function (b) {
    b.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;     // a new tab or window
      e.preventDefault();
      if (b.pathname === path) return;
      history.pushState(null, '', b.pathname);
      showPage();
    });
  });
  window.addEventListener('popstate', function () { if (location.pathname !== path) showPage(); });

  function filename(ext) { return 'qr-' + QC.fileSlug(current.name) + '.' + ext; }
  $('sq-png').addEventListener('click', function () {
    if (!current) return;
    S.pngBlob(current.text, design, { level: level(current.text), px: 1200 })
      .then(function (b) { QC.downloadBlob(b, filename('png')); })
      .catch(function (e) { QC.toast(e.message, 'error'); });
  });
  $('sq-svg').addEventListener('click', function () {
    if (!current) return;
    var svg = S.svg(current.text, design, { level: level(current.text), title: current.name });
    QC.downloadBlob(new Blob([svg], { type: 'image/svg+xml' }), filename('svg'));
  });
  $('sq-file').addEventListener('click', function () {
    var file = FILES[type];
    if (current && file) QC.downloadBlob(new Blob([file.body(current.text)], { type: file.mime }), file.name(current.values));
  });

  if (cfg.premium) {
    QC.qrDesigner({}, function (d) { design = d; update(); });
  } else if (document.getElementById('qr-designer')) {
    QC.qrDesigner({}, function () {});         // previews only; the panel is locked
  }

  // Links from before every type had its own page: /qr#wifi
  var old = link(function (b) { return '#' + b.getAttribute('data-type') === location.hash; });
  if (old) history.replaceState(null, '', old.pathname);
  if (old) showPage(); else selectType(link(function (b) { return b.hasAttribute('aria-current'); }).getAttribute('data-type'));
})();
