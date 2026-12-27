/*
 * Softcard - the checkout page (/checkout), where every payment is completed.
 *
 * The server decides what is being paid for and writes the options for
 * Paddle.Checkout.open() into #checkout-data. This script opens Paddle's
 * window and switches between the steps of the page ([data-step]):
 *
 *   pay    the order, with the pay button
 *   wait   Paddle took the payment; polls until the webhook has arrived. If that
 *          takes long, the server asks Paddle (POST /api/checkout/confirm)
 *   done   confirmed
 *   late   the webhook is taking long: nothing to do but wait
 *
 * Links made by Paddle (?_ptxn=txn_...) are opened by Paddle.js itself as soon
 * as it is initialized. They have nothing to poll: pay is followed by done.
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var dataEl = document.getElementById('checkout-data');
  if (!dataEl) return;                      // nothing to pay
  var cfg = JSON.parse(dataEl.textContent);
  var button = document.getElementById('checkout-pay');
  var completed = false;
  var ASK_PADDLE = [4, 9, 16, 30, 60, 110];       // at which tries, one every 2 seconds

  function show(step) {
    document.querySelectorAll('[data-step]').forEach(function (el) {
      el.hidden = el.getAttribute('data-step') !== step;
    });
    window.scrollTo(0, 0);
  }

  function waitForWebhook(transaction) {
    show('wait');
    var tries = 0;
    var timer = setInterval(async function () {
      tries += 1;
      if (transaction && ASK_PADDLE.indexOf(tries) !== -1) {
        QC.api('POST', '/api/checkout/confirm', { transaction: transaction }).catch(function () { /* the webhook can still come */ });
      }
      try {
        var url = cfg.poll.url;
        if (cfg.poll.txn) url += '?txn=' + encodeURIComponent(transaction || '');
        var res = await QC.api('GET', url);
        if (res[cfg.poll.key]) {
          clearInterval(timer);
          try { window.Paddle.Checkout.close(); } catch (e) { /* not loaded or already closed */ }
          show('done');
          return;
        }
      } catch (e) { /* keep trying */ }
      if (tries === 45) show('late');
      if (tries >= 150) clearInterval(timer);      // five minutes
    }, 2000);
  }

  function complete(transaction) {
    if (completed) return;
    completed = true;
    if (!cfg.poll) { show('done'); return; }
    // Reloading the page must not offer to pay again (see billing.checkout_page).
    var url = new URL(window.location.href);
    url.searchParams.set('paid', '1');
    if (transaction) url.searchParams.set('txn', transaction);
    history.replaceState(null, '', url.pathname + url.search);
    waitForWebhook(transaction);
  }

  if (cfg.poll && /[?&]paid=1(&|$)/.test(window.location.search)) {
    completed = true;
    waitForWebhook(new URL(window.location.href).searchParams.get('txn'));
    return;
  }

  if (!window.Paddle) {                     // blocked, or Paddle could not be reached
    document.getElementById('checkout-blocked').hidden = false;
    button.hidden = true;
    return;
  }

  var settings = Object.assign({ displayMode: 'overlay', theme: 'light', locale: 'en' }, cfg.open.settings);
  if (cfg.environment === 'sandbox') window.Paddle.Environment.set('sandbox');
  window.Paddle.Initialize({
    token: cfg.token,
    checkout: { settings: settings },
    eventCallback: function (event) {
      if (event && event.name === 'checkout.completed') complete(event.data && event.data.transaction_id);
    }
  });
  button.disabled = false;
  button.addEventListener('click', function () {
    window.Paddle.Checkout.open(Object.assign({}, cfg.open, { settings: settings }));
  });
})();
