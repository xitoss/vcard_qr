/*
 * vCard Studio - contact field validation.
 *
 * These rules are repeated, character for character, in
 * scripts/vcard_publisher.py, which re-validates every submission on the
 * trusted side. Keep both files in sync.
 */
(function (root) {
  'use strict';

  var LIMITS = { name: 100, org: 100, title: 100, phone: 30, email: 254 };
  var WHITESPACE = /[ \t\r\n\u00a0\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/g;
  // Control characters, invisible formatting and bidi overrides (spoofing).
  // Zero-width (non-)joiners U+200C/U+200D are allowed: some scripts need them.
  var FORBIDDEN = /[\u0000-\u001F\u007F-\u009F\u200b\u200e\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb]/;
  var PHONE = /^\+?[0-9 ().\-]+$/;
  var EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;

  function normalize(value) {
    if (value === null || value === undefined) return '';
    return String(value).normalize('NFC').replace(WHITESPACE, ' ').trim();
  }

  function codePointLength(value) {
    return Array.from(value).length;
  }

  function checkText(label, value, limit, required) {
    if (!value) return required ? label + ' is required.' : null;
    if (FORBIDDEN.test(value)) return label + ' contains characters that are not allowed.';
    if (codePointLength(value) > limit) return label + ' must be at most ' + limit + ' characters.';
    return null;
  }

  function checkPhone(value) {
    var err = checkText('Contact number', value, LIMITS.phone, true);
    if (err) return err;
    if (!PHONE.test(value)) {
      return 'Contact number may only contain digits, spaces, a leading +, and the characters ( ) - .';
    }
    var digits = value.replace(/[^0-9]/g, '').length;
    if (digits < 7 || digits > 15) return 'Contact number must contain between 7 and 15 digits.';
    return null;
  }

  function checkEmail(value) {
    var err = checkText('Email address', value, LIMITS.email, false);
    if (err) return err;
    if (value && !EMAIL.test(value)) return 'Email address is not valid (for example name@example.com).';
    return null;
  }

  /**
   * Validate raw form input.
   * @returns {{values: Object, errors: Object, valid: boolean}}
   */
  function validateContact(input) {
    var values = {
      name: normalize(input.name),
      phone: normalize(input.phone),
      email: normalize(input.email),
      org: normalize(input.org),
      title: normalize(input.title)
    };
    var errors = {};
    var e;
    if ((e = checkText('Full name', values.name, LIMITS.name, true))) errors.name = e;
    if ((e = checkPhone(values.phone))) errors.phone = e;
    if ((e = checkEmail(values.email))) errors.email = e;
    if ((e = checkText('Organization', values.org, LIMITS.org, false))) errors.org = e;
    if ((e = checkText('Position', values.title, LIMITS.title, false))) errors.title = e;
    return { values: values, errors: errors, valid: Object.keys(errors).length === 0 };
  }

  root.VCardStudio = root.VCardStudio || {};
  root.VCardStudio.validation = {
    LIMITS: LIMITS,
    normalize: normalize,
    validateContact: validateContact,
    checkPhone: checkPhone,
    checkEmail: checkEmail
  };
})(typeof window !== 'undefined' ? window : globalThis);
