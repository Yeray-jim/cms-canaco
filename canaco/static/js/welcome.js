(function () {
  'use strict';

  var STORAGE_KEY = 'canaco_welcome_cerrada';
  var card = document.getElementById('welcome-card');

  if (!card) return;

  function guardarCierre() {
    try {
      window.localStorage.setItem(STORAGE_KEY, '1');
    } catch (error) {
      return;
    }
  }

  function cerrar() {
    if (card.hidden) return;

    guardarCierre();
    card.classList.add('welcome-card-cerrando');
    window.setTimeout(function () {
      card.hidden = true;
    }, 220);
  }

  var yaCerrada = false;
  try {
    yaCerrada = window.localStorage.getItem(STORAGE_KEY) === '1';
  } catch (error) {
    yaCerrada = false;
  }

  if (yaCerrada) {
    card.hidden = true;
    return;
  }

  card.hidden = false;

  var boton = document.getElementById('welcome-card-close');
  if (boton) {
    boton.addEventListener('click', cerrar);
  }

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && !card.hidden) {
      cerrar();
    }
  });
})();
