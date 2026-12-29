/* =========================================================================
   Tablero: opciones de ECharts por tipo de visual (líneas, barras, cascada,
   Pareto, funnel). Recibe los datos ya calculados por modelo.js y devuelve la opción.
   Reglas de marca (skill dataviz + DISENO.md): marcas finas, un solo eje,
   color por entidad y nunca por rango, texto siempre en tinta, rejilla tenue.
   ========================================================================= */
(function (raiz) {
  'use strict';
  var T = raiz.Tablero = raiz.Tablero || {};
  var formatear = T.modelo.formatear;

  /* --- Tema: se lee de las variables CSS de .tablero (tablero.css) --- */
  function tema(nodo) {
    var cs = getComputedStyle(nodo);
    var v = function (n, d) { var x = cs.getPropertyValue(n).trim(); return x || d; };
    return {
      serie: {
        'serie-1': v('--serie-1', '#00836E'),
        'serie-2': v('--serie-2', '#C27B32'),
        'serie-3': v('--serie-3', '#5A78C8'),
        'serie-4': v('--serie-4', '#8E3F6E'),
        contexto: v('--serie-contexto', '#A9AFA9')
      },
      positivo: v('--color-positivo', '#4C7A1E'),
      negativo: v('--color-negativo', '#AE2F2A'),
      total: v('--viz-total', '#46524D'),
      tinta: v('--color-tinta', '#252B29'),
      texto: v('--color-grafito', '#4A5450'),
      secundario: v('--color-grafito', '#4A5450'),
      rejilla: v('--viz-rejilla', '#ECE8E0'),
      eje: v('--viz-eje', '#B5BAB3'),
      seleccion: v('--color-tinta', '#252B29'),
      superficie: v('--color-hoja', '#FFFFFF'),
      linea: v('--color-linea', '#E3DFD6'),
      fuente: v('--fuente-texto', 'Archivo, "Segoe UI", Arial, sans-serif')
    };
  }

  function escapar(s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  var OPACIDAD_ATENUADA = 0.28;

  function base(t, ctx) {
    var animar = !!ctx.animar;
    return {
      animation: animar,
      animationDuration: 700,
      animationEasing: 'cubicOut',
      animationDelay: function (i) { return (ctx.retraso || 0) + i * 18; },
      animationDurationUpdate: ctx.transicion ? 320 : 0,
      animationEasingUpdate: 'cubicInOut',
      textStyle: { fontFamily: t.fuente, color: t.texto, fontSize: 12 },
      aria: { enabled: false },
      tooltip: {
        confine: true,
        backgroundColor: t.superficie,
        borderColor: t.linea,
        borderWidth: 1,
        padding: [8, 10],
        textStyle: { color: t.tinta, fontFamily: t.fuente, fontSize: 13 },
        extraCssText: 'border-radius:4px;box-shadow:0 2px 10px rgba(37,43,41,.1);line-height:1.45;',
        transitionDuration: 0.12
      }
    };
  }

  /* --- Tooltip: el valor manda, el nombre acompaña; clave de línea, no caja --- */
  function clave(color, estilo) {
    var borde = estilo === 'discontinua' ? 'dashed' : 'solid';
    return '<span style="display:inline-block;width:14px;height:0;border-top:2px ' + borde + ' ' + color +
      ';margin-right:8px;vertical-align:middle"></span>';
  }
  function filaTooltip(color, estilo, valor, nombre, t) {
    return '<div style="white-space:nowrap">' + (color ? clave(color, estilo) : '') +
      '<b style="font-weight:600">' + escapar(valor) + '</b> <span style="color:' + t.secundario + '">' + escapar(nombre) + '</span></div>';
  }
  function tituloTooltip(texto, t) {
    return '<div style="color:' + t.secundario + ';font-size:12px;margin-bottom:4px">' + escapar(texto) + '</div>';
  }

  /* --- Escala «bonita» propia: marcas redondas y los mismos decimales en todo el eje --- */
  function pasoBonito(rango, partes) {
    var bruto = rango / partes;
    var base = Math.pow(10, Math.floor(Math.log10(bruto)));
    var f = bruto / base;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * base;
  }
  function decimalesDe(x) {
    var r = function (v) { return Math.round(v * 1e6) / 1e6; };
    if (Number.isInteger(r(x))) return 0;
    if (Number.isInteger(r(x * 10))) return 1;
    return 2;
  }
  /** valores: los datos del eje; o: { desdeCero, partes, min, max } fijos opcionales */
  function escalaBonita(valores, o) {
    var v = valores.filter(function (x) { return x !== null && x !== undefined && isFinite(x); });
    var min = v.length ? Math.min.apply(null, v) : 0;
    var max = v.length ? Math.max.apply(null, v) : 1;
    if (o.desdeCero) { min = Math.min(0, min); max = Math.max(0, max); }
    if (min === max) max = min + (Math.abs(min) || 1);
    var paso = pasoBonito(max - min, o.partes || 5);
    var lo = Math.floor(min / paso + 1e-9) * paso;
    var hi = Math.ceil(max / paso - 1e-9) * paso;
    return { min: o.min !== undefined ? o.min : lo, max: o.max !== undefined ? o.max : hi, intervalo: paso };
  }
  function formatoDeEje(formato, escala) {
    var f = {};
    Object.keys(formato || {}).forEach(function (k) { f[k] = formato[k]; });
    var tipo = f.tipo || 'numero';
    var paso = escala.intervalo;
    if (tipo === 'porcentaje' || tipo === 'puntos') { f.decimales = decimalesDe(paso * 100); return f; }
    if (tipo === 'indice') { f.decimales = decimalesDe(paso); return f; }
    var tope = Math.max(Math.abs(escala.min), Math.abs(escala.max));
    f.escala = tope >= 1e6 ? 'M' : (tope >= 1e4 ? 'mil' : undefined);
    var factor = f.escala === 'M' ? 1e6 : (f.escala === 'mil' ? 1e3 : 1);
    f.decimales = decimalesDe(paso / factor);
    return f;
  }

  function ejeValor(t, formato, ctx, extra, valores, opcionesEscala) {
    var escala = escalaBonita(valores || [], opcionesEscala || {});
    var fEje = formatoDeEje(formato, escala);
    var eje = {
      type: 'value',
      min: escala.min, max: escala.max, interval: escala.intervalo,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: t.rejilla, width: 1, type: 'solid' } },
      axisLabel: {
        color: t.secundario, fontSize: 12,
        formatter: function (x) { return formatear(x, fEje, { simbolo: ctx.simbolo }); }
      }
    };
    Object.keys(extra || {}).forEach(function (k) { eje[k] = extra[k]; });
    return eje;
  }
  function todos(series) {
    return series.reduce(function (a, s) { return a.concat(s.valores); }, []);
  }

  function ejeCategoria(t, nombres, extra) {
    var eje = {
      type: 'category',
      data: nombres,
      axisLine: { lineStyle: { color: t.eje, width: 1 } },
      axisTick: { show: false },
      axisLabel: { color: t.secundario, fontSize: 12, hideOverlap: true }
    };
    Object.keys(extra || {}).forEach(function (k) { eje[k] = extra[k]; });
    return eje;
  }

  function lineaReferencia(t, ref, formato, ctx, eje, posicion) {
    if (!ref) return null;
    var dato = {};
    dato[eje || 'yAxis'] = ref.valor;
    return {
      silent: true,
      symbol: 'none',
      lineStyle: { color: t.secundario, width: 1.5, type: [6, 4] },
      label: {
        show: true, position: posicion || (eje === 'xAxis' ? 'end' : 'insideEndTop'), color: t.secundario, fontSize: 12,
        formatter: (ref.etiqueta ? ref.etiqueta + ' ' : '') + formatear(ref.valor, ref.formato || formato, { simbolo: ctx.simbolo })
      },
      data: [dato]
    };
  }

  /* ---------------------------------------------------------------------
     Líneas: real frente a plan, curva S (acumulado o fotos semiaditivas)
     --------------------------------------------------------------------- */
  function lineas(datos, visual, t, ctx) {
    var o = base(t, ctx);
    var nombres = datos.categorias.map(function (c) { return c.corto || c.nombre; });
    var formato = datos.series[0].formato;
    var conEtiqueta = visual.etiqueta_final !== false;
    o.grid = { left: 8, right: conEtiqueta ? 64 : 16, top: 16, bottom: 4, containLabel: true };
    o.xAxis = ejeCategoria(t, nombres, { boundaryGap: false });
    o.yAxis = ejeValor(t, formato, ctx, {}, todos(datos.series).concat(visual.referencia ? [visual.referencia.valor] : []), { desdeCero: !!visual.desde_cero });
    o.tooltip.trigger = 'axis';
    o.tooltip.axisPointer = { type: 'line', lineStyle: { color: t.eje, width: 1 } };
    o.tooltip.formatter = function (ps) {
      var i = ps[0].dataIndex;
      return tituloTooltip(datos.categorias[i].nombre, t) + ps.map(function (p) {
        var s = datos.series[p.seriesIndex];
        return filaTooltip(t.serie[s.color], s.estilo, formatear(p.value, s.formato, { simbolo: ctx.simbolo }), s.nombre, t);
      }).join('');
    };
    o.series = datos.series.map(function (s, i) {
      var color = t.serie[s.color];
      var serie = {
        id: 's' + i, name: s.nombre, type: 'line', data: s.valores,
        showSymbol: datos.categorias.length <= 2, symbol: 'circle', symbolSize: 8,
        connectNulls: false, z: 10 - i,
        lineStyle: { width: 2, color: color, type: s.estilo === 'discontinua' ? [6, 4] : 'solid', cap: 'round', join: 'round' },
        itemStyle: { color: color, borderColor: t.superficie, borderWidth: 2 },
        emphasis: { disabled: true }
      };
      if (visual.area && i === 0) serie.areaStyle = { color: color, opacity: 0.1 };
      if (conEtiqueta && i === 0) {
        serie.endLabel = {
          show: s.valores.some(function (x) { return x !== null && x !== undefined; }),   // sin valores, el rótulo caería fuera del gráfico
          distance: 6, color: t.tinta, fontWeight: 600, fontSize: 12,
          formatter: function (p) { return formatear(p.value, s.formato, { simbolo: ctx.simbolo }); }
        };
      }
      return serie;
    });
    var marcas = [];
    var ref = lineaReferencia(t, visual.referencia, formato, ctx);
    if (ref) marcas = marcas.concat(ref.data.map(function (d) { d.lineStyle = ref.lineStyle; d.label = ref.label; return d; }));
    if (ctx.seleccion && ctx.seleccion.length) {
      datos.categorias.forEach(function (c, i) {
        if (ctx.seleccion.indexOf(c.id) >= 0) {
          marcas.push({ xAxis: i, lineStyle: { color: t.seleccion, width: 2, type: 'solid' }, label: { show: false } });
        }
      });
    }
    // Siempre se declara (aunque vacía): al fusionar opciones, una marca vieja no debe quedarse
    o.series[0].markLine = { silent: true, symbol: 'none', animation: false, data: marcas };
    return o;
  }

  /* ---------------------------------------------------------------------
     Barras: horizontales (ranking) y agrupadas (real frente a plan)
     --------------------------------------------------------------------- */
  function barras(datos, visual, t, ctx) {
    var o = base(t, ctx);
    var horizontal = visual.orientacion === 'horizontal';
    var nombres = datos.categorias.map(function (c) { return horizontal ? c.nombre : (c.corto || c.nombre); });
    var formato = datos.series[0].formato;
    var varias = datos.series.length > 1;
    var etiquetas = visual.etiquetas !== undefined ? visual.etiquetas : (!varias && (horizontal || datos.categorias.length <= 12));
    var anchoEtiqueta = Math.max(80, Math.min(200, Math.round((ctx.ancho || 600) * 0.42)));

    var cat = ejeCategoria(t, nombres, horizontal ? {
      inverse: true,
      axisLine: { show: false },
      axisLabel: { color: t.texto, fontSize: 12, width: anchoEtiqueta, overflow: 'truncate', interval: 0 }
    } : { axisLabel: { color: t.secundario, fontSize: 12, interval: 0, hideOverlap: true, width: 80, overflow: 'truncate' } });
    // Combinado: series con forma «linea» y, opcionalmente, en un eje secundario (solo vertical)
    var principales = datos.series.filter(function (s) { return s.eje !== 'secundario'; });
    var secundarias = datos.series.filter(function (s) { return s.eje === 'secundario'; });
    var val = ejeValor(t, formato, ctx, {}, todos(principales).concat(visual.referencia ? [visual.referencia.valor] : []), { desdeCero: true });
    if (horizontal && etiquetas) { val.axisLabel.show = false; val.splitLine.show = false; }
    /* Con negativos, su etiqueta sale a la izquierda de la barra: se aparta el nombre para que no se pisen */
    if (horizontal && etiquetas && todos(principales).some(function (x) { return x < 0; })) cat.axisLabel.margin = 68;
    var val2 = secundarias.length && !horizontal
      ? ejeValor(t, secundarias[0].formato, ctx, { position: 'right', splitLine: { show: false } }, todos(secundarias), { desdeCero: true })
      : null;

    o.grid = horizontal
      ? { left: 8, right: etiquetas ? 64 : 20, top: visual.referencia ? 24 : 8, bottom: 4, containLabel: true }
      : { left: 8, right: 12, top: etiquetas ? 24 : 16, bottom: 4, containLabel: true };
    o.xAxis = horizontal ? val : cat;
    o.yAxis = horizontal ? cat : (val2 ? [val, val2] : val);
    o.tooltip.trigger = 'axis';
    o.tooltip.axisPointer = { type: 'shadow', shadowStyle: { color: 'rgba(22,78,69,0.07)' } };
    o.tooltip.formatter = function (ps) {
      var i = ps[0].dataIndex;
      return tituloTooltip(datos.categorias[i].nombre, t) + ps.map(function (p) {
        var s = datos.series[p.seriesIndex];
        return filaTooltip(t.serie[s.color], s.forma === 'linea' ? s.estilo : 'continua', formatear(s.valores[i], s.formato, { simbolo: ctx.simbolo }), s.nombre, t);
      }).join('');
    };
    var sel = ctx.seleccion && ctx.seleccion.length ? ctx.seleccion : null;
    o.series = datos.series.map(function (s, k) {
      var color = t.serie[s.color];
      if (s.forma === 'linea') {
        var linea = {
          id: 's' + k, name: s.nombre, type: 'line', data: s.valores, z: 12,
          showSymbol: true, symbol: 'circle', symbolSize: 7, connectNulls: false,
          lineStyle: { width: 2, color: color, type: s.estilo === 'discontinua' ? [6, 4] : 'solid', cap: 'round', join: 'round' },
          itemStyle: { color: color, borderColor: t.superficie, borderWidth: 2 },
          emphasis: { disabled: true },
          markLine: { data: [] }
        };
        if (horizontal) linea.xAxisIndex = 0;
        else linea.yAxisIndex = s.eje === 'secundario' && val2 ? 1 : 0;
        return linea;
      }
      return {
        id: 's' + k, name: s.nombre, type: 'bar', yAxisIndex: !horizontal && s.eje === 'secundario' && val2 ? 1 : 0,
        barMaxWidth: horizontal ? 18 : 24,
        barGap: '10%', barCategoryGap: horizontal ? '38%' : '34%',
        data: s.valores.map(function (x, i) {
          var negativo = x !== null && x < 0;
          var radio = horizontal ? (negativo ? [4, 0, 0, 4] : [0, 4, 4, 0]) : (negativo ? [0, 0, 4, 4] : [4, 4, 0, 0]);
          var c = datos.categorias[i];
          return {
            value: x,
            itemStyle: {
              color: c.otros ? t.serie.contexto : color, borderRadius: radio,
              opacity: sel && c.id !== null && sel.indexOf(c.id) < 0 ? OPACIDAD_ATENUADA : (sel && c.id === null ? OPACIDAD_ATENUADA : 1)
            },
            label: etiquetas ? { position: horizontal ? (negativo ? 'left' : 'right') : (negativo ? 'bottom' : 'top') } : undefined
          };
        }),
        label: {
          show: !!etiquetas, color: t.tinta, fontSize: 12, fontWeight: 600, distance: 4,
          formatter: function (p) { return formatear(p.value, s.formato, { simbolo: ctx.simbolo, compacto: !horizontal && !visual.etiquetas_completas }); }
        },
        emphasis: { disabled: true },
        markLine: (k === 0 && lineaReferencia(t, visual.referencia, formato, ctx, horizontal ? 'xAxis' : 'yAxis')) || { data: [] }
      };
    });
    return o;
  }

  /* ---------------------------------------------------------------------
     Cascada: puente del resultado (inicio → pasos → fin)
     --------------------------------------------------------------------- */
  function cascada(datos, visual, t, ctx) {
    var o = base(t, ctx);
    var n = datos.barras.length;
    var banda = (ctx.ancho || 600) / Math.max(n, 1);
    /* Etiquetas: todas si caben; si no, solo los totales y el paso de mayor impacto (la historia) */
    var mayor = -1, mayorAbs = -1;
    datos.barras.forEach(function (b, i) { if (b.tipo !== 'total' && Math.abs(b.valor || 0) > mayorAbs) { mayorAbs = Math.abs(b.valor || 0); mayor = i; } });
    var conEtiqueta = function (b, i) { return banda >= 64 || b.tipo === 'total' || i === mayor; };
    var conEtiquetas = banda >= 28;
    var topeAbs = 0;
    datos.barras.forEach(function (b) { topeAbs = Math.max(topeAbs, Math.abs(b.desde), Math.abs(b.hasta)); });
    var escalaEtiqueta = topeAbs >= 1e6 ? 'M' : (topeAbs >= 1e4 ? 'mil' : undefined);
    var factorEtiqueta = escalaEtiqueta === 'M' ? 1e6 : (escalaEtiqueta === 'mil' ? 1e3 : 1);
    /* Etiqueta corta, sin símbolo (el eje ya lo dice); dos decimales si el paso es menor a una unidad */
    var etiquetaDe = function (b) {
      var f = { tipo: 'numero', escala: escalaEtiqueta, decimales: Math.abs(b.valor || 0) / factorEtiqueta < 1 ? 2 : 1 };
      return formatear(b.valor, f, { signo: b.tipo !== 'total' });
    };
    var nombres = datos.barras.map(function (b) { return b.corto || b.nombre; });
    var colorDe = function (b) { return b.tipo === 'total' ? t.total : (b.tipo === 'sube' ? t.positivo : t.negativo); };
    var minimo = 0, maximo = 0;
    datos.barras.forEach(function (b) { minimo = Math.min(minimo, b.desde, b.hasta); maximo = Math.max(maximo, b.desde, b.hasta); });

    o.grid = { left: 8, right: 8, top: conEtiquetas ? 24 : 12, bottom: 4, containLabel: true };
    o.xAxis = ejeCategoria(t, nombres, {
      axisLabel: banda >= 58
        ? { color: t.secundario, fontSize: 11, interval: 0, width: banda - 6, overflow: 'break', lineHeight: 13 }
        : { color: t.secundario, fontSize: 11, interval: 0, rotate: 40, width: 84, overflow: 'truncate' }
    });
    o.yAxis = ejeValor(t, datos.formato, ctx, {}, [minimo, maximo], { desdeCero: true });
    o.tooltip.trigger = 'item';
    o.tooltip.formatter = function (p) {
      var b = datos.barras[p.dataIndex];
      var f = datos.formato;
      if (b.tipo === 'total') return tituloTooltip(b.nombre, t) + filaTooltip(null, null, formatear(b.valor, f, { simbolo: ctx.simbolo }), '', t);
      return tituloTooltip(b.nombre, t) +
        filaTooltip(colorDe(b), 'continua', formatear(b.valor, f, { simbolo: ctx.simbolo, signo: true }), 'de impacto', t) +
        '<div style="color:' + t.secundario + ';font-size:12px">De ' + escapar(formatear(b.desde, f, { simbolo: ctx.simbolo })) +
        ' a ' + escapar(formatear(b.hasta, f, { simbolo: ctx.simbolo })) + '</div>';
    };
    o.series = [{
      id: 'cascada', type: 'custom',
      data: datos.barras.map(function (b, i) {
        return { value: [i, Math.min(b.desde, b.hasta), Math.max(b.desde, b.hasta), b.hasta], itemStyle: { color: colorDe(b) } };
      }),
      encode: { x: 0, y: [1, 2] },
      renderItem: function (params, api) {
        var i = api.value(0);
        var b = datos.barras[i];
        var arriba = api.coord([i, api.value(2)]);
        var abajo = api.coord([i, api.value(1)]);
        var w = Math.min(api.size([1, 0])[0] * 0.62, 44);
        var x = arriba[0] - w / 2;
        var rect = {
          type: 'rect',
          shape: { x: x, y: arriba[1], width: w, height: Math.max(abajo[1] - arriba[1], 1), r: 2 },
          style: { fill: api.visual('color') }
        };
        if (conEtiquetas && conEtiqueta(b, i)) {
          rect.textContent = {
            style: {
              text: etiquetaDe(b),
              fill: t.tinta, fontSize: 11, fontWeight: 600, fontFamily: t.fuente
            }
          };
          rect.textConfig = { position: b.tipo === 'baja' ? 'bottom' : 'top', distance: 4 };
        }
        var hijos = [rect];
        if (i < n - 1) {
          var nivel = api.coord([i, api.value(3)]);
          var siguiente = api.coord([i + 1, api.value(3)]);
          hijos.push({
            type: 'line', silent: true,
            shape: { x1: x + w, y1: nivel[1], x2: siguiente[0] - w / 2, y2: nivel[1] },
            style: { stroke: t.eje, lineWidth: 1 }
          });
        }
        return { type: 'group', children: hijos };
      }
    }];
    return o;
  }

  /* ---------------------------------------------------------------------
     Pareto: barras = participación, línea = acumulado; un solo eje (0–100 %)
     --------------------------------------------------------------------- */
  function pareto(datos, visual, t, ctx) {
    var o = base(t, ctx);
    var pct = { tipo: 'porcentaje', decimales: 1 };
    var nombres = datos.filas.map(function (f) { return f.corto || f.nombre; });
    var sel = ctx.seleccion && ctx.seleccion.length ? ctx.seleccion : null;
    o.grid = { left: 8, right: 16, top: 20, bottom: 4, containLabel: true };
    o.xAxis = ejeCategoria(t, nombres, { axisLabel: { color: t.secundario, fontSize: 11, interval: 'auto', hideOverlap: true, rotate: nombres.length > 8 ? 40 : 0 } });
    o.yAxis = ejeValor(t, { tipo: 'porcentaje' }, ctx, {}, [0, 1], { min: 0, max: 1 });
    o.tooltip.trigger = 'axis';
    o.tooltip.axisPointer = { type: 'shadow', shadowStyle: { color: 'rgba(22,78,69,0.07)' } };
    o.tooltip.formatter = function (ps) {
      var f = datos.filas[ps[0].dataIndex];
      return tituloTooltip(f.nombre, t) +
        filaTooltip(t.serie['serie-1'], 'continua', formatear(f.valor, datos.formato, { simbolo: ctx.simbolo }), datos.medidaNombre, t) +
        filaTooltip(null, null, formatear(f.participacion, pct), 'del total', t) +
        filaTooltip(t.serie['serie-2'], 'continua', formatear(f.acumulado, pct), 'acumulado', t);
    };
    o.series = [
      {
        id: 'participacion', name: 'Participación', type: 'bar', barMaxWidth: 24, barCategoryGap: '30%',
        data: datos.filas.map(function (f) {
          return {
            value: f.participacion,
            itemStyle: {
              color: f.otros ? t.serie.contexto : t.serie['serie-1'], borderRadius: [4, 4, 0, 0],
              opacity: sel && (f.id === null || sel.indexOf(f.id) < 0) ? OPACIDAD_ATENUADA : 1
            }
          };
        }),
        emphasis: { disabled: true },
        markLine: lineaReferencia(t, { valor: datos.umbral, formato: { tipo: 'porcentaje', decimales: 0 } }, pct, ctx, 'yAxis', 'insideStartTop')
      },
      {
        id: 'acumulado', name: 'Acumulado', type: 'line', data: datos.filas.map(function (f) { return f.acumulado; }),
        symbol: 'circle', symbolSize: 8, showSymbol: true, z: 5,
        lineStyle: { width: 2, color: t.serie['serie-2'] },
        itemStyle: { color: t.serie['serie-2'], borderColor: t.superficie, borderWidth: 2 },
        emphasis: { disabled: true }
      }
    ];
    return o;
  }

  /* ---------------------------------------------------------------------
     Funnel: una barra centrada por etapa y, entre dos etapas, lo que pasa
     --------------------------------------------------------------------- */
  var PORCENTAJE = { tipo: 'porcentaje', decimales: 1 };

  function funnel(datos, visual, t, ctx) {
    var o = base(t, ctx);
    var etapas = datos.categorias;
    var n = etapas.length;
    var ancho = ctx.ancho || 600;
    var color = t.serie['serie-1'];
    var sel = ctx.seleccion && ctx.seleccion.length ? ctx.seleccion : null;
    var opacidad = function (i) { return sel && sel.indexOf(etapas[i].id) < 0 ? OPACIDAD_ATENUADA : 1; };
    var maximo = etapas.reduce(function (m, e) { return Math.max(m, e.valor); }, 0) || 1;
    var texto = function (e, compacto) { return formatear(e.valor, datos.formato, { simbolo: ctx.simbolo, compacto: compacto }); };
    var largoTexto = function (s) { return s.length * 7.5; };
    // Los nombres saltan de línea entre palabras: la más larga tiene que caber entera
    var palabra = Math.max.apply(null, etapas.map(function (e) {
      return Math.max.apply(null, e.nombre.split(/\s+/).map(function (p) { return p.length; }));
    }));
    var anchoNombres = Math.min(Math.max(72, Math.min(180, ancho * 0.26), palabra * 7), ancho * 0.4);

    o.grid = { left: 8, right: 8, top: 4, bottom: 4, containLabel: true };
    o.xAxis = { type: 'value', show: false, min: -maximo / 2, max: maximo / 2 };
    o.yAxis = ejeCategoria(t, etapas.map(function (e) { return e.nombre; }), {
      inverse: true,
      axisLine: { show: false },
      axisLabel: { color: t.texto, fontSize: 12, interval: 0, margin: 12, width: Math.round(anchoNombres), overflow: 'break', lineHeight: 14 }
    });
    o.tooltip.trigger = 'item';
    o.tooltip.formatter = function (p) {
      var e = etapas[p.dataIndex], sig = etapas[p.dataIndex + 1];
      return tituloTooltip(e.nombre, t) + filaTooltip(color, 'continua', texto(e), datos.medidaNombre, t) +
        (e.delInicio !== null && p.dataIndex ? filaTooltip(null, null, formatear(e.delInicio, PORCENTAJE), 'de ' + etapas[0].nombre, t) : '') +
        (e.conversion !== null ? filaTooltip(null, null, formatear(e.conversion, PORCENTAJE), 'pasa a ' + sig.nombre, t) : '');
    };
    o.series = [{
      id: 'funnel', type: 'custom',
      data: etapas.map(function (e, i) { return [e.valor, i]; }),
      encode: { x: 0, y: 1 },
      renderItem: function (params, api) {
        var i = params.dataIndex;
        var e = etapas[i], sig = etapas[i + 1];
        var centro = api.coord([0, i]);
        var banda = api.size([0, 1])[1];
        var alto = Math.min(Math.round(banda * 0.54), 34);
        var largo = function (valor) { return valor > 0 ? Math.max(api.size([valor, 0])[0], 2) : 0; };
        var w = largo(e.valor);
        var y = centro[1] - alto / 2;
        // La cifra va dentro de la barra; si no cabe, a su derecha y en tinta. Si alguna no cabe
        // en ningún lado (importes largos en móvil), todas se abrevian: «S/ 6,9 M»
        var dentro = function (x, s) { return largo(x.valor) >= largoTexto(s) + 12; };
        var abreviar = etapas.some(function (x) {
          return !dentro(x, texto(x)) && largo(x.valor) / 2 + 6 + largoTexto(texto(x)) > params.coordSys.width / 2 + 8;
        });
        var rotulo = texto(e, abreviar);
        var cabe = dentro(e, rotulo);
        var hijos = [];
        if (sig) {
          var w2 = largo(sig.valor), y2 = y + banda;
          hijos.push({
            type: 'polygon', silent: true, style: { fill: color, opacity: 0.12 },
            shape: { points: [[centro[0] - w / 2, y + alto], [centro[0] + w / 2, y + alto], [centro[0] + w2 / 2, y2], [centro[0] - w2 / 2, y2]] }
          });
        }
        hijos.push({
          type: 'rect',
          shape: { x: centro[0] - w / 2, y: y, width: w, height: alto, r: 3 },
          style: { fill: color, opacity: opacidad(i) }
        });
        hijos.push({
          type: 'text', silent: true,
          style: {
            text: rotulo, x: cabe ? centro[0] : centro[0] + w / 2 + 6, y: centro[1],
            align: cabe ? 'center' : 'left', verticalAlign: 'middle',
            fill: cabe && opacidad(i) === 1 ? t.superficie : t.tinta, fontSize: 13, fontWeight: 600, fontFamily: t.fuente
          }
        });
        if (e.conversion !== null) {
          var menor = i === datos.menorPaso;   // el paso donde más se pierde, en tinta y negrita
          hijos.push({
            type: 'text', silent: true,
            style: {
              text: '\u2193 ' + formatear(e.conversion, PORCENTAJE), x: centro[0], y: y + alto + (banda - alto) / 2,
              align: 'center', verticalAlign: 'middle',
              fill: menor ? t.tinta : t.secundario, fontSize: 12, fontWeight: menor ? 700 : 500, fontFamily: t.fuente
            }
          });
        }
        return { type: 'group', children: hijos };
      }
    }];
    return o;
  }

  /* ---------------------------------------------------------------------
     Leyenda y tabla de datos (vista accesible de cada gráfico)
     --------------------------------------------------------------------- */
  function leyenda(datos, t) {
    if (datos.tipo === 'lineas' || datos.tipo === 'barras') {
      if (datos.series.length < 2) return [];
      return datos.series.map(function (s) {
        var forma = datos.tipo === 'lineas' ? 'linea' : (s.forma || 'barra');
        return { nombre: s.nombre + (s.eje === 'secundario' ? ' (eje der.)' : ''), color: t.serie[s.color], forma: forma, estilo: s.estilo };
      });
    }
    if (datos.tipo === 'pareto') {
      return [
        { nombre: 'Participación en el total', color: t.serie['serie-1'], forma: 'barra' },
        { nombre: 'Acumulado', color: t.serie['serie-2'], forma: 'linea' }
      ];
    }
    if (datos.tipo === 'cascada') {
      return [
        { nombre: 'Total', color: t.total, forma: 'barra' },
        { nombre: 'Suma al resultado', color: t.positivo, forma: 'barra' },
        { nombre: 'Resta al resultado', color: t.negativo, forma: 'barra' }
      ];
    }
    if (datos.tipo === 'calor') {
      return datos.niveles.map(function (n) { return { nombre: n.texto, color: 'var(--calor-' + n.tono + ')', forma: 'nivel' }; })
        .concat(datos.hayNoAplica ? [{ nombre: 'No aplica', forma: 'no-aplica' }] : [])
        .concat(datos.haySinDato ? [{ nombre: 'Sin dato', forma: 'sin-dato' }] : []);
    }
    return [];
  }

  /** Lo que dice una celda del mapa de calor: su cifra completa o por qué no la tiene. */
  function textoCelda(celda, datos, modelo) {
    if (celda.estado === 'no-aplica') return 'No aplica';
    if (celda.estado === 'sin-dato') return 'Sin dato';
    return modelo.formatear(celda.valor, datos.formato);
  }

  /** Datos en filas para la vista «Ver datos»: { columnas, filas: [{ id, celdas }], pie } */
  function tablaDeDatos(datos, modelo, etiquetaDimension) {
    var fm = function (x, f, o) { return modelo.formatear(x, f, o); };
    if (datos.tipo === 'lineas' || datos.tipo === 'barras') {
      return {
        columnas: [etiquetaDimension].concat(datos.series.map(function (s) { return s.nombre; })),
        filas: datos.categorias.map(function (c, i) {
          return { id: c.id, nombre: c.nombre, celdas: datos.series.map(function (s) { return fm(s.valores[i], s.formato); }) };
        })
      };
    }
    if (datos.tipo === 'cascada') {
      return {
        columnas: ['Paso', 'Impacto', 'Desde', 'Hasta'],
        filas: datos.barras.map(function (b) {
          var total = b.tipo === 'total';
          return { id: null, nombre: b.nombre, celdas: [fm(b.valor, datos.formato, { signo: !total }), total ? '' : fm(b.desde, datos.formato), fm(b.hasta, datos.formato)] };
        })
      };
    }
    if (datos.tipo === 'pareto') {
      var pct = { tipo: 'porcentaje', decimales: 1 };
      return {
        columnas: [etiquetaDimension, datos.medidaNombre, 'Participación', 'Acumulado'],
        filas: datos.filas.map(function (f) {
          return { id: f.id, nombre: f.nombre, celdas: [fm(f.valor, datos.formato), fm(f.participacion, pct), fm(f.acumulado, pct)] };
        })
      };
    }
    if (datos.tipo === 'funnel') {
      return {
        columnas: [etiquetaDimension, datos.medidaNombre].concat(datos.conConversion ? ['Pasa a la siguiente', 'Del inicio'] : []),
        filas: datos.categorias.map(function (e) {
          return { id: e.id, nombre: e.nombre, celdas: [fm(e.valor, datos.formato)].concat(datos.conConversion ? [fm(e.conversion, PORCENTAJE), fm(e.delInicio, PORCENTAJE)] : []) };
        })
      };
    }
    if (datos.tipo === 'calor') {
      var conTotal = !!datos.total;
      return {
        columnas: [etiquetaDimension].concat(datos.columnas.map(function (c) { return c.nombre; }), conTotal ? [datos.total.nombre] : []),
        filas: datos.filas.map(function (f) {
          return { id: f.id, nombre: f.nombre, celdas: f.celdas.map(function (c) { return textoCelda(c, datos, modelo); }).concat(conTotal ? [fm(f.total, datos.formato)] : []) };
        }),
        pie: conTotal ? { nombre: datos.total.nombre, celdas: datos.total.valores.concat(datos.total.total).map(function (x) { return fm(x, datos.formato); }) } : null
      };
    }
    return { columnas: [], filas: [] };
  }

  /** Dónde se pierde más y cuánto llega al final; va escrito debajo del funnel. */
  function notaFunnel(datos) {
    if (datos.menorPaso === null) return '';
    var e = datos.categorias, i = datos.menorPaso, fin = e[e.length - 1];
    return 'Donde más se pierde: de ' + e[i].nombre + ' a ' + e[i + 1].nombre + ' pasa el ' + formatear(e[i].conversion, PORCENTAJE) + '.' +
      (e.length > 2 && fin.delInicio !== null ? ' A ' + fin.nombre + ' llega el ' + formatear(fin.delInicio, PORCENTAJE) + ' de ' + e[0].nombre + '.' : '');
  }

  /** Resumen en una frase para el aria-label del gráfico. */
  function resumen(datos, modelo) {
    try {
      if (datos.tipo === 'lineas' || datos.tipo === 'barras') {
        var n = datos.categorias.length;
        if (!n) return 'Sin datos para los filtros elegidos.';
        var ultima = datos.tipo === 'lineas' ? n - 1 : 0;
        var c = datos.categorias[ultima];
        return n + ' valores. ' + c.nombre + ': ' + datos.series.map(function (s) {
          return s.nombre + ' ' + modelo.formatear(s.valores[ultima], s.formato);
        }).join(', ') + '.';
      }
      if (datos.tipo === 'cascada') {
        var a = datos.barras[0], z = datos.barras[datos.barras.length - 1];
        return 'De ' + a.nombre + ' ' + modelo.formatear(a.valor, datos.formato) + ' a ' + z.nombre + ' ' + modelo.formatear(z.valor, datos.formato) + '.';
      }
      if (datos.tipo === 'pareto' && datos.alcanzaUmbral) {
        return datos.alcanzaUmbral + ' de ' + datos.categoriasTotales + ' concentran el ' + Math.round(datos.umbral * 100) + ' % del total.';
      }
      if (datos.tipo === 'funnel') {
        return datos.categorias.map(function (e) { return e.nombre + ' ' + modelo.formatear(e.valor, datos.formato); }).join(', ') + '. ' + notaFunnel(datos);
      }
      if (datos.tipo === 'calor') {
        return datos.filas.length + ' filas de ' + datos.filasEtiqueta + ' por ' + datos.columnas.length + ' columnas de ' + datos.columnasEtiqueta + '. Medida: ' + datos.medidaNombre + '.';
      }
    } catch (e) { /* el resumen es opcional */ }
    return '';
  }

  T.visuales = {
    tema: tema,
    escapar: escapar,
    opciones: { lineas: lineas, barras: barras, cascada: cascada, pareto: pareto, funnel: funnel },
    leyenda: leyenda,
    notaFunnel: notaFunnel,
    textoCelda: textoCelda,
    tablaDeDatos: tablaDeDatos,
    resumen: resumen
  };
}(typeof self !== 'undefined' ? self : this));
