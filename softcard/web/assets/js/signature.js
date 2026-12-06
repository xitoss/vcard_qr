/*
 * Softcard - email signature (Share page, "Email signature" tab).
 *
 * Builds a table-based HTML signature with inline styles only: that is what
 * Gmail, Outlook and Apple Mail keep when a signature is pasted. Images are
 * absolute links to the profile's photo and logo on softcard.online.
 * Layouts: classic (every plan), modern and compact (Premium).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };
  var dataEl = $('sig-data');
  if (!dataEl) return;
  var sig = JSON.parse(dataEl.textContent);

  var ACCENT = { teal: '#0f766e', blue: '#1d4ed8', indigo: '#4338ca', violet: '#6d28d9', rose: '#be123c',
                 amber: '#b45309', emerald: '#047857', slate: '#0f172a' };
  var FONT = 'font-family:Arial,Helvetica,sans-serif;';
  var INK = '#0f172a', TEXT = '#334155', MUTED = '#64748b', LINE = '#e2e8f0';
  var accent = ACCENT[sig.accent] || ACCENT.teal;

  var prefs = { layout: 'classic', photo: !!sig.photo, logo: !!sig.logo, button: true };
  try { Object.assign(prefs, JSON.parse(localStorage.getItem('softcard.signature') || '{}')); } catch (e) { /* ignore */ }
  if (!sig.premium || ['classic', 'modern', 'compact'].indexOf(prefs.layout) < 0) prefs.layout = 'classic';
  prefs.photo = prefs.photo && !!sig.photo;
  prefs.logo = prefs.logo && !!sig.logo;

  var logoSize = null;      // {w, h} for the logo at signature height, once known

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function link(href, text, color) {
    return '<a href="' + esc(href) + '" style="color:' + (color || TEXT) + ';text-decoration:none;">' + esc(text) + '</a>';
  }
  function role() { return [sig.title, sig.org].filter(Boolean).join(' · '); }

  /** The logo at `height` px, but never wider than `maxW` (default 150). */
  function logoImg(height, maxW) {
    if (!prefs.logo || !logoSize) return '';
    var w = Math.round(Math.min(maxW || 150, logoSize.w * height / logoSize.h));
    var h = Math.round(w * logoSize.h / logoSize.w);
    return '<img src="' + esc(sig.logo) + '" width="' + w + '" height="' + h + '" alt="' + esc(sig.org || 'Company logo') +
      '" style="display:block;border:0;width:' + w + 'px;height:' + h + 'px;">';
  }
  function photoImg(size) {
    if (!prefs.photo) return '';
    return '<img src="' + esc(sig.photo) + '" width="' + size + '" height="' + size + '" alt="' + esc(sig.name) +
      '" style="display:block;border:0;width:' + size + 'px;height:' + size + 'px;border-radius:50%;">';
  }
  function button(bg, arrow) {
    if (!prefs.button) return '';
    return '<a href="' + esc(sig.url) + '" style="display:inline-block;padding:7px 14px;background:' + bg + ';color:#ffffff;' +
      'border-radius:6px;text-decoration:none;font-size:12px;font-weight:bold;' + FONT + '">View my profile' + (arrow ? '&nbsp;&rarr;' : '') + '</a>';
  }
  function contactRows(labelColor) {
    var rows = [];
    var lab = function (t) { return '<span style="color:' + labelColor + ';font-weight:bold;">' + t + '</span>&nbsp;&nbsp;'; };
    if (sig.phone) rows.push(lab('M') + link(sig.phone_href, sig.phone));
    if (sig.email) rows.push(lab('E') + link('mailto:' + sig.email, sig.email));
    if (sig.website) rows.push(lab('W') + link(sig.website_href, sig.website));
    return rows.map(function (r) { return '<div style="margin:0;">' + r + '</div>'; }).join('');
  }

  var LAYOUTS = {
    classic: function () {
      // Left column: the company logo (or, without a logo, the photo). The photo sits next to the name.
      var logo = logoImg(84, 120);
      var side = logo || photoImg(84);
      var face = logo ? photoImg(44) : '';
      var heading = '<div style="font-size:16px;font-weight:bold;color:' + INK + ';margin:0;">' + esc(sig.name) + '</div>' +
        (role() ? '<div style="color:' + MUTED + ';margin:0;">' + esc(role()) + '</div>' : '');
      return '<table cellpadding="0" cellspacing="0" border="0" style="' + FONT + 'font-size:13px;line-height:1.5;color:' + TEXT + ';border-collapse:collapse;">' +
        '<tr>' +
        (side ? '<td style="vertical-align:middle;padding:0 18px 0 0;">' + side + '</td>' : '') +
        '<td style="vertical-align:top;padding:0 0 0 ' + (side ? '18px' : '0') + ';' + (side ? 'border-left:2px solid ' + LINE + ';' : '') + '">' +
          (face ? '<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;"><tr>' +
                    '<td style="vertical-align:middle;padding:0 12px 0 0;">' + face + '</td>' +
                    '<td style="vertical-align:middle;">' + heading + '</td></tr></table>'
                : heading) +
          '<div style="height:8px;line-height:8px;font-size:1px;">&nbsp;</div>' +
          contactRows(INK) +
          (prefs.button ? '<div style="margin:10px 0 0;">' + button(INK) + '</div>' : '') +
        '</td></tr></table>';
    },
    modern: function () {
      // The logo leads: it sits in a card with an accent top edge, the details beside it.
      // Without a logo the card holds the photo; the photo otherwise sits next to the name.
      var logo = logoImg(72, 150);
      var feature = logo || photoImg(88);
      var face = logo ? photoImg(40) : '';
      var org = [sig.org, sig.department].filter(Boolean).join(' · ');
      var heading = '<div style="font-size:18px;font-weight:bold;color:' + INK + ';margin:0;line-height:1.25;">' + esc(sig.name) + '</div>' +
        (sig.title ? '<div style="font-size:11px;font-weight:bold;letter-spacing:1px;text-transform:uppercase;color:' + accent + ';margin:2px 0 0;">' + esc(sig.title) + '</div>' : '');
      var rows = [];
      var row = function (label, value) {
        rows.push('<tr><td style="padding:1px 10px 1px 0;font-size:10px;font-weight:bold;letter-spacing:1px;text-transform:uppercase;color:' + MUTED + ';white-space:nowrap;">' + label + '</td>' +
          '<td style="padding:1px 0;font-size:13px;">' + value + '</td></tr>');
      };
      if (sig.phone) row('Mobile', link(sig.phone_href, sig.phone, INK));
      if (sig.email) row('Email', link('mailto:' + sig.email, sig.email, INK));
      if (sig.website) row('Web', link(sig.website_href, sig.website, INK));
      var chips = sig.socials.slice(0, 5).map(function (s) {
        return '<a href="' + esc(s.url) + '" style="display:inline-block;margin:0 4px 4px 0;padding:2px 10px;border:1px solid ' + LINE + ';border-radius:999px;' +
          'font-size:11px;color:' + accent + ';text-decoration:none;">' + esc(s.label) + '</a>';
      }).join('');
      return '<table cellpadding="0" cellspacing="0" border="0" style="' + FONT + 'font-size:13px;line-height:1.5;color:' + TEXT + ';border-collapse:separate;">' +
        '<tr>' +
        (feature ? '<td align="center" style="vertical-align:middle;text-align:center;padding:18px 20px;background:#ffffff;border:1px solid ' + LINE + ';' +
                     'border-top:3px solid ' + accent + ';border-radius:10px;">' +
                     '<table cellpadding="0" cellspacing="0" border="0" align="center" style="border-collapse:collapse;margin:0 auto;"><tr><td>' + feature + '</td></tr></table>' +
                   '</td>' +
                   '<td style="width:22px;font-size:1px;line-height:1px;">&nbsp;</td>' : '') +
        '<td style="vertical-align:middle;">' +
          (face ? '<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;"><tr>' +
                    '<td style="vertical-align:middle;padding:0 12px 0 0;">' + face + '</td>' +
                    '<td style="vertical-align:middle;">' + heading + '</td></tr></table>'
                : heading) +
          (org ? '<div style="color:' + MUTED + ';margin:2px 0 0;">' + esc(org) + '</div>' : '') +
          '<div style="width:32px;height:2px;background:' + accent + ';margin:10px 0 8px;line-height:2px;font-size:1px;">&nbsp;</div>' +
          (rows.length ? '<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;">' + rows.join('') + '</table>' : '') +
          (chips ? '<div style="margin:8px 0 0;">' + chips + '</div>' : '') +
          (prefs.button ? '<div style="margin:' + (chips ? '6px' : '12px') + ' 0 0;">' + button(accent, true) + '</div>' : '') +
        '</td></tr></table>';
    },
    compact: function () {
      var logo = logoImg(34);
      var bits = [];
      if (sig.phone) bits.push(link(sig.phone_href, sig.phone));
      if (sig.email) bits.push(link('mailto:' + sig.email, sig.email));
      if (prefs.button) bits.push(link(sig.url, sig.short_url, accent));
      else if (sig.website) bits.push(link(sig.website_href, sig.website));
      return '<table cellpadding="0" cellspacing="0" border="0" style="' + FONT + 'font-size:13px;line-height:1.5;color:' + TEXT + ';border-collapse:collapse;">' +
        '<tr>' +
        (logo ? '<td style="vertical-align:middle;padding:0 14px 0 0;border-right:2px solid ' + accent + ';">' + logo + '</td>' : '') +
        '<td style="vertical-align:middle;padding:0 0 0 ' + (logo ? '14px' : '0') + ';">' +
          '<div style="margin:0;"><span style="font-size:15px;font-weight:bold;color:' + INK + ';">' + esc(sig.name) + '</span>' +
            (role() ? '<span style="color:' + MUTED + ';">&nbsp;&nbsp;|&nbsp;&nbsp;' + esc(role()) + '</span>' : '') + '</div>' +
          (bits.length ? '<div style="margin:0;">' + bits.join('<span style="color:' + LINE + ';">&nbsp;&nbsp;|&nbsp;&nbsp;</span>') + '</div>' : '') +
        '</td></tr></table>';
    }
  };

  function html() { return LAYOUTS[prefs.layout](); }
  function text() {
    return [sig.name, role(), sig.phone, sig.email, sig.website, sig.url].filter(Boolean).join('\n');
  }

  var photoOpt = document.querySelector('[data-sig-opt="photo"]');
  function render() {
    if (photoOpt && sig.photo) photoOpt.disabled = prefs.layout === 'compact';   // compact has no photo
    $('sig-preview').innerHTML = html();
    try { localStorage.setItem('softcard.signature', JSON.stringify(prefs)); } catch (e) { /* ignore */ }
  }

  document.querySelectorAll('[name="sig-layout"]').forEach(function (r) {
    r.checked = r.value === prefs.layout;
    r.addEventListener('change', function () { prefs.layout = r.value; render(); });
  });
  document.querySelectorAll('[data-sig-opt]').forEach(function (c) {
    var key = c.getAttribute('data-sig-opt');
    if (!c.disabled) c.checked = prefs[key];
    c.addEventListener('change', function () { prefs[key] = c.checked; render(); });
  });

  async function copyRich() {
    var markup = html();
    if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {
      try {
        await navigator.clipboard.write([new ClipboardItem({
          'text/html': new Blob([markup], { type: 'text/html' }),
          'text/plain': new Blob([text()], { type: 'text/plain' })
        })]);
        return true;
      } catch (e) { /* fall back to selecting the preview */ }
    }
    var range = document.createRange();
    range.selectNodeContents($('sig-preview'));
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    sel.removeAllRanges();
    return ok;
  }

  $('sig-copy').addEventListener('click', async function () {
    var ok = await copyRich();
    QC.toast(ok ? 'Signature copied. Paste it into your email signature settings.' : 'Could not copy. Select the preview and copy it manually.', ok ? '' : 'error');
  });
  $('sig-copy-html').addEventListener('click', async function () {
    var ok = await QC.copyText(html());
    QC.toast(ok ? 'HTML code copied.' : 'Could not copy the code.', ok ? '' : 'error');
  });

  if (sig.logo) {
    var img = new Image();
    img.onload = function () { logoSize = { w: img.naturalWidth, h: img.naturalHeight }; render(); };
    img.onerror = function () { prefs.logo = false; render(); };
    img.src = sig.logo;
  }
  render();
})();
