/* Animación de la portada (escena.css): pasa de escena cuando termina la barra de avance del paso,
   pausa, reanuda y repite. Da dos vueltas y se queda en «Decisión». No se mueve fuera de pantalla;
   con movimiento reducido no arranca: muestra el tablero y los pasos cambian de escena a mano. */
(function () {
  'use strict';

  var demo = document.querySelector('[data-demo]');
  if (!demo) return;
  var VUELTAS = 2;
  var pasos = Array.prototype.slice.call(demo.querySelectorAll('[data-ir]'));
  var orden = pasos.map(function (b) { return b.getAttribute('data-ir'); });
  var control = demo.querySelector('[data-control]');
  var quieto = window.matchMedia('(prefers-reduced-motion: reduce)');
  var vuelta = 1;

  /* corre: avanza sola · pausa: la detuvo la persona · fin: dio sus vueltas · quieta: movimiento reducido */
  var ROTULOS = { corre: ['Pausar', 'pausa'], pausa: ['Reanudar', 'reproducir'], fin: ['Repetir', 'repetir'] };
  function fijar(estado) {
    demo.setAttribute('data-estado', estado);
    control.hidden = estado === 'quieta';
    if (!ROTULOS[estado]) return;
    control.querySelector('span').textContent = ROTULOS[estado][0];
    control.querySelector('use').setAttribute('href', '#i-' + ROTULOS[estado][1]);
  }
  function mostrar(nombre) {
    demo.setAttribute('data-escena', nombre);
    pasos.forEach(function (b) {
      if (b.getAttribute('data-ir') === nombre) b.setAttribute('aria-current', 'step');
      else b.removeAttribute('aria-current');
    });
  }
  function avanzar() {
    var i = orden.indexOf(demo.getAttribute('data-escena')) + 1;
    if (i < orden.length) { mostrar(orden[i]); return; }
    if (vuelta >= VUELTAS) { fijar('fin'); return; }
    vuelta += 1;
    mostrar(orden[0]);
  }

  demo.addEventListener('animationend', function (e) {
    if (e.animationName === 'demo-avance' && demo.getAttribute('data-estado') === 'corre') avanzar();
  });
  pasos.forEach(function (b) {
    b.addEventListener('click', function () {
      mostrar(b.getAttribute('data-ir'));
      if (!quieto.matches) fijar('pausa');
    });
  });
  control.addEventListener('click', function () {
    var estado = demo.getAttribute('data-estado');
    if (estado === 'corre') { fijar('pausa'); return; }
    if (estado === 'fin') { vuelta = 1; mostrar(orden[0]); }
    fijar('corre');
  });

  function segunPreferencia() {
    if (quieto.matches) { mostrar('analisis'); fijar('quieta'); }
    else if (demo.getAttribute('data-estado') === 'quieta') fijar('pausa');
  }
  if (quieto.addEventListener) quieto.addEventListener('change', segunPreferencia);
  segunPreferencia();

  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entradas) {
      demo.setAttribute('data-visible', entradas[entradas.length - 1].isIntersecting ? 'si' : 'no');
    }, { threshold: 0.25 }).observe(demo);
  }
})();
