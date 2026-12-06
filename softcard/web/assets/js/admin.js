/* Softcard admin panel: confirmations and the mobile menu. No inline scripts (CSP). */
(function () {
  'use strict';

  document.addEventListener('submit', function (event) {
    var button = event.submitter;
    var message = (button && button.getAttribute('data-confirm')) ||
      event.target.getAttribute('data-confirm');
    if (message && !window.confirm(message)) event.preventDefault();
  });

  var toggle = document.querySelector('[data-nav-toggle]');
  if (toggle) {
    var nav = document.getElementById(toggle.getAttribute('aria-controls'));
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // File inputs with a size limit (the sponsor logo): say so before uploading.
  document.querySelectorAll('input[type="file"][data-max-bytes]').forEach(function (input) {
    input.addEventListener('change', function () {
      var file = input.files && input.files[0];
      var max = parseInt(input.getAttribute('data-max-bytes'), 10);
      input.setCustomValidity(file && file.size > max ? input.getAttribute('data-too-large') : '');
      if (file && file.size > max) input.reportValidity();
    });
  });
})();
