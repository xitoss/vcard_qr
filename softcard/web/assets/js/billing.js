/*
 * Softcard - "Manage subscription" on the account page: opens Paddle's
 * customer portal. Payments themselves are made on /checkout (checkout.js).
 */
(function () {
  'use strict';
  var QC = window.Softcard;
  var portal = document.getElementById('billing-portal');
  if (!portal) return;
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
})();
