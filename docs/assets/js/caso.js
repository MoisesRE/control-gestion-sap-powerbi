/* Página de caso: menú móvil, animación en bucle, cifras de control y siguiente caso.
   El tablero se monta solo (assets/js/tablero/tablero.js). Documentación: DISENO.md */
(function () {
  'use strict';

  var sinMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)');

  function el(etiqueta, atributos, hijos) {
    var nodo = document.createElement(etiqueta);
    Object.keys(atributos || {}).forEach(function (k) {
      var v = atributos[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'texto') nodo.textContent = v;
      else nodo.setAttribute(k, v === true ? '' : v);
    });
    (hijos || []).forEach(function (h) { if (h) nodo.appendChild(typeof h === 'string' ? document.createTextNode(h) : h); });
    return nodo;
  }

  /* --- Menú en pantallas angostas (igual que el hub) --- */
  var nav = document.querySelector('.nav');
  var botonMenu = nav && nav.querySelector('.nav__menu');
  function fijarMenu(abierto) {
    nav.setAttribute('data-abierto', String(abierto));
    botonMenu.setAttribute('aria-expanded', String(abierto));
  }
  if (botonMenu) {
    botonMenu.addEventListener('click', function () { fijarMenu(nav.getAttribute('data-abierto') !== 'true'); });
    nav.querySelectorAll('.nav__lista a').forEach(function (a) { a.addEventListener('click', function () { fijarMenu(false); }); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.getAttribute('data-abierto') === 'true') { fijarMenu(false); botonMenu.focus(); }
    });
  }

  /* --- Animación en bucle: data-video-mp4 / data-video-webm / data-poster en .caso-medio ---
     Corre sola, en silencio, solo mientras se ve. Con movimiento reducido muestra el póster y un botón. */
  var medio = document.querySelector('.caso-medio[data-video-mp4], .caso-medio[data-video-webm]');
  if (medio && (medio.dataset.videoMp4 || medio.dataset.videoWebm)) {
    var ahorroDatos = !!(navigator.connection && navigator.connection.saveData);
    var video = el('video', { muted: true, loop: true, playsinline: true, preload: 'none', poster: medio.dataset.poster || null, 'aria-hidden': 'true' });
    video.muted = true;
    if (medio.dataset.videoWebm) video.appendChild(el('source', { src: medio.dataset.videoWebm, type: 'video/webm' }));
    if (medio.dataset.videoMp4) video.appendChild(el('source', { src: medio.dataset.videoMp4, type: 'video/mp4' }));
    var boton = el('button', { type: 'button', class: 'boton boton--compacto caso-medio__control', texto: 'Reproducir la animación' });
    medio.classList.remove('caso-medio--vacio');
    medio.replaceChildren(video, boton);
    var reproducir = function () { video.play().catch(function () {}); };
    var actualizarBoton = function () {
      boton.hidden = !sinMovimiento.matches && !ahorroDatos;
      boton.textContent = video.paused ? 'Reproducir la animación' : 'Pausar la animación';
    };
    boton.addEventListener('click', function () { if (video.paused) reproducir(); else video.pause(); });
    video.addEventListener('play', actualizarBoton);
    video.addEventListener('pause', actualizarBoton);
    actualizarBoton();
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entradas) {
        entradas.forEach(function (e) {
          if (e.isIntersecting && !sinMovimiento.matches && !ahorroDatos) reproducir();
          else if (!e.isIntersecting) video.pause();
        });
      }, { threshold: 0.35 }).observe(medio);
    } else if (!sinMovimiento.matches && !ahorroDatos) {
      reproducir();
    }
  }

  /* --- Cifras de control: el tablero las recalcula y esta tabla las muestra --- */
  var tablaControl = document.querySelector('[data-controles-tabla]');
  var resumenControl = document.querySelector('[data-controles-resumen]');
  document.addEventListener('tablero:control', function (e) {
    if (!tablaControl) return;
    var r = e.detail.resultados;
    var malas = r.filter(function (x) { return !x.ok; }).length;
    var cuerpo = tablaControl.querySelector('tbody');
    cuerpo.replaceChildren.apply(cuerpo, r.map(function (x) {
      return el('tr', {}, [
        el('th', { scope: 'row' }, [x.etiqueta, el('small', { class: 'control__fuente', texto: x.fuente })]),
        el('td', { class: 'num', texto: x.esperadoTexto }),
        el('td', { class: 'num', texto: x.obtenidoTexto }),
        el('td', {}, [el('span', { class: 'semaforo semaforo--' + (x.ok ? 'bueno' : 'malo'), texto: x.ok ? 'Cuadra' : 'No cuadra' })])
      ]);
    }));
    if (resumenControl) {
      resumenControl.textContent = malas
        ? malas + ' de ' + r.length + ' cifras no cuadran: el tablero no está listo para publicarse.'
        : 'Las ' + r.length + ' cifras cuadran: el navegador las recalculó con los datos publicados al cargar esta página.';
    }
  });

  /* Si el lector salta directo a «Controles», carga los datos sin esperar a ver el tablero */
  var tablero = document.querySelector('[data-tablero]');
  if (tablaControl && tablero && 'IntersectionObserver' in window) {
    var cerca = new IntersectionObserver(function (entradas) {
      if (entradas.some(function (x) { return x.isIntersecting; }) && tablero._tablero) {
        cerca.disconnect();
        tablero._tablero.preparar().catch(function () {});
      }
    }, { rootMargin: '400px 0px' });
    cerca.observe(tablaControl);
  }

  /* --- Siguiente caso, desde assets/proyectos.json --- */
  var siguiente = document.querySelector('[data-siguiente]');
  var actual = document.body.getAttribute('data-slug');
  if (siguiente) {
    fetch('../../assets/proyectos.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : Promise.reject(); }).then(function (datos) {
      var lista = (datos.proyectos || []).filter(function (p) { return p.estado === 'publicado'; })
        .sort(function (a, b) { return a.orden - b.orden; });
      var i = lista.map(function (p) { return p.slug; }).indexOf(actual);
      var otro = i >= 0 ? (lista.length > 1 ? lista[(i + 1) % lista.length] : null) : lista[0];
      if (!otro) return;   // sin otro caso publicado se queda el enlace a todos los proyectos
      siguiente.replaceChildren(
        el('p', { class: 'caso-siguiente__etiqueta', texto: 'Siguiente caso' }),
        el('a', { class: 'caso-siguiente__enlace', href: '../' + otro.slug + '/', texto: otro.titulo }),
        el('p', { class: 'caso-siguiente__pregunta', texto: otro.pregunta })
      );
    }).catch(function () { /* se queda el enlace a todos los proyectos */ });
  }
})();
