/* Hub: menú móvil, fecha del CV y filas de proyectos desde assets/proyectos.json */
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

  /* --- Menú en pantallas angostas --- */
  var nav = document.querySelector('.nav');
  var botonMenu = nav && nav.querySelector('.nav__menu');
  function fijarMenu(abierto) {
    nav.setAttribute('data-abierto', String(abierto));
    botonMenu.setAttribute('aria-expanded', String(abierto));
  }
  if (botonMenu) {
    botonMenu.addEventListener('click', function () {
      fijarMenu(nav.getAttribute('data-abierto') !== 'true');
    });
    nav.querySelectorAll('.nav__lista a').forEach(function (a) {
      a.addEventListener('click', function () { fijarMenu(false); });
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.getAttribute('data-abierto') === 'true') {
        fijarMenu(false);
        botonMenu.focus();
      }
    });
  }

  /* --- Fecha del CV (la escribe herramientas/actualizar_cv.ps1) --- */
  leerJSON('assets/cv.json').then(function (cv) {
    if (cv.mes) {
      document.querySelectorAll('[data-cv-fecha]').forEach(function (n) {
        n.textContent = 'CV actualizado: ' + cv.mes;
      });
    }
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

  /* --- Proyectos --- */
  var lista = document.getElementById('lista-casos');
  if (!lista) return;

  function medio(p) {
    var m = p.media || {};
    if (m.video_mp4 || m.video_webm) {
      var video = el('video', {
        muted: true, loop: true, playsinline: true, preload: 'none',
        poster: m.poster, 'aria-hidden': 'true'
      });
      video.muted = true;
      if (m.video_webm) video.appendChild(el('source', { src: m.video_webm, type: 'video/webm' }));
      if (m.video_mp4) video.appendChild(el('source', { src: m.video_mp4, type: 'video/mp4' }));
      return el('div', { class: 'caso__medio' }, [video]);
    }
    if (m.poster) {
      return el('div', { class: 'caso__medio' }, [
        el('img', { src: m.poster, alt: '', loading: 'lazy', width: '1600', height: '1000' })
      ]);
    }
    return el('div', { class: 'caso__medio caso__medio--vacio', 'aria-hidden': 'true' }, [
      el('strong', { texto: 'Animación del tablero' }),
      el('span', { texto: 'Se publica junto con la página del caso' })
    ]);
  }

  /* Las animaciones arrancan solas en cuanto se ven (y se pausan al salir de pantalla).
     preload="none": un vídeo no se descarga hasta que entra en pantalla, así la carga inicial
     no pasa de 3 MB. Sin animación si el sistema pide movimiento reducido o ahorro de datos. */
  var ahorroDatos = !!(navigator.connection && navigator.connection.saveData);
  var vigiaVideos = (!sinMovimiento && !ahorroDatos && 'IntersectionObserver' in window)
    ? new IntersectionObserver(function (entradas) {
        entradas.forEach(function (e) {
          if (e.isIntersecting) e.target.play().catch(function () {});
          else e.target.pause();
        });
      }, { threshold: 0.3 })
    : null;
  function observarVideo(video) {
    if (vigiaVideos) vigiaVideos.observe(video);
  }

  function fila(p) {
    var publicado = p.estado === 'publicado';
    var url = 'proyectos/' + p.slug + '/';

    var meta = el('p', { class: 'caso__meta' }, [
      el('span', { class: 'chip chip--sector', texto: p.sector }),
      p.empresa_ficticia ? el('span', { texto: 'Empresa ficticia: ' + p.empresa_ficticia }) : null
    ]);

    var titulo = el('h3', { class: 'caso__titulo' }, [
      publicado ? el('a', { href: url, texto: p.titulo }) : p.titulo
    ]);

    var cifras = el('dl', { class: 'caso__cifras' }, (p.cifras || []).slice(0, 2).map(function (c) {
      return el('div', {}, [
        el('dt', { texto: c.etiqueta }),
        el('dd', {}, [el('span', { class: 'cifra', texto: c.valor })])
      ]);
    }));

    var stack = el('ul', { class: 'chips', 'aria-label': 'Herramientas' }, (p.stack || []).map(function (s) {
      return el('li', { class: 'chip', texto: s });
    }));

    var pie = el('div', { class: 'caso__pie' }, [
      publicado
        ? el('a', { class: 'boton', href: url, texto: 'Ver el caso' })
        : el('p', { class: 'caso__estado', texto: 'Página del caso en preparación' }),
      stack
    ]);

    var articulo = el('article', { class: 'caso', 'data-slug': p.slug }, [
      medio(p),
      el('div', {}, [meta, titulo, el('p', { class: 'caso__pregunta', texto: p.pregunta }), cifras, pie])
    ]);

    var video = articulo.querySelector('video');
    if (video) observarVideo(video);
    return articulo;
  }

  leerJSON('assets/proyectos.json').then(function (datos) {
    var proyectos = (datos.proyectos || []).slice().sort(function (a, b) { return a.orden - b.orden; });
    lista.replaceChildren.apply(lista, proyectos.map(fila));
  }).catch(function () {
    var local = location.protocol === 'file:';
    lista.replaceChildren(el('p', {
      class: 'casos__error',
      texto: local
        ? 'La lista de proyectos no carga al abrir el archivo con doble clic. Sirve la carpeta docs con un servidor local (por ejemplo, python -m http.server) y abre http://localhost:8000.'
        : 'No se pudo cargar la lista de proyectos. Vuelve a cargar la página en unos segundos.'
    }));
  });
})();
