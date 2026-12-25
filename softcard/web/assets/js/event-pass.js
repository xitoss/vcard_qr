/*
 * Softcard - the guest's event card (/e/pass?t=...): draws it, and saves it as a
 * picture or as a PDF to print (event-card.js).
 */
(function () {
  'use strict';
  var EC = window.Softcard.eventCard;
  var data = JSON.parse(document.getElementById('card-data').textContent);
  var canvas = document.getElementById('pass-canvas');
  var error = document.getElementById('pass-error');
  var images = { logo: null };

  function show(message) { error.textContent = message; error.hidden = !message; }

  function render() {
    var scale = 2;
    canvas.width = EC.W * scale;
    canvas.height = EC.H * scale;
    var ctx = canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    EC.draw(ctx, data, 'front', images);
  }

  function button(id, make, name) {
    var btn = document.getElementById(id);
    btn.addEventListener('click', async function () {
      if (btn.disabled) return;
      btn.disabled = true;
      show('');
      try { EC.save(await make(data, images), name); } catch (e) { show(e.message || 'Could not create the file.'); }
      btn.disabled = false;
    });
  }

  EC.loadImage(data.logo).then(function (logo) {
    images.logo = logo;
    render();
  });
  button('pass-png', EC.png, data.file + '-card.png');
  button('pass-pdf', EC.pdf, data.file + '-card.pdf');
})();
