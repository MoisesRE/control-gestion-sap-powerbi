// Genera el reporte PBIR (fase 6) en powerbi/PlaneamientoEstrategico.Report.
// Uso: node scripts/generar_reporte.js
// Reescribe pages/, el tema y el logo registrados; conserva .platform, definition.pbir y version.json.
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const REP = path.join(ROOT, 'powerbi', 'PlaneamientoEstrategico.Report');
const DEF = path.join(REP, 'definition');
const RR = path.join(REP, 'StaticResources', 'RegisteredResources');

const SCHEMA = {
  visual: 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.11.0/schema.json',
  page: 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json',
  pages: 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json',
  report: 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.1.0/schema.json',
};

const THEME_NAME = 'AndesurCorporativo-5e8c21a7.json';
const LOGO_NAME = 'logo_grupo_andesur.png';
const GANTT = 'GanttChartByMAQSoftware1448688115701';
const W = 1600, H = 900;

// ---------- Paleta ----------
const C = {
  navy: '#14294B', azul: '#1F5A99', petroleo: '#00897B', ambar: '#C47F17', morado: '#6A4FA3',
  celeste: '#3F9FD1', rosa: '#B5547A', ink: '#1F2A37', ink2: '#5B6675', ink3: '#8A94A3',
  plan: '#9AA5B1', page: '#F3F5F8', card: '#FFFFFF', line: '#E3E8EF', soft: '#EAF1F8',
  ok: '#1B7F5A', warn: '#D99A00', bad: '#C0392B', navyText: '#C9D6E8',
};

// ---------- Helpers de expresiones ----------
const L = (v) => ({ expr: { Literal: { Value: v } } });
const S = (s) => L(`'${String(s).replace(/'/g, "''")}'`);
const B = (b) => L(b ? 'true' : 'false');
const D = (n) => L(`${n}D`);
const Ln = (n) => L(`${n}L`);
const col = (hex) => ({ solid: { color: S(hex) } });
const M = '_Medidas';
const measExpr = (m, t = M) => ({ Measure: { Expression: { SourceRef: { Entity: t } }, Property: m } });
const colExpr = (t, c) => ({ Column: { Expression: { SourceRef: { Entity: t } }, Property: c } });
const colorMeasure = (m) => ({ solid: { color: { expr: measExpr(m) } } });

function projMeasure(m, opts = {}) {
  const p = { field: measExpr(m), queryRef: `${M}.${m}`, nativeQueryRef: m };
  if (opts.displayName) p.displayName = opts.displayName;
  return p;
}
function projCol(t, c, opts = {}) {
  const p = { field: colExpr(t, c), queryRef: `${t}.${c}`, nativeQueryRef: c };
  if (opts.active) p.active = true;
  if (opts.displayName) p.displayName = opts.displayName;
  return p;
}
const AGG = { sum: 0, avg: 1, count: 2, min: 3, max: 4 };
function projAgg(t, c, fn, opts = {}) {
  const name = { 0: 'Sum', 1: 'Avg', 2: 'Count', 3: 'Min', 4: 'Max' }[AGG[fn]];
  const p = { field: { Aggregation: { Expression: colExpr(t, c), Function: AGG[fn] } }, queryRef: `${name}(${t}.${c})`, nativeQueryRef: `${name} of ${c}` };
  if (opts.displayName) p.displayName = opts.displayName;
  return p;
}
const qref = (m) => `${M}.${m}`;

// ---------- Contenedor común ----------
const pad = (t, r, b, l) => [{ properties: { top: D(t), right: D(r), bottom: D(b), left: D(l) } }];
function chrome({ title, titleExpr, bg = true, border = true, padding = [10, 12, 10, 12], header = false, alt } = {}) {
  const v = {
    background: [{ properties: { show: B(bg), color: col(C.card), transparency: D(0) } }],
    border: [{ properties: { show: B(border), color: col(C.line), radius: D(8), width: D(1) } }],
    dropShadow: [{ properties: { show: B(false) } }],
    visualHeader: [{ properties: { show: B(header) } }],
    padding: pad(...padding),
  };
  if (title || titleExpr) {
    v.title = [{ properties: {
      show: B(true), text: titleExpr ? { expr: titleExpr } : S(title), fontSize: D(12),
      fontFamily: S('Segoe UI Semibold'), fontColor: col(C.navy), alignment: S('left'),
    } }];
  } else {
    v.title = [{ properties: { show: B(false) } }];
  }
  if (alt) v.general = [{ properties: { altText: S(alt) } }];
  return v;
}

let z = 1000;
function container(name, x, y, w, h, visual, extra = {}) {
  z += 10;
  return Object.assign({
    $schema: SCHEMA.visual, name,
    position: { x, y, z: extra.z ?? z, height: h, width: w, tabOrder: extra.tab ?? z },
    visual,
  }, extra.howCreated ? { howCreated: extra.howCreated } : {});
}

// ---------- Fábricas de visuales ----------
function textbox(name, x, y, w, h, runs, { align = 'left', z: zz } = {}) {
  const paragraphs = (Array.isArray(runs[0]) ? runs : [runs]).map((rs) => ({
    textRuns: rs.map((r) => Object.assign({ value: r.t, textStyle: Object.assign({ fontFamily: r.font || 'Segoe UI', fontSize: `${r.size || 11}pt`, color: r.color || C.ink }, r.bold ? { fontWeight: 'bold' } : {}) }, r.url ? { url: r.url } : {})),
    horizontalTextAlignment: align,
  }));
  return container(name, x, y, w, h, {
    visualType: 'textbox',
    objects: { general: [{ properties: { paragraphs } }] },
    visualContainerObjects: { background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0), visualHeader: [{ properties: { show: B(false) } }] },
  }, { z: zz });
}

function shape(name, x, y, w, h, fill, { radius = 0, z: zz, outline } = {}) {
  // Las esquinas redondeadas se logran con el borde del contenedor (radio en px), no con roundEdge.
  const card = radius > 0;
  return container(name, x, y, w, h, {
    visualType: 'shape',
    objects: {
      shape: [{ properties: { tileShape: S('rectangle') } }],
      fill: [{ properties: { show: B(true) } }, { properties: { fillColor: col(fill), transparency: D(0) }, selector: { id: 'default' } }],
      outline: [{ properties: { show: B(false) } }, { properties: { show: B(false) }, selector: { id: 'default' } }],
    },
    visualContainerObjects: {
      background: [{ properties: { show: B(false) } }],
      border: [{ properties: { show: B(false), radius: D(card ? 10 : 0) } }],
      padding: pad(0, 0, 0, 0), visualHeader: [{ properties: { show: B(false) } }], title: [{ properties: { show: B(false) } }],
    },
  }, { z: zz ?? 100 });
}

function image(name, x, y, w, h, { nav } = {}) {
  const vco = { background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0), visualHeader: [{ properties: { show: B(false) } }] };
  if (nav) vco.visualLink = [{ properties: { show: B(true), type: S('PageNavigation'), navigationSection: S(nav), tooltip: S('Ir a la portada') } }];
  return container(name, x, y, w, h, {
    visualType: 'image',
    objects: {
      general: [{ properties: { imageUrl: { expr: { ResourcePackageItem: { PackageName: 'RegisteredResources', PackageType: 1, ItemName: LOGO_NAME } } } } }],
      imageScaling: [{ properties: { imageScalingType: S('Fit') } }],
    },
    visualContainerObjects: vco,
    drillFilterOtherVisuals: true,
  });
}

// Tarjeta de texto dinámico (una medida de texto, sin etiqueta)
function dynText(name, x, y, w, h, measure, { size = 10, color = C.ink2, bold = false, align = 'left' } = {}) {
  return container(name, x, y, w, h, {
    visualType: 'cardVisual',
    query: { queryState: { Data: { projections: [projMeasure(measure)] } } },
    objects: {
      value: [{ properties: { fontSize: D(size), fontColor: col(color), fontFamily: S(bold ? 'Segoe UI Semibold' : 'Segoe UI'), horizontalAlignment: S(align) }, selector: { id: 'default' } }],
      label: [{ properties: { show: B(false) }, selector: { id: 'default' } }],
      outline: [{ properties: { show: B(false) }, selector: { id: 'default' } }],
      fillCustom: [{ properties: { show: B(false) }, selector: { id: 'default' } }],
      padding: [{ properties: { paddingUniform: D(0) }, selector: { id: 'default' } }],
      layout: [{ properties: { paddingUniform: D(0), alignment: S(align), backgroundShow: B(false) }, selector: { id: 'default' } }],
    },
    visualContainerObjects: { background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0), title: [{ properties: { show: B(false) } }], visualHeader: [{ properties: { show: B(false) } }] },
  });
}

// Tarjeta KPI multi-valor
function kpiCard(name, x, y, w, h, projections, { title, titleExpr, valueSize = 22, labelSize = 10, valueColor = C.navy, columns, rows, accent, align = 'left', alt, extraValue = [] } = {}) {
  const layoutProps = { paddingUniform: D(0), alignment: S(align), style: S('Table'), customizeLines: B(true), gridlineWidth: D(1), gridlineColor: col(C.line), gridlineTransparency: D(0), gridlineStyle: S('solid') };
  if (columns) layoutProps.columnCount = Ln(columns);
  if (rows) layoutProps.rowCount = Ln(rows);
  const objects = {
    value: [{ properties: { fontSize: D(valueSize), fontColor: col(valueColor), fontFamily: S('Segoe UI Semibold'), horizontalAlignment: S(align) }, selector: { id: 'default' } }, ...extraValue],
    label: [{ properties: { show: B(true), fontSize: D(labelSize), fontColor: col(C.ink2), position: S('aboveValue'), horizontalAlignment: S(align) }, selector: { id: 'default' } }],
    outline: [{ properties: { show: B(false) }, selector: { id: 'default' } }],
    fillCustom: [{ properties: { show: B(false) }, selector: { id: 'default' } }],
    padding: [{ properties: { paddingUniform: D(8) }, selector: { id: 'default' } }],
    layout: [{ properties: layoutProps, selector: { id: 'default' } }],
  };
  if (accent) objects.accentBar = [{ properties: { show: B(true), position: S('Left'), width: D(4), color: accent }, selector: { id: 'default' } }];
  return container(name, x, y, w, h, {
    visualType: 'cardVisual',
    query: { queryState: { Data: { projections } } },
    objects,
    visualContainerObjects: chrome({ title, titleExpr, padding: [6, 8, 6, 8], alt }),
  });
}

function slicer(name, x, y, w, h, t, c, header, { sync, single = false, oneClick = false, preselect, z: zz } = {}) {
  const objects = {
    data: [{ properties: { mode: S('Dropdown') } }],
    header: [{ properties: { show: B(true), text: S(header), fontColor: col(C.ink2), textSize: D(9), fontFamily: S('Segoe UI Semibold') } }],
    items: [{ properties: { fontColor: col(C.ink), textSize: D(10), background: col(C.card) } }],
    selection: [{ properties: { strictSingleSelect: B(single), singleSelect: B(single || oneClick), selectAllCheckboxEnabled: B(!single && !oneClick) } }],
  };
  if (preselect !== undefined) {
    objects.general = [{ properties: { filter: { filter: {
      Version: 2,
      From: [{ Name: 's', Entity: t, Type: 0 }],
      Where: [{ Condition: { In: { Expressions: [{ Column: { Expression: { SourceRef: { Source: 's' } }, Property: c } }], Values: [[{ Literal: { Value: `'${preselect.replace(/'/g, "''")}'` } }]] } } }],
    } } } }];
  }
  const visual = {
    visualType: 'slicer',
    query: { queryState: { Values: { projections: [projCol(t, c, { active: true })] } } },
    objects,
    visualContainerObjects: { background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(8, 0, 8, 0), title: [{ properties: { show: B(false) } }], visualHeader: [{ properties: { show: B(false) } }] },
  };
  if (sync) visual.syncGroup = { groupName: sync, fieldChanges: true, filterChanges: true };
  return container(name, x, y, w, h, visual, { z: zz });
}

// Texto de botón centrado en vertical y sin márgenes: con el padding del tema (10 px) el texto se recortaba abajo
const BTN_TEXT_BOX = { verticalAlignment: S('middle'), topMargin: Ln(0), bottomMargin: Ln(0), leftMargin: Ln(4), rightMargin: Ln(4) };

function navButton(name, x, y, w, h, label, target, active, { size = 10 } = {}) {
  const fg = active ? '#FFFFFF' : C.navy;
  const bg = active ? C.navy : C.card;
  return container(name, x, y, w, h, {
    visualType: 'actionButton',
    objects: {
      text: [
        { properties: { show: B(true) } },
        { properties: Object.assign({ text: S(label), fontSize: D(size), fontFamily: S('Segoe UI Semibold'), fontColor: col(fg), horizontalAlignment: S('center') }, BTN_TEXT_BOX), selector: { id: 'default' } },
        { properties: { fontColor: col(active ? '#FFFFFF' : C.azul) }, selector: { id: 'hover' } },
      ],
      icon: [{ properties: { show: B(false) } }, { properties: { shapeType: S('rightArrow'), placement: S('left') }, selector: { id: 'default' } }],
      fill: [
        { properties: { show: B(true) } },
        { properties: { fillColor: col(bg), transparency: D(0) }, selector: { id: 'default' } },
        { properties: { fillColor: col(active ? C.navy : C.soft), transparency: D(0) }, selector: { id: 'hover' } },
      ],
      outline: active ? [{ properties: { show: B(false) } }] : [{ properties: { show: B(true) } }, { properties: { lineColor: col(C.line), weight: Ln(1) }, selector: { id: 'default' } }],
      shape: [{ properties: { tileShape: S('rectangleRounded'), roundEdge: Ln(6) } }, { properties: { tileShape: S('rectangleRounded') }, selector: { id: 'default' } }],
    },
    visualContainerObjects: {
      background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0),
      visualLink: [{ properties: { show: B(true), type: S('PageNavigation'), navigationSection: S(target), tooltip: S(`Ir a ${label}`) } }],
    },
    drillFilterOtherVisuals: true,
  }, { howCreated: 'InsertVisualButton' });
}

// Botón transparente que cubre una tarjeta de navegación de la portada
function overlayButton(name, x, y, w, h, target, tooltip) {
  return container(name, x, y, w, h, {
    visualType: 'actionButton',
    objects: {
      text: [{ properties: { show: B(false) } }],
      icon: [{ properties: { show: B(false) } }, { properties: { placement: S('left') }, selector: { id: 'default' } }],
      fill: [{ properties: { show: B(true) } }, { properties: { fillColor: col('#FFFFFF'), transparency: D(100) }, selector: { id: 'default' } }, { properties: { fillColor: col(C.azul), transparency: D(92) }, selector: { id: 'hover' } }],
      outline: [{ properties: { show: B(false) } }],
      shape: [{ properties: { tileShape: S('rectangleRounded'), roundEdge: Ln(12) } }, { properties: { tileShape: S('rectangleRounded') }, selector: { id: 'default' } }],
    },
    visualContainerObjects: {
      background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0),
      visualLink: [{ properties: { show: B(true), type: S('PageNavigation'), navigationSection: S(target), tooltip: S(tooltip) } }],
    },
    drillFilterOtherVisuals: true,
  }, { howCreated: 'InsertVisualButton', z: 5000 });
}

function clearButton(name, x, y, w, h) {
  return container(name, x, y, w, h, {
    visualType: 'actionButton',
    objects: {
      text: [{ properties: { show: B(true) } }, { properties: Object.assign({ text: S('Limpiar filtros'), fontSize: D(10), fontFamily: S('Segoe UI Semibold'), fontColor: col(C.azul), horizontalAlignment: S('center') }, BTN_TEXT_BOX), selector: { id: 'default' } }],
      icon: [{ properties: { show: B(false) } }, { properties: { placement: S('left') }, selector: { id: 'default' } }],
      fill: [{ properties: { show: B(true) } }, { properties: { fillColor: col(C.soft), transparency: D(0) }, selector: { id: 'default' } }],
      outline: [{ properties: { show: B(false) } }],
      shape: [{ properties: { tileShape: S('rectangleRounded'), roundEdge: Ln(6) } }, { properties: { tileShape: S('rectangleRounded') }, selector: { id: 'default' } }],
    },
    visualContainerObjects: {
      background: [{ properties: { show: B(false) } }], border: [{ properties: { show: B(false) } }], padding: pad(0, 0, 0, 0),
      visualLink: [{ properties: { show: B(true), type: S('ClearAllSlicers'), tooltip: S('Quitar todas las selecciones de esta página') } }],
    },
    drillFilterOtherVisuals: true,
  }, { howCreated: 'InsertVisualButton' });
}

const axisCommon = () => ({
  categoryAxis: [{ properties: { show: B(true), fontSize: D(9), labelColor: col(C.ink2), showAxisTitle: B(false) } }],
  valueAxis: [{ properties: { show: B(true), fontSize: D(9), labelColor: col(C.ink3), showAxisTitle: B(false), gridlineShow: B(true), gridlineColor: col(C.line), gridlineStyle: S('dotted') } }],
  legend: [{ properties: { show: B(true), position: S('Top'), fontSize: D(9), labelColor: col(C.ink2), showTitle: B(false) } }],
});

// ---------- Páginas ----------
const PAGES = { portada: 'portada', principal: 'vista_principal', actividad: 'vista_actividad', indicadores: 'indicadores' };
const PAGE_TITLES = { principal: '1 · Vista Principal', actividad: '2 · Vista por Actividad', indicadores: '3 · Indicadores' };

function header(prefix, key, titleMeasure) {
  const v = [];
  v.push(shape(`${prefix}_hdr_fondo`, 0, 0, W, 64, C.card, { z: 50 }));
  v.push(shape(`${prefix}_hdr_linea`, 0, 64, W, 2, C.line, { z: 51 }));
  v.push(image(`${prefix}_hdr_logo`, 24, 12, 40, 40, { nav: PAGES.portada }));
  v.push(textbox(`${prefix}_hdr_titulo`, 76, 8, 640, 26, [
    { t: 'Seguimiento del Portafolio de Iniciativas Estratégicas', size: 14, font: 'Segoe UI Semibold', color: C.navy },
  ]));
  v.push(textbox(`${prefix}_hdr_pagina`, 76, 36, 250, 22, [{ t: `GRUPO ANDESUR  ·  ${PAGE_TITLES[key]}`, size: 8.5, font: 'Segoe UI Semibold', color: C.petroleo }]));
  v.push(dynText(`${prefix}_hdr_subtitulo`, 336, 38, 372, 20, titleMeasure, { size: 9, color: C.ink2 }));
  // Autoría visible en todas las vistas
  v.push(shape(`${prefix}_hdr_autor_sep`, 724, 14, 1, 36, C.line, { z: 52 }));
  v.push(textbox(`${prefix}_hdr_autor`, 736, 12, 264, 40, [
    [{ t: 'Elaborado por', size: 7.5, color: C.ink3 }],
    [{ t: 'Moisés Retuerto Espinoza', size: 10, font: 'Segoe UI Semibold', color: C.navy,
       url: 'https://www.linkedin.com/in/moises-retuerto-b5882747/' }],
  ]));
  // Navegación
  const items = [['Portada', 'portada'], ['Vista Principal', 'principal'], ['Por Actividad', 'actividad'], ['Indicadores', 'indicadores']];
  const bw = 136, gap = 8; let x = W - 24 - items.length * bw - (items.length - 1) * gap;
  for (const [label, k] of items) { v.push(navButton(`${prefix}_nav_${k}`, x, 12, bw, 40, label, PAGES[k], k === key)); x += bw + gap; }
  return v;
}

function filterPanel(prefix, defs, { height = 804 } = {}) {
  const v = [];
  v.push(shape(`${prefix}_flt_panel`, 16, 80, 216, height, C.card, { radius: 2, outline: C.line, z: 60 }));
  v.push(textbox(`${prefix}_flt_titulo`, 28, 90, 190, 22, [{ t: 'Filtros', size: 11, font: 'Segoe UI Semibold', color: C.navy }]));
  let y = 116;
  defs.forEach((d, i) => { v.push(slicer(`${prefix}_slc_${d.id}`, 28, y, 192, 76, d.t, d.c, d.h, d)); y += 76; });
  v.push(clearButton(`${prefix}_flt_limpiar`, 28, 80 + height - 52, 192, 40));
  return v;
}

const SL = {
  corte: { id: 'corte', t: 'Fecha Corte', c: 'Etiqueta Corte', h: 'Corte semanal (vacío = último)', sync: 'sync_corte', oneClick: true },
  unidad: { id: 'unidad', t: 'Iniciativa', c: 'Unidad de Negocio', h: 'Unidad de negocio', sync: 'sync_unidad' },
  gerencia: { id: 'gerencia', t: 'Iniciativa', c: 'Gerencia', h: 'Gerencia', sync: 'sync_gerencia' },
  responsable: { id: 'responsable', t: 'Iniciativa', c: 'Responsable', h: 'Responsable', sync: 'sync_responsable' },
  prioridad: { id: 'prioridad', t: 'Iniciativa', c: 'Prioridad', h: 'Prioridad' },
  pilar: { id: 'pilar', t: 'Iniciativa', c: 'Pilar Estratégico', h: 'Pilar estratégico' },
  perspectiva: { id: 'perspectiva', t: 'Iniciativa', c: 'Perspectiva', h: 'Perspectiva' },
  estado: { id: 'estado', t: 'Iniciativa', c: 'Estado Actual', h: 'Estado actual' },
};
const INICIATIVA_DEMO = 'Programa de eficiencia de costos operativos';
const KPI_DEMO = 'Costo por entrega';

// ---------- Portada ----------
function pagePortada() {
  const p = 'po'; const v = [];
  v.push(shape(`${p}_banda`, 0, 0, W, 392, C.navy, { z: 50 }));
  v.push(shape(`${p}_banda_acento`, 0, 392, W, 4, C.petroleo, { z: 51 }));
  v.push(image(`${p}_logo`, 96, 64, 64, 64));
  v.push(textbox(`${p}_marca`, 176, 70, 500, 26, [{ t: 'GRUPO ANDESUR', size: 14, font: 'Segoe UI Semibold', color: '#FFFFFF' }]));
  v.push(textbox(`${p}_marca_sub`, 176, 98, 600, 22, [{ t: 'Corporativo · Retail · Industrial · Servicios', size: 10, color: C.navyText }]));
  v.push(textbox(`${p}_titulo`, 96, 160, 1200, 56, [{ t: 'Seguimiento del Portafolio de Iniciativas Estratégicas', size: 30, font: 'Segoe UI Semibold', color: '#FFFFFF' }]));
  v.push(textbox(`${p}_objetivo`, 96, 224, 1080, 56, [{ t: 'Visibilidad semanal del avance, del cumplimiento del cronograma (SPI) y de los KPI de cada iniciativa del holding, para priorizar recursos y corregir desvíos antes de que impacten en el presupuesto.', size: 13, color: C.navyText }]));
  v.push(dynText(`${p}_corte`, 96, 288, 260, 36, 'Texto Corte', { size: 11, color: C.navy, bold: true, align: 'center' }));
  // Cifras clave
  v.push(kpiCard(`${p}_kpis`, 96, 332, 1408, 120, [
    projMeasure('Total Iniciativas', { displayName: 'Iniciativas en el portafolio' }),
    projMeasure('Iniciativas Activas', { displayName: 'Iniciativas activas' }),
    projMeasure('% Avance Real Ponderado', { displayName: 'Avance real' }),
    projMeasure('SPI', { displayName: 'SPI (real ÷ plan)' }),
    projMeasure('Total Indicadores', { displayName: 'KPI monitoreados' }),
  ], { valueSize: 30, labelSize: 10, alt: 'Cifras clave del portafolio al corte seleccionado' }));
  // Tarjetas de navegación
  const cards = [
    ['01', 'Vista Principal', 'Estado del portafolio, curva S real frente a plan, SPI semanal y avance por unidad de negocio y pilar estratégico.', 'principal'],
    ['02', 'Vista por Actividad', 'Ficha de la iniciativa, cronograma Gantt de actividades y tareas, tareas atrasadas y avance real frente a plan.', 'actividad'],
    ['03', 'Indicadores', 'KPI de cada iniciativa: meta, real 2025 y 2026, % de cumplimiento con semáforo e histórico mensual frente a meta.', 'indicadores'],
  ];
  const cw = 448, cg = 32; let x = 96;
  for (const [num, title, desc, k] of cards) {
    v.push(shape(`${p}_card_${k}`, x, 496, cw, 216, C.card, { radius: 2, outline: C.line, z: 200 }));
    v.push(shape(`${p}_card_${k}_acento`, x + 24, 520, 40, 4, C.petroleo, { z: 210 }));
    v.push(textbox(`${p}_card_${k}_num`, x + 24, 534, 120, 38, [{ t: num, size: 18, font: 'Segoe UI Semibold', color: C.petroleo }], { z: 220 }));
    v.push(textbox(`${p}_card_${k}_titulo`, x + 24, 572, cw - 48, 30, [{ t: title, size: 16, font: 'Segoe UI Semibold', color: C.navy }], { z: 220 }));
    v.push(textbox(`${p}_card_${k}_desc`, x + 24, 608, cw - 48, 60, [{ t: desc, size: 10.5, color: C.ink2 }], { z: 220 }));
    v.push(textbox(`${p}_card_${k}_ir`, x + 24, 672, cw - 48, 24, [{ t: 'Abrir vista  →', size: 10, font: 'Segoe UI Semibold', color: C.azul }], { z: 220 }));
    v.push(overlayButton(`${p}_card_${k}_btn`, x, 496, cw, 216, PAGES[k], `Ir a ${title}`));
    x += cw + cg;
  }
  // Pie
  v.push(shape(`${p}_pie_linea`, 96, 820, 1408, 1, C.line, { z: 60 }));
  v.push(textbox(`${p}_pie_firma`, 96, 830, 800, 48, [
    [{ t: 'Elaborado por  ', size: 10, color: C.ink3 },
     { t: 'Moisés Retuerto Espinoza', size: 10.5, font: 'Segoe UI Semibold', color: C.navy }],
    [{ t: 'Control de Gestión · Planeamiento Financiero · Análisis de Datos  ·  ', size: 9.5, color: C.ink2 },
     { t: 'linkedin.com/in/moises-retuerto-b5882747', size: 9.5, font: 'Segoe UI Semibold', color: C.azul,
       url: 'https://www.linkedin.com/in/moises-retuerto-b5882747/' }],
  ]));
  v.push(textbox(`${p}_pie_nota`, 904, 836, 600, 24, [{ t: 'Caso ficticio con datos anonimizados · SQL Server + Power BI', size: 10, color: C.ink3 }], { align: 'right' }));
  return { name: PAGES.portada, displayName: 'Portada', visuals: v };
}

// ---------- 1. Vista Principal ----------
function pagePrincipal() {
  const p = 'vp'; const v = [...header(p, 'principal', 'Título Avance')];
  v.push(...filterPanel(p, [SL.corte, SL.unidad, SL.gerencia, SL.responsable,
    { id: 'iniciativa', t: 'Iniciativa', c: 'Iniciativa', h: 'Iniciativa' }, SL.prioridad, SL.pilar, SL.perspectiva, SL.estado]));
  const X = 248;
  // Fila KPI
  v.push(kpiCard(`${p}_kpi_portafolio`, X, 80, 600, 104, [
    projMeasure('Total Iniciativas', { displayName: 'Total' }),
    projMeasure('Iniciativas En Proceso', { displayName: 'En proceso' }),
    projMeasure('Iniciativas En Espera', { displayName: 'En espera' }),
    projMeasure('Iniciativas Ejecutadas', { displayName: 'Ejecutadas' }),
    projMeasure('Iniciativas Canceladas', { displayName: 'Canceladas' }),
  ], { title: 'Iniciativas al corte' }));
  v.push(kpiCard(`${p}_kpi_cronograma`, X + 616, 80, 560, 104, [
    projMeasure('% Avance Real Ponderado', { displayName: 'Avance real' }),
    projMeasure('% Avance Plan Ponderado', { displayName: 'Avance plan' }),
    projMeasure('Brecha Avance', { displayName: 'Brecha vs plan' }),
    projMeasure('Días de Atraso Promedio', { displayName: 'Atraso prom. (días)' }),
  ], { title: 'Cronograma' }));
  v.push(kpiCard(`${p}_kpi_spi`, X + 1192, 80, 144, 104, [projMeasure('SPI', { displayName: 'SPI' })], {
    title: 'Índice SPI', valueSize: 26, accent: colorMeasure('Color SPI'),
    extraValue: [], alt: 'SPI ponderado; verde en plazo, ámbar en riesgo, rojo atrasado',
  }));
  // Color del valor del SPI por semáforo
  const spi = v[v.length - 1];
  spi.visual.objects.value[0].properties.fontColor = colorMeasure('Color SPI');
  spi.visual.query.queryState.Data.projections[0].displayName = 'SPI';
  spi.visual.objects.label[0].properties.show = B(false);

  // Fila 2
  const curva = container(`${p}_curva_s`, X, 200, 560, 320, {
    visualType: 'lineChart',
    query: { queryState: {
      Category: { projections: [projCol('Fecha Corte', 'Fecha Corte', { active: true })] },
      Y: { projections: [projMeasure('% Avance Real Global', { displayName: 'Real' }), projMeasure('% Avance Plan Global', { displayName: 'Plan' })] },
      Tooltips: { projections: [projMeasure('SPI Global'), projMeasure('Total Tareas', { displayName: 'Tareas en seguimiento' })] },
    } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [
        { properties: { fill: col(C.azul) }, selector: { metadata: qref('% Avance Real Global') } },
        { properties: { fill: col(C.plan) }, selector: { metadata: qref('% Avance Plan Global') } },
      ],
      lineStyles: [
        { properties: { strokeWidth: D(3), showMarker: B(false) } },
        { properties: { lineStyle: S('dashed'), strokeWidth: D(2) }, selector: { metadata: qref('% Avance Plan Global') } },
      ],
    }),
    visualContainerObjects: chrome({ title: 'Curva S · avance real frente a plan (ponderado por duración)', alt: 'Curva S del portafolio: avance real y plan por viernes de corte' }),
  });
  curva.visual.visualContainerObjects.subTitle = [{ properties: { show: B(true), titleWrap: B(true), fontSize: D(9), fontColor: col(C.ink2),
    text: S('Escalón final: en los cortes del 31/07 y 07/08/2026 entran al seguimiento 332 tareas de iniciativas ya en curso (≈31 % de la duración), con menor avance. Baja la base, no el trabajo hecho; el SPI es la lectura comparable.') } }];
  v.push(curva);
  const tendencia = container(`${p}_tendencia_spi`, X + 576, 200, 392, 320, {
    visualType: 'lineChart',
    query: { queryState: {
      Category: { projections: [projCol('Fecha Corte', 'Fecha Corte', { active: true })] },
      Y: { projections: [projMeasure('SPI')] },
      Tooltips: { projections: [projMeasure('Estado SPI'), projMeasure('Variación SPI Semanal')] },
    } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [{ properties: { fill: col(C.petroleo) }, selector: { metadata: qref('SPI') } }],
      lineStyles: [{ properties: { strokeWidth: D(2.5), showMarker: B(false) } }],
      y1AxisReferenceLine: [{ properties: { show: B(true), displayName: S('Meta SPI = 1,00'), value: D(1), lineColor: col(C.ok), style: S('dashed'), width: D(1.5), position: S('back'), dataLabelShow: B(true) }, selector: { id: '1' } }],
      legend: [{ properties: { show: B(false) } }],
      valueAxis: [{ properties: { show: B(true), fontSize: D(9), labelColor: col(C.ink3), showAxisTitle: B(false), gridlineShow: B(true), gridlineColor: col(C.line), gridlineStyle: S('dotted'), start: D(0) } }],
    }),
    visualContainerObjects: chrome({ title: 'Tendencia semanal del SPI (meta ≥ 1,00)' }),
  });
  v.push(tendencia);
  v.push(container(`${p}_estado`, X + 984, 200, 352, 320, {
    visualType: 'barChart',
    query: { queryState: { Category: { projections: [projCol('Iniciativa', 'Unidad de Negocio', { active: true })] }, Y: { projections: [
      projMeasure('Iniciativas En Proceso', { displayName: 'En proceso' }),
      projMeasure('Iniciativas En Espera', { displayName: 'En espera' }),
      projMeasure('Iniciativas Ejecutadas', { displayName: 'Ejecutadas' }),
      projMeasure('Iniciativas Canceladas', { displayName: 'Canceladas' }),
    ] } } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [
        { properties: { fill: col(C.azul) }, selector: { metadata: qref('Iniciativas En Proceso') } },
        { properties: { fill: col(C.warn) }, selector: { metadata: qref('Iniciativas En Espera') } },
        { properties: { fill: col(C.ok) }, selector: { metadata: qref('Iniciativas Ejecutadas') } },
        { properties: { fill: col(C.ink3) }, selector: { metadata: qref('Iniciativas Canceladas') } },
      ],
      labels: [{ properties: { show: B(true), fontSize: D(9), color: col('#FFFFFF') } }],
      legend: [{ properties: { show: B(true), position: S('Top'), fontSize: D(9), labelColor: col(C.ink2), showTitle: B(false) } }],
      valueAxis: [{ properties: { show: B(false), gridlineShow: B(false) } }],
    }),
    visualContainerObjects: chrome({ title: 'Estado de las iniciativas al corte, por unidad de negocio' }),
  }));

  // Fila 3
  v.push(container(`${p}_unidad`, X, 536, 320, 348, {
    visualType: 'clusteredBarChart',
    query: { queryState: {
      Category: { projections: [projCol('Iniciativa', 'Unidad de Negocio', { active: true })] },
      Y: { projections: [projMeasure('% Avance Real Ponderado', { displayName: 'Real' }), projMeasure('% Avance Plan Ponderado', { displayName: 'Plan' })] },
      Tooltips: { projections: [projMeasure('SPI'), projMeasure('Total Iniciativas')] },
    }, sortDefinition: { sort: [{ field: colExpr('Iniciativa', 'Unidad de Negocio'), direction: 'Ascending' }], isDefaultSort: true } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [
        { properties: { fill: col(C.azul) }, selector: { metadata: qref('% Avance Real Ponderado') } },
        { properties: { fill: col(C.plan) }, selector: { metadata: qref('% Avance Plan Ponderado') } },
      ],
      labels: [{ properties: { show: B(true), fontSize: D(9), color: col(C.ink2) } }],
      valueAxis: [{ properties: { show: B(false), gridlineShow: B(false) } }],
    }),
    visualContainerObjects: chrome({ title: 'Avance real frente a plan por unidad de negocio' }),
  }));
  v.push(container(`${p}_pilar`, X + 336, 536, 336, 348, {
    visualType: 'clusteredBarChart',
    query: { queryState: {
      Category: { projections: [projCol('Iniciativa', 'Pilar Estratégico', { active: true })] },
      Y: { projections: [projMeasure('SPI')] },
      Tooltips: { projections: [projMeasure('Estado SPI'), projMeasure('% Avance Real Ponderado'), projMeasure('% Avance Plan Ponderado'), projMeasure('Total Iniciativas')] },
    } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [{ properties: { fill: colorMeasure('Color SPI') }, selector: { data: [{ dataViewWildcard: { matchingOption: 1 } }] } }],
      categoryAxis: [{ properties: { show: B(true), fontSize: D(9), labelColor: col(C.ink2), showAxisTitle: B(false), maxMarginFactor: Ln(45) } }],
      labels: [{ properties: { show: B(true), fontSize: D(9), color: col(C.ink2) } }],
      legend: [{ properties: { show: B(false) } }],
      valueAxis: [{ properties: { show: B(false), gridlineShow: B(false), start: D(0) } }],
    }),
    visualContainerObjects: chrome({ title: 'SPI por pilar estratégico (semáforo)' }),
  }));
  v.push(container(`${p}_tabla`, X + 688, 536, 648, 348, {
    visualType: 'tableEx',
    query: { queryState: { Values: { projections: [
      projCol('Iniciativa', 'Código'), projCol('Iniciativa', 'Iniciativa'),
      projMeasure('Estado a la Fecha de Corte', { displayName: 'Estado' }),
      projMeasure('% Avance Real Iniciativa', { displayName: '% Real' }),
      projMeasure('% Avance Plan Iniciativa', { displayName: '% Plan' }),
      projMeasure('SPI Iniciativa', { displayName: 'SPI' }),
      projMeasure('Brecha Avance Iniciativa', { displayName: 'Brecha' }),
    ] } }, sortDefinition: { sort: [{ field: colExpr('Iniciativa', 'Código'), direction: 'Ascending' }] } },
    objects: fixedWidths(tableObjects([{ m: 'SPI Iniciativa', color: 'Color SPI' }]), [['Iniciativa.Código', 92], ['Iniciativa.Iniciativa', 200], [qref('Estado a la Fecha de Corte'), 76], [qref('% Avance Real Iniciativa'), 58], [qref('% Avance Plan Iniciativa'), 58], [qref('SPI Iniciativa'), 50], [qref('Brecha Avance Iniciativa'), 58]]),
    visualContainerObjects: chrome({ title: 'Iniciativas al corte · SPI con semáforo' }),
  }));
  const interactions = [
    { source: `${p}_slc_corte`, target: `${p}_curva_s`, type: 'NoFilter' },
    { source: `${p}_slc_corte`, target: `${p}_tendencia_spi`, type: 'NoFilter' },
  ];
  return { name: PAGES.principal, displayName: '1. Vista Principal', visuals: v, interactions };
}

function fixedWidths(o, widths) {
  Object.assign(o.columnHeaders[0].properties, { columnAdjustment: S('fixedWidth'), autoSizeColumnWidth: B(false) });
  o.columnWidth = widths.map(([ref, w]) => ({ properties: { value: D(w) }, selector: { metadata: ref } }));
  return o;
}

function tableObjects(colorCols = [], { fontSize = 9 } = {}) {
  const o = {
    columnHeaders: [{ properties: { columnAdjustment: S('growToFit'), autoSizeColumnWidth: B(true), fontColor: col(C.navy), backColor: col(C.soft), fontFamily: S('Segoe UI Semibold'), fontSize: D(fontSize), wordWrap: B(true) } }],
    values: [{ properties: { fontSize: D(fontSize), fontColorPrimary: col(C.ink), backColorPrimary: col('#FFFFFF'), fontColorSecondary: col(C.ink), backColorSecondary: col('#F8FAFC'), wordWrap: B(false) } }],
    grid: [{ properties: { gridVertical: B(false), gridHorizontal: B(true), gridHorizontalColor: col(C.line), outlineColor: col(C.line), rowPadding: D(3) } }],
    total: [{ properties: { totals: B(false) } }],
  };
  for (const c of colorCols) {
    o.values.push({ properties: { fontColor: colorMeasure(c.color) }, selector: { data: [{ dataViewWildcard: { matchingOption: 1 } }], metadata: c.ref || qref(c.m) } });
  }
  return o;
}

// ---------- 2. Vista por Actividad ----------
function pageActividad() {
  const p = 'va'; const v = [...header(p, 'actividad', 'Título Tareas')];
  v.push(...filterPanel(p, [SL.corte, SL.unidad, SL.gerencia, SL.responsable,
    { id: 'iniciativa', t: 'Iniciativa', c: 'Iniciativa', h: 'Iniciativa (una)', single: true, preselect: INICIATIVA_DEMO, sync: 'sync_iniciativa_detalle' }]));
  const X = 248;
  v.push(kpiCard(`${p}_ficha`, X, 80, 1336, 120, [
    projAgg('Iniciativa', 'Código', 'min', { displayName: 'Código' }),
    projAgg('Iniciativa', 'Responsable', 'min', { displayName: 'Responsable' }),
    projAgg('Iniciativa', 'Prioridad', 'min', { displayName: 'Prioridad' }),
    projAgg('Iniciativa', 'Pilar Estratégico', 'min', { displayName: 'Pilar estratégico' }),
    projAgg('Iniciativa', 'Perspectiva', 'min', { displayName: 'Perspectiva' }),
    projAgg('Iniciativa', 'Objetivo Estratégico', 'min', { displayName: 'Objetivo estratégico' }),
  ], { titleExpr: { Aggregation: { Expression: colExpr('Iniciativa', 'Iniciativa'), Function: 3 } }, valueSize: 11, labelSize: 8.5, valueColor: C.ink }));
  v.push(kpiCard(`${p}_kpi_tareas`, X, 216, 1336, 96, [
    projMeasure('Total Tareas', { displayName: 'Tareas' }),
    projMeasure('Tareas Ejecutadas', { displayName: 'Ejecutadas' }),
    projMeasure('% Tareas Ejecutadas', { displayName: '% ejecutadas' }),
    projMeasure('Tareas En Proceso', { displayName: 'En proceso' }),
    projMeasure('Tareas No Iniciadas', { displayName: 'No iniciadas' }),
    projMeasure('Tareas Desfasadas', { displayName: 'Desfasadas' }),
    projMeasure('Tareas Atrasadas', { displayName: 'Atrasadas' }),
    projMeasure('Días de Atraso Promedio', { displayName: 'Días de atraso prom.' }),
  ], { valueSize: 20 }));
  // Gantt (MAQ Software)
  v.push(container(`${p}_gantt`, X, 328, 968, 556, {
    visualType: GANTT,
    query: { queryState: {
      Category: { projections: [projCol('Tarea', 'Actividad', { active: true }), projCol('Tarea', 'Tarea', { active: true })] },
      StartDate: { projections: [projAgg('Tarea', 'Inicio Proyectado', 'min', { displayName: 'Inicio' })] },
      EndDate: { projections: [projAgg('Tarea', 'Fin Proyectado', 'min', { displayName: 'Fin' })] },
      KPIValueBag: { projections: [projCol('Tarea', '% Avance Actual', { displayName: '% Avance' })] },
      Resource: { projections: [projAgg('Tarea', 'Responsable', 'min', { displayName: 'Responsable' })] },
    } },
    objects: {
      legend: [{ properties: { show: B(false) } }],
      taskLabels: [{ properties: { show: B(true), isHierarchy: B(true), isExpanded: B(true), fill: col(C.ink), fontSize: D(10) } }],
      parentBar: [{ properties: { showColors: B(true), showKPIValues: B(true), level1: col(C.navy) } }],
      taskResource: [{ properties: { show: B(true), position: S('Left'), fill: col(C.ink2), fontSize: D(9), showParentDataLabels: B(false) } }],
      barColor: [{ properties: { defaultColor: col(C.petroleo), showall: B(false) } }],
      // Sin indicador «Today»: el visual lo calcula con la fecha del sistema y no admite una fecha propia.
      // El reporte se lee siempre al viernes de corte (ver subtítulo del encabezado), no a la fecha de hoy.
      dateType: [{ properties: { type: S('Month'), enableToday: B(false) } }],
      // Abre la línea de tiempo al final (meses recientes) en vez de nov. 2024; el fondo gris de la rejilla y el
      // encabezado «Category hierarchy» no son configurables en este visual (revisado en su panel de formato)
      scrollPosition: [{ properties: { position: S('End') } }],
    },
    visualContainerObjects: chrome({ title: 'Cronograma de actividades y tareas (Gantt) · % de avance al último corte', alt: 'Gantt de la iniciativa: actividades, tareas, fechas proyectadas y % de avance al último viernes de corte' }),
  }));
  v.push(container(`${p}_gauge`, X + 984, 328, 352, 260, {
    visualType: 'gauge',
    query: { queryState: {
      Y: { projections: [projMeasure('% Avance Real Ponderado', { displayName: 'Avance real' })] },
      TargetValue: { projections: [projMeasure('% Avance Plan Ponderado', { displayName: 'Avance plan' })] },
      Tooltips: { projections: [projMeasure('SPI'), projMeasure('Brecha Avance')] },
    } },
    objects: {
      axis: [{ properties: { min: D(0), max: D(1) } }],
      dataPoint: [{ properties: { fill: col(C.azul), target: col(C.navy) } }],
      calloutValue: [{ properties: { show: B(true), color: col(C.navy) } }],
      target: [{ properties: { show: B(true), color: col(C.ink2), fontSize: D(9) } }],
      labels: [{ properties: { show: B(true), color: col(C.ink3), fontSize: D(9) } }],
    },
    visualContainerObjects: chrome({ title: 'Avance real frente a plan (la marca es el plan)' }),
  }));
  v.push(container(`${p}_estado_tareas`, X + 984, 604, 352, 280, {
    visualType: 'clusteredBarChart',
    query: { queryState: {
      Category: { projections: [projCol('Seguimiento Tareas', 'Estado Cumplimiento', { active: true })] },
      Y: { projections: [projMeasure('Total Tareas', { displayName: 'Tareas' })] },
    } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [{ properties: { fill: col(C.azul) } }],
      labels: [{ properties: { show: B(true), fontSize: D(9), color: col(C.ink2) } }],
      legend: [{ properties: { show: B(false) } }],
      valueAxis: [{ properties: { show: B(false), gridlineShow: B(false) } }],
    }),
    visualContainerObjects: chrome({ title: 'Tareas por estado de cumplimiento' }),
  }));
  return { name: PAGES.actividad, displayName: '2. Vista por Actividad', visuals: v };
}

// ---------- 3. Indicadores ----------
function pageIndicadores() {
  const p = 'vi'; const v = [...header(p, 'indicadores', 'Título Indicadores')];
  v.push(...filterPanel(p, [SL.unidad, SL.gerencia, SL.responsable,
    { id: 'iniciativa', t: 'Iniciativa', c: 'Iniciativa', h: 'Iniciativa (una)', single: true, preselect: INICIATIVA_DEMO, sync: 'sync_iniciativa_detalle' },
    { id: 'anio', t: 'Fecha', c: 'Año', h: 'Año' },
    { id: 'unidad_medida', t: 'Indicador', c: 'Unidad Medida', h: 'Unidad de medida' },
    { id: 'kpi_grafico', t: 'Indicador', c: 'Indicador', h: 'KPI del gráfico mensual', single: true, preselect: KPI_DEMO }]));
  const X = 248;
  v.push(kpiCard(`${p}_ficha`, X, 80, 896, 112, [
    projAgg('Iniciativa', 'Código', 'min', { displayName: 'Código' }),
    projAgg('Iniciativa', 'Responsable', 'min', { displayName: 'Responsable' }),
    projAgg('Iniciativa', 'Unidad de Negocio', 'min', { displayName: 'Unidad de negocio' }),
    projAgg('Iniciativa', 'Pilar Estratégico', 'min', { displayName: 'Pilar estratégico' }),
  ], { titleExpr: { Aggregation: { Expression: colExpr('Iniciativa', 'Iniciativa'), Function: 3 } }, valueSize: 11, labelSize: 8.5, valueColor: C.ink }));
  v.push(kpiCard(`${p}_kpi_resumen`, X + 912, 80, 424, 112, [
    projMeasure('Valor Formateado', { displayName: 'Real' }),
    projMeasure('Meta Formateada', { displayName: 'Meta' }),
    projMeasure('% Cumplimiento', { displayName: 'Cumplimiento' }),
  ], { title: 'KPI del gráfico · periodo filtrado', valueSize: 15,
    extraValue: [{ properties: { fontColor: colorMeasure('Color Cumplimiento KPI') }, selector: { metadata: qref('% Cumplimiento') } }] }));
  v.push(container(`${p}_tabla_kpi`, X, 208, 1336, 228, {
    visualType: 'tableEx',
    query: { queryState: { Values: { projections: [
      projCol('Indicador', 'Id Indicador', { displayName: 'Id' }), projCol('Indicador', 'Indicador', { displayName: 'KPI' }),
      projCol('Indicador', 'Área'), projCol('Indicador', 'Frecuencia'), projCol('Indicador', 'Unidad Medida', { displayName: 'Unidad' }),
      projMeasure('Meta Formateada', { displayName: 'Meta' }), projMeasure('Valor Formateado', { displayName: 'Real periodo' }),
      projMeasure('Real 2025'), projMeasure('Real 2026'),
      projMeasure('% Cumplimiento 2025', { displayName: '% Cumpl. 2025' }), projMeasure('% Cumplimiento 2026', { displayName: '% Cumpl. 2026' }),
      projMeasure('% Cumplimiento', { displayName: '% Cumpl. periodo' }), projMeasure('Estado Cumplimiento KPI', { displayName: 'Semáforo' }),
    ] } } },
    objects: tableObjects([{ m: '% Cumplimiento', color: 'Color Cumplimiento KPI' }, { m: 'Estado Cumplimiento KPI', color: 'Color Cumplimiento KPI' }]),
    visualContainerObjects: chrome({ title: 'Tablero de KPI de la iniciativa (semáforo: ≥ 100 % cumple · 90–100 % en riesgo · < 90 % no cumple)' }),
  }));
  v.push(container(`${p}_matriz`, X, 452, 760, 432, {
    visualType: 'pivotTable',
    query: { queryState: {
      Rows: { projections: [projCol('Indicador', 'Indicador', { active: true, displayName: 'KPI' })] },
      Columns: { projections: [projCol('Fecha', 'Año Mes', { active: true })] },
      Values: { projections: [projMeasure('Valor')] },
    } },
    objects: Object.assign(tableObjects(), {
      rowHeaders: [{ properties: { fontSize: D(9), fontColor: col(C.ink), wordWrap: B(true) } }],
      subTotals: [{ properties: { rowSubtotals: B(false), columnSubtotals: B(false) } }],
    }),
    visualContainerObjects: chrome({ title: 'Histórico mensual del valor real por KPI' }),
  }));
  delete v[v.length - 1].visual.objects.total;
  const kpiTitle = { Aggregation: { Expression: colExpr('Indicador', 'Indicador'), Function: 3 } };
  v.push(container(`${p}_combo`, X + 776, 452, 560, 432, {
    visualType: 'lineClusteredColumnComboChart',
    query: { queryState: {
      Category: { projections: [projCol('Fecha', 'Año Mes', { active: true })] },
      Y: { projections: [projMeasure('Valor', { displayName: 'Real' })] },
      Y2: { projections: [projMeasure('Meta del Mes', { displayName: 'Meta' })] },
      Tooltips: { projections: [projMeasure('% Cumplimiento'), projMeasure('Estado Cumplimiento KPI')] },
    } },
    objects: Object.assign(axisCommon(), {
      dataPoint: [
        { properties: { fill: col(C.azul) }, selector: { metadata: qref('Valor') } },
        { properties: { fill: col(C.ambar) }, selector: { metadata: qref('Meta del Mes') } },
      ],
      lineStyles: [{ properties: { strokeWidth: D(2.5), showMarker: B(true), markerSize: D(4) } }],
      valueAxis: [{ properties: { show: B(true), fontSize: D(9), labelColor: col(C.ink3), showAxisTitle: B(false), gridlineShow: B(true), gridlineColor: col(C.line), gridlineStyle: S('dotted'), secShow: B(false) } }],
    }),
    visualContainerObjects: Object.assign(chrome({ titleExpr: kpiTitle }), {
      subTitle: [{ properties: { show: B(true), text: S('Valor real (barras) frente a meta del mes (línea) · el % de cumplimiento está en la información sobre herramientas'), fontSize: D(9), fontColor: col(C.ink2) } }],
    }),
  }));
  const k = `${p}_slc_kpi_grafico`;
  const interactions = [`${p}_tabla_kpi`, `${p}_matriz`, `${p}_ficha`, `${p}_hdr_subtitulo`].map((t) => ({ source: k, target: t, type: 'NoFilter' }));
  return { name: PAGES.indicadores, displayName: '3. Indicadores', visuals: v, interactions };
}

// ---------- Tema ----------
function theme() {
  return {
    name: THEME_NAME,
    dataColors: [C.azul, C.petroleo, C.ambar, C.morado, C.celeste, C.rosa, C.navy, C.plan],
    good: C.ok, neutral: C.warn, bad: C.bad,
    maximum: C.navy, center: '#7FA6C9', minimum: '#EAF1F8', null: C.ink3,
    foreground: C.ink, foregroundNeutralSecondary: C.ink2, foregroundNeutralTertiary: C.ink3,
    background: '#FFFFFF', backgroundLight: C.line, backgroundNeutral: '#C9D1DB', tableAccent: C.azul,
    hyperlink: C.azul, visitedHyperlink: C.morado,
    textClasses: {
      callout: { fontSize: 24, fontFace: 'Segoe UI Semibold', color: C.navy },
      title: { fontSize: 12, fontFace: 'Segoe UI Semibold', color: C.navy },
      header: { fontSize: 11, fontFace: 'Segoe UI Semibold', color: C.navy },
      label: { fontSize: 9, fontFace: 'Segoe UI', color: C.ink2 },
      largeTitle: { fontSize: 14, fontFace: 'Segoe UI Semibold', color: C.navy },
    },
    visualStyles: {
      '*': { '*': {
        background: [{ show: true, color: { solid: { color: '#FFFFFF' } }, transparency: 0 }],
        border: [{ show: true, color: { solid: { color: C.line } }, radius: 8, width: 1 }],
        dropShadow: [{ show: false }],
        title: [{ show: true, fontFamily: 'Segoe UI Semibold', fontSize: 12, fontColor: { solid: { color: C.navy } }, alignment: 'left' }],
        padding: [{ top: 10, bottom: 10, left: 12, right: 12 }],
      } },
      page: { '*': {
        background: [{ color: { solid: { color: C.page } }, transparency: 0 }],
        outspace: [{ color: { solid: { color: C.page } }, transparency: 0 }],
      } },
    },
  };
}

// ---------- Escritura ----------
function rmrf(p) { if (fs.existsSync(p)) fs.rmSync(p, { recursive: true, force: true }); }
function writeJson(p, obj) { fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, JSON.stringify(obj, null, 2) + '\n', 'utf8'); }

function main() {
  const pages = [pagePortada(), pagePrincipal(), pageActividad(), pageIndicadores()];
  rmrf(path.join(DEF, 'pages'));
  for (const pg of pages) {
    const pdir = path.join(DEF, 'pages', pg.name);
    const pj = {
      $schema: SCHEMA.page, name: pg.name, displayName: pg.displayName, displayOption: 'FitToPage', height: H, width: W,
      objects: {
        background: [{ properties: { color: col(C.page), transparency: D(0) } }],
        outspace: [{ properties: { color: col(C.page), transparency: D(0) } }],
      },
    };
    if (pg.interactions) pj.visualInteractions = pg.interactions;
    writeJson(path.join(pdir, 'page.json'), pj);
    const seen = new Set();
    for (const vis of pg.visuals) {
      if (seen.has(vis.name)) throw new Error('Nombre repetido: ' + vis.name);
      seen.add(vis.name);
      writeJson(path.join(pdir, 'visuals', vis.name, 'visual.json'), vis);
    }
  }
  writeJson(path.join(DEF, 'pages', 'pages.json'), { $schema: SCHEMA.pages, pageOrder: pages.map((x) => x.name), activePageName: PAGES.portada });

  // Recursos registrados
  fs.mkdirSync(RR, { recursive: true });
  for (const f of fs.readdirSync(RR)) if (/^AndesurCorporativo-.*\.json$/.test(f) && f !== THEME_NAME) fs.unlinkSync(path.join(RR, f));
  writeJson(path.join(RR, THEME_NAME), theme());
  fs.copyFileSync(path.join(ROOT, 'docs', 'img', LOGO_NAME), path.join(RR, LOGO_NAME));

  const report = {
    $schema: SCHEMA.report,
    themeCollection: {
      customTheme: { name: THEME_NAME, reportVersionAtImport: { visual: '1.8.93', report: '2.0.93', page: '1.3.93' }, type: 'RegisteredResources' },
    },
    objects: {
      section: [{ properties: { verticalAlignment: S('Middle') } }],
      outspacePane: [{ properties: { expanded: B(false), visible: B(true) } }],
    },
    publicCustomVisuals: [GANTT],
    resourcePackages: [{
      name: 'RegisteredResources', type: 'RegisteredResources',
      items: [{ name: THEME_NAME, path: THEME_NAME, type: 'CustomTheme' }, { name: LOGO_NAME, path: LOGO_NAME, type: 'Image' }],
    }],
    settings: { useStylableVisualContainerHeader: true, defaultDrillFilterOtherVisuals: true, allowChangeFilterTypes: true, useEnhancedTooltips: true },
  };
  writeJson(path.join(DEF, 'report.json'), report);
  console.log('Reporte generado:', pages.map((x) => `${x.displayName} (${x.visuals.length} visuales)`).join('; '));
}
main();
