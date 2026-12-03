/*
 * QR Contact - contact field validation.
 *
 * These rules are repeated, character for character, in
 * qrcontact/validation.py, which re-validates every submission on the
 * trusted side. Keep both files in sync.
 */
(function (root) {
  'use strict';

  // key: [label, max length, required]
  var TEXT_FIELDS = {
    name: ['Full name', 100, true],
    prefix: ['Name prefix', 30, false],
    suffix: ['Name suffix', 30, false],
    nickname: ['Nickname', 60, false],
    org: ['Organization', 100, false],
    department: ['Department', 100, false],
    title: ['Job title', 100, false],
    street: ['Street address', 200, false],
    city: ['City', 100, false],
    region: ['State / region', 100, false],
    postal_code: ['Postal code', 20, false],
    country: ['Country', 100, false]
  };
  var PHONE_FIELDS = { phone: ['Mobile number', true], phone_work: ['Work phone', false], phone_home: ['Home phone', false], fax: ['Fax', false] };
  var EMAIL_FIELDS = { email: 'Email address', email2: 'Second email' };
  // key: [label, URL prefix for a bare username, known host]
  var SOCIAL_FIELDS = {
    linkedin: ['LinkedIn', 'https://www.linkedin.com/in/', 'linkedin.com'],
    facebook: ['Facebook', 'https://www.facebook.com/', 'facebook.com'],
    instagram: ['Instagram', 'https://www.instagram.com/', 'instagram.com'],
    x: ['X', 'https://x.com/', 'x.com'],
    youtube: ['YouTube', 'https://www.youtube.com/@', 'youtube.com'],
    tiktok: ['TikTok', 'https://www.tiktok.com/@', 'tiktok.com'],
    github: ['GitHub', 'https://github.com/', 'github.com']
  };
  var NOTE_LIMIT = 500;
  var URL_LIMIT = 300;
  var ALL_FIELDS = Object.keys(TEXT_FIELDS).concat(Object.keys(PHONE_FIELDS), Object.keys(EMAIL_FIELDS),
    ['website'], Object.keys(SOCIAL_FIELDS), ['birthday', 'note']);

  var WHITESPACE = /[ \t\r\n\u00a0\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/g;
  var INLINE_SPACE = /[ \t\u00a0\u2000-\u200a\u202f\u205f\u3000]+/g;
  // Control characters, invisible formatting and bidi overrides (spoofing).
  // Zero-width (non-)joiners U+200C/U+200D are allowed: some scripts need them.
  var FORBIDDEN = /[\u0000-\u001F\u007F-\u009F\u200b\u200e\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb]/;
  var PHONE = /^\+?[0-9 ().\-]+$/;
  var EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;
  var URL_RE = /^https?:\/\/[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}(?::[0-9]{1,5})?(?:[/?#][^\s<>"'\\`]*)?$/;
  var HANDLE = /^[A-Za-z0-9._-]{1,100}$/;
  var BIRTHDAY = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;

  function str(value) {
    if (value === null || value === undefined) return '';
    return String(value).normalize('NFC');
  }

  function normalize(value) {
    return str(value).replace(WHITESPACE, ' ').trim();
  }

  function len(value) { return Array.from(value).length; }

  function checkText(label, value, limit, required) {
    if (!value) return required ? label + ' is required.' : null;
    if (FORBIDDEN.test(value)) return label + ' contains characters that are not allowed.';
    if (len(value) > limit) return label + ' must be at most ' + limit + ' characters.';
    return null;
  }

  function checkPhone(value, label, required) {
    label = label || 'Mobile number';
    var err = checkText(label, value, 30, required !== false);
    if (err || !value) return err;
    if (!PHONE.test(value)) return label + ' may only contain digits, spaces, a leading +, and the characters ( ) - .';
    var digits = value.replace(/[^0-9]/g, '').length;
    if (digits < 7 || digits > 15) return label + ' must contain between 7 and 15 digits.';
    return null;
  }

  function checkEmail(value, label) {
    label = label || 'Email address';
    var err = checkText(label, value, 254, false);
    if (err) return err;
    if (value && !EMAIL.test(value)) return label + ' is not valid (for example name@example.com).';
    return null;
  }

  // URL helpers return {value} or {error}.
  function finishUrl(label, url) {
    url = url.replace(/;/g, '%3B').replace(/,/g, '%2C');
    if (url.length > URL_LIMIT || !URL_RE.test(url)) return { error: label + ' is not a valid web address.' };
    return { value: url };
  }

  function website(value) {
    var err = checkText('Website', value, URL_LIMIT, false);
    if (err) return { error: err };
    if (!value) return { value: '' };
    if (!/^https?:\/\//i.test(value)) value = 'https://' + value;
    return finishUrl('Website', value);
  }

  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  function social(key, value) {
    var spec = SOCIAL_FIELDS[key];
    var label = spec[0];
    var err = checkText(label, value, URL_LIMIT, false);
    if (err) return { error: err };
    if (!value) return { value: '' };
    if (/^https?:\/\//i.test(value)) return finishUrl(label, value);
    if (new RegExp('^(www\\.|m\\.)?' + escapeRe(spec[2]) + '/', 'i').test(value)) return finishUrl(label, 'https://' + value);
    var handle = value.replace(/^@+/, '');
    if (key === 'linkedin' && /^in\//i.test(handle)) handle = handle.slice(3);
    if (!HANDLE.test(handle)) return { error: label + ': enter a username or a full link.' };
    return finishUrl(label, spec[1] + encodeURIComponent(handle));
  }

  function birthday(value) {
    if (!value) return { value: '' };
    var m = BIRTHDAY.exec(value);
    var bad = { error: 'Birthday is not a valid date.' };
    if (!m) return bad;
    var y = +m[1], mo = +m[2], d = +m[3];
    var date = new Date(Date.UTC(y, mo - 1, d));
    if (date.getUTCFullYear() !== y || date.getUTCMonth() !== mo - 1 || date.getUTCDate() !== d) return bad;
    if (y < 1900 || date.getTime() > Date.now()) return bad;
    return { value: value };
  }

  function note(value) {
    var text = str(value).replace(/\r\n?/g, '\n').split('\n').map(function (line) {
      return line.replace(INLINE_SPACE, ' ').trim();
    }).join('\n').replace(/\n{3,}/g, '\n\n').trim();
    if (!text) return { value: '' };
    if (FORBIDDEN.test(text.replace(/\n/g, ' '))) return { error: 'Note contains characters that are not allowed.' };
    if (len(text) > NOTE_LIMIT) return { error: 'Note must be at most ' + NOTE_LIMIT + ' characters.' };
    return { value: text };
  }

  /**
   * Validate raw form input (an object keyed by field name).
   * @returns {{values: Object, errors: Object, valid: boolean}}
   */
  function validateContact(input) {
    var values = {};
    var errors = {};
    var e;
    Object.keys(TEXT_FIELDS).forEach(function (k) {
      var spec = TEXT_FIELDS[k];
      values[k] = normalize(input[k]);
      if ((e = checkText(spec[0], values[k], spec[1], spec[2]))) errors[k] = e;
    });
    Object.keys(PHONE_FIELDS).forEach(function (k) {
      values[k] = normalize(input[k]);
      if ((e = checkPhone(values[k], PHONE_FIELDS[k][0], PHONE_FIELDS[k][1]))) errors[k] = e;
    });
    Object.keys(EMAIL_FIELDS).forEach(function (k) {
      values[k] = normalize(input[k]);
      if ((e = checkEmail(values[k], EMAIL_FIELDS[k]))) errors[k] = e;
    });
    function apply(k, r) { if (r.error) { errors[k] = r.error; values[k] = normalize(input[k]); } else values[k] = r.value; }
    apply('website', website(normalize(input.website)));
    Object.keys(SOCIAL_FIELDS).forEach(function (k) { apply(k, social(k, normalize(input[k]))); });
    apply('birthday', birthday(normalize(input.birthday)));
    apply('note', note(input.note));
    return { values: values, errors: errors, valid: Object.keys(errors).length === 0 };
  }

  root.QRContact = root.QRContact || {};
  root.QRContact.validation = {
    ALL_FIELDS: ALL_FIELDS,
    NOTE_LIMIT: NOTE_LIMIT,
    normalize: normalize,
    validateContact: validateContact,
    checkPhone: checkPhone,
    checkEmail: checkEmail
  };
})(typeof window !== 'undefined' ? window : globalThis);
