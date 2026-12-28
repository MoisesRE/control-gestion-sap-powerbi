/* Cascada «del presupuesto al real» (caso P&L por centros de coste), dibujada desde su propia tabla
   «Ver datos»: la tabla es la fuente y la versión accesible; el SVG es solo la vista (aria-hidden). */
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

  var lienzo = document.querySelector('[data-cascada]');
  var tablaCascada = document.querySelector('[data-cascada-datos]');
  var SVG = 'http://www.w3.org/2000/svg';
  function numero(texto) {
    var limpio = (texto || '').replace(/\s/g, '').replace('−', '-').replace('+', '');
    return limpio === '' ? null : Number(limpio);
  }
  function miles(v, conSigno) {
    var s = Math.abs(v).toLocaleString('es-PE').replace(/,/g, ' ').replace(/\u00a0|\u202f/g, ' ');
    if (v < 0) return '−' + s;
    return (conSigno ? '+' : '') + s;
  }
  /* Rótulos del eje: completos si la columna mide ≥ 100 px; si no, abreviados en una o dos líneas */
  var rotulos = {
    'Resultado presupuestado': [['Presupuesto'], ['Ppto.']],
    'Ingresos': [['Ingresos'], ['Ingresos']],
    'Costo de ventas': [['Costo de ventas'], ['Costo', 'ventas']],
    'Gastos administrativos': [['Administración'], ['Gastos', 'admin.']],
    'Depreciación': [['Depreciación'], ['Deprec.']],
    'Otros ingresos y gastos': [['Otros'], ['Otros']],
    'Resultado real': [['Real'], ['Real']]
  };
  function nodoSvg(etiqueta, attrs) {
    var n = document.createElementNS(SVG, etiqueta);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function filasCascada() {
    var acumulado = 0;
    return Array.prototype.map.call(tablaCascada.tBodies[0].rows, function (tr) {
      var celdas = tr.cells;
      var nombre = tr.cells[0].textContent.trim();
      var total = tr.getAttribute('data-tipo') === 'total';
      var efecto = numero(celdas[3].textContent);
      var desde, hasta;
      if (total) { desde = 0; hasta = efecto; acumulado = efecto; }
      else { desde = acumulado; hasta = acumulado + efecto; acumulado = hasta; }
      return {
        nombre: nombre, rotulo: rotulos[nombre] || [[nombre], [nombre]], total: total, efecto: efecto,
        real: numero(celdas[1].textContent), ppto: numero(celdas[2].textContent),
        desde: desde, hasta: hasta
      };
    });
  }
  function globoPara(globo, d) {
    var lineas = [el('b', { texto: d.nombre })];
    if (d.total) lineas.push(el('span', { texto: 'S/ ' + miles(d.efecto) + ' mil' }));
    else {
      lineas.push(el('span', { texto: 'Efecto en el resultado: ' + miles(d.efecto, true) + ' mil' }));
      lineas.push(el('span', { texto: 'Real ' + miles(d.real) + ' frente a ' + miles(d.ppto) + ' presupuestado' }));
    }
    globo.replaceChildren.apply(globo, lineas);
    globo.hidden = false;
  }

  /* En pantallas angostas la cascada se tumba: una fila por línea del P&L, rótulo completo a la izquierda */
  function dibujarHorizontal(datos, ancho) {
    var izq = 118, der = 58, fila = 34, grosor = 16, arriba = 4;
    var alto = arriba + fila * datos.length + 6;
    var maximo = Math.max.apply(null, datos.map(function (d) { return Math.max(d.desde, d.hasta); }));
    var x = function (v) { return izq + (v / maximo) * (ancho - izq - der); };
    var svg = nodoSvg('svg', { viewBox: '0 0 ' + ancho + ' ' + alto, width: ancho, height: alto, focusable: 'false' });
    var globo = el('div', { class: 'cascada__globo', hidden: true });
    datos.forEach(function (d, i) {
      var y0 = arriba + fila * i, cy = y0 + fila / 2;
      var izqV = Math.min(d.desde, d.hasta), derV = Math.max(d.desde, d.hasta);
      var largo = Math.max(2, x(derV) - x(izqV));
      var tipo = d.total ? 'total' : (d.efecto >= 0 ? 'sube' : 'baja');
      var g = nodoSvg('g', { class: 'cascada__columna', style: '--i:' + i });
      g.appendChild(nodoSvg('rect', { class: 'cascada__zona', x: 0, y: y0 + 1, width: ancho, height: fila - 2, rx: 3 }));
      var rotulo = nodoSvg('text', { class: 'cascada__rotulo', x: izq - 10, y: cy + 4, 'text-anchor': 'end' });
      rotulo.textContent = d.rotulo[0][0];
      g.appendChild(rotulo);
      g.appendChild(nodoSvg('rect', {
        class: 'cascada__barra cascada__barra--' + tipo,
        x: tipo === 'baja' ? x(derV) - largo : x(izqV), y: cy - grosor / 2, width: largo, height: grosor, rx: 2
      }));
      if (i < datos.length - 1) {
        g.appendChild(nodoSvg('line', { class: 'cascada__conector', x1: x(d.hasta), x2: x(d.hasta), y1: cy + grosor / 2, y2: cy + fila - grosor / 2 }));
      }
      var valor = nodoSvg('text', { class: 'cascada__valor' + (d.total ? ' cascada__valor--total' : ''), x: x(derV) + 6, y: cy + 5 });
      valor.textContent = d.total ? miles(d.efecto) : miles(d.efecto, true);
      g.appendChild(valor);
      g.addEventListener('pointerenter', function () {
        globoPara(globo, d);
        globo.style.left = Math.max(0, ancho - globo.offsetWidth) / 2 + 'px';
        globo.style.top = (y0 + fila + 2) + 'px';
      });
      g.addEventListener('pointerleave', function () { globo.hidden = true; });
      svg.appendChild(g);
    });
    svg.appendChild(nodoSvg('line', { class: 'cascada__base', x1: x(0), x2: x(0), y1: 0, y2: alto }));
    return [svg, globo];
  }

  function dibujarCascada(trazar) {
    var datos = filasCascada();
    var ancho = Math.max(280, Math.round(lienzo.clientWidth));
    var angosto = ancho < 480;
    lienzo.setAttribute('data-orientacion', angosto ? 'h' : 'v');
    if (trazar) lienzo.setAttribute('data-trazar', '');
    else lienzo.removeAttribute('data-trazar');
    if (angosto) { lienzo.replaceChildren.apply(lienzo, dibujarHorizontal(datos, ancho)); return; }
    var izq = 44;
    var banda = (ancho - izq - 4) / datos.length;
    var abreviar = banda < 100;
    var alto = 300;
    var m = { arriba: 24, abajo: abreviar ? 44 : 30, izq: izq, der: 4 };
    var w = ancho - m.izq - m.der, h = alto - m.arriba - m.abajo;
    var maximo = Math.ceil(Math.max.apply(null, datos.map(function (d) { return Math.max(d.desde, d.hasta); })) / 2000) * 2000;
    var y = function (v) { return m.arriba + h - (v / maximo) * h; };
    var barra = Math.min(64, banda * 0.56);

    var svg = nodoSvg('svg', { viewBox: '0 0 ' + ancho + ' ' + alto, width: ancho, height: alto, focusable: 'false' });
    var rejilla = nodoSvg('g', { class: 'cascada__rejilla' });
    for (var v = 0; v <= maximo; v += 2000) {
      if (v > 0) rejilla.appendChild(nodoSvg('line', { x1: m.izq, x2: ancho - m.der, y1: y(v), y2: y(v) }));
      var t = nodoSvg('text', { x: m.izq - 8, y: y(v) + 4, 'text-anchor': 'end', class: 'cascada__eje' });
      t.textContent = miles(v);
      rejilla.appendChild(t);
    }
    svg.appendChild(rejilla);

    var globo = el('div', { class: 'cascada__globo', hidden: true });
    datos.forEach(function (d, i) {
      var x0 = m.izq + banda * i;
      var cx = x0 + banda / 2;
      var arriba = Math.max(d.desde, d.hasta), abajo = Math.min(d.desde, d.hasta);
      var altoBarra = Math.max(2, y(abajo) - y(arriba));
      var tipo = d.total ? 'total' : (d.efecto >= 0 ? 'sube' : 'baja');
      var g = nodoSvg('g', { class: 'cascada__columna', style: '--i:' + i });
      g.appendChild(nodoSvg('rect', { class: 'cascada__zona', x: x0 + 1, y: m.arriba - 18, width: banda - 2, height: h + 18 + m.abajo - 4, rx: 3 }));
      g.appendChild(nodoSvg('rect', {
        class: 'cascada__barra cascada__barra--' + tipo, x: cx - barra / 2,
        y: tipo === 'baja' ? y(arriba) : y(arriba) + (y(abajo) - y(arriba)) - altoBarra,
        width: barra, height: altoBarra, rx: 2
      }));
      if (i < datos.length - 1) {
        var nivel = y(d.hasta);
        g.appendChild(nodoSvg('line', { class: 'cascada__conector', x1: cx + barra / 2, x2: cx + banda - barra / 2, y1: nivel, y2: nivel }));
      }
      var valor = nodoSvg('text', {
        class: 'cascada__valor' + (d.total ? ' cascada__valor--total' : ''),
        x: cx, y: y(arriba) - 7, 'text-anchor': 'middle'
      });
      valor.textContent = d.total ? miles(d.efecto) : miles(d.efecto, true);
      g.appendChild(valor);
      var rotulo = nodoSvg('text', { class: 'cascada__rotulo', x: cx, y: m.arriba + h + 18, 'text-anchor': 'middle' });
      d.rotulo[abreviar ? 1 : 0].forEach(function (linea, k) {
        var ts = nodoSvg('tspan', { x: cx, dy: k ? 14 : 0 });
        ts.textContent = linea;
        rotulo.appendChild(ts);
      });
      g.appendChild(rotulo);

      g.addEventListener('pointerenter', function () {
        globoPara(globo, d);
        var izquierda = Math.min(Math.max(0, cx - globo.offsetWidth / 2), ancho - globo.offsetWidth);
        globo.style.left = izquierda + 'px';
        globo.style.top = Math.max(0, y(arriba) - globo.offsetHeight - 30) + 'px';
      });
      g.addEventListener('pointerleave', function () { globo.hidden = true; });
      svg.appendChild(g);
    });
    svg.appendChild(nodoSvg('line', { class: 'cascada__base', x1: m.izq, x2: ancho - m.der, y1: y(0), y2: y(0) }));

    lienzo.replaceChildren(svg, globo);
  }
  if (lienzo && tablaCascada) {
    dibujarCascada(false);
    /* Se traza la primera vez que se ve; antes de eso ya está dibujada, por si alguien imprime */
    if (!sinMovimiento && 'IntersectionObserver' in window) {
      var vigia = new IntersectionObserver(function (entradas) {
        if (!entradas.some(function (e) { return e.isIntersecting; })) return;
        vigia.disconnect();
        dibujarCascada(true);
      }, { threshold: 0.35 });
      vigia.observe(lienzo);
    }
    var anchoPrevio = lienzo.clientWidth;
    if ('ResizeObserver' in window) {
      new ResizeObserver(function () {
        if (Math.abs(lienzo.clientWidth - anchoPrevio) < 8) return;
        anchoPrevio = lienzo.clientWidth;
        dibujarCascada(false);   /* al cambiar de tamaño se redibuja sin volver a animar */
      }).observe(lienzo);
    }
  }
})();
