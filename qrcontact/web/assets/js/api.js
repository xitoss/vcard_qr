/*
 * QR Contact - server API client.
 */
(function (root) {
  'use strict';

  function ApiError(message, field, status) {
    this.name = 'ApiError';
    this.message = message;
    this.field = field || '';
    this.status = status || 0;
  }
  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  async function request(method, url, body) {
    var res;
    try {
      res = await fetch(url, {
        method: method,
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: body ? JSON.stringify(body) : undefined,
        credentials: 'same-origin',
        cache: 'no-store'
      });
    } catch (e) {
      throw new ApiError('Could not reach the server. Check your internet connection and try again.');
    }
    var data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      var message = (data && data.error) ||
        (res.status === 413 ? 'The photo is too large.' :
         res.status === 429 ? 'Too many requests. Please try again later.' :
         'The server returned an error (' + res.status + '). Please try again.');
      throw new ApiError(message, data && data.field, res.status);
    }
    return data;
  }

  /** Create a contact. Returns {id, url, vcf_url, delete_token}. */
  function createContact(values, photoBase64, honeypot) {
    return request('POST', '/api/contacts', {
      name: values.name,
      phone: values.phone,
      email: values.email || '',
      org: values.org || '',
      title: values.title || '',
      photo: photoBase64 || '',
      consent: true,
      website: honeypot || ''
    });
  }

  function deleteContact(id, token) {
    return request('DELETE', '/api/contacts/' + encodeURIComponent(id), { token: token });
  }

  root.QRContact = root.QRContact || {};
  root.QRContact.api = { ApiError: ApiError, createContact: createContact, deleteContact: deleteContact };
})(typeof window !== 'undefined' ? window : globalThis);
