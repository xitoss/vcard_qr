/*
 * vCard Studio - vCard 3.0 (RFC 2425 / RFC 2426) builder and minimal parser.
 *
 * The published file is rebuilt by scripts/vcard_publisher.py with exactly the
 * same rules, so the copy you download before publishing matches the public one
 * (apart from the UID). Keep both implementations in sync.
 */
(function (root) {
  'use strict';

  var CRLF = '\r\n';

  /** Escape a TEXT value: backslash, newline, semicolon and comma. */
  function escapeText(value) {
    return String(value)
      .replace(/\\/g, '\\\\')
      .replace(/\r\n|\r|\n/g, '\\n')
      .replace(/;/g, '\\;')
      .replace(/,/g, '\\,');
  }

  function unescapeText(value) {
    return String(value).replace(/\\([\\;,nN])/g, function (_, ch) {
      return ch === 'n' || ch === 'N' ? '\n' : ch;
    });
  }

  function utf8Length(ch) {
    var cp = ch.codePointAt(0);
    return cp < 0x80 ? 1 : cp < 0x800 ? 2 : cp < 0x10000 ? 3 : 4;
  }

  /** Fold a content line at 75 octets without splitting UTF-8 characters. */
  function foldLine(line) {
    var chars = Array.from(line);
    var total = 0;
    var i;
    for (i = 0; i < chars.length; i++) total += utf8Length(chars[i]);
    if (total <= 75) return line;
    var out = [];
    var current = '';
    var size = 0;
    var limit = 75;
    for (i = 0; i < chars.length; i++) {
      var w = utf8Length(chars[i]);
      if (size + w > limit) {
        out.push(current);
        current = '';
        size = 0;
        limit = 74; // continuation lines begin with one space
      }
      current += chars[i];
      size += w;
    }
    out.push(current);
    return out.join(CRLF + ' ');
  }

  /** Split a full name into {given, family}; the last word is the family name. */
  function splitName(full) {
    var parts = String(full).split(' ');
    if (parts.length === 1) return { given: parts[0], family: '' };
    return { given: parts.slice(0, -1).join(' '), family: parts[parts.length - 1] };
  }

  function uuid() {
    if (root.crypto && typeof root.crypto.randomUUID === 'function') return root.crypto.randomUUID();
    var b = new Uint8Array(16);
    root.crypto.getRandomValues(b);
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    var h = Array.from(b, function (x) { return ('0' + x.toString(16)).slice(-2); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }

  /**
   * Build a vCard 3.0 document.
   * @param {Object} c validated contact {name, phone, email, org, title}
   * @param {Object} [opts] {uid, photoBase64 (JPEG, no data: prefix)}
   */
  function buildVCard(c, opts) {
    opts = opts || {};
    var n = splitName(c.name);
    var lines = [
      'BEGIN:VCARD',
      'VERSION:3.0',
      'PRODID:-//vCard Studio//EN',
      'N:' + escapeText(n.family) + ';' + escapeText(n.given) + ';;;',
      'FN:' + escapeText(c.name)
    ];
    if (c.org) lines.push('ORG:' + escapeText(c.org));
    if (c.title) lines.push('TITLE:' + escapeText(c.title));
    lines.push('TEL;TYPE=CELL:' + c.phone);
    if (c.email) lines.push('EMAIL;TYPE=INTERNET:' + c.email);
    if (opts.photoBase64) lines.push('PHOTO;ENCODING=b;TYPE=JPEG:' + opts.photoBase64);
    lines.push('UID:urn:uuid:' + (opts.uid || uuid()));
    lines.push('END:VCARD');
    return lines.map(foldLine).join(CRLF) + CRLF;
  }

  /**
   * Compact vCard for embedding directly in a QR code ("Contact QR").
   * Phone cameras (iOS Camera, Android camera / Google Lens) recognise it and
   * offer "Add contact" immediately: no browser, no download. It has no photo
   * (a photo cannot fit in a QR code) and no UID/PRODID, and lines are not
   * folded, which keeps the QR code as small as possible.
   */
  function buildQrVCard(c) {
    var n = splitName(c.name);
    var lines = [
      'BEGIN:VCARD',
      'VERSION:3.0',
      'N:' + escapeText(n.family) + ';' + escapeText(n.given) + ';;;',
      'FN:' + escapeText(c.name)
    ];
    if (c.org) lines.push('ORG:' + escapeText(c.org));
    if (c.title) lines.push('TITLE:' + escapeText(c.title));
    lines.push('TEL;TYPE=CELL:' + c.phone);
    if (c.email) lines.push('EMAIL:' + c.email);
    lines.push('END:VCARD');
    return lines.join(CRLF);
  }

  /** Read the contact fields from a vCard (used to reopen a published card). */
  function readContact(text) {
    var props = parseVCard(text);
    var get = function (name) {
      var p = getProperty(props, name);
      return p ? p.value : '';
    };
    return {
      name: unescapeText(get('FN')),
      phone: get('TEL'),
      email: get('EMAIL'),
      org: unescapeText(get('ORG').replace(/(^|[^\\]);+$/, '$1')),
      title: unescapeText(get('TITLE')),
      photoBase64: get('PHOTO').replace(/\s+/g, '')
    };
  }

  /**
   * Minimal parser used to verify a published file.
   * @returns {Array<{name: string, params: string, value: string}>}
   */
  function parseVCard(text) {
    var unfolded = String(text).replace(/\r\n[ \t]/g, '').replace(/\n[ \t]/g, '');
    return unfolded.split(/\r\n|\n/).filter(Boolean).map(function (line) {
      var colon = line.indexOf(':');
      if (colon < 0) return { name: '', params: '', value: line };
      var head = line.slice(0, colon);
      var semi = head.indexOf(';');
      return {
        name: (semi < 0 ? head : head.slice(0, semi)).toUpperCase(),
        params: semi < 0 ? '' : head.slice(semi + 1),
        value: line.slice(colon + 1)
      };
    });
  }

  function getProperty(props, name) {
    for (var i = 0; i < props.length; i++) if (props[i].name === name) return props[i];
    return null;
  }

  root.VCardStudio = root.VCardStudio || {};
  root.VCardStudio.vcard = {
    escapeText: escapeText,
    unescapeText: unescapeText,
    foldLine: foldLine,
    splitName: splitName,
    buildVCard: buildVCard,
    buildQrVCard: buildQrVCard,
    readContact: readContact,
    parseVCard: parseVCard,
    getProperty: getProperty,
    uuid: uuid
  };
})(typeof window !== 'undefined' ? window : globalThis);
