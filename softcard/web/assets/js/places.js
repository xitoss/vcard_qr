/* Pages with Google ads (ads.py). Not called ads.js, because ad blockers would
   stop it, and then the empty boxes would stay. It fills the ad places, and lets
   people from the EU, the UK and Switzerland change their cookie choices again. */
(function () {
  'use strict';
  var places = document.querySelectorAll('ins.adsbygoogle');
  window.adsbygoogle = window.adsbygoogle || [];
  for (var i = 0; i < places.length; i++) window.adsbygoogle.push({});

  // Google's script is blocked in this browser: leave no empty boxes.
  window.addEventListener('load', function () {
    if (window.adsbygoogle.loaded) return;
    document.querySelectorAll('.ad').forEach(function (box) { box.hidden = true; });
  });

  // Google's consent message comes with the ad script. Its own rules decide who sees it.
  var link = document.querySelector('[data-ad-choices]');
  window.googlefc = window.googlefc || {};
  window.googlefc.callbackQueue = window.googlefc.callbackQueue || [];
  window.googlefc.callbackQueue.push({
    CONSENT_API_READY: function () {
      if (typeof window.__tcfapi !== 'function') return;
      window.__tcfapi('addEventListener', 2, function (data, ok) {
        if (ok && data.gdprApplies) link.parentNode.hidden = false;
      });
    }
  });
  link.addEventListener('click', function (event) {
    event.preventDefault();
    window.googlefc.callbackQueue.push(window.googlefc.showRevocationMessage);
  });
})();
