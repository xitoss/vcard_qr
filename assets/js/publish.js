/*
 * vCard Studio - publishing client.
 *
 * A static site cannot write to a GitHub repository without credentials, and
 * shipping a write token in JavaScript would let anyone vandalise the repo.
 * Publishing therefore goes through a GitHub-native, authenticated step:
 *
 *   1. The browser builds a "submission code" (contact fields + JPEG photo).
 *   2. The user opens the repository's "Publish my contact" issue form
 *      (prefilled when the code is short enough for a URL, otherwise the code
 *      is copied to the clipboard for pasting) and submits it.
 *   3. .github/workflows/publish-contact.yml validates the submission, writes
 *      contacts/<random-id>.vcf plus receipts/<nonce>.json, and deploys Pages.
 *   4. This module polls receipts/<nonce>.json on the site, then downloads the
 *      public .vcf and checks it matches what was submitted. Only then does the
 *      app report success and draw the QR code.
 *
 * Progress information (issue found, awaiting approval, rejected, failed) comes
 * from GitHub's public, unauthenticated search API. It is best-effort: if
 * GitHub rate-limits it, the receipt check still works.
 */
(function (root) {
  'use strict';

  var cfg = root.VCARD_STUDIO_CONFIG || {};
  var BEGIN = '-----BEGIN VCARD STUDIO SUBMISSION-----';
  var END = '-----END VCARD STUDIO SUBMISSION-----';
  var MAX_PREFILL_URL = 6000;
  var NONCE_RE = /^[a-f0-9]{32}$/;
  var ID_RE = /^[a-f0-9]{10}$/;

  function PublishError(message, kind) {
    this.name = 'PublishError';
    this.message = message;
    this.kind = kind || 'error';
  }
  PublishError.prototype = Object.create(Error.prototype);
  PublishError.prototype.constructor = PublishError;

  /** Determine OWNER/REPO from the config or from https://OWNER.github.io/REPO/. */
  function detectRepository(loc) {
    loc = loc || root.location;
    var owner = String(cfg.owner || '').trim();
    var repo = String(cfg.repo || '').trim();
    var m = /^([a-z0-9-]+)\.github\.io$/i.exec(loc.hostname);
    if (m) {
      if (!owner) owner = m[1];
      if (!repo) {
        var first = loc.pathname.split('/').filter(Boolean)[0];
        repo = first && !/\.html?$/i.test(first) ? decodeURIComponent(first) : m[1] + '.github.io';
      }
    }
    if (!/^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/.test(owner) || !/^[A-Za-z0-9._-]{1,100}$/.test(repo)) {
      return null;
    }
    return { owner: owner, repo: repo, slug: owner + '/' + repo, url: 'https://github.com/' + owner + '/' + repo };
  }

  /** Base URL of this site (the folder containing index.html). */
  function siteBase() {
    return new URL('./', root.document ? root.document.baseURI : root.location.href);
  }

  function randomHex(bytes) {
    var b = new Uint8Array(bytes);
    root.crypto.getRandomValues(b);
    return Array.from(b, function (x) { return ('0' + x.toString(16)).slice(-2); }).join('');
  }

  /** JSON with every non-ASCII character escaped, so copy/paste cannot alter it. */
  function asciiJson(value) {
    return JSON.stringify(value).replace(/[\u007f-\uffff]/g, function (c) {
      return '\\u' + ('0000' + c.charCodeAt(0).toString(16)).slice(-4);
    });
  }

  /**
   * Create a submission for validated contact values.
   * @returns {{nonce: string, code: string}}
   */
  function createSubmission(values, photoBase64) {
    var nonce = randomHex(16);
    var payload = {
      v: 1,
      nonce: nonce,
      name: values.name,
      phone: values.phone,
      email: values.email || '',
      org: values.org || '',
      title: values.title || '',
      photo: photoBase64 || '',
      consent: true
    };
    return { nonce: nonce, code: BEGIN + '\n' + asciiJson(payload) + '\n' + END };
  }

  /** URL of the issue form. The code is prefilled only when the URL stays short. */
  function issueUrl(repoInfo, submission) {
    var base = repoInfo.url + '/issues/new?template=' + encodeURIComponent(cfg.issueTemplate || 'publish-contact.yml') +
      '&title=' + encodeURIComponent('vCard Studio submission ' + submission.nonce);
    var full = base + '&payload=' + encodeURIComponent(submission.code);
    return full.length <= MAX_PREFILL_URL ? { url: full, prefilled: true } : { url: base, prefilled: false };
  }

  function sleep(ms, signal) {
    return new Promise(function (resolve, reject) {
      var t = setTimeout(resolve, ms);
      if (signal) {
        signal.addEventListener('abort', function () {
          clearTimeout(t);
          reject(new PublishError('Cancelled.', 'aborted'));
        }, { once: true });
      }
    });
  }

  /** Fetch receipts/<nonce>.json. Returns null while it does not exist yet. */
  async function fetchReceipt(nonce, signal) {
    if (!NONCE_RE.test(nonce)) throw new PublishError('Invalid submission reference.');
    var url = new URL('receipts/' + nonce + '.json?t=' + Date.now(), siteBase());
    var res = await fetch(url, { cache: 'no-store', signal: signal });
    if (res.status === 404) return null;
    if (!res.ok) throw new PublishError('The website returned HTTP ' + res.status + '.', 'network');
    var data = await res.json();
    if (!data || !ID_RE.test(data.id) || typeof data.url !== 'string' || !/^https?:\/\//.test(data.url)) {
      throw new PublishError('The publishing receipt is malformed.');
    }
    return data;
  }

  function labelsOf(item) {
    return (item.labels || []).map(function (l) { return l.name; });
  }

  /**
   * Look for the submitted issue via GitHub's public search API.
   * @returns {Promise<{issues: Array, rateLimited: boolean}>}
   */
  async function findIssues(repoInfo, nonce, signal) {
    var q = nonce + ' repo:' + repoInfo.slug + ' in:title is:issue';
    var res = await fetch('https://api.github.com/search/issues?per_page=10&q=' + encodeURIComponent(q), {
      headers: { Accept: 'application/vnd.github+json' },
      cache: 'no-store',
      signal: signal
    });
    if (res.status === 403 || res.status === 429) return { issues: [], rateLimited: true };
    if (!res.ok) return { issues: [], rateLimited: false };
    var data = await res.json();
    var issues = (data.items || []).filter(function (it) {
      return typeof it.title === 'string' && it.title.indexOf(nonce) >= 0 && !it.pull_request;
    }).map(function (it) {
      return { number: it.number, url: it.html_url, state: it.state, labels: labelsOf(it) };
    });
    return { issues: issues, rateLimited: false };
  }

  /** Read the latest message the workflow posted on an issue (plain text). */
  async function fetchBotMessage(repoInfo, number, signal) {
    var res = await fetch('https://api.github.com/repos/' + repoInfo.slug + '/issues/' + number + '/comments?per_page=50', {
      headers: { Accept: 'application/vnd.github+json' },
      signal: signal
    });
    if (!res.ok) return null;
    var comments = await res.json();
    for (var i = comments.length - 1; i >= 0; i--) {
      var c = comments[i];
      if (c.user && c.user.login === 'github-actions[bot]' && c.body) {
        return c.body
          .replace(/<!--[\s\S]*?-->/g, '')
          .replace(/^#+\s.*$/gm, '')
          .replace(/[`*_]/g, '')
          .trim();
      }
    }
    return null;
  }

  /** Summarise the state of all issues carrying this submission. */
  function summariseIssues(issues) {
    if (!issues.length) return { state: 'not-found' };
    var by = function (label) {
      return issues.filter(function (i) { return i.labels.indexOf(label) >= 0; });
    };
    if (by('contact-published').length) return { state: 'published', issue: by('contact-published')[0] };
    var pending = issues.filter(function (i) {
      return i.labels.indexOf('contact-rejected') < 0 && i.labels.indexOf('publish-failed') < 0;
    });
    if (pending.length) {
      var waiting = pending.filter(function (i) { return i.labels.indexOf('awaiting-approval') >= 0; });
      return waiting.length ? { state: 'awaiting-approval', issue: waiting[0] } : { state: 'processing', issue: pending[0] };
    }
    var failed = by('publish-failed');
    return failed.length ? { state: 'failed', issue: failed[0] } : { state: 'rejected', issue: issues[0] };
  }

  /** Download the public vCard and check it matches the submission. */
  async function verifyPublished(url, expected, signal) {
    var res = await fetch(url + '?verify=' + Date.now(), { cache: 'no-store', signal: signal });
    if (res.status === 404) return { ok: false, reason: 'not-yet' };
    if (!res.ok) return { ok: false, reason: 'http-' + res.status };
    var text = await res.text();
    var V = root.VCardStudio.vcard;
    var props = V.parseVCard(text);
    var get = function (n) { var p = V.getProperty(props, n); return p ? p.value : null; };
    if (!props.length || props[0].value !== 'VCARD' || get('VERSION') !== '3.0' || get('END') !== 'VCARD') {
      return { ok: false, reason: 'invalid' };
    }
    if (V.unescapeText(get('FN') || '') !== expected.name || get('TEL') !== expected.phone ||
        Boolean(get('PHOTO')) !== Boolean(expected.hasPhoto)) {
      return { ok: false, reason: 'mismatch' };
    }
    return { ok: true, text: text, bytes: text.length };
  }

  /**
   * Wait until the submission is published and verified.
   * @param {Object} opts {nonce, expected, repoInfo, signal, onStatus(status)}
   * @returns {Promise<{receipt, verification}>}
   */
  async function waitForPublication(opts) {
    var timeoutMs = (cfg.pollTimeoutMinutes || 20) * 60000;
    var started = Date.now();
    var lastSearch = 0;
    var searchEvery = 20000;
    var networkFailures = 0;
    var report = opts.onStatus || function () {};

    report({ phase: 'waiting-submit' });
    while (Date.now() - started < timeoutMs) {
      try {
        var receipt = await fetchReceipt(opts.nonce, opts.signal);
        networkFailures = 0;
        if (receipt) {
          report({ phase: 'verifying', receipt: receipt });
          for (var attempt = 0; attempt < 36; attempt++) {
            var v = await verifyPublished(receipt.url, opts.expected, opts.signal);
            if (v.ok) return { receipt: receipt, verification: v };
            if (v.reason === 'mismatch' || v.reason === 'invalid') {
              throw new PublishError(
                'The published file does not match your submission. Please create a new submission.', 'mismatch');
            }
            await sleep(5000, opts.signal);
          }
          throw new PublishError('The contact was published, but its public URL is not reachable yet. ' +
            'GitHub Pages may be slow; use "Check again" in a few minutes.', 'unreachable');
        }

        if (opts.repoInfo && Date.now() - lastSearch >= searchEvery) {
          lastSearch = Date.now();
          var found = await findIssues(opts.repoInfo, opts.nonce, opts.signal);
          if (found.rateLimited) searchEvery = 60000;
          var summary = summariseIssues(found.issues);
          if (summary.state === 'rejected' || summary.state === 'failed') {
            var msg = await fetchBotMessage(opts.repoInfo, summary.issue.number, opts.signal).catch(function () { return null; });
            var failure = new PublishError(
              (summary.state === 'rejected' ? 'GitHub rejected the submission. ' : 'The publishing workflow failed. ') +
              (msg || 'See the issue on GitHub for details.'), summary.state);
            failure.issue = summary.issue;
            throw failure;
          }
          if (summary.state !== 'not-found') report({ phase: summary.state, issue: summary.issue });
        }
      } catch (err) {
        if (err instanceof PublishError) throw err;
        if (err && err.name === 'AbortError') throw new PublishError('Cancelled.', 'aborted');
        networkFailures++;
        report({ phase: 'offline', failures: networkFailures });
      }
      await sleep(networkFailures ? Math.min(30000, 5000 * networkFailures) : 5000, opts.signal);
    }
    throw new PublishError('Publishing has not finished yet. If you have already submitted the form on GitHub, ' +
      'it may be waiting for approval or GitHub may be slow. Use "Check again" later.', 'timeout');
  }

  root.VCardStudio = root.VCardStudio || {};
  root.VCardStudio.publish = {
    PublishError: PublishError,
    detectRepository: detectRepository,
    siteBase: siteBase,
    createSubmission: createSubmission,
    issueUrl: issueUrl,
    fetchReceipt: fetchReceipt,
    findIssues: findIssues,
    summariseIssues: summariseIssues,
    verifyPublished: verifyPublished,
    waitForPublication: waitForPublication
  };
})(typeof window !== 'undefined' ? window : globalThis);
