/* =========================================================================
   Tablero: montaje en la página (DOM, segmentadores, filtrado cruzado,
   KPI, tabla con semáforo, pestañas de página y carga diferida de ECharts).
   Requiere modelo.js y visuales.js antes que este archivo.
   Uso: <div class="tablero" data-tablero="tablero.json"></div>. API en LEEME.md.
   ========================================================================= */
(function (raiz) {
  'use strict';
  var T = raiz.Tablero = raiz.Tablero || {};
  var M = T.modelo;
  var V = T.visuales;
  if (!M || !V) { console.error('Tablero: carga modelo.js y visuales.js antes de tablero.js'); return; }

  var guion = document.currentScript;
  var RUTA_ECHARTS = guion ? new URL('../../vendor/echarts-5.6.0.min.js', guion.src).href : null;
  var ALTOS = { s: 220, m: 300, l: 380 };
  var preferencia = raiz.matchMedia ? raiz.matchMedia('(prefers-reduced-motion: reduce)') : null;
  var contador = 0;

  /* --- Utilidades DOM (los textos vienen de JSON: nunca innerHTML) --- */
  function el(etiqueta, atributos, hijos) {
    var nodo = document.createElement(etiqueta);
    Object.keys(atributos || {}).forEach(function (k) {
      var v = atributos[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'texto') nodo.textContent = v;
      else if (k === 'clase') nodo.className = v;
      else nodo.setAttribute(k, v === true ? '' : v);
    });
    (hijos || []).forEach(function (h) {
      if (h !== null && h !== undefined && h !== false) nodo.appendChild(typeof h === 'string' ? document.createTextNode(h) : h);
    });
    return nodo;
  }
  var SVG = 'http://www.w3.org/2000/svg';
  function svg(etiqueta, atributos, hijos) {
    var nodo = document.createElementNS(SVG, etiqueta);
    Object.keys(atributos || {}).forEach(function (k) { nodo.setAttribute(k, atributos[k]); });
    (hijos || []).forEach(function (h) { nodo.appendChild(h); });
    return nodo;
  }
  function leerJSON(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(url + ': HTTP ' + r.status);
      return r.json();
    });
  }
  var cargaEcharts = null;
  function cargarEcharts(url) {
    if (raiz.echarts) return Promise.resolve(raiz.echarts);
    if (!cargaEcharts) {
      cargaEcharts = new Promise(function (ok, mal) {
        var s = document.createElement('script');
        s.src = url;
        s.async = true;
        s.onload = function () { raiz.echarts ? ok(raiz.echarts) : mal(new Error('ECharts no quedó disponible')); };
        s.onerror = function () { mal(new Error('No se pudo cargar ' + url)); };
        document.head.appendChild(s);
      });
    }
    return cargaEcharts;
  }
  function fuentesListas() {
    if (!document.fonts || !document.fonts.load) return Promise.resolve();
    return Promise.race([
      Promise.all([document.fonts.load('400 12px Archivo'), document.fonts.load('600 12px Archivo')]),
      new Promise(function (ok) { setTimeout(ok, 1500); })
    ]).catch(function () {});
  }
  function iconoSemaforo(estado) {
    var g;
    if (estado === 'bueno') g = [svg('circle', { cx: 8, cy: 8, r: 7 }), svg('path', { d: 'M4.6 8.2l2.3 2.3 4.5-4.6', fill: 'none', stroke: '#fff', 'stroke-width': 1.8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' })];
    else if (estado === 'alerta') g = [svg('path', { d: 'M8 1.2l7 12.6H1z' }), svg('path', { d: 'M8 5.6v4M8 11.6v.1', fill: 'none', stroke: '#fff', 'stroke-width': 1.8, 'stroke-linecap': 'round' })];
    else g = [svg('rect', { x: 1.2, y: 1.2, width: 13.6, height: 13.6, rx: 2 }), svg('path', { d: 'M5.4 5.4l5.2 5.2M10.6 5.4l-5.2 5.2', fill: 'none', stroke: '#fff', 'stroke-width': 1.8, 'stroke-linecap': 'round' })];
    return svg('svg', { viewBox: '0 0 16 16', width: 16, height: 16, 'aria-hidden': 'true', focusable: 'false', class: 'semaforo__icono' }, g);
  }

  function iconoRestablecer() {
    return svg('svg', { viewBox: '0 0 20 20', width: 18, height: 18, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false' },
      [svg('path', { d: 'M4.2 8.2A6.3 6.3 0 1 1 3.7 11.5' }), svg('path', { d: 'M3.6 3.9v4.4H8' })]);
  }

  /* =====================================================================
     Instancia
     ===================================================================== */
  function Instancia(nodo, opciones) {
    this.nodo = nodo;
    this.o = opciones || {};
    this.id = 'tablero-' + (++contador);
    this.vista = null;
    this.modelo = null;
    this.echarts = null;
    this.pagina = 0;
    this.estados = {};
    this.visuales = [];
    this.animar = !(preferencia && preferencia.matches) && this.o.animar !== false;
    this.yaAnimo = false;
    this.observador = null;
  }

  /* --- Carga: vista → modelo → ECharts + fuentes --- */
  Instancia.prototype.preparar = function () {
    var self = this;
    if (this._preparado) return this._preparado;
    var urlVista = this.o.vista || this.nodo.getAttribute('data-tablero');
    var base = new URL(urlVista, document.baseURI).href;
    var rutaEcharts = this.o.echarts || this.nodo.getAttribute('data-echarts') || RUTA_ECHARTS;
    this.avisar('Cargando el tablero…');
    this._preparado = leerJSON(base).then(function (vista) {
      var problemas = M.validarVista(vista, null);
      if (problemas.length) throw new M.ErrorContrato(problemas, 'La vista del tablero');
      self.vista = vista;
      return leerJSON(new URL(vista.modelo, base).href);
    }).then(function (json) {
      self.modelo = M.crear(json);
      self.emitirControl();   // las cifras de control no esperan a ECharts ni a que el tablero se vea
      var problemas = M.validarVista(self.vista, self.modelo);
      if (problemas.length) throw new M.ErrorContrato(problemas, 'La vista del tablero');
      return Promise.all([cargarEcharts(rutaEcharts), fuentesListas()]);
    }).then(function (r) {
      self.echarts = r[0];
      return self;
    });
    this._preparado.catch(function (e) { self.fallar(e); });
    return this._preparado;
  };

  Instancia.prototype.avisar = function (texto) {
    if (this.marco) return;
    this.nodo.setAttribute('aria-busy', 'true');
    this.nodo.replaceChildren(el('p', { clase: 'tablero__aviso', texto: texto }));
  };

  Instancia.prototype.fallar = function (e) {
    console.error('Tablero:', e && e.message ? e.message : e);
    var local = location.protocol === 'file:';
    var texto = local
      ? 'El tablero no carga al abrir el archivo con doble clic. Sirve la carpeta docs con un servidor local (por ejemplo, python -m http.server) y abre la página desde http://localhost.'
      : (e && e.name === 'ErrorContrato'
        ? 'El tablero no pudo cargarse: los datos no cumplen el contrato (' + e.problemas.length + ' problemas). El detalle está en la consola.'
        : 'El tablero no pudo cargarse. Vuelve a cargar la página en unos segundos.');
    this.nodo.removeAttribute('aria-busy');
    this.nodo.replaceChildren(el('p', { clase: 'tablero__aviso tablero__aviso--error', role: 'alert', texto: texto }));
  };

  /* --- Estado por página: segmentadores + una selección cruzada --- */
  Instancia.prototype.estadoInicial = function (pag) {
    var self = this;
    var seg = {};
    (pag.segmentadores || []).forEach(function (s) {
      var dim = self.modelo.dimensiones[s.dimension];
      if (s.inicial === 'ultimo') seg[s.dimension] = [dim.valores[dim.valores.length - 1].id];
      else if (s.inicial !== undefined) seg[s.dimension] = Array.isArray(s.inicial) ? s.inicial.slice() : [s.inicial];
      else seg[s.dimension] = null;
    });
    return { segmentadores: seg, seleccion: null };
  };

  Instancia.prototype.estado = function () {
    var pag = this.vista.paginas[this.pagina];
    if (!this.estados[pag.id]) this.estados[pag.id] = this.estadoInicial(pag);
    return this.estados[pag.id];
  };

  Instancia.prototype.esInicial = function () {
    var pag = this.vista.paginas[this.pagina];
    return M.claveFiltros(this.filtrosSegmentadores()) === M.claveFiltros(this.filtrosSegmentadores(this.estadoInicial(pag))) && !this.estado().seleccion;
  };

  Instancia.prototype.filtrosSegmentadores = function (estado) {
    var self = this;
    var e = estado || this.estado();
    var pag = this.vista.paginas[this.pagina];
    var f = {};
    (pag.segmentadores || []).forEach(function (s) {
      var ids = e.segmentadores[s.dimension];
      if (!ids || !ids.length) return;
      if (s.modo === 'hasta') {
        var dim = self.modelo.dimensiones[s.dimension];
        var tope = dim.indice[ids[0]];
        ids = dim.valores.slice(0, tope + 1).map(function (v) { return v.id; });
      }
      f = M.intersectar(f, s.dimension, ids);
    });
    return f;
  };

  /** Contexto de filtro de un visual: segmentadores + selección de otro visual. */
  Instancia.prototype.filtrosPara = function (visualId) {
    var f = this.filtrosSegmentadores();
    var sel = this.estado().seleccion;
    if (sel && sel.visual !== visualId) f = M.intersectar(f, sel.dimension, sel.valores);
    return f;
  };

  /* --- Construcción del marco (una vez) --- */
  Instancia.prototype.construir = function () {
    var self = this;
    var vista = this.vista;
    var meta = this.modelo.meta;
    var corte = meta.corte.split('-');
    var meses = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic'];

    // aria-disabled y no disabled: al restablecer, el foco del teclado se queda en el botón
    this.botonQuitar = el('button', { type: 'button', clase: 'boton boton--compacto tablero__quitar', 'aria-disabled': 'true' }, [iconoRestablecer(), 'Restablecer filtros']);
    this.botonQuitar.addEventListener('click', function () { if (!self.esInicial()) self.quitarFiltros(); });

    this.tituloPagina = el('h3', { clase: 'tablero__pagina', id: this.id + '-titulo' });
    this.preguntaPagina = el('p', { clase: 'tablero__pregunta' });
    var barra = el('div', { clase: 'tablero__barra' }, [
      el('div', { clase: 'tablero__titulos' }, [
        el('p', { clase: 'tablero__informe', texto: vista.titulo }),
        this.tituloPagina,
        this.preguntaPagina
      ]),
      el('div', { clase: 'tablero__estado' }, [
        el('p', { clase: 'tablero__corte' }, [
          el('span', { texto: 'Datos al ' + Number(corte[2]) + ' ' + meses[Number(corte[1]) - 1] + ' ' + corte[0] }),
          el('span', { texto: vista.aviso_datos || 'Empresa ficticia' })
        ]),
        this.botonQuitar
      ])
    ]);
    this.filtros = el('div', { clase: 'tablero__filtros', role: 'group', 'aria-label': 'Segmentadores' });
    this.activos = el('div', { clase: 'tablero__activos', role: 'group', 'aria-label': 'Filtros aplicados' });
    this.lienzo = el('div', { clase: 'tablero__lienzo', id: this.id + '-lienzo', role: 'tabpanel', 'aria-labelledby': this.id + '-titulo' });

    this.pestanas = null;
    if (vista.paginas.length > 1) {
      this.pestanas = el('div', { clase: 'tablero__pestanas', role: 'tablist', 'aria-label': 'Páginas del informe' },
        vista.paginas.map(function (p, i) {
          var b = el('button', { type: 'button', role: 'tab', clase: 'tablero__pestana', id: self.id + '-pestana-' + i, 'aria-controls': self.id + '-lienzo', texto: p.titulo });
          b.addEventListener('click', function () { self.irAPagina(i); });
          b.addEventListener('keydown', function (e) {
            var n = vista.paginas.length;
            var j = e.key === 'ArrowRight' ? (i + 1) % n : e.key === 'ArrowLeft' ? (i - 1 + n) % n : e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : -1;
            if (j >= 0) { e.preventDefault(); self.irAPagina(j); self.pestanas.children[j].focus(); }
          });
          return b;
        }));
    }

    this.marco = el('div', { clase: 'tablero__marco' + (this.pestanas ? ' tablero__marco--paginas' : '') },
      [barra, this.filtros, this.activos, this.lienzo, this.pestanas]);
    this.control = el('div', { clase: 'tablero__control' });
    this.nodo.removeAttribute('aria-busy');
    this.nodo.replaceChildren(this.marco, this.control);

    if (raiz.ResizeObserver) {
      var pendiente = false;
      this.redimension = new ResizeObserver(function () {
        if (pendiente) return;
        pendiente = true;
        raiz.requestAnimationFrame(function () { pendiente = false; self.redibujar(); });
      });
      this.redimension.observe(this.lienzo);
    }
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (self.ayudaAbierta) { self.cerrarAyuda(true); return; }
      if (self.estado().seleccion && self.nodo.contains(document.activeElement)) self.limpiarSeleccion();
    });
    document.addEventListener('pointerdown', function (e) {
      if (self.ayudaAbierta && !self.ayudaAbierta.caja.contains(e.target)) self.cerrarAyuda(false);
    });
    this.pintarControl();
  };

  /* --- Cifras de control --- */
  Instancia.prototype.emitirControl = function () {
    var r = this.modelo.controlar();
    r.forEach(function (x) {
      if (!x.ok) console.warn('Tablero: la cifra de control "' + x.id + '" no cuadra: esperado ' + x.esperado + ', obtenido ' + x.obtenido);
    });
    this.resultadosControl = r;
    this.nodo.dispatchEvent(new CustomEvent('tablero:control', { bubbles: true, detail: { resultados: r, modelo: this.modelo } }));
  };

  Instancia.prototype.pintarControl = function () {
    var r = this.resultadosControl || this.modelo.controlar();
    var malas = r.filter(function (x) { return !x.ok; });
    var texto = malas.length
      ? malas.length + ' de ' + r.length + ' cifras de control no cuadran con el modelo de origen.'
      : (r.length === 1 ? 'La cifra de control cuadra' : 'Las ' + r.length + ' cifras de control cuadran') + ' con el modelo de origen.';
    var destino = this.o.controles || this.nodo.getAttribute('data-controles');
    this.control.replaceChildren(el('p', { clase: 'tablero__control-linea' + (malas.length ? ' tablero__control-linea--mal' : '') }, [
      iconoSemaforo(malas.length ? 'malo' : 'bueno'),
      el('span', {}, [texto + ' ', destino ? el('a', { href: destino, texto: 'Ver los controles' }) : null])
    ]));
  };

  /* --- Página --- */
  Instancia.prototype.irAPagina = function (i) {
    if (i === this.pagina && this.visuales.length) return;
    this.pagina = i;
    this.pintarPagina(true);
    this.nodo.dispatchEvent(new CustomEvent('tablero:pagina', { bubbles: true, detail: { pagina: this.vista.paginas[i].id } }));
  };

  Instancia.prototype.pintarPagina = function (animar) {
    var self = this;
    var pag = this.vista.paginas[this.pagina];
    this.visuales.forEach(function (v) { if (v.grafico) v.grafico.dispose(); });
    this.visuales = [];
    this.tituloPagina.textContent = pag.titulo;
    this.preguntaPagina.textContent = pag.pregunta || '';
    this.preguntaPagina.hidden = !pag.pregunta;
    if (this.pestanas) {
      Array.prototype.forEach.call(this.pestanas.children, function (b, i) {
        b.setAttribute('aria-selected', String(i === self.pagina));
        b.tabIndex = i === self.pagina ? 0 : -1;
      });
      this.lienzo.setAttribute('aria-labelledby', this.id + '-pestana-' + this.pagina);
    }
    this.pintarSegmentadores(pag);
    var nodos = pag.visuales.map(function (def, i) { return self.crearVisual(def, i); });
    this.lienzo.replaceChildren.apply(this.lienzo, nodos);
    var entrada = animar && this.animar;
    this.lienzo.classList.toggle('tablero__lienzo--entrada', !!entrada);
    this.actualizar({ entrada: entrada });
  };

  /* --- Segmentadores --- */
  Instancia.prototype.pintarSegmentadores = function (pag) {
    var self = this;
    var lista = pag.segmentadores || [];
    this.filtros.hidden = !lista.length;
    this.controlesSegmentador = {};
    this.filtros.replaceChildren.apply(this.filtros, lista.map(function (s, k) {
      var dim = self.modelo.dimensiones[s.dimension];
      var etiqueta = s.etiqueta || dim.etiqueta;
      var idEtiqueta = self.id + '-seg-' + k;
      var todos = s.todos_texto || 'Todos';
      if (s.tipo === 'desplegable') {
        var select = el('select', { clase: 'segmentador__lista', id: idEtiqueta + '-control' },
          (s.modo === 'hasta' || s.obligatorio ? [] : [el('option', { value: '', texto: todos })]).concat(
            dim.valores.map(function (v) { return el('option', { value: v.id, texto: v.nombre }); })));
        select.addEventListener('change', function () {
          self.estado().segmentadores[s.dimension] = select.value ? [select.value] : null;
          self.estado().seleccion = null;
          self.actualizar({ transicion: true, anuncio: etiqueta + ': ' + (select.value ? self.modelo.nombre(s.dimension, select.value) : todos) });
        });
        self.controlesSegmentador[s.dimension] = { tipo: 'desplegable', nodo: select };
        return el('div', { clase: 'segmentador' }, [
          el('label', { clase: 'segmentador__etiqueta', for: idEtiqueta + '-control', texto: etiqueta }), select
        ]);
      }
      var botones = [el('button', { type: 'button', clase: 'segmentador__boton', 'data-id': '', texto: todos })]
        .concat(dim.valores.map(function (v) { return el('button', { type: 'button', clase: 'segmentador__boton', 'data-id': v.id, texto: v.nombre }); }));
      var grupo = el('div', { clase: 'segmentador__botones', role: 'group', 'aria-labelledby': idEtiqueta }, botones);
      grupo.addEventListener('click', function (e) {
        var b = e.target.closest('.segmentador__boton');
        if (!b) return;
        var id = b.getAttribute('data-id');
        var actual = self.estado().segmentadores[s.dimension] || [];
        var nuevo;
        if (!id) nuevo = null;
        else if (s.multiple) {
          nuevo = actual.indexOf(id) >= 0 ? actual.filter(function (x) { return x !== id; }) : actual.concat(id);
          if (!nuevo.length) nuevo = null;
        } else nuevo = (actual.length === 1 && actual[0] === id) ? null : [id];
        self.estado().segmentadores[s.dimension] = nuevo;
        self.estado().seleccion = null;
        self.actualizar({ transicion: true, anuncio: etiqueta + ': ' + (nuevo ? nuevo.map(function (x) { return self.modelo.nombre(s.dimension, x); }).join(', ') : todos) });
      });
      self.controlesSegmentador[s.dimension] = { tipo: 'botones', nodo: grupo };
      return el('div', { clase: 'segmentador' }, [el('span', { clase: 'segmentador__etiqueta', id: idEtiqueta, texto: etiqueta }), grupo]);
    }));
  };

  Instancia.prototype.sincronizarSegmentadores = function () {
    var e = this.estado();
    var self = this;
    Object.keys(this.controlesSegmentador || {}).forEach(function (d) {
      var c = self.controlesSegmentador[d];
      var ids = e.segmentadores[d];
      if (c.tipo === 'desplegable') c.nodo.value = ids && ids.length ? ids[0] : '';
      else Array.prototype.forEach.call(c.nodo.children, function (b) {
        var id = b.getAttribute('data-id');
        b.setAttribute('aria-pressed', String(id ? !!(ids && ids.indexOf(id) >= 0) : !(ids && ids.length)));
      });
    });
  };

  /* --- Visuales: tarjeta --- */
  Instancia.prototype.crearVisual = function (def, i) {
    var self = this;
    var v = { def: def, indice: i, verTabla: false, orden: null };
    var ancho = def.ancho || (def.tipo === 'kpi' ? 3 : 6);
    var clases = 'visual visual--' + def.tipo + (this.filtra(def) ? ' visual--filtra' : '');
    v.nodo = el('section', { clase: clases, style: '--ancho:' + ancho + ';--i:' + i, 'data-visual': def.id, 'aria-label': def.titulo || def.etiqueta || null });
    if (def.tipo === 'kpi') { this.visuales.push(v); return v.nodo; }

    v.titulo = el('h4', { clase: 'visual__titulo', texto: def.titulo });
    v.subtitulo = el('p', { clase: 'visual__subtitulo', texto: def.subtitulo || '' });
    v.subtitulo.hidden = !def.subtitulo;
    var cabecera = el('div', { clase: 'visual__cabecera' }, [el('div', { clase: 'visual__titulos' }, [v.titulo, v.subtitulo]), this.crearAyuda(def, def.titulo)]);
    if (def.tipo !== 'tabla') {
      v.botonTabla = el('button', { type: 'button', clase: 'visual__accion', 'aria-pressed': 'false', texto: 'Ver datos' });
      v.botonTabla.addEventListener('click', function () {
        v.verTabla = !v.verTabla;
        v.botonTabla.setAttribute('aria-pressed', String(v.verTabla));
        v.botonTabla.textContent = v.verTabla ? 'Ver gráfico' : 'Ver datos';
        self.pintarVisual(v, {});
      });
      cabecera.appendChild(v.botonTabla);
    }
    v.leyenda = el('ul', { clase: 'visual__leyenda', 'aria-label': 'Leyenda' });
    v.nota = el('p', { clase: 'visual__nota' });
    v.nota.hidden = true;
    v.cuerpo = el('div', { clase: 'visual__cuerpo' });
    v.nodo.append(cabecera, v.leyenda, v.cuerpo, v.nota);
    this.visuales.push(v);
    return v.nodo;
  };

  Instancia.prototype.filtra = function (def) {
    if (def.filtra === false) return false;
    return def.tipo === 'barras' || def.tipo === 'lineas' || def.tipo === 'pareto' || def.tipo === 'tabla';
  };

  Instancia.prototype.dimensionDe = function (def) {
    return def.tipo === 'tabla' ? def.filas : def.eje;
  };

  /* --- Recalcular y pintar todos los visuales de la página --- */
  Instancia.prototype.actualizar = function (o) {
    var self = this;
    o = o || {};
    this.sincronizarSegmentadores();
    this.visuales.forEach(function (v, k) {
      v.datos = M.calcularVisual(self.modelo, v.def, self.filtrosPara(v.def.id));
      self.pintarVisual(v, { animar: o.entrada, transicion: o.transicion && self.animar, retraso: k * 60 });
    });
    this.pintarActivos();
    this.botonQuitar.setAttribute('aria-disabled', String(this.esInicial()));
    if (o.anuncio) this.anunciar(o.anuncio);
    this.nodo.dispatchEvent(new CustomEvent('tablero:filtro', { bubbles: true, detail: this.estadoPublico() }));
  };

  Instancia.prototype.redibujar = function () {
    var self = this;
    this.visuales.forEach(function (v) {
      self.marcarDesborde(v);
      if (v.grafico && !v.verTabla) {
        v.grafico.resize();
        var ancho = v.cuerpo.clientWidth;
        if (Math.abs(ancho - (v.anchoPintado || 0)) > 24) self.pintarVisual(v, {});
      }
    });
  };

  Instancia.prototype.pintarVisual = function (v, o) {
    var def = v.def;
    var datos = v.datos;
    if (def.tipo === 'kpi') return this.pintarKpi(v, o);
    if (def.tipo === 'tabla') return this.pintarTabla(v);

    var t = V.tema(this.nodo);
    var leyenda = V.leyenda(datos, t);
    v.leyenda.hidden = !leyenda.length;
    v.leyenda.replaceChildren.apply(v.leyenda, leyenda.map(function (l) {
      return el('li', { style: '--color:' + l.color }, [
        el('span', { clase: 'leyenda__marca leyenda__marca--' + l.forma + (l.estilo === 'discontinua' ? ' leyenda__marca--discontinua' : ''), 'aria-hidden': 'true' }),
        l.nombre
      ]);
    }));

    // Nota: Pareto (concentración) y descuadre de la cascada
    var nota = '';
    if (datos.tipo === 'pareto' && datos.alcanzaUmbral) {
      nota = datos.alcanzaUmbral + ' de ' + datos.categoriasTotales + ' ' + (def.unidad_plural || 'elementos') +
        ' concentran el ' + Math.round(datos.umbral * 100) + ' % del total.';
    }
    if (datos.tipo === 'cascada' && datos.descuadre) {
      nota = 'El puente no cuadra por ' + this.modelo.formatear(datos.descuadre, datos.formato) + '. Revisa las medidas de inicio, pasos y fin.';
      console.warn('Tablero: la cascada "' + def.id + '" no cuadra por ' + datos.descuadre);
    }
    v.nota.textContent = nota;
    v.nota.hidden = !nota;

    var vacio = (datos.categorias && !datos.categorias.length) || (datos.filas && !datos.filas.length);
    if (vacio) {
      if (v.grafico) { v.grafico.dispose(); v.grafico = null; }
      v.cuerpo.style.height = '';
      v.cuerpo.replaceChildren(this.estadoVacio());
      return;
    }

    if (v.verTabla) {
      if (v.grafico) { v.grafico.dispose(); v.grafico = null; }
      v.cuerpo.style.height = '';
      v.cuerpo.replaceChildren(this.tablaDeDatos(v));
      this.marcarDesborde(v);
      return;
    }

    var alto = ALTOS[def.alto || 'm'];
    if (def.tipo === 'barras' && def.orientacion === 'horizontal') alto = Math.max(alto, datos.categorias.length * 30 + 24);
    if (!v.grafico) {
      v.lienzoGrafico = el('div', { clase: 'visual__grafico', role: 'img' });
      v.cuerpo.replaceChildren(v.lienzoGrafico);
      v.cuerpo.style.height = alto + 'px';
      v.grafico = this.echarts.init(v.lienzoGrafico, null, { renderer: 'svg' });
      this.conectarClics(v);
      o = { animar: o.animar, retraso: o.retraso };   // un gráfico nuevo se pinta entero, sin transición
    } else {
      v.cuerpo.style.height = alto + 'px';
    }
    var sel = this.estado().seleccion;
    var ctx = {
      animar: !!o.animar, transicion: !!o.transicion, retraso: o.retraso || 0,
      seleccion: sel && sel.visual === def.id ? sel.valores : null,
      ancho: v.cuerpo.clientWidth, simbolo: this.modelo.meta.moneda.simbolo
    };
    var opcion = V.opciones[def.tipo](datos, def, t, ctx);
    /* La cascada es una serie propia: si cambian sus pasos, ECharts mezclaría el dibujo anterior
       con el nuevo (trazos y rótulos sobrantes, posiciones NaN). En ese caso se borra antes. */
    var pasos = datos.barras ? datos.barras.map(function (b) { return b.nombre + b.tipo; }).join('|') : '';
    if (v.pasosPintados !== undefined && pasos !== v.pasosPintados) v.grafico.clear();
    v.pasosPintados = pasos;
    v.grafico.setOption(opcion, { notMerge: !o.transicion, lazyUpdate: false });
    v.grafico.resize();
    v.anchoPintado = ctx.ancho;
    var resumen = V.resumen(datos, this.modelo);
    v.lienzoGrafico.setAttribute('aria-label', (def.titulo || '') + '. ' + resumen + ' Usa «Ver datos» para leer todas las cifras.');
  };

  /** Mensaje para un visual sin filas: dice por qué y ofrece la salida. */
  Instancia.prototype.estadoVacio = function () {
    var self = this;
    var b = el('button', { type: 'button', clase: 'boton boton--compacto' }, [iconoRestablecer(), 'Restablecer filtros']);
    b.addEventListener('click', function () { self.quitarFiltros(); self.botonQuitar.focus(); });
    return el('div', { clase: 'visual__vacio' }, [
      el('p', { clase: 'visual__vacio-titulo', texto: 'No hay datos para esta combinación de filtros' }),
      el('p', { texto: 'Cambia o quita alguno de los filtros aplicados para volver a ver este visual.' }),
      this.esInicial() ? null : b
    ]);
  };

  /* --- Ayuda de un indicador («?»): campo opcional "ayuda" de la vista ---
     Se abre con clic, teclado o al pasar el cursor; Escape o un clic fuera la cierran. */
  Instancia.prototype.crearAyuda = function (def, nombre) {
    if (!def.ayuda) return null;
    var self = this;
    var id = this.id + '-ayuda-' + def.id;
    var boton = el('button', { type: 'button', clase: 'ayuda__boton', 'aria-expanded': 'false', 'aria-controls': id, 'aria-label': 'Qué significa ' + nombre }, [el('span', { 'aria-hidden': 'true', texto: '?' })]);
    var texto = el('p', { clase: 'ayuda__texto', id: id, role: 'status' });
    var caja = el('span', { clase: 'ayuda' }, [boton, texto]);
    var a = { caja: caja, boton: boton, texto: texto, fija: false };
    texto.hidden = true;
    var abrir = function (fija) {
      if (self.ayudaAbierta && self.ayudaAbierta !== a) self.cerrarAyuda(false);
      a.fija = a.fija || fija;
      self.ayudaAbierta = a;
      boton.setAttribute('aria-expanded', 'true');
      texto.textContent = def.ayuda;
      texto.hidden = false;
      // No se sale del tablero: se corre lo justo a la izquierda
      texto.style.setProperty('--corrimiento', '0px');
      var limite = self.lienzo.getBoundingClientRect(), t = texto.getBoundingClientRect();
      var sobra = Math.max(t.right - limite.right + 8, 0);
      texto.style.setProperty('--corrimiento', -Math.min(sobra, Math.max(t.left - limite.left - 8, 0)) + 'px');
    };
    boton.addEventListener('click', function () {
      if (self.ayudaAbierta === a && a.fija) self.cerrarAyuda(false); else abrir(true);
    });
    caja.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') abrir(false); });
    caja.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse' && self.ayudaAbierta === a && !a.fija) self.cerrarAyuda(false); });
    boton.addEventListener('blur', function () { if (self.ayudaAbierta === a) self.cerrarAyuda(false); });
    return caja;
  };

  Instancia.prototype.cerrarAyuda = function (devolverFoco) {
    var a = this.ayudaAbierta;
    if (!a) return;
    this.ayudaAbierta = null;
    a.fija = false;
    a.boton.setAttribute('aria-expanded', 'false');
    a.texto.hidden = true;
    if (devolverFoco && a.caja.contains(document.activeElement)) a.boton.focus();
  };

  /* --- Clics en gráficos → filtrado cruzado --- */
  Instancia.prototype.conectarClics = function (v) {
    var self = this;
    if (!this.filtra(v.def)) return;
    var zr = v.grafico.getZr();
    zr.on('click', function (e) {
      var punto = [e.offsetX, e.offsetY];
      var datos = v.datos;
      if (!v.grafico.containPixel({ gridIndex: 0 }, punto)) { if (self.estado().seleccion) self.limpiarSeleccion(); return; }
      var coord = v.grafico.convertFromPixel({ gridIndex: 0 }, punto);
      var horizontal = v.def.tipo === 'barras' && v.def.orientacion === 'horizontal';
      var i = Math.round(horizontal ? coord[1] : coord[0]);
      var lista = datos.categorias || datos.filas;
      if (!lista || i < 0 || i >= lista.length) return;
      var id = lista[i].id;
      if (id === null) return;
      var aditivo = e.event && (e.event.ctrlKey || e.event.metaKey || e.event.shiftKey);
      self.alternar(v.def.id, self.dimensionDe(v.def), id, aditivo);
    });
  };

  Instancia.prototype.alternar = function (visualId, dimension, id, aditivo) {
    var e = this.estado();
    var sel = e.seleccion;
    var valores;
    if (sel && sel.visual === visualId) {
      var esta = sel.valores.indexOf(id) >= 0;
      if (aditivo) valores = esta ? sel.valores.filter(function (x) { return x !== id; }) : sel.valores.concat(id);
      else valores = (esta && sel.valores.length === 1) ? [] : [id];
    } else valores = [id];
    e.seleccion = valores.length ? { visual: visualId, dimension: dimension, valores: valores } : null;
    var self = this;
    var dim = this.modelo.dimensiones[dimension];
    this.actualizar({
      transicion: true,
      anuncio: e.seleccion
        ? 'Filtrado por ' + dim.etiqueta + ': ' + valores.map(function (x) { return self.modelo.nombre(dimension, x); }).join(', ') + '. Los demás visuales se actualizaron.'
        : 'Se quitó el filtro de ' + dim.etiqueta + '.'
    });
  };

  Instancia.prototype.limpiarSeleccion = function () {
    this.estado().seleccion = null;
    this.actualizar({ transicion: true, anuncio: 'Se quitó el filtro cruzado.' });
  };

  Instancia.prototype.quitarFiltros = function () {
    var pag = this.vista.paginas[this.pagina];
    this.estados[pag.id] = this.estadoInicial(pag);
    this.actualizar({ transicion: true, anuncio: 'Filtros restablecidos: el tablero muestra la vista inicial.' });
  };

  /** Vuelve un segmentador a su valor inicial. */
  Instancia.prototype.quitarSegmentador = function (dimension) {
    var inicial = this.estadoInicial(this.vista.paginas[this.pagina]);
    this.estado().segmentadores[dimension] = inicial.segmentadores[dimension];
    this.actualizar({ transicion: true, anuncio: 'Se quitó el filtro de ' + this.modelo.dimensiones[dimension].etiqueta + '.' });
  };

  /* --- Filtros aplicados: una etiqueta por cada filtro distinto del inicial, que se quita al pulsarla --- */
  Instancia.prototype.pintarActivos = function () {
    var self = this;
    var pag = this.vista.paginas[this.pagina];
    var e = this.estado();
    var inicial = this.estadoInicial(pag);
    var nombres = function (d, ids) { return ids.map(function (x) { return self.modelo.nombre(d, x); }); };
    var chips = [];
    var chip = function (etiqueta, texto, detalle, quitar) {
      var b = el('button', { type: 'button', clase: 'tablero__activo', 'aria-label': 'Quitar el filtro ' + etiqueta + ': ' + texto }, [
        el('span', { texto: etiqueta + ': ' + texto }),
        detalle ? el('small', { texto: detalle }) : null,
        el('span', { clase: 'tablero__activo-x', 'aria-hidden': 'true', texto: '×' })
      ]);
      var k = chips.length;
      b.addEventListener('click', function () {
        quitar();
        (self.activos.querySelectorAll('.tablero__activo')[Math.max(k - 1, 0)] || self.botonQuitar).focus();   // el foco no se pierde
      });
      chips.push(b);
    };
    (pag.segmentadores || []).forEach(function (s) {
      var ids = e.segmentadores[s.dimension], ini = inicial.segmentadores[s.dimension];
      if (JSON.stringify(ids && ids.length ? ids : null) === JSON.stringify(ini && ini.length ? ini : null)) return;
      var lista = ids && ids.length ? nombres(s.dimension, ids) : [s.todos_texto || 'Todos'];
      var texto = lista.length > 3 ? lista.slice(0, 2).join(', ') + ' y ' + (lista.length - 2) + ' más' : lista.join(', ');
      chip(s.etiqueta || self.modelo.dimensiones[s.dimension].etiqueta, texto, '', function () { self.quitarSegmentador(s.dimension); });
    });
    if (e.seleccion) {
      var visual = this.visuales.filter(function (v) { return v.def.id === e.seleccion.visual; })[0];
      chip(this.modelo.dimensiones[e.seleccion.dimension].etiqueta, nombres(e.seleccion.dimension, e.seleccion.valores).join(', '),
        'elegido en «' + (visual && (visual.def.titulo || visual.def.etiqueta) || e.seleccion.visual) + '»', function () { self.limpiarSeleccion(); });
    }
    this.activos.hidden = !chips.length;
    this.activos.replaceChildren.apply(this.activos, chips.length ? [el('span', { clase: 'tablero__activos-etiqueta', texto: chips.length === 1 ? 'Filtro aplicado' : 'Filtros aplicados' })].concat(chips) : []);
  };

  Instancia.prototype.anunciar = function (texto) {
    if (!this.voz) {
      this.voz = el('p', { clase: 'solo-lectores', 'aria-live': 'polite' });
      this.nodo.appendChild(this.voz);
    }
    this.voz.textContent = '';
    var voz = this.voz;
    setTimeout(function () { voz.textContent = texto; }, 60);
  };

  /* --- KPI --- */
  Instancia.prototype.pintarKpi = function (v) {
    var d = v.datos;
    var def = v.def;
    var m = this.modelo;
    var sinDatos = d.valor === null || d.valor === undefined;
    if (this.ayudaAbierta && v.nodo.contains(this.ayudaAbierta.caja)) this.cerrarAyuda(false);
    var hijos = [
      el('div', { clase: 'kpi__cabecera' }, [el('p', { clase: 'kpi__etiqueta', texto: d.etiqueta }), this.crearAyuda(def, d.etiqueta)]),
      el('p', { clase: 'kpi__valor', texto: m.formatear(d.valor, d.formato) })
    ];
    if (sinDatos) {
      hijos.push(el('p', { clase: 'kpi__comparacion', texto: 'Sin datos con estos filtros' }));
      v.nodo.replaceChildren.apply(v.nodo, hijos);
      return;
    }
    if (d.comparacion !== null && d.comparacion !== undefined) {
      var fDelta = d.tipoDelta === 'porcentaje' ? { tipo: 'porcentaje', decimales: 1 } : (d.tipoDelta === 'puntos' ? { tipo: 'puntos', decimales: 1 } : d.formato);
      var flecha = d.delta === null || Math.abs(d.delta) < 1e-12 ? '' : (d.delta > 0 ? '▲' : '▼');
      hijos.push(el('p', { clase: 'kpi__delta kpi__delta--' + d.estado }, [
        flecha ? el('span', { clase: 'kpi__flecha', 'aria-hidden': 'true', texto: flecha }) : null,
        el('b', { texto: m.formatear(d.delta, fDelta, { signo: true }) }),
        ' ' + (def.comparar_texto || ('frente a ' + d.comparacionEtiqueta.toLowerCase()))
      ]));
      hijos.push(el('p', { clase: 'kpi__comparacion', texto: (def.comparar_nombre || d.comparacionEtiqueta) + ': ' + m.formatear(d.comparacion, d.formato) }));
    }
    if (d.tendencia && d.tendencia.length > 1) hijos.push(this.sparkline(d.tendencia));
    v.nodo.replaceChildren.apply(v.nodo, hijos);
  };

  Instancia.prototype.sparkline = function (puntos) {
    var vals = puntos.map(function (p) { return p.valor; }).filter(function (x) { return x !== null; });
    var min = Math.min.apply(null, vals), max = Math.max.apply(null, vals);
    var rango = max - min || 1;
    var n = puntos.length;
    var xy = puntos.map(function (p, i) {
      return [(i / (n - 1)) * 100, p.valor === null ? null : 26 - ((p.valor - min) / rango) * 22];
    }).filter(function (p) { return p[1] !== null; });
    var linea = xy.map(function (p) { return p[0].toFixed(2) + ',' + p[1].toFixed(2); }).join(' ');
    var ult = xy.slice(-2).map(function (p) { return p[0].toFixed(2) + ',' + p[1].toFixed(2); }).join(' ');
    return svg('svg', { class: 'kpi__tendencia', viewBox: '0 0 100 28', preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' }, [
      svg('polyline', { points: linea, class: 'kpi__tendencia-linea' }),
      svg('polyline', { points: ult, class: 'kpi__tendencia-ultimo' })
    ]);
  };

  /* --- Tabla con semáforo --- */
  Instancia.prototype.pintarTabla = function (v) {
    var self = this;
    var d = v.datos;
    var m = this.modelo;
    var sel = this.estado().seleccion;
    var propia = sel && sel.visual === v.def.id ? sel.valores : null;
    var filas = d.filas.slice();
    if (!filas.length) { v.cuerpo.replaceChildren(this.estadoVacio()); return; }
    if (v.orden) {
      var k = v.orden.columna, s = v.orden.sentido;
      filas.sort(function (a, b) {
        if (k === -1) return s * a.nombre.localeCompare(b.nombre, 'es');
        var x = a.valores[k], y = b.valores[k];
        if (x === null) return 1;
        if (y === null) return -1;
        return s * (x - y);
      });
    }
    var cabecera = function (texto, k, numerica) {
      var activo = v.orden && v.orden.columna === k;
      var b = el('button', { type: 'button', clase: 'tabla-datos__orden', texto: texto });
      b.addEventListener('click', function () {
        var sentido = activo ? -v.orden.sentido : (k === -1 ? 1 : -1);
        v.orden = { columna: k, sentido: sentido };
        self.pintarTabla(v);
      });
      return el('th', { scope: 'col', clase: numerica ? 'num' : null, 'aria-sort': activo ? (v.orden.sentido > 0 ? 'ascending' : 'descending') : null }, [b]);
    };
    var encabezados = [cabecera(d.dimensionEtiqueta, -1, false)]
      .concat(d.columnas.map(function (c, k) { return cabecera(c.titulo, k, true); }));
    if (d.semaforoTitulo) encabezados.push(el('th', { scope: 'col', texto: d.semaforoTitulo }));
    var filtra = this.filtra(v.def);
    var celdaSemaforo = function (s) {
      return el('td', { clase: 'tabla-datos__semaforo' }, s ? [el('span', { clase: 'semaforo semaforo--' + s.estado }, [iconoSemaforo(s.estado), s.etiqueta])] : ['—']);
    };
    var cuerpo = filas.map(function (f) {
      var elegido = propia && propia.indexOf(f.id) >= 0;
      var nombre = filtra
        ? el('button', { type: 'button', clase: 'tabla-datos__filtro', 'aria-pressed': String(!!elegido), texto: f.nombre })
        : f.nombre;
      if (filtra) nombre.addEventListener('click', function (e) { self.alternar(v.def.id, d.dimension, f.id, e.ctrlKey || e.metaKey || e.shiftKey); });
      var tr = el('tr', { clase: elegido ? 'es-elegida' : (propia ? 'es-atenuada' : null) },
        [el('th', { scope: 'row' }, [nombre])]
          .concat(d.columnas.map(function (c, k) { return el('td', { clase: 'num', texto: m.formatear(f.valores[k], c.formato) }); })));
      if (d.semaforoTitulo) tr.appendChild(celdaSemaforo(f.semaforo));
      return tr;
    });
    var pie = d.total ? el('tfoot', {}, [el('tr', {}, [el('th', { scope: 'row', texto: d.total.nombre })]
      .concat(d.columnas.map(function (c, k) { return el('td', { clase: 'num', texto: m.formatear(d.total.valores[k], c.formato) }); }))
      .concat(d.semaforoTitulo ? [celdaSemaforo(d.total.semaforo)] : []))]) : null;
    var tabla = el('table', { clase: 'tabla-datos' }, [
      el('caption', { clase: 'solo-lectores', texto: v.def.titulo + (filtra ? '. Pulsa un nombre para filtrar el resto del tablero.' : '') }),
      el('thead', {}, [el('tr', {}, encabezados)]),
      el('tbody', {}, cuerpo),
      pie
    ]);
    v.cuerpo.replaceChildren(el('div', { clase: 'tabla-datos__marco', tabindex: '0', role: 'region', 'aria-label': v.def.titulo }, [tabla]));
    this.marcarDesborde(v);
  };

  /** Si la tabla no cabe, lo dice: sombra en el borde y una línea «Desliza…» debajo. */
  Instancia.prototype.marcarDesborde = function (v) {
    var marco = v.cuerpo && v.cuerpo.querySelector('.tabla-datos__marco');
    if (!marco) return;
    var pista = v.cuerpo.querySelector('.tabla-datos__pista');
    if (!pista) {
      pista = el('p', { clase: 'tabla-datos__pista', 'aria-hidden': 'true', texto: 'Desliza la tabla para ver más columnas' });
      v.cuerpo.appendChild(pista);
      marco.addEventListener('scroll', function () {
        marco.classList.toggle('tabla-datos__marco--sigue', marco.scrollLeft + marco.clientWidth < marco.scrollWidth - 4);
      }, { passive: true });
    }
    var sobra = marco.scrollWidth - marco.clientWidth > 4;
    pista.hidden = !sobra;
    marco.classList.toggle('tabla-datos__marco--sigue', sobra && marco.scrollLeft + marco.clientWidth < marco.scrollWidth - 4);
  };

  /* --- Vista «Ver datos» de un gráfico --- */
  Instancia.prototype.tablaDeDatos = function (v) {
    var self = this;
    var dimension = this.dimensionDe(v.def) || (v.def.pasos && v.def.pasos.dimension);
    var etiqueta = dimension ? this.modelo.dimensiones[dimension].etiqueta : '';
    var tabla = V.tablaDeDatos(v.datos, this.modelo, etiqueta);
    var filtra = this.filtra(v.def);
    var sel = this.estado().seleccion;
    var propia = sel && sel.visual === v.def.id ? sel.valores : null;
    return el('div', { clase: 'tabla-datos__marco', tabindex: '0', role: 'region', 'aria-label': 'Datos de ' + v.def.titulo }, [
      el('table', { clase: 'tabla-datos' }, [
        el('caption', { clase: 'solo-lectores', texto: 'Datos de ' + v.def.titulo }),
        el('thead', {}, [el('tr', {}, tabla.columnas.map(function (c, k) { return el('th', { scope: 'col', clase: k ? 'num' : null, texto: c }); }))]),
        el('tbody', {}, tabla.filas.map(function (f) {
          var elegido = propia && f.id !== null && propia.indexOf(f.id) >= 0;
          var nombre = filtra && f.id !== null
            ? el('button', { type: 'button', clase: 'tabla-datos__filtro', 'aria-pressed': String(!!elegido), texto: f.nombre })
            : f.nombre;
          if (typeof nombre !== 'string') nombre.addEventListener('click', function (e) { self.alternar(v.def.id, dimension, f.id, e.ctrlKey || e.metaKey || e.shiftKey); });
          return el('tr', { clase: elegido ? 'es-elegida' : null }, [el('th', { scope: 'row' }, [nombre])]
            .concat(f.celdas.map(function (c) { return el('td', { clase: 'num', texto: c }); })));
        }))
      ])
    ]);
  };

  /* --- API pública de la instancia --- */
  Instancia.prototype.estadoPublico = function () {
    var e = this.estado();
    return {
      pagina: this.vista.paginas[this.pagina].id,
      segmentadores: JSON.parse(JSON.stringify(e.segmentadores)),
      seleccion: e.seleccion ? JSON.parse(JSON.stringify(e.seleccion)) : null
    };
  };

  Instancia.prototype.fijarSegmentador = function (dimension, ids) {
    this.estado().segmentadores[dimension] = ids && ids.length ? ids.slice() : null;
    this.estado().seleccion = null;
    this.actualizar({ transicion: true });
  };

  Instancia.prototype.seleccionar = function (visualId, ids) {
    var v = this.visuales.filter(function (x) { return x.def.id === visualId; })[0];
    if (!v) throw new Error('No hay un visual "' + visualId + '" en la página actual');
    this.estado().seleccion = ids && ids.length ? { visual: visualId, dimension: this.dimensionDe(v.def), valores: ids.slice() } : null;
    this.actualizar({ transicion: true });
  };

  Instancia.prototype.destruir = function () {
    this.visuales.forEach(function (v) { if (v.grafico) v.grafico.dispose(); });
    if (this.redimension) this.redimension.disconnect();
    if (this.observador) this.observador.disconnect();
    this.nodo.replaceChildren();
  };

  /** Monta cuando el tablero se acerca a la pantalla y anima al hacerse visible. */
  Instancia.prototype.iniciar = function () {
    var self = this;
    var mostrar = function (animar) {
      self.preparar().then(function () {
        if (self.marco) return;
        self.construir();
        self.pintarPagina(animar);
        self.yaAnimo = true;
        self.nodo.dispatchEvent(new CustomEvent('tablero:listo', { bubbles: true, detail: { instancia: self } }));
      }).catch(function () { /* fallar() ya avisó */ });
    };
    if (!raiz.IntersectionObserver || this.o.inmediato) { mostrar(false); return this; }
    var cerca = new IntersectionObserver(function (entradas) {
      if (entradas.some(function (x) { return x.isIntersecting; })) { cerca.disconnect(); self.preparar(); }
    }, { rootMargin: '800px 0px' });
    cerca.observe(this.nodo);
    this.observador = new IntersectionObserver(function (entradas) {
      if (entradas.some(function (x) { return x.isIntersecting; })) { self.observador.disconnect(); mostrar(self.animar); }
    }, { threshold: 0.12 });
    this.observador.observe(this.nodo);
    return this;
  };

  T.montar = function (nodo, opciones) {
    if (nodo._tablero) return nodo._tablero;
    var instancia = new Instancia(nodo, opciones);
    nodo._tablero = instancia;
    return instancia.iniciar();
  };

  function auto() {
    document.querySelectorAll('[data-tablero]').forEach(function (n) { T.montar(n); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto);
  else auto();
}(window));
