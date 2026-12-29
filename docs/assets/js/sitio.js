/* Lo común a todas las páginas: menú con desplegable de proyectos, sección activa, cielo del cierre y volver arriba.
   El HTML del menú lo escribe herramientas/generar_bloques.py; aquí solo está el comportamiento. */
(function () {
  'use strict';

  document.documentElement.classList.add('con-js');
  var sinMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)');
  var nav = document.querySelector('.nav');

  /* --- Menú: panel en pantallas angostas y desplegable de proyectos ---
     El desplegable es un botón que muestra una lista de enlaces (patrón «disclosure»): se abre con
     clic, Enter, Espacio o flecha abajo; dentro, las flechas, Inicio y Fin mueven el foco; Escape
     cierra y devuelve el foco al botón; también se cierra al pulsar fuera o al salir con Tab. */
  if (nav) {
    var botonMenu = nav.querySelector('.nav__menu');
    var grupo = nav.querySelector('.nav__grupo');
    var botonGrupo = grupo && grupo.querySelector('.nav__enlace');
    var enlaces = grupo ? Array.prototype.slice.call(grupo.querySelectorAll('.submenu a')) : [];

    var abierto = function (nodo) { return nodo.getAttribute('data-abierto') === 'true'; };
    var fijar = function (nodo, boton, valor) {
      nodo.setAttribute('data-abierto', String(valor));
      boton.setAttribute('aria-expanded', String(valor));
    };
    var cerrarGrupo = function () { if (grupo && abierto(grupo)) fijar(grupo, botonGrupo, false); };
    var cerrarMenu = function () { cerrarGrupo(); if (botonMenu && abierto(nav)) fijar(nav, botonMenu, false); };

    if (botonMenu) {
      botonMenu.addEventListener('click', function () {
        if (abierto(nav)) cerrarMenu(); else fijar(nav, botonMenu, true);
      });
    }
    nav.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', cerrarMenu); });

    if (grupo) {
      botonGrupo.addEventListener('click', function () { fijar(grupo, botonGrupo, !abierto(grupo)); });
      grupo.addEventListener('keydown', function (e) {
        var i = enlaces.indexOf(document.activeElement);
        var destino = null;
        if (e.key === 'ArrowDown') destino = i < 0 ? 0 : (i + 1) % enlaces.length;
        else if (e.key === 'ArrowUp') destino = i < 0 ? enlaces.length - 1 : (i - 1 + enlaces.length) % enlaces.length;
        else if (e.key === 'Home' && i >= 0) destino = 0;
        else if (e.key === 'End' && i >= 0) destino = enlaces.length - 1;
        if (destino === null) return;
        e.preventDefault();
        fijar(grupo, botonGrupo, true);
        enlaces[destino].focus();
      });
      grupo.addEventListener('focusout', function (e) {
        if (e.relatedTarget && !grupo.contains(e.relatedTarget)) cerrarGrupo();
      });
    }

    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (grupo && abierto(grupo)) {
        var dentro = grupo.contains(document.activeElement);
        cerrarGrupo();
        if (dentro) botonGrupo.focus();
      } else if (botonMenu && abierto(nav)) {
        cerrarMenu();
        botonMenu.focus();
      }
    });
    document.addEventListener('pointerdown', function (e) {
      if (!nav.contains(e.target)) cerrarMenu();
      else if (grupo && !grupo.contains(e.target)) cerrarGrupo();
    });
  }

  /* --- Sección activa: marca con aria-current el enlace de la sección que se está leyendo --- */
  function vigilar(contenedor, alCambiar) {
    var pares = [];
    contenedor.querySelectorAll('a[href^="#"]').forEach(function (a) {
      var seccion = document.getElementById(a.getAttribute('href').slice(1));
      if (seccion && a.closest('.submenu') === null) pares.push({ enlace: a, seccion: seccion, id: seccion.id });
    });
    return function (secciones) {
      var limite = window.innerHeight * 0.35;
      var actual = null;
      secciones.forEach(function (s) { if (s.getBoundingClientRect().top <= limite) actual = s.id; });
      var alFinal = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      if (alFinal && secciones.length) actual = secciones[secciones.length - 1].id;
      pares.forEach(function (p) {
        if (p.id === actual) p.enlace.setAttribute('aria-current', 'location');
        else p.enlace.removeAttribute('aria-current');
      });
      if (alCambiar) alCambiar(actual, pares);
    };
  }

  var actualizadores = [];
  var esCaso = document.body.hasAttribute('data-slug');
  var seccionesPagina = Array.prototype.slice.call(document.querySelectorAll('main section[id]'));
  if (nav && !esCaso) {
    var marcarNav = vigilar(nav.querySelector('.nav__lista'), function (actual) {
      if (!grupo) return;
      if (actual === 'proyectos') grupo.setAttribute('data-activo', '');
      else grupo.removeAttribute('data-activo');
    });
    actualizadores.push(function () { marcarNav(seccionesPagina); });
  }
  var subnav = document.querySelector('.subnav__lista');
  if (subnav) {
    var previo = null;
    var marcarSubnav = vigilar(subnav, function (actual, pares) {
      if (actual === previo) return;
      previo = actual;
      if (!actual) subnav.scrollTo({ left: 0 });   // de vuelta en la cabecera del caso
      pares.forEach(function (p) {
        if (p.id !== actual) return;
        var a = p.enlace, izq = a.offsetLeft - subnav.offsetLeft;
        if (izq < subnav.scrollLeft || izq + a.offsetWidth > subnav.scrollLeft + subnav.clientWidth) {
          subnav.scrollTo({ left: Math.max(0, izq - 24), behavior: sinMovimiento.matches ? 'auto' : 'smooth' });
        }
      });
    });
    actualizadores.push(function () { marcarSubnav(seccionesPagina); });
  }

  /* --- Un enlace a contenido plegado (#metodo, #portafolio) lo abre antes de llegar --- */
  function desplegar(ancla) {
    var nodo = ancla.length > 1 ? document.getElementById(ancla.slice(1)) : null;
    var plegado = nodo && nodo.closest('details');
    if (plegado) plegado.open = true;
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (a) desplegar(a.getAttribute('href'));
  });
  window.addEventListener('hashchange', function () { desplegar(location.hash); });
  desplegar(location.hash);

  /* --- Salto a una sección: el tablero se monta después y empuja lo que tiene debajo.
         Mientras la persona no se desplace por su cuenta, la sección pedida se mantiene en su sitio --- */
  var destino = null, reloj = 0;
  function soltar() { destino = null; window.clearTimeout(reloj); }
  function seguir(ancla) {
    soltar();
    var id = '';
    try { id = decodeURIComponent(ancla.slice(1)); } catch (e) { return; }
    destino = id ? document.getElementById(id) : null;
    if (destino) reloj = window.setTimeout(soltar, 15000);
  }
  if ('ResizeObserver' in window) {
    var principal = document.querySelector('main');
    var altoAnterior = principal.offsetHeight;
    new ResizeObserver(function () {
      var alto = principal.offsetHeight;
      if (alto === altoAnterior) return;
      altoAnterior = alto;
      if (destino) destino.scrollIntoView({ block: 'start', behavior: 'instant' });
    }).observe(principal);
    ['wheel', 'touchmove', 'pointerdown', 'keydown'].forEach(function (tipo) {
      window.addEventListener(tipo, soltar, { passive: true, capture: true });
    });
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#"]');
      if (a) seguir(a.getAttribute('href'));
    });
    // Al recargar o volver atrás manda la posición que recuerda el navegador
    var llegada = window.performance && performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
    if (location.hash && (!llegada || llegada.type === 'navigate')) seguir(location.hash);
  }

  /* --- Cierre con el atardecer: los rayos del sol, los astros pequeños y las estrellas se mueven solo con la
         sección a la vista, y se pueden pausar --- */
  var cierre = document.getElementById('contacto');
  var pausaCielo = document.querySelector('[data-pausa-cielo]');
  if (cierre && pausaCielo && !sinMovimiento.matches && 'IntersectionObserver' in window) {
    var cieloVisible = false;
    var cieloPausado = false;
    var fijarCielo = function () {
      cierre.setAttribute('data-cielo', cieloVisible && !cieloPausado ? 'corre' : 'quieto');
    };
    pausaCielo.addEventListener('click', function () {
      cieloPausado = !cieloPausado;
      var rotulo = (cieloPausado ? 'Reanudar' : 'Pausar') + ' el movimiento del fondo';
      pausaCielo.setAttribute('aria-label', rotulo);
      pausaCielo.setAttribute('title', rotulo);
      pausaCielo.querySelector('use').setAttribute('href', cieloPausado ? '#i-reproducir' : '#i-pausa');
      fijarCielo();
    });
    new IntersectionObserver(function (entradas) {
      cieloVisible = entradas[entradas.length - 1].isIntersecting;
      fijarCielo();
    }, { threshold: 0.4 }).observe(cierre);
    fijarCielo();
  }

  /* --- Volver arriba --- */
  var SVG = 'http://www.w3.org/2000/svg';
  var arriba = document.createElement('button');
  arriba.type = 'button';
  arriba.className = 'volver-arriba';
  arriba.setAttribute('aria-label', 'Volver arriba');
  arriba.setAttribute('data-oculto', 'true');
  var icono = document.createElementNS(SVG, 'svg');
  icono.setAttribute('aria-hidden', 'true');
  var uso = document.createElementNS(SVG, 'use');
  uso.setAttribute('href', '#i-arriba');
  icono.appendChild(uso);
  arriba.appendChild(icono);
  arriba.addEventListener('click', function () {
    soltar();
    window.scrollTo({ top: 0, behavior: sinMovimiento.matches ? 'auto' : 'smooth' });
    var marca = document.querySelector('.marca');
    if (marca) marca.focus({ preventScroll: true });
  });
  document.body.appendChild(arriba);
  actualizadores.push(function () {
    arriba.setAttribute('data-oculto', String(window.scrollY < window.innerHeight * 1.2));
  });

  var pendiente = false;
  function actualizar() {
    pendiente = false;
    actualizadores.forEach(function (f) { f(); });
  }
  function pedir() {
    if (pendiente) return;
    pendiente = true;
    window.requestAnimationFrame(actualizar);
  }
  window.addEventListener('scroll', pedir, { passive: true });
  window.addEventListener('resize', pedir);
  actualizar();
})();
