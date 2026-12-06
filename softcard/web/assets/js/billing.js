/*
 * Softcard - Premium checkout (Paddle.js overlay) and the billing portal link.
 *
 * Paddle collects the payment; the server learns about the subscription from
 * Paddle's webhook a few seconds later. After checkout.completed this page
 * polls /api/account/plan until the account is Premium, then reloads.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var $ = function (id) { return document.getElementById(id); };

  if (/[?&]upgraded=1/.test(window.location.search)) {
    QC.toast('Welcome to Premium! Every premium feature is now unlocked.');
    history.replaceState(null, '', '/account#plan');
  }

  var portal = $('billing-portal');
  if (portal) {
    portal.addEventListener('click', function () {
      QC.busy(portal, async function () {
        try {
          var res = await QC.api('POST', '/api/account/billing-portal', {});
          window.location.assign(res.url);
          await new Promise(function () {});
        } catch (err) {
          QC.toast(err.message, 'error');
        }
      });
    });
  }

  var dataEl = $('checkout-data');
  if (!dataEl) return;
  var cfg = JSON.parse(dataEl.textContent);
  var buttons = document.querySelectorAll('[data-checkout]');
  var polling = false;

  function waitForPremium() {
    if (polling) return;
    polling = true;
    $('checkout-wait').hidden = false;
    var tries = 0;
    var timer = setInterval(async function () {
      tries += 1;
      try {
        var res = await QC.api('GET', '/api/account/plan');
        if (res.premium) {
          clearInterval(timer);
          try { window.Paddle.Checkout.close(); } catch (e) { /* already closed */ }
          window.location.replace('/account?upgraded=1');
          return;
        }
      } catch (e) { /* keep trying */ }
      if (tries >= 45) {
        clearInterval(timer);
        $('checkout-wait').querySelector('span').textContent =
          'Your payment went through. Premium can take a minute to activate: refresh this page shortly.';
      }
    }, 2000);
  }

  if (!window.Paddle) {
    buttons.forEach(function (btn) {
      btn.disabled = false;
      btn.addEventListener('click', function () {
        QC.toast('The payment form could not load. Disable any ad or script blocker for this site and reload the page.', 'error');
      });
    });
    return;
  }

  if (cfg.environment === 'sandbox') window.Paddle.Environment.set('sandbox');
  window.Paddle.Initialize({
    token: cfg.token,
    eventCallback: function (event) {
      if (event && event.name === 'checkout.completed') waitForPremium();
    }
  });

  buttons.forEach(function (btn) {
    btn.disabled = false;
    btn.addEventListener('click', function () {
      window.Paddle.Checkout.open({
        items: [{ priceId: cfg.prices[btn.getAttribute('data-checkout')], quantity: 1 }],
        customer: { email: cfg.email },
        customData: { user_id: cfg.user_id },
        settings: { displayMode: 'overlay', theme: 'light', locale: 'en', allowLogout: false }
      });
    });
  });
})();
