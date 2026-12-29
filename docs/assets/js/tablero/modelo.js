/* =========================================================================
   Tablero: núcleo de datos (sin DOM ni ECharts)
   - Valida los contratos `tablero-modelo/1` y `tablero-vista/1`.
   - Evalúa medidas con contexto de filtro (como DAX: CALCULATE, semiaditivas).
   - Calcula los datos de cada visual y las cifras de control.
   Funciona en el navegador (window.Tablero.modelo) y en Node (require).
   API y contrato: LEEME.md y CONTRATO.md en esta carpeta.
   ========================================================================= */
(function (raiz, fabrica) {
  'use strict';
  var api = fabrica();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else { raiz.Tablero = raiz.Tablero || {}; raiz.Tablero.modelo = api; }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var CONTRATO_MODELO = 'tablero-modelo/1';
  var CONTRATO_VISTA = 'tablero-vista/1';
  var MENOS = '\u2212';          // signo menos tipográfico
  var MILES = '\u202F';          // espacio fino sin corte: separador de miles
  var NBSP = '\u00A0';           // espacio sin corte antes de %, pp y unidades
  var TOLERANCIA = 0.0005;       // tolerancia por defecto de las cifras de control

  var TIPOS_BASE = ['suma', 'conteo', 'conteo_distinto', 'promedio', 'minimo', 'maximo'];
  var TIPOS_COMPUESTOS = ['cociente', 'diferencia', 'variacion', 'negativo'];
  var TIPOS_FORMATO = ['numero', 'moneda', 'porcentaje', 'puntos', 'indice'];
  var TIPOS_VISUAL = ['kpi', 'lineas', 'barras', 'cascada', 'pareto', 'tabla', 'embudo', 'calor'];
  var NIVELES_CALOR = 5;         // tonos del mapa de calor (--calor-1 … --calor-5)
  var TIPOS_SEGMENTADOR = ['botones', 'desplegable'];

  /* ---------------------------------------------------------------------
     Utilidades
     --------------------------------------------------------------------- */
  function esObjeto(x) { return x !== null && typeof x === 'object' && !Array.isArray(x); }
  function esNumero(x) { return typeof x === 'number' && isFinite(x); }
  function esTexto(x) { return typeof x === 'string' && x.trim() !== ''; }
  function propio(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }

  function ErrorContrato(problemas, contexto) {
    this.name = 'ErrorContrato';
    this.problemas = problemas;
    this.message = (contexto || 'El archivo') + ' no cumple el contrato: ' +
      problemas.length + (problemas.length === 1 ? ' problema' : ' problemas') +
      '.\n- ' + problemas.slice(0, 25).join('\n- ') +
      (problemas.length > 25 ? '\n- … y ' + (problemas.length - 25) + ' más' : '');
  }
  ErrorContrato.prototype = Object.create(Error.prototype);

  /* ---------------------------------------------------------------------
     Formato de números (convención del sitio: coma decimal, espacio fino de
     miles, signo menos tipográfico, «M» = millones y «mil» = miles)
     --------------------------------------------------------------------- */
  function agruparMiles(entero) { return entero.replace(/\B(?=(\d{3})+(?!\d))/g, MILES); }

  function cuerpo(n, decimales) {
    var partes = Math.abs(n).toFixed(decimales).split('.');
    return agruparMiles(partes[0]) + (partes[1] ? ',' + partes[1] : '');
  }

  function signoDe(n, decimales, forzar) {
    if (Number(Math.abs(n).toFixed(decimales)) === 0) return '';
    if (n < 0) return MENOS;
    return forzar ? '+' : '';
  }

  function escalar(v, escala) {
    var a = Math.abs(v);
    if (escala === 'auto') escala = a >= 1e6 ? 'M' : (a >= 1e4 ? 'mil' : null);
    if (escala === 'M') return { n: v / 1e6, sufijo: NBSP + 'M' };
    if (escala === 'mil' || escala === 'K') return { n: v / 1e3, sufijo: NBSP + 'mil' };
    return { n: v, sufijo: '' };
  }

  /**
   * formatear(valor, formato, opciones) → texto
   * formato: { tipo, decimales, escala: 'M'|'mil'|'auto', simbolo, prefijo, sufijo }
   * opciones: { signo: true (muestra + en positivos), compacto: true (escala auto, para ejes),
   *             simbolo: 'S/' (moneda del modelo), vacio: '—' }
   */
  function formatear(valor, formato, opciones) {
    var f = formato || { tipo: 'numero' };
    var o = opciones || {};
    if (valor === null || valor === undefined || !esNumero(valor)) return o.vacio !== undefined ? o.vacio : '—';
    var tipo = f.tipo || 'numero';
    var dec, n, texto;

    if (tipo === 'porcentaje' || tipo === 'puntos') {
      dec = f.decimales !== undefined ? f.decimales : 1;
      if (o.compacto) dec = Math.min(dec, Math.abs(valor * 100) < 10 ? 1 : 0);
      n = valor * 100;
      texto = signoDe(n, dec, o.signo) + cuerpo(n, dec) + NBSP + (tipo === 'puntos' ? 'pp' : '%');
    } else if (tipo === 'indice') {
      dec = f.decimales !== undefined ? f.decimales : 2;
      texto = signoDe(valor, dec, o.signo) + cuerpo(valor, dec);
    } else {
      var esc = escalar(valor, o.compacto ? 'auto' : (f.escala || null));
      n = esc.n;
      dec = f.decimales !== undefined ? f.decimales : (esc.sufijo ? 1 : 0);
      if (o.compacto) dec = esc.sufijo ? (Math.abs(n) < 10 ? 1 : 0) : 0;
      var simbolo = tipo === 'moneda' ? (f.simbolo || o.simbolo || '') : '';
      texto = signoDe(n, dec, o.signo) + (simbolo ? simbolo + NBSP : '') + cuerpo(n, dec) + esc.sufijo;
    }
    return (f.prefijo || '') + texto + (f.sufijo || '');
  }

  /* ---------------------------------------------------------------------
     Filtros: { dimension: [ids] }. Sin clave = sin filtro. [] = nada pasa.
     --------------------------------------------------------------------- */
  function claveFiltros(f) {
    if (!f) return '';
    return Object.keys(f).sort().map(function (d) {
      return d + '=' + f[d].slice().sort().join(',');
    }).join(';');
  }

  /** Reemplaza el filtro de cada dimensión de `extra` (semántica de CALCULATE). */
  function combinar(base, extra) {
    var r = {};
    Object.keys(base || {}).forEach(function (d) { r[d] = base[d]; });
    Object.keys(extra || {}).forEach(function (d) { r[d] = extra[d]; });
    return r;
  }

  /** Intersecta la dimensión `d` con `ids` (semántica de un segmentador más). */
  function intersectar(base, d, ids) {
    var r = combinar(base, null);
    if (r[d]) {
      var permitidos = {};
      r[d].forEach(function (id) { permitidos[id] = true; });
      r[d] = ids.filter(function (id) { return permitidos[id]; });
    } else {
      r[d] = ids.slice();
    }
    return r;
  }

  /* ---------------------------------------------------------------------
     Validación del contrato del modelo (docs/datos/<slug>/modelo.json)
     --------------------------------------------------------------------- */
  function validarFormato(f, donde, problemas) {
    if (f === undefined) return;
    if (!esObjeto(f) || TIPOS_FORMATO.indexOf(f.tipo) < 0) {
      problemas.push(donde + ': "formato.tipo" debe ser uno de ' + TIPOS_FORMATO.join(', '));
      return;
    }
    if (f.decimales !== undefined && !(Number.isInteger(f.decimales) && f.decimales >= 0 && f.decimales <= 4)) {
      problemas.push(donde + ': "formato.decimales" debe ser un entero entre 0 y 4');
    }
    if (f.escala !== undefined && ['M', 'mil', 'K', 'auto'].indexOf(f.escala) < 0) {
      problemas.push(donde + ': "formato.escala" debe ser M, mil o auto');
    }
  }

  function validarFiltroFijo(filtro, donde, dims, problemas) {
    if (filtro === undefined) return;
    if (!esObjeto(filtro)) { problemas.push(donde + ': "filtro" debe ser un objeto { dimension: [ids] }'); return; }
    Object.keys(filtro).forEach(function (d) {
      if (!dims[d]) { problemas.push(donde + ': el filtro usa la dimensión "' + d + '", que no existe'); return; }
      if (!Array.isArray(filtro[d])) { problemas.push(donde + ': el filtro de "' + d + '" debe ser una lista de ids'); return; }
      filtro[d].forEach(function (id) {
        if (!propio(dims[d], id)) problemas.push(donde + ': el filtro de "' + d + '" usa el id "' + id + '", que no está en la dimensión');
      });
    });
  }

  /** Campos que apuntan a otras medidas en una medida compuesta. */
  function refsDe(def) {
    if (def.tipo === 'cociente') return ['numerador', 'denominador'];
    if (def.tipo === 'negativo') return ['a'];
    return ['a', 'b'];
  }

  function validarModelo(json) {
    var p = [];
    if (!esObjeto(json)) return ['El modelo debe ser un objeto JSON'];
    if (json.contrato !== CONTRATO_MODELO) p.push('"contrato" debe ser "' + CONTRATO_MODELO + '"');

    var meta = json.meta;
    if (!esObjeto(meta)) {
      p.push('Falta el bloque "meta"');
    } else {
      if (!/^_?[a-z0-9]+(-[a-z0-9]+)*$/.test(meta.slug || '')) p.push('meta.slug debe ir en minúsculas con guiones (p. ej. "pl-centros-de-coste")');
      ['titulo', 'empresa_ficticia'].forEach(function (k) { if (!esTexto(meta[k])) p.push('meta.' + k + ' es obligatorio'); });
      if (!/^\d{4}-\d{2}-\d{2}$/.test(meta.corte || '')) p.push('meta.corte debe ser una fecha AAAA-MM-DD');
      if (!esObjeto(meta.moneda) || !esTexto(meta.moneda.codigo) || !esTexto(meta.moneda.simbolo)) p.push('meta.moneda necesita "codigo" y "simbolo"');
      if (!esObjeto(meta.origen) || !esTexto(meta.origen.script) || !esTexto(meta.origen.fuente) || !/^\d{4}-\d{2}-\d{2}/.test(meta.origen.fecha || '')) {
        p.push('meta.origen necesita "script", "fuente" y "fecha" (los datos se generan por script, nunca a mano)');
      }
    }

    // Dimensiones: índice id → posición
    var dims = {};
    if (!esObjeto(json.dimensiones) || !Object.keys(json.dimensiones).length) {
      p.push('Falta "dimensiones" (al menos una)');
    } else {
      Object.keys(json.dimensiones).forEach(function (d) {
        var dim = json.dimensiones[d];
        var donde = 'dimensiones.' + d;
        if (!/^[a-z][a-z0-9_]*$/.test(d)) p.push(donde + ': el id debe ir en minúsculas, sin tildes ni espacios');
        if (!esObjeto(dim) || !esTexto(dim.etiqueta)) { p.push(donde + ': necesita "etiqueta"'); return; }
        if (dim.tipo !== undefined && ['categoria', 'tiempo'].indexOf(dim.tipo) < 0) p.push(donde + ': "tipo" debe ser categoria o tiempo');
        if (!Array.isArray(dim.valores) || !dim.valores.length) { p.push(donde + ': "valores" debe ser una lista no vacía'); return; }
        var idx = {};
        dim.valores.forEach(function (v, i) {
          if (!esObjeto(v) || !esTexto(v.id) || !esTexto(v.nombre)) { p.push(donde + '.valores[' + i + ']: necesita "id" y "nombre" (texto)'); return; }
          if (propio(idx, v.id)) p.push(donde + ': el id "' + v.id + '" está repetido');
          idx[v.id] = i;
        });
        dims[d] = idx;
      });
    }

    // Tablas
    var tablas = {};
    if (!esObjeto(json.tablas) || !Object.keys(json.tablas).length) {
      p.push('Falta "tablas" (al menos una tabla de hechos)');
    } else {
      Object.keys(json.tablas).forEach(function (t) {
        var tabla = json.tablas[t];
        var donde = 'tablas.' + t;
        if (!esObjeto(tabla) || !Array.isArray(tabla.columnas) || !Array.isArray(tabla.filas)) {
          p.push(donde + ': necesita "columnas" (lista) y "filas" (lista de listas)');
          return;
        }
        var col = {};
        tabla.columnas.forEach(function (c, i) {
          if (!esTexto(c)) p.push(donde + '.columnas[' + i + ']: debe ser texto');
          if (propio(col, c)) p.push(donde + ': la columna "' + c + '" está repetida');
          col[c] = i;
        });
        if (!tabla.columnas.some(function (c) { return dims[c]; })) p.push(donde + ': ninguna columna es una dimensión (no se podría filtrar)');
        var errores = 0;
        for (var r = 0; r < tabla.filas.length && errores < 10; r++) {
          var fila = tabla.filas[r];
          if (!Array.isArray(fila) || fila.length !== tabla.columnas.length) {
            p.push(donde + '.filas[' + r + ']: debe tener ' + tabla.columnas.length + ' valores'); errores++; continue;
          }
          for (var c = 0; c < fila.length; c++) {
            var nombre = tabla.columnas[c];
            var v = fila[c];
            if (v === null) continue;
            if (dims[nombre]) {
              if (!propio(dims[nombre], v)) { p.push(donde + '.filas[' + r + ']: "' + v + '" no es un id de la dimensión "' + nombre + '"'); errores++; }
            } else if (!esNumero(v)) {
              p.push(donde + '.filas[' + r + ']: la columna "' + nombre + '" debe ser numérica o null'); errores++;
            }
          }
        }
        if (errores >= 10) p.push(donde + ': hay más errores en las filas; se cortó la revisión');
        tablas[t] = col;
      });
    }

    // Medidas
    var medidas = esObjeto(json.medidas) ? json.medidas : null;
    if (!medidas || !Object.keys(medidas).length) {
      p.push('Falta "medidas" (al menos una)');
    } else {
      Object.keys(medidas).forEach(function (m) {
        var def = medidas[m];
        var donde = 'medidas.' + m;
        if (!/^[a-z][a-z0-9_]*$/.test(m)) p.push(donde + ': el id debe ir en minúsculas, sin tildes ni espacios');
        if (!esObjeto(def)) { p.push(donde + ': debe ser un objeto'); return; }
        if (!esTexto(def.etiqueta)) p.push(donde + ': necesita "etiqueta"');
        validarFormato(def.formato, donde, p);
        validarFiltroFijo(def.filtro, donde, dims, p);
        if (TIPOS_BASE.indexOf(def.tipo) >= 0) {
          var col = tablas[def.tabla];
          if (!col) { p.push(donde + ': la tabla "' + def.tabla + '" no existe'); return; }
          if (def.tipo !== 'conteo') {
            if (!propio(col, def.columna)) p.push(donde + ': la columna "' + def.columna + '" no existe en la tabla "' + def.tabla + '"');
            else if (dims[def.columna] && def.tipo !== 'conteo_distinto') p.push(donde + ': "' + def.columna + '" es una dimensión; solo admite conteo_distinto');
          }
          if (def.semiaditiva !== undefined) {
            if (!dims[def.semiaditiva]) p.push(donde + ': "semiaditiva" debe ser una dimensión');
            else if (!propio(col, def.semiaditiva)) p.push(donde + ': la tabla "' + def.tabla + '" no tiene la columna "' + def.semiaditiva + '" (semiaditiva)');
          }
        } else if (TIPOS_COMPUESTOS.indexOf(def.tipo) >= 0) {
          refsDe(def).forEach(function (k) {
            if (!propio(medidas, def[k])) p.push(donde + ': "' + k + '" debe ser el id de otra medida');
          });
        } else {
          p.push(donde + ': "tipo" debe ser uno de ' + TIPOS_BASE.concat(TIPOS_COMPUESTOS).join(', '));
        }
      });
      // Ciclos
      var estado = {};
      var visitar = function (m, camino) {
        if (estado[m] === 2) return;
        if (estado[m] === 1) { p.push('medidas: referencia circular (' + camino.concat(m).join(' → ') + ')'); return; }
        estado[m] = 1;
        var def = medidas[m];
        if (def && TIPOS_COMPUESTOS.indexOf(def.tipo) >= 0) {
          refsDe(def).forEach(function (k) {
            var r = def[k];
            if (propio(medidas, r)) visitar(r, camino.concat(m));
          });
        }
        estado[m] = 2;
      };
      Object.keys(medidas).forEach(function (m) { visitar(m, []); });
    }

    // Control
    var control = json.control;
    if (!esObjeto(control) || !Array.isArray(control.cifras) || !control.cifras.length) {
      p.push('Falta el bloque "control" con "cifras" (al menos una cifra para conciliar)');
    } else {
      if (control.tolerancia !== undefined && !(esNumero(control.tolerancia) && control.tolerancia >= 0)) p.push('control.tolerancia debe ser un número ≥ 0');
      var ids = {};
      control.cifras.forEach(function (c, i) {
        var donde = 'control.cifras[' + i + ']';
        if (!esObjeto(c)) { p.push(donde + ': debe ser un objeto'); return; }
        if (!esTexto(c.id)) p.push(donde + ': necesita "id"');
        else if (ids[c.id]) p.push(donde + ': el id "' + c.id + '" está repetido');
        ids[c.id] = true;
        if (!esTexto(c.etiqueta)) p.push(donde + ': necesita "etiqueta"');
        if (!esTexto(c.fuente)) p.push(donde + ': necesita "fuente" (de dónde sale la cifra esperada)');
        if (!esNumero(c.esperado)) p.push(donde + ': "esperado" debe ser un número');
        if (!medidas || !propio(medidas, c.medida)) p.push(donde + ': "medida" debe ser el id de una medida');
        if (c.tolerancia !== undefined && !(esNumero(c.tolerancia) && c.tolerancia >= 0)) p.push(donde + ': "tolerancia" debe ser un número ≥ 0');
        validarFiltroFijo(c.filtros, donde, dims, p);
      });
    }
    return p;
  }

  /* ---------------------------------------------------------------------
     Modelo en memoria
     --------------------------------------------------------------------- */
  function Modelo(json) {
    var self = this;
    this.json = json;
    this.meta = json.meta;
    this.dimensiones = {};
    Object.keys(json.dimensiones).forEach(function (d) {
      var dim = json.dimensiones[d];
      var indice = {};
      dim.valores.forEach(function (v, i) { indice[v.id] = i; });
      self.dimensiones[d] = { id: d, etiqueta: dim.etiqueta, tipo: dim.tipo || 'categoria', valores: dim.valores, indice: indice };
    });
    this.tablas = {};
    Object.keys(json.tablas).forEach(function (t) {
      var tabla = json.tablas[t];
      var col = {};
      tabla.columnas.forEach(function (c, i) { col[c] = i; });
      self.tablas[t] = { id: t, columnas: tabla.columnas, col: col, filas: tabla.filas };
    });
    this.medidas = json.medidas;
    this.control = json.control;
    this._filas = new Map();
    this._valores = new Map();
  }

  Modelo.prototype.medida = function (id) {
    var def = this.medidas[id];
    if (!def) throw new Error('La medida "' + id + '" no existe en el modelo');
    return def;
  };

  Modelo.prototype.formatoDe = function (id) { return this.medida(id).formato || { tipo: 'numero' }; };

  Modelo.prototype.formatear = function (valor, formato, opciones) {
    var o = combinar({ simbolo: this.meta.moneda.simbolo }, opciones);
    return formatear(valor, formato, o);
  };

  Modelo.prototype.nombre = function (dim, id) {
    var d = this.dimensiones[dim];
    var i = d ? d.indice[id] : undefined;
    return i === undefined ? String(id) : d.valores[i].nombre;
  };

  /** Filas de una tabla que pasan el filtro (solo las dimensiones que la tabla tiene). */
  Modelo.prototype.filas = function (tablaId, filtros) {
    var tabla = this.tablas[tablaId];
    var activos = Object.keys(filtros || {}).filter(function (d) { return propio(tabla.col, d); });
    var clave = tablaId + '|' + claveFiltros(activos.reduce(function (o, d) { o[d] = filtros[d]; return o; }, {}));
    var memo = this._filas.get(clave);
    if (memo) return memo;
    var pruebas = activos.map(function (d) {
      var permitidos = {};
      filtros[d].forEach(function (id) { permitidos[id] = true; });
      return { c: tabla.col[d], ok: permitidos };
    });
    var res = pruebas.length ? tabla.filas.filter(function (fila) {
      for (var i = 0; i < pruebas.length; i++) {
        var v = fila[pruebas[i].c];
        if (v === null || !pruebas[i].ok[v]) return false;
      }
      return true;
    }) : tabla.filas;
    if (this._filas.size > 4000) this._filas.clear();
    this._filas.set(clave, res);
    return res;
  };

  /** Semiaditiva: se queda con el último valor de la dimensión que tiene filas (LASTNONBLANK). */
  Modelo.prototype._ultimo = function (tablaId, filas, dim) {
    var c = this.tablas[tablaId].col[dim];
    var indice = this.dimensiones[dim].indice;
    var max = -1;
    filas.forEach(function (f) { var i = indice[f[c]]; if (i > max) max = i; });
    if (max < 0) return [];
    var id = this.dimensiones[dim].valores[max].id;
    return filas.filter(function (f) { return f[c] === id; });
  };

  /** Valor de una medida en un contexto de filtro. null = vacío (BLANK). */
  Modelo.prototype.evaluar = function (id, filtros) {
    var clave = id + '|' + claveFiltros(filtros);
    if (this._valores.has(clave)) return this._valores.get(clave);
    var def = this.medida(id);
    var f = def.filtro ? combinar(filtros, def.filtro) : (filtros || {});
    var v = null;
    var a, b;
    if (def.tipo === 'cociente') {
      a = this.evaluar(def.numerador, f); b = this.evaluar(def.denominador, f);
      v = (a === null || b === null || b === 0) ? null : a / b;
    } else if (def.tipo === 'diferencia') {
      a = this.evaluar(def.a, f); b = this.evaluar(def.b, f);
      v = (a === null && b === null) ? null : (a || 0) - (b || 0);
    } else if (def.tipo === 'variacion') {
      a = this.evaluar(def.a, f); b = this.evaluar(def.b, f);
      v = (a === null || b === null || b === 0) ? null : (a - b) / Math.abs(b);
    } else if (def.tipo === 'negativo') {
      a = this.evaluar(def.a, f);
      v = a === null ? null : -a;
    } else {
      var filas = this.filas(def.tabla, f);
      if (def.semiaditiva) filas = this._ultimo(def.tabla, filas, def.semiaditiva);
      v = agregar(def, filas, this.tablas[def.tabla].col);
    }
    if (this._valores.size > 50000) this._valores.clear();
    this._valores.set(clave, v);
    return v;
  };

  function agregar(def, filas, col) {
    if (def.tipo === 'conteo') return filas.length ? filas.length : null;
    var c = col[def.columna];
    var n = 0, s = 0, min = Infinity, max = -Infinity, distintos = {};
    for (var i = 0; i < filas.length; i++) {
      var x = filas[i][c];
      if (x === null || x === undefined) continue;
      n++;
      if (def.tipo === 'conteo_distinto') { distintos[x] = true; continue; }
      s += x;
      if (x < min) min = x;
      if (x > max) max = x;
    }
    if (!n) return null;
    switch (def.tipo) {
      case 'suma': return s;
      case 'promedio': return s / n;
      case 'minimo': return min;
      case 'maximo': return max;
      case 'conteo_distinto': return Object.keys(distintos).length;
    }
    return null;
  }

  /**
   * Agrupa por una dimensión: una fila por valor (en el orden de la dimensión).
   * opciones.acumulado: cada punto suma desde el primer valor permitido (contexto «≤ x»).
   * opciones.conVacios: conserva valores donde todas las medidas son null.
   */
  Modelo.prototype.agruparPor = function (medidas, dimId, filtros, opciones) {
    var self = this;
    var o = opciones || {};
    var dim = this.dimensiones[dimId];
    if (!dim) throw new Error('La dimensión "' + dimId + '" no existe en el modelo');
    var permitidos = null;
    if (filtros && filtros[dimId]) {
      permitidos = {};
      filtros[dimId].forEach(function (id) { permitidos[id] = true; });
    }
    var valores = dim.valores.filter(function (v) { return !permitidos || permitidos[v.id]; });
    var grupos = valores.map(function (v, i) {
      var ids = o.acumulado ? valores.slice(0, i + 1).map(function (x) { return x.id; }) : [v.id];
      var f = combinar(filtros, {});
      f[dimId] = ids;
      return {
        id: v.id, nombre: v.nombre, corto: v.corto || v.nombre,
        valores: medidas.map(function (m) { return self.evaluar(m, f); })
      };
    });
    if (!o.conVacios) grupos = grupos.filter(function (g) { return g.valores.some(function (x) { return x !== null; }); });
    return grupos;
  };

  /** Recalcula cada cifra del bloque `control` y la compara con la esperada. */
  Modelo.prototype.controlar = function () {
    var self = this;
    var tolBase = esNumero(this.control.tolerancia) ? this.control.tolerancia : TOLERANCIA;
    return this.control.cifras.map(function (c) {
      var obtenido = self.evaluar(c.medida, c.filtros || {});
      var tol = esNumero(c.tolerancia) ? c.tolerancia : tolBase;
      var diferencia = obtenido === null ? null : obtenido - c.esperado;
      var formato = c.formato || self.formatoDe(c.medida);
      return {
        id: c.id, etiqueta: c.etiqueta, fuente: c.fuente, medida: c.medida, filtros: c.filtros || {},
        esperado: c.esperado, obtenido: obtenido, diferencia: diferencia, tolerancia: tol,
        ok: diferencia !== null && Math.abs(diferencia) <= tol,
        esperadoTexto: self.formatear(c.esperado, formato),
        obtenidoTexto: self.formatear(obtenido, formato)
      };
    });
  };

  function crear(json) {
    var problemas = validarModelo(json);
    if (problemas.length) throw new ErrorContrato(problemas, 'El modelo');
    return new Modelo(json);
  }

  /* ---------------------------------------------------------------------
     Validación de la vista (docs/proyectos/<slug>/tablero.json)
     --------------------------------------------------------------------- */
  function validarVista(vista, modelo) {
    var p = [];
    if (!esObjeto(vista)) return ['La vista debe ser un objeto JSON'];
    if (vista.contrato !== CONTRATO_VISTA) p.push('"contrato" debe ser "' + CONTRATO_VISTA + '"');
    if (!esTexto(vista.modelo)) p.push('"modelo" debe ser la ruta relativa al modelo (p. ej. "../../datos/<slug>/modelo.json")');
    if (!esTexto(vista.titulo)) p.push('"titulo" es obligatorio (nombre del informe, como en Power BI)');
    if (!Array.isArray(vista.paginas) || !vista.paginas.length) return p.concat('"paginas" debe ser una lista no vacía');

    var m = modelo;
    var tieneMedida = function (id) { return m ? propio(m.medidas, id) : esTexto(id); };
    var tieneDim = function (id) { return m ? propio(m.dimensiones, id) : esTexto(id); };
    var idsPagina = {};

    vista.paginas.forEach(function (pag, ip) {
      var dp = 'paginas[' + ip + ']';
      if (!esObjeto(pag)) { p.push(dp + ': debe ser un objeto'); return; }
      if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(pag.id || '')) p.push(dp + ': "id" en minúsculas con guiones');
      if (idsPagina[pag.id]) p.push(dp + ': id de página repetido');
      idsPagina[pag.id] = true;
      if (!esTexto(pag.titulo)) p.push(dp + ': necesita "titulo"');

      (pag.segmentadores || []).forEach(function (s, is) {
        var ds = dp + '.segmentadores[' + is + ']';
        if (!tieneDim(s.dimension)) p.push(ds + ': la dimensión "' + s.dimension + '" no existe');
        if (TIPOS_SEGMENTADOR.indexOf(s.tipo) < 0) p.push(ds + ': "tipo" debe ser botones o desplegable');
        if (s.modo !== undefined && ['igual', 'hasta'].indexOf(s.modo) < 0) p.push(ds + ': "modo" debe ser igual o hasta');
        if (s.modo === 'hasta' && s.tipo !== 'desplegable') p.push(ds + ': el modo "hasta" solo funciona con tipo desplegable');
        if (m && s.inicial !== undefined && s.inicial !== 'ultimo' && tieneDim(s.dimension)) {
          var ini = Array.isArray(s.inicial) ? s.inicial : [s.inicial];
          ini.forEach(function (id) {
            if (!propio(m.dimensiones[s.dimension].indice, id)) p.push(ds + ': "inicial" usa el id "' + id + '", que no está en la dimensión');
          });
        }
      });

      var idsVisual = {};
      if (!Array.isArray(pag.visuales) || !pag.visuales.length) { p.push(dp + ': "visuales" debe ser una lista no vacía'); return; }
      pag.visuales.forEach(function (v, iv) {
        var dv = dp + '.visuales[' + iv + ']' + (v && v.id ? ' (' + v.id + ')' : '');
        if (!esObjeto(v)) { p.push(dv + ': debe ser un objeto'); return; }
        if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(v.id || '')) p.push(dv + ': "id" en minúsculas con guiones');
        if (idsVisual[v.id]) p.push(dv + ': id de visual repetido en la página');
        idsVisual[v.id] = true;
        if (TIPOS_VISUAL.indexOf(v.tipo) < 0) { p.push(dv + ': "tipo" debe ser uno de ' + TIPOS_VISUAL.join(', ')); return; }
        if (v.tipo !== 'kpi' && !esTexto(v.titulo)) p.push(dv + ': necesita "titulo"');
        if (v.ancho !== undefined && !(Number.isInteger(v.ancho) && v.ancho >= 2 && v.ancho <= 12)) p.push(dv + ': "ancho" debe ser un entero de 2 a 12 (columnas)');
        if (v.alto !== undefined && ['s', 'm', 'l'].indexOf(v.alto) < 0) p.push(dv + ': "alto" debe ser s, m o l');
        if (v.ayuda !== undefined && !esTexto(v.ayuda)) p.push(dv + ': "ayuda" debe ser texto (una o dos frases)');
        var med = function (id, k) { if (!tieneMedida(id)) p.push(dv + ': "' + k + '" usa la medida "' + id + '", que no existe'); };
        var dim = function (id, k) { if (!tieneDim(id)) p.push(dv + ': "' + k + '" usa la dimensión "' + id + '", que no existe'); };
        if (v.ignora !== undefined) {
          if (!Array.isArray(v.ignora) || !v.ignora.length) p.push(dv + ': "ignora" debe ser una lista de dimensiones');
          else v.ignora.forEach(function (d, i) { dim(d, 'ignora[' + i + ']'); });
        }
        var series = function () {
          if (!Array.isArray(v.series) || !v.series.length) { p.push(dv + ': "series" debe ser una lista no vacía'); return; }
          if (v.series.length > 4) p.push(dv + ': máximo 4 series por visual (más colores no se distinguen)');
          v.series.forEach(function (s, i) {
            med(s.medida, 'series[' + i + '].medida');
            if (s.color !== undefined && ['serie-1', 'serie-2', 'serie-3', 'serie-4', 'contexto'].indexOf(s.color) < 0) p.push(dv + ': series[' + i + '].color debe ser serie-1…serie-4 o contexto');
            if (s.tipo !== undefined || s.eje !== undefined) {
              if (v.tipo !== 'barras') p.push(dv + ': series[' + i + ']: "tipo" y "eje" solo valen en visuales de barras (combinado)');
              if (s.tipo !== undefined && ['barra', 'linea'].indexOf(s.tipo) < 0) p.push(dv + ': series[' + i + '].tipo debe ser barra o linea');
              if (s.eje !== undefined && ['principal', 'secundario'].indexOf(s.eje) < 0) p.push(dv + ': series[' + i + '].eje debe ser principal o secundario');
              if (s.eje === 'secundario' && v.orientacion === 'horizontal') p.push(dv + ': series[' + i + ']: el eje secundario solo vale con orientación vertical');
            }
          });
          if (v.tipo === 'barras' && !v.series.some(function (s) { return s && s.tipo !== 'linea'; })) p.push(dv + ': un visual de barras necesita al menos una serie de barras');
        };
        switch (v.tipo) {
          case 'kpi':
            med(v.medida, 'medida');
            if (v.etiqueta !== undefined && !esTexto(v.etiqueta)) p.push(dv + ': "etiqueta" debe ser texto (si falta, se usa la de la medida)');
            if (v.comparar !== undefined) med(v.comparar, 'comparar');
            if (v.delta !== undefined && ['absoluto', 'porcentaje', 'puntos'].indexOf(v.delta) < 0) p.push(dv + ': "delta" debe ser absoluto, porcentaje o puntos');
            if (v.sentido !== undefined && ['mayor_mejor', 'menor_mejor'].indexOf(v.sentido) < 0) p.push(dv + ': "sentido" debe ser mayor_mejor o menor_mejor');
            if (v.tendencia !== undefined) dim(v.tendencia, 'tendencia');
            break;
          case 'lineas':
            dim(v.eje, 'eje'); series(); break;
          case 'barras':
            dim(v.eje, 'eje'); series();
            if (v.orientacion !== undefined && ['vertical', 'horizontal'].indexOf(v.orientacion) < 0) p.push(dv + ': "orientacion" debe ser vertical u horizontal');
            if (v.orden !== undefined && ['dimension', 'desc', 'asc'].indexOf(v.orden) < 0) p.push(dv + ': "orden" debe ser dimension, desc o asc');
            break;
          case 'cascada':
            if (!esObjeto(v.inicio) || !esObjeto(v.fin) || !esObjeto(v.pasos)) { p.push(dv + ': necesita "inicio", "pasos" y "fin"'); break; }
            med(v.inicio.medida, 'inicio.medida'); med(v.fin.medida, 'fin.medida');
            med(v.pasos.medida, 'pasos.medida'); dim(v.pasos.dimension, 'pasos.dimension');
            break;
          case 'pareto':
            dim(v.eje, 'eje'); med(v.medida, 'medida');
            if (v.umbral !== undefined && !(esNumero(v.umbral) && v.umbral > 0 && v.umbral < 1)) p.push(dv + ': "umbral" debe estar entre 0 y 1');
            break;
          case 'tabla':
            dim(v.filas, 'filas');
            if (v.pivote !== undefined) {
              if (!esObjeto(v.pivote)) { p.push(dv + ': "pivote" debe ser { dimension, medida }'); break; }
              dim(v.pivote.dimension, 'pivote.dimension'); med(v.pivote.medida, 'pivote.medida');
              if (v.pivote.dimension === v.filas) p.push(dv + ': "pivote.dimension" debe ser distinta de "filas"');
              if (v.columnas !== undefined || v.semaforo !== undefined || v.orden !== undefined) p.push(dv + ': con "pivote" no se usan "columnas", "semaforo" ni "orden"');
              break;
            }
            if (!Array.isArray(v.columnas) || !v.columnas.length) p.push(dv + ': "columnas" debe ser una lista no vacía');
            else v.columnas.forEach(function (c, i) { med(c.medida, 'columnas[' + i + '].medida'); });
            if (v.semaforo !== undefined) {
              var s = v.semaforo;
              if (!esObjeto(s) || !Array.isArray(s.umbrales) || s.umbrales.length !== 2 || !(s.umbrales[0] <= s.umbrales[1])) p.push(dv + ': "semaforo.umbrales" debe ser [bajo, alto]');
              else med(s.medida, 'semaforo.medida');
              if (s && s.sentido !== undefined && ['mayor_mejor', 'menor_mejor'].indexOf(s.sentido) < 0) p.push(dv + ': "semaforo.sentido" debe ser mayor_mejor o menor_mejor');
            }
            break;
          case 'embudo':
            dim(v.eje, 'eje'); med(v.medida, 'medida');
            validarFormato(v.formato, dv, p);
            if (v.conversion !== undefined && typeof v.conversion !== 'boolean') p.push(dv + ': "conversion" debe ser true o false');
            if (m && tieneDim(v.eje) && m.dimensiones[v.eje].valores.length < 2) p.push(dv + ': el embudo necesita al menos dos etapas en "' + v.eje + '"');
            break;
          case 'calor':
            dim(v.filas, 'filas'); med(v.medida, 'medida');
            if (Array.isArray(v.columnas)) p.push(dv + ': en un mapa de calor "columnas" es el id de una dimensión, no una lista de medidas');
            else dim(v.columnas, 'columnas');
            validarFormato(v.formato, dv, p);
            if (v.filas !== undefined && v.filas === v.columnas) p.push(dv + ': "columnas" debe ser una dimensión distinta de "filas"');
            if (v.aplica !== undefined) med(v.aplica, 'aplica');
            if (v.total !== undefined && typeof v.total !== 'boolean') p.push(dv + ': "total" debe ser true o false');
            if (v.orden !== undefined && ['dimension', 'desc', 'asc'].indexOf(v.orden) < 0) p.push(dv + ': "orden" debe ser dimension, desc o asc');
            var u = v.umbrales;
            var creciente = Array.isArray(u) && u.length >= 1 && u.length < NIVELES_CALOR &&
              u.every(function (x, i) { return esNumero(x) && (i === 0 || x > u[i - 1]); });
            if (u !== undefined && !creciente) p.push(dv + ': "umbrales" debe ser una lista creciente de 1 a ' + (NIVELES_CALOR - 1) + ' números');
            if (v.etiquetas !== undefined) {
              if (!Array.isArray(v.etiquetas) || !v.etiquetas.every(esTexto)) p.push(dv + ': "etiquetas" debe ser una lista de textos');
              else if (!Array.isArray(u) || v.etiquetas.length !== u.length + 1) p.push(dv + ': "etiquetas" necesita "umbrales" y un texto más que ellos');
            }
            break;
        }
      });
    });
    return p;
  }

  /* ---------------------------------------------------------------------
     Datos de cada visual (lo que el dibujante pinta). Puro: no toca el DOM.
     --------------------------------------------------------------------- */
  function nombreMedida(modelo, id, alternativo) { return alternativo || modelo.medida(id).etiqueta; }

  function estadoDelta(delta, sentido) {
    if (delta === null || delta === 0) return 'neutro';
    var mejor = sentido === 'menor_mejor' ? delta < 0 : delta > 0;
    return mejor ? 'positivo' : 'negativo';
  }

  function semaforo(valor, s) {
    if (valor === null) return null;
    var bajo = s.umbrales[0], alto = s.umbrales[1];
    var etiquetas = s.etiquetas || {};
    var estado;
    if (s.sentido === 'menor_mejor') estado = valor <= bajo ? 'bueno' : (valor <= alto ? 'alerta' : 'malo');
    else estado = valor >= alto ? 'bueno' : (valor >= bajo ? 'alerta' : 'malo');
    var porDefecto = { bueno: 'Cumple', alerta: 'En riesgo', malo: 'No cumple' };
    return { estado: estado, etiqueta: etiquetas[estado] || porDefecto[estado] };
  }

  /** Matriz: filas = una dimensión, columnas = los valores de otra, celdas = una medida. */
  function tablaPivote(modelo, v, f) {
    var pv = v.pivote;
    var formato = pv.formato || modelo.formatoDe(pv.medida);
    var permitidas = f[pv.dimension] ? f[pv.dimension] : null;
    var valoresCol = modelo.dimensiones[pv.dimension].valores.filter(function (x) { return !permitidas || permitidas.indexOf(x.id) >= 0; });
    var celda = function (extra) { return modelo.evaluar(pv.medida, combinar(f, extra)); };
    var por = function (d, id) { var o = {}; o[d] = [id]; return o; };
    var cols = valoresCol.map(function (x) { return { id: x.id, titulo: x.corto || x.nombre, formato: formato }; });
    var conTotal = pv.total !== false;
    if (conTotal) cols.push({ id: null, titulo: pv.total_titulo || 'Total', formato: formato });
    var permFilas = f[v.filas] ? f[v.filas] : null;
    var filasT = modelo.dimensiones[v.filas].valores.filter(function (x) { return !permFilas || permFilas.indexOf(x.id) >= 0; }).map(function (x) {
      var valores = valoresCol.map(function (c) { var e = por(v.filas, x.id); e[pv.dimension] = [c.id]; return celda(e); });
      if (conTotal) valores.push(celda(por(v.filas, x.id)));
      return { id: x.id, nombre: x.nombre, valores: valores, semaforo: null };
    }).filter(function (fila) { return fila.valores.some(function (x) { return x !== null; }); });
    var totalT = v.total ? {
      nombre: v.total_etiqueta || 'Total',
      valores: valoresCol.map(function (c) { return celda(por(pv.dimension, c.id)); }).concat(conTotal ? [modelo.evaluar(pv.medida, f)] : []),
      semaforo: null
    } : null;
    return {
      tipo: 'tabla', dimension: v.filas, dimensionEtiqueta: modelo.dimensiones[v.filas].etiqueta,
      columnas: cols, filas: filasT, total: totalT, semaforoTitulo: null
    };
  }

  /** Dimensiones por las que un visual puede filtrar a los demás; la primera es la principal. */
  function dimensionesDe(def) {
    switch (def.tipo) {
      case 'barras': case 'lineas': case 'pareto': case 'embudo': return [def.eje];
      case 'tabla': return [def.filas];
      case 'calor': return [def.filas, def.columnas];
    }
    return [];
  }

  /** Embudo: etapas en el orden de la dimensión, con lo que pasa de cada una a la siguiente. */
  function calcularEmbudo(modelo, v, f) {
    var indice = modelo.dimensiones[v.eje].indice;
    var grupos = modelo.agruparPor([v.medida], v.eje, f, { conVacios: true });
    // Una etapa sin filas es un cero (nadie llegó); si no hay ninguna fila, no hay embudo
    var hay = grupos.some(function (g) { return g.valores[0] !== null; });
    var etapas = hay ? grupos.map(function (g) { return { id: g.id, nombre: g.nombre, corto: g.corto, valor: g.valores[0] || 0 }; }) : [];
    var conConversion = v.conversion !== false;
    var menor = null;
    etapas.forEach(function (e, i) {
      var sig = etapas[i + 1];
      e.delInicio = conConversion && etapas[0].valor ? e.valor / etapas[0].valor : null;
      // Solo entre etapas vecinas: con un filtro que salta etapas, la división no diría nada
      e.conversion = conConversion && sig && e.valor && indice[sig.id] === indice[e.id] + 1 ? sig.valor / e.valor : null;
      if (e.conversion !== null && (menor === null || e.conversion < etapas[menor].conversion)) menor = i;
    });
    return {
      tipo: 'embudo', dimension: v.eje, categorias: etapas, conConversion: conConversion, menorPaso: menor,
      medidaNombre: nombreMedida(modelo, v.medida, v.nombre), formato: v.formato || modelo.formatoDe(v.medida)
    };
  }

  /** Paso redondo (1, 2, 2,5 o 5 × 10ⁿ) para partir un rango en tramos. */
  function pasoRedondo(rango, partes) {
    var bruto = rango / partes;
    var base = Math.pow(10, Math.floor(Math.log10(bruto)));
    var f = bruto / base - 1e-9;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * base;
  }

  /** Formato corto de un corte de la escala, sin redondear lo que dice: 12 500 → «12,5 mil». */
  function formatoCorte(x, formato) {
    var f = combinar(formato, null);
    var a = Math.abs(x), factor = 1;
    if (f.tipo === 'porcentaje' || f.tipo === 'puntos') factor = 0.01;
    else if (f.tipo !== 'indice') {
      f.escala = a >= 1e6 ? 'M' : (a >= 1e4 ? 'mil' : null);
      factor = f.escala === 'M' ? 1e6 : (f.escala === 'mil' ? 1e3 : 1);
    }
    var n = a / factor;
    f.decimales = 0;
    while (f.decimales < 4 && Math.abs(Number(n.toFixed(f.decimales)) - n) > 1e-9 * Math.max(1, n)) f.decimales++;
    return f;
  }

  /**
   * Niveles de color: cada uno va de `desde` (incluido) a `hasta` (sin incluir). Con `umbrales`,
   * los que fija la vista. Sin ellos, tramos iguales y redondos; si hay ceros y ningún negativo,
   * el cero ocupa solo el primer nivel, para que «nada» no se confunda con «poco». Los conteos
   * pequeños (hasta cinco enteros seguidos, como 0 y 1) llevan un nivel por número.
   */
  function nivelesCalor(valores, visual, texto) {
    if (!valores.length) return [];
    var cortes = visual.umbrales;
    var conCero = false, uno = false;
    if (!cortes) {
      var min = Math.min.apply(null, valores), max = Math.max.apply(null, valores);
      var enteros = valores.every(Number.isInteger);
      cortes = [];
      uno = enteros && max - min < NIVELES_CALOR;
      if (uno) {
        for (var x = min + 1; x <= max; x++) cortes.push(x);
      } else {
        conCero = min === 0;
        var base = Math.min(min, 0);
        var partes = conCero ? NIVELES_CALOR - 1 : NIVELES_CALOR;
        var paso = pasoRedondo(Math.max(max, 0) - base, partes);
        if (enteros) paso = Math.ceil(paso);
        var inicio = Math.floor(base / paso + 1e-9) * paso;
        if (conCero) cortes.push(Number.MIN_VALUE);
        for (var i = 1; i < partes && inicio + i * paso <= max; i++) cortes.push(Number((inicio + i * paso).toPrecision(12)));
      }
    }
    var n = cortes.length + 1;
    // Con menos de cinco niveles, los tonos se reparten para que sigan bien separados
    var tonos = [[max > 0 ? 4 : 1], [1, 4], [1, 3, 5], [1, 2, 4, 5], [1, 2, 3, 4, 5]][n - 1];
    return tonos.map(function (tono, k) {
      var hasta = k < n - 1 ? cortes[k] : Infinity;
      var t;
      if (visual.etiquetas) t = visual.etiquetas[k];
      else if (uno) t = texto(min + k);
      else if (conCero && k === 0) t = texto(0);
      else if (k === 0 || (conCero && k === 1)) t = hasta === Infinity ? 'Más de ' + texto(0) : 'Menos de ' + texto(hasta);
      else t = hasta === Infinity ? texto(cortes[k - 1]) + ' o más' : texto(cortes[k - 1]) + ' a ' + texto(hasta);
      return { hasta: hasta, texto: t, tono: tono };
    });
  }

  /** Mapa de calor: dos dimensiones, una medida y el nivel de color de cada celda. */
  function calcularCalor(modelo, v, f) {
    var formato = v.formato || modelo.formatoDe(v.medida);
    var porTotal = v.orden === 'desc' || v.orden === 'asc';
    var valoresDe = function (d) {
      var elegidos = f[d];
      return modelo.dimensiones[d].valores.filter(function (x) { return !elegidos || elegidos.indexOf(x.id) >= 0; });
    };
    var en = function (fila, columna) {
      var extra = {};
      if (fila) extra[v.filas] = [fila.id];
      if (columna) extra[v.columnas] = [columna.id];
      return combinar(f, extra);
    };
    var columnas = valoresDe(v.columnas);
    var filas = valoresDe(v.filas).map(function (x) {
      return {
        id: x.id, nombre: x.nombre,
        celdas: columnas.map(function (c) {
          var ctx = en(x, c);
          if (v.aplica && !modelo.evaluar(v.aplica, ctx)) return { estado: 'no-aplica', valor: null };
          var valor = modelo.evaluar(v.medida, ctx);
          return { estado: valor === null ? 'sin-dato' : 'valor', valor: valor };
        }),
        total: v.total || porTotal ? modelo.evaluar(v.medida, en(x, null)) : null
      };
    }).filter(function (fila) { return fila.celdas.some(function (c) { return c.estado === 'valor'; }); });
    if (porTotal) {
      var signo = v.orden === 'desc' ? -1 : 1;
      filas.sort(function (a, b) {
        if (a.total === null) return 1;
        if (b.total === null) return -1;
        return signo * (a.total - b.total);
      });
    }

    var celdas = filas.reduce(function (l, fila) { return l.concat(fila.celdas); }, []);
    var conValor = celdas.filter(function (c) { return c.estado === 'valor'; });
    var niveles = nivelesCalor(conValor.map(function (c) { return c.valor; }), v, function (x) { return modelo.formatear(x, formatoCorte(x, formato)); });
    conValor.forEach(function (c) {
      var nivel = niveles.filter(function (n) { return c.valor < n.hasta; })[0];
      c.tono = nivel.tono;
      c.nivel = nivel.texto;
    });
    var hay = function (estado) { return celdas.some(function (c) { return c.estado === estado; }); };
    return {
      tipo: 'calor', dimension: v.filas, dimensionColumnas: v.columnas,
      filasEtiqueta: modelo.dimensiones[v.filas].etiqueta, columnasEtiqueta: modelo.dimensiones[v.columnas].etiqueta,
      columnas: columnas.map(function (c) { return { id: c.id, nombre: c.nombre, corto: c.corto || c.nombre }; }),
      filas: filas, niveles: niveles, hayNoAplica: hay('no-aplica'), haySinDato: hay('sin-dato'),
      total: v.total && filas.length ? {
        nombre: 'Total', valores: columnas.map(function (c) { return modelo.evaluar(v.medida, en(null, c)); }), total: modelo.evaluar(v.medida, f)
      } : null,
      medidaNombre: nombreMedida(modelo, v.medida, v.nombre), formato: formato
    };
  }

  function calcularVisual(modelo, visual, filtros) {
    var v = visual;
    var f = filtros || {};
    if (v.ignora) {
      // Como «Editar interacciones → Ninguno» en Power BI: estas dimensiones no filtran el visual
      var sinIgnoradas = {};
      Object.keys(f).forEach(function (d) { if (v.ignora.indexOf(d) < 0) sinIgnoradas[d] = f[d]; });
      f = sinIgnoradas;
    }
    switch (v.tipo) {
      case 'kpi': {
        var valor = modelo.evaluar(v.medida, f);
        var comp = v.comparar ? modelo.evaluar(v.comparar, f) : null;
        var delta = null;
        var tipoDelta = v.delta || 'porcentaje';
        if (valor !== null && comp !== null) {
          if (tipoDelta === 'porcentaje') delta = comp === 0 ? null : (valor - comp) / Math.abs(comp);
          else delta = valor - comp;
        }
        var tendencia = v.tendencia ? modelo.agruparPor([v.medida], v.tendencia, f).slice(-12).map(function (g) {
          return { id: g.id, nombre: g.nombre, valor: g.valores[0] };
        }) : null;
        return {
          tipo: 'kpi', etiqueta: nombreMedida(modelo, v.medida, v.etiqueta), valor: valor, comparacion: comp,
          comparacionEtiqueta: v.comparar ? nombreMedida(modelo, v.comparar, v.comparar_etiqueta) : null,
          delta: delta, tipoDelta: tipoDelta, estado: estadoDelta(delta, v.sentido), tendencia: tendencia,
          formato: v.formato || modelo.formatoDe(v.medida)
        };
      }
      case 'lineas':
      case 'barras': {
        var medidas = v.series.map(function (s) { return s.medida; });
        var grupos = modelo.agruparPor(medidas, v.eje, f, { acumulado: v.tipo === 'lineas' && v.acumulado });
        if (v.tipo === 'barras' && v.orden && v.orden !== 'dimension') {
          var signo = v.orden === 'desc' ? -1 : 1;
          grupos.sort(function (a, b) {
            var x = a.valores[0], y = b.valores[0];
            if (x === null) return 1;
            if (y === null) return -1;
            return signo * (x - y);
          });
        }
        if (v.tipo === 'barras' && v.top && grupos.length > v.top + 1) {
          var resto = grupos.slice(v.top);
          grupos = grupos.slice(0, v.top);
          if (v.otros !== false) {
            var fr = combinar(f, {});
            fr[v.eje] = resto.map(function (g) { return g.id; });
            grupos.push({
              id: null, nombre: 'Otros (' + resto.length + ')', corto: 'Otros', otros: true,
              valores: medidas.map(function (m) { return modelo.evaluar(m, fr); })
            });
          }
        }
        return {
          tipo: v.tipo, dimension: v.eje,
          categorias: grupos.map(function (g) { return { id: g.id, nombre: g.nombre, corto: g.corto, otros: !!g.otros }; }),
          series: v.series.map(function (s, i) {
            return {
              medida: s.medida, nombre: nombreMedida(modelo, s.medida, s.nombre), color: s.color || ('serie-' + (i + 1)),
              estilo: s.estilo || 'continua', formato: s.formato || modelo.formatoDe(s.medida),
              forma: v.tipo === 'barras' && s.tipo === 'linea' ? 'linea' : (v.tipo === 'barras' ? 'barra' : 'linea'),
              eje: s.eje === 'secundario' ? 'secundario' : 'principal',
              valores: grupos.map(function (g) { return g.valores[i]; })
            };
          })
        };
      }
      case 'cascada': {
        var inicio = modelo.evaluar(v.inicio.medida, f);
        var fin = modelo.evaluar(v.fin.medida, f);
        var pasos = modelo.agruparPor([v.pasos.medida], v.pasos.dimension, f).map(function (g) {
          return { id: g.id, nombre: g.nombre, corto: g.corto, valor: g.valores[0] || 0 };
        });
        if (v.pasos.orden === 'impacto') pasos.sort(function (a, b) { return Math.abs(b.valor) - Math.abs(a.valor); });
        var max = v.pasos.maximo || 8;
        if (pasos.length > max) {
          var ordenados = pasos.slice().sort(function (a, b) { return Math.abs(b.valor) - Math.abs(a.valor); });
          var quedan = {};
          ordenados.slice(0, max - 1).forEach(function (x) { quedan[x.id] = true; });
          var plegados = pasos.filter(function (x) { return !quedan[x.id]; });
          pasos = pasos.filter(function (x) { return quedan[x.id]; });
          pasos.push({ id: null, nombre: 'Otros (' + plegados.length + ')', corto: 'Otros', otros: true,
            valor: plegados.reduce(function (s, x) { return s + x.valor; }, 0) });
        }
        var acumulado = inicio || 0;
        var barras = [{ id: null, nombre: v.inicio.etiqueta || nombreMedida(modelo, v.inicio.medida), corto: v.inicio.corto || null, tipo: 'total', desde: 0, hasta: inicio || 0, valor: inicio }];
        pasos.forEach(function (x) {
          barras.push({ id: x.id, nombre: x.nombre, corto: x.corto, tipo: x.valor >= 0 ? 'sube' : 'baja', desde: acumulado, hasta: acumulado + x.valor, valor: x.valor, otros: !!x.otros });
          acumulado += x.valor;
        });
        barras.push({ id: null, nombre: v.fin.etiqueta || nombreMedida(modelo, v.fin.medida), corto: v.fin.corto || null, tipo: 'total', desde: 0, hasta: fin || 0, valor: fin });
        var descuadre = (inicio === null || fin === null) ? null : acumulado - fin;
        var tol = Math.max(1e-6, Math.abs(fin || 0) * 1e-9);
        return {
          tipo: 'cascada', dimension: v.pasos.dimension, barras: barras,
          descuadre: descuadre !== null && Math.abs(descuadre) > tol ? descuadre : 0,
          formato: v.formato || modelo.formatoDe(v.fin.medida)
        };
      }
      case 'pareto': {
        var g = modelo.agruparPor([v.medida], v.eje, f)
          .filter(function (x) { return x.valores[0] !== null && x.valores[0] > 0; })
          .sort(function (a, b) { return b.valores[0] - a.valores[0]; });
        var total = g.reduce(function (s, x) { return s + x.valores[0]; }, 0);
        var top = v.top || 15;
        var filas = g.slice(0, top).map(function (x) { return { id: x.id, nombre: x.nombre, corto: x.corto, valor: x.valores[0] }; });
        if (g.length > top) {
          var resto2 = g.slice(top);
          filas.push({ id: null, nombre: 'Resto (' + resto2.length + ')', corto: 'Resto', otros: true,
            valor: resto2.reduce(function (s, x) { return s + x.valores[0]; }, 0) });
        }
        var acum = 0;
        var umbral = v.umbral || 0.8;
        var alcanza = null;
        filas.forEach(function (x, i) {
          x.participacion = total ? x.valor / total : null;
          acum += x.valor;
          x.acumulado = total ? acum / total : null;
          if (alcanza === null && x.acumulado !== null && x.acumulado >= umbral - 1e-12 && !x.otros) alcanza = i + 1;
        });
        return {
          tipo: 'pareto', dimension: v.eje, filas: filas, total: total, umbral: umbral,
          categoriasTotales: g.length, alcanzaUmbral: alcanza,
          medidaNombre: nombreMedida(modelo, v.medida, v.nombre), formato: v.formato || modelo.formatoDe(v.medida)
        };
      }
      case 'embudo': return calcularEmbudo(modelo, v, f);
      case 'calor': return calcularCalor(modelo, v, f);
      case 'tabla': {
        if (v.pivote) return tablaPivote(modelo, v, f);
        var cols = v.columnas.map(function (c) {
          return { medida: c.medida, titulo: c.titulo || modelo.medida(c.medida).etiqueta, formato: c.formato || modelo.formatoDe(c.medida) };
        });
        var medidasTabla = cols.map(function (c) { return c.medida; });
        var conSemaforo = v.semaforo ? medidasTabla.concat(v.semaforo.medida) : medidasTabla;
        var gruposT = modelo.agruparPor(conSemaforo, v.filas, f);
        var filasT = gruposT.map(function (gr) {
          return {
            id: gr.id, nombre: gr.nombre, valores: gr.valores.slice(0, cols.length),
            semaforo: v.semaforo ? semaforo(gr.valores[cols.length], v.semaforo) : null
          };
        });
        if (v.orden) {
          var k = medidasTabla.indexOf(v.orden.medida);
          var s2 = v.orden.sentido === 'asc' ? 1 : -1;
          if (k >= 0) filasT.sort(function (a, b) {
            if (a.valores[k] === null) return 1;
            if (b.valores[k] === null) return -1;
            return s2 * (a.valores[k] - b.valores[k]);
          });
        }
        var totalT = v.total ? {
          nombre: v.total_etiqueta || 'Total',
          valores: medidasTabla.map(function (m) { return modelo.evaluar(m, f); }),
          semaforo: v.semaforo ? semaforo(modelo.evaluar(v.semaforo.medida, f), v.semaforo) : null
        } : null;
        return {
          tipo: 'tabla', dimension: v.filas, dimensionEtiqueta: modelo.dimensiones[v.filas].etiqueta,
          columnas: cols, filas: filasT, total: totalT,
          semaforoTitulo: v.semaforo ? (v.semaforo.titulo || 'Estado') : null
        };
      }
    }
    throw new Error('Tipo de visual desconocido: ' + v.tipo);
  }

  return {
    CONTRATO_MODELO: CONTRATO_MODELO,
    CONTRATO_VISTA: CONTRATO_VISTA,
    ErrorContrato: ErrorContrato,
    validarModelo: validarModelo,
    validarVista: validarVista,
    crear: crear,
    formatear: formatear,
    combinar: combinar,
    intersectar: intersectar,
    claveFiltros: claveFiltros,
    dimensionesDe: dimensionesDe,
    calcularVisual: calcularVisual
  };
}));
