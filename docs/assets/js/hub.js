/* Hub: datos del CV, cadena del método y búsqueda de proyectos.
   Las tarjetas ya vienen en el HTML (herramientas/generar_bloques.py); el menú está en sitio.js
   y la animación de la portada, en escena.js. */
(function () {
  'use strict';

  var sinMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* --- Utilidad: crear nodos sin innerHTML (los textos vienen de JSON) --- */
  function el(etiqueta, atributos, hijos) {
    var nodo = document.createElement(etiqueta);
    Object.keys(atributos || {}).forEach(function (clave) {
      var valor = atributos[clave];
      if (valor === null || valor === undefined || valor === false) return;
      if (clave === 'texto') nodo.textContent = valor;
      else nodo.setAttribute(clave, valor === true ? '' : valor);
    });
    (hijos || []).forEach(function (hijo) {
      if (hijo) nodo.appendChild(typeof hijo === 'string' ? document.createTextNode(hijo) : hijo);
    });
    return nodo;
  }

  function leerJSON(ruta) {
    return fetch(ruta, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(ruta + ': HTTP ' + r.status);
      return r.json();
    });
  }

  /* --- Datos del CV junto a su enlace (los escribe herramientas/actualizar_cv.ps1) --- */
  leerJSON('assets/cv.json').then(function (cv) {
    var detalle = ['PDF'];
    if (cv.paginas) detalle.push(cv.paginas + (cv.paginas === 1 ? ' página' : ' páginas'));
    if (cv.bytes) detalle.push(Math.round(cv.bytes / 1024) + ' KB');
    if (cv.mes) detalle.push('actualizado en ' + cv.mes);
    document.querySelectorAll('[data-cv-detalle]').forEach(function (n) {
      n.textContent = detalle.join(', ');
    });
  }).catch(function () { /* sin cv.json el botón del CV sigue funcionando */ });

  /* --- Método: la cadena de control se traza una sola vez al entrar en pantalla --- */
  var cadena = document.querySelector('[data-cadena]');
  if (cadena && !sinMovimiento && 'IntersectionObserver' in window) {
    cadena.setAttribute('data-cadena', 'espera');
    var vigiaCadena = new IntersectionObserver(function (entradas) {
      if (!entradas.some(function (e) { return e.isIntersecting; })) return;
      vigiaCadena.disconnect();
      requestAnimationFrame(function () { cadena.setAttribute('data-cadena', 'visto'); });
    }, { threshold: 0.45 });
    vigiaCadena.observe(cadena);
  }

  /* --- Proyectos: búsqueda por palabra y filtro por categoría ---
     El texto donde se busca viene en data-busca, ya en minúsculas y sin tildes. */
  var lista = document.getElementById('lista-casos');
  if (!lista) return;
  var tarjetas = Array.prototype.slice.call(lista.querySelectorAll('.tarjeta'));
  var repositorio = lista.querySelector('[data-repositorio]');
  var buscador = document.querySelector('[data-buscador]');
  var sinResultados = document.querySelector('[data-sin-resultados]');

  if (buscador) {
    var campo = buscador.querySelector('input');
    var filtros = Array.prototype.slice.call(buscador.querySelectorAll('.filtro'));
    var cuenta = buscador.querySelector('[data-cuenta]');
    var categoria = '';
    var normalizar = function (t) {
      return t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
    };
    var filtrar = function () {
      var palabras = normalizar(campo.value).split(/\s+/).filter(Boolean);
      var visibles = 0;
      tarjetas.forEach(function (t) {
        var texto = t.getAttribute('data-busca');
        var si = (!categoria || t.getAttribute('data-categoria') === categoria) &&
          palabras.every(function (p) { return texto.indexOf(p) >= 0; });
        t.hidden = !si;
        if (si) visibles += 1;
      });
      var filtrando = !!(categoria || palabras.length);
      if (repositorio) repositorio.hidden = filtrando;
      sinResultados.hidden = visibles > 0;
      cuenta.textContent = filtrando ? visibles + ' de ' + tarjetas.length + (visibles === 1 && tarjetas.length === 1 ? ' proyecto' : ' proyectos') : '';
    };
    var elegir = function (valor) {
      categoria = valor;
      filtros.forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-categoria') === valor)); });
      filtrar();
    };
    buscador.hidden = false;
    buscador.addEventListener('submit', function (e) { e.preventDefault(); });
    campo.addEventListener('input', filtrar);
    filtros.forEach(function (b) { b.addEventListener('click', function () { elegir(b.getAttribute('data-categoria')); }); });
    sinResultados.querySelector('[data-limpiar]').addEventListener('click', function () {
      campo.value = '';
      elegir('');
      campo.focus();
    });
    /* Un enlace a #caso-<slug> siempre debe encontrar su tarjeta, aunque haya un filtro puesto */
    window.addEventListener('hashchange', function () {
      var destino = tarjetas.filter(function (t) { return '#' + t.id === location.hash; })[0];
      if (!destino || !destino.hidden) return;
      campo.value = '';
      elegir('');
      destino.scrollIntoView();
    });
    if (campo.value) filtrar();   // el navegador puede restaurar el texto al volver atrás
  }

  /* --- Vista previa en movimiento: el recorrido del tablero, solo al pasar el cursor.
     No se descarga nada antes; sin animación con movimiento reducido o ahorro de datos. */
  var ahorroDatos = !!(navigator.connection && navigator.connection.saveData);
  var conCursor = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  if (conCursor && !sinMovimiento && !ahorroDatos) {
    tarjetas.forEach(function (t) {
      var vista = t.querySelector('.tarjeta__vista[data-video]');
      if (!vista) return;
      var espera = null, video = null;
      t.addEventListener('pointerenter', function () {
        espera = setTimeout(function () {
          if (!video) {
            video = el('video', { muted: true, loop: true, playsinline: true, preload: 'auto', 'aria-hidden': 'true', src: vista.getAttribute('data-video') });
            video.muted = true;
            video.addEventListener('playing', function () { video.setAttribute('data-listo', ''); });
            vista.appendChild(video);
          }
          video.play().catch(function () {});
        }, 250);
      });
      t.addEventListener('pointerleave', function () {
        clearTimeout(espera);
        if (video) { video.pause(); video.removeAttribute('data-listo'); }
      });
    });
  }
})();
