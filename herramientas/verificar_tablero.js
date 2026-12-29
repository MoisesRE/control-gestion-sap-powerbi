#!/usr/bin/env node
/* =========================================================================
   Verifica el tablero de un caso sin navegador (Node 18 o superior).
   Usa el mismo núcleo que la página (docs/assets/js/tablero/modelo.js), así
   que si esto pasa, el navegador calcula las mismas cifras.

     node herramientas/verificar_tablero.js --slug planeamiento-estrategico
     node herramientas/verificar_tablero.js docs/datos/<slug>/modelo.json [docs/proyectos/<slug>/tablero.json]

   Comprueba:
     1. El modelo cumple el contrato tablero-modelo/1 y pesa ≤ 1,5 MB (aviso desde 800 KB).
     2. Las cifras del bloque `control` cuadran (cada una con su tolerancia).
     3. La vista cumple tablero-vista/1, apunta a este modelo y solo usa medidas y dimensiones que existen.
     4. Cada visual se calcula sin errores en el estado inicial, con cada valor de cada
        segmentador y con cada selección cruzada posible (en un mapa de calor: filas, columnas
        y celdas); las cascadas cuadran.
     5. Un funnel no tiene etapas negativas, y avisa si una etapa supera a la anterior. Un mapa
        de calor no esconde una cifra detrás de «No aplica», y avisa si su escala no distingue nada.
   Devuelve 0 si todo está bien y 1 si algo falla.
   ========================================================================= */
'use strict';
const fs = require('fs');
const path = require('path');

const RAIZ = path.resolve(__dirname, '..');
const T = require(path.join(RAIZ, 'docs', 'assets', 'js', 'tablero', 'modelo.js'));

const LIMITE = 1.5 * 1024 * 1024;
const AVISO = 800 * 1024;

const errores = [];
const avisos = [];
const ok = [];

function leer(ruta, que) {
  if (!fs.existsSync(ruta)) { errores.push(`${que}: no existe ${path.relative(RAIZ, ruta)}`); return null; }
  const tam = fs.statSync(ruta).size;
  try {
    return { json: JSON.parse(fs.readFileSync(ruta, 'utf8')), tam };
  } catch (e) {
    errores.push(`${que}: JSON inválido en ${path.relative(RAIZ, ruta)} (${e.message})`);
    return null;
  }
}

function argumentos() {
  const a = process.argv.slice(2);
  if (!a.length || a.includes('-h') || a.includes('--ayuda')) {
    console.log('Uso: node herramientas/verificar_tablero.js --slug <slug>\n     node herramientas/verificar_tablero.js <modelo.json> [<tablero.json>]');
    process.exit(a.length ? 0 : 1);
  }
  const i = a.indexOf('--slug');
  if (i >= 0) {
    const slug = a[i + 1];
    const vista = path.join(RAIZ, 'docs', 'proyectos', slug, 'tablero.json');
    return { modelo: path.join(RAIZ, 'docs', 'datos', slug, 'modelo.json'), vista: fs.existsSync(vista) ? vista : null, slug };
  }
  return { modelo: path.resolve(a[0]), vista: a[1] ? path.resolve(a[1]) : null, slug: null };
}

function estadosDePagina(modelo, pag) {
  // Estado inicial + cada valor de cada segmentador (uno a la vez)
  const inicial = {};
  (pag.segmentadores || []).forEach((s) => {
    const dim = modelo.dimensiones[s.dimension];
    if (s.inicial === 'ultimo') inicial[s.dimension] = [dim.valores[dim.valores.length - 1].id];
    else if (s.inicial !== undefined) inicial[s.dimension] = [].concat(s.inicial);
  });
  const filtrosDe = (seg) => {
    let f = {};
    (pag.segmentadores || []).forEach((s) => {
      let ids = seg[s.dimension];
      if (!ids || !ids.length) return;
      if (s.modo === 'hasta') {
        const dim = modelo.dimensiones[s.dimension];
        ids = dim.valores.slice(0, dim.indice[ids[0]] + 1).map((v) => v.id);
      }
      f = T.intersectar(f, s.dimension, ids);
    });
    return f;
  };
  const estados = [{ nombre: 'inicial', filtros: filtrosDe(inicial) }];
  (pag.segmentadores || []).forEach((s) => {
    modelo.dimensiones[s.dimension].valores.forEach((v) => {
      const seg = Object.assign({}, inicial, { [s.dimension]: [v.id] });
      estados.push({ nombre: `${s.dimension}=${v.id}`, filtros: filtrosDe(seg) });
    });
  });
  return estados;
}

function revisarFunnel(d, donde) {
  d.categorias.forEach((e, i) => {
    if (e.valor < 0) errores.push(`${donde}: la etapa "${e.nombre}" es negativa (${e.valor}); el ancho de la barra no puede mostrarla`);
    const ant = d.categorias[i - 1];
    if (ant && ant.conversion !== null && ant.conversion > 1) {
      avisos.push(`${donde}: "${e.nombre}" supera a "${ant.nombre}". Si la medida no cuenta lo que llegó a cada etapa, pon "conversion": false`);
    }
  });
}

function revisarCalor(modelo, v, d, filtros, donde) {
  const propios = Object.fromEntries(Object.entries(filtros).filter(([dim]) => !(v.ignora || []).includes(dim)));
  const con = (fila, col) => T.combinar(propios, { [v.filas]: [fila.id], [v.columnas]: [col.id] });
  const niveles = new Set();
  let negativos = false;
  d.filas.forEach((fila) => fila.celdas.forEach((c, k) => {
    if (c.estado === 'valor') { niveles.add(c.nivel); negativos = negativos || c.valor < 0; }
    if (c.estado !== 'no-aplica') return;
    const oculto = modelo.evaluar(v.medida, con(fila, d.columnas[k]));
    if (oculto) errores.push(`${donde}: "${fila.nombre}" × "${d.columnas[k].nombre}" dice «No aplica», pero la medida vale ${oculto}`);
  }));
  if (d.filas.length > 1 && niveles.size === 1) avisos.push(`${donde}: todas las celdas tienen el mismo color («${[...niveles][0]}»); revisa "umbrales"`);
  if (negativos && !v.umbrales) avisos.push(`${donde}: hay valores negativos y la escala va de claro a oscuro; fija "umbrales" y "etiquetas" para que se entiendan`);
}

/** Filtros que puede poner un visual al elegir en él: por cada dimensión suya y, en un mapa de calor, por celda. */
function seleccionesDe(modelo, fuente) {
  if (fuente.filtra === false) return [];
  const dims = T.dimensionesDe(fuente);
  const ids = dims.map((d) => modelo.dimensiones[d].valores.map((x) => x.id));
  const una = dims.flatMap((d, i) => ids[i].map((id) => ({ [d]: [id] })));
  return dims.length < 2 ? una : una.concat(ids[0].flatMap((a) => ids[1].map((b) => ({ [dims[0]]: [a], [dims[1]]: [b] }))));
}

function simular(modelo, vista) {
  let calculos = 0;
  vista.paginas.forEach((pag) => {
    const estados = estadosDePagina(modelo, pag);
    estados.forEach((est) => {
      pag.visuales.forEach((v) => {
        try {
          const d = T.calcularVisual(modelo, v, est.filtros);
          calculos++;
          if (d.tipo === 'cascada' && d.descuadre) errores.push(`Página "${pag.id}", visual "${v.id}" (${est.nombre}): la cascada no cuadra por ${d.descuadre}`);
          if (est.nombre === 'inicial') {
            const vacio = (d.categorias && !d.categorias.length) || (d.filas && !d.filas.length) || (d.tipo === 'kpi' && d.valor === null);
            if (vacio) avisos.push(`Página "${pag.id}", visual "${v.id}": sin datos en el estado inicial`);
            const donde = `Página "${pag.id}", visual "${v.id}"`;
            if (d.tipo === 'funnel') revisarFunnel(d, donde);
            if (d.tipo === 'calor') revisarCalor(modelo, v, d, est.filtros, donde);
          }
        } catch (e) {
          errores.push(`Página "${pag.id}", visual "${v.id}" (${est.nombre}): ${e.message}`);
        }
      });
      // Selección cruzada: cada elemento de cada visual que filtra
      if (est.nombre !== 'inicial') return;
      pag.visuales.forEach((fuente) => {
        seleccionesDe(modelo, fuente).forEach((sel) => {
          const f = Object.keys(sel).reduce((x, dim) => T.intersectar(x, dim, sel[dim]), est.filtros);
          pag.visuales.forEach((v) => {
            if (v.id === fuente.id) return;
            try { T.calcularVisual(modelo, v, f); calculos++; } catch (e) {
              errores.push(`Página "${pag.id}": al filtrar desde "${fuente.id}" por ${Object.keys(sel).map((k) => `${k}=${sel[k]}`).join(' y ')}, el visual "${v.id}" falla: ${e.message}`);
            }
          });
        });
      });
    });
  });
  return calculos;
}

function main() {
  const a = argumentos();
  const m = leer(a.modelo, 'Modelo');
  if (m) {
    const kb = (m.tam / 1024).toFixed(0);
    if (m.tam > LIMITE) errores.push(`Modelo: pesa ${kb} KB; el límite es 1 536 KB (agrega por un grano más grueso)`);
    else if (m.tam > AVISO) avisos.push(`Modelo: pesa ${kb} KB; conviene bajar de 800 KB`);
    const problemas = T.validarModelo(m.json);
    problemas.forEach((p) => errores.push('Contrato del modelo: ' + p));
    if (!problemas.length) {
      ok.push(`Contrato del modelo tablero-modelo/1 (${kb} KB, ${Object.values(m.json.tablas).reduce((s, t) => s + t.filas.length, 0)} filas)`);
      const carpeta = path.basename(path.dirname(a.modelo));
      if (m.json.meta.slug !== carpeta) errores.push(`meta.slug es "${m.json.meta.slug}" pero la carpeta es "${carpeta}"`);
      const modelo = T.crear(m.json);
      const r = modelo.controlar();
      r.forEach((x) => {
        if (x.ok) ok.push(`Control ${x.id}: ${x.obtenidoTexto} (esperado ${x.esperadoTexto})`);
        else errores.push(`Control ${x.id} NO cuadra: esperado ${x.esperado}, obtenido ${x.obtenido}, diferencia ${x.diferencia} (tolerancia ${x.tolerancia}). Fuente: ${x.fuente}`);
      });

      if (a.vista) {
        const v = leer(a.vista, 'Vista');
        if (v) {
          const pv = T.validarVista(v.json, modelo);
          pv.forEach((p) => errores.push('Contrato de la vista: ' + p));
          const apunta = path.resolve(path.dirname(a.vista), v.json.modelo || '');
          if (apunta !== a.modelo) errores.push(`La vista apunta a ${path.relative(RAIZ, apunta)}, no a ${path.relative(RAIZ, a.modelo)}`);
          if (!pv.length) {
            ok.push(`Contrato de la vista tablero-vista/1 (${v.json.paginas.length} páginas, ${v.json.paginas.reduce((s, p) => s + p.visuales.length, 0)} visuales)`);
            const n = simular(modelo, v.json);
            ok.push(`Simulación: ${n} cálculos de visuales sin errores en estados de segmentadores y selecciones cruzadas`);
          }
        }
      } else {
        avisos.push('Sin vista (tablero.json): solo se revisó el modelo');
      }
    }
  }

  ok.forEach((x) => console.log('  OK     ' + x));
  avisos.forEach((x) => console.log('  AVISO  ' + x));
  errores.forEach((x) => console.log('  ERROR  ' + x));
  console.log(errores.length ? `\n✗ ${errores.length} error(es). El tablero no está listo.` : `\n✓ Tablero verificado${avisos.length ? ` (con ${avisos.length} aviso(s))` : ''}.`);
  process.exit(errores.length ? 1 : 0);
}

main();
