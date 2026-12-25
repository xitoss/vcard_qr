/*
 * Softcard - the guest's event card (/e/pass?t=...): draws it in the shape of a
 * phone screen, and saves it as a picture to keep on the phone (event-card.js).
 */
(function () {
  'use strict';
  var EC = window.Softcard.eventCard;
  var data = JSON.parse(document.getElementById('card-data').textContent);
  var canvas = document.getElementById('pass-canvas');
  var error = document.getElementById('pass-error');
  var images = { logo: null };
  var btn = document.getElementById('pass-png');

  EC.loadImage(data.logo).then(function (logo) {
    images.logo = logo;
    EC.show(canvas, data, images);
  });
  btn.addEventListener('click', async function () {
    if (btn.disabled) return;
    btn.disabled = true;
    error.hidden = true;
    try {
      EC.save(await EC.png(data, images), data.file + '-card.png');
    } catch (e) {
      error.textContent = e.message || 'Could not create the picture.';
      error.hidden = false;
    }
    btn.disabled = false;
  });
})();
