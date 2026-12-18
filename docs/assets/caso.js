// Analisis de desviaciones de la portada del caso: el puente del resultado,
// la tabla por grupo de coste, la de centros y las cifras del texto.
//
// Ningun importe esta escrito en el HTML. Las frases llevan huecos
// <span data-cifra="clave"> que se rellenan desde cifras.json, el mismo
// fichero que genera scripts/generar_cifras_web.py desde SQL Server. Si la
// carga falla, los huecos se quedan con su raya: es mas honesto que una cifra
// escrita a mano que nadie ha comprobado.

import { cargarDatos, compacto, crear, escalaBonita, lienzo, nodo } from "./comun.js";

const UNO = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const ENTERO = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0, useGrouping: "always" });

/** Millones con un decimal y el signo explicito cuando se pide: «−5,1 M». */
function millones(valor, conSigno = false) {
  const texto = `${UNO.format(Math.abs(valor) / 1e6)} M`;
  if (!conSigno) return valor < 0 ? `−${texto}` : texto;
  return valor < 0 ? `−${texto}` : `+${texto}`;
}

const pct = (valor, conSigno = false) => {
  const texto = `${UNO.format(Math.abs(valor))} %`;
  if (!conSigno) return valor < 0 ? `−${texto}` : texto;
  return valor < 0 ? `−${texto}` : `+${texto}`;
};

const suma = (filas, campo) => filas.reduce((total, f) => total + f[campo], 0);

/** Los pasos del puente de un ejercicio, del resultado presupuestado al real.
 *
 *  La suma de las desviaciones por grupo es la desviacion del resultado al
 *  centimo (lo prueba test_cifras_web.py). El presupuesto flexible solo parte
 *  la de los costes variables en dos: lo que tenian que bajar porque hubo
 *  menos actividad y lo que bajaron de menos. */
function puente(datos, ejercicio) {
  const grupos = datos.desviacion_grupos.filter((g) => g.ejercicio === ejercicio);
  const de = (naturaleza) => grupos.filter((g) => g.naturaleza === naturaleza);
  const variables = de("Variable");
  const presupuestado = suma(grupos, "presupuesto");
  const pasos = [
    { rotulo: ["Resultado", "presupuestado"], valor: presupuestado, total: true },
    { rotulo: ["Menor", "ingreso"], valor: suma(de("Ingreso"), "desviacion") },
    {
      rotulo: ["Ahorro esperado", "por vender menos"],
      valor: variables.reduce((t, g) => t + g.presupuesto_flexible - g.presupuesto, 0),
    },
    {
      rotulo: ["Gasto variable", "de más"],
      valor: variables.reduce((t, g) => t + g.real - g.presupuesto_flexible, 0),
    },
    { rotulo: ["Mano de", "obra"], valor: suma(de("Mano de obra"), "desviacion") },
    { rotulo: ["Resto de", "partidas"], valor: suma(de("Resto"), "desviacion") },
  ];
  pasos.push({ rotulo: ["Resultado", "real"], valor: suma(grupos, "real"), total: true });
  return pasos;
}

function graficoPuente(pasos, ejercicio) {
  const ancho = 640, alto = 340;
  const margen = { arriba: 28, derecha: 8, abajo: 50, izquierda: 8 };
  const util = { ancho: ancho - margen.izquierda - margen.derecha, alto: alto - margen.arriba - margen.abajo };

  // Nivel acumulado tras cada paso, para colocar cada barra donde empieza.
  let nivel = 0;
  const barras = pasos.map((paso) => {
    if (paso.total) {
      nivel = paso.valor;
      return { ...paso, desde: 0, hasta: paso.valor };
    }
    const desde = nivel;
    nivel += paso.valor;
    return { ...paso, desde, hasta: nivel };
  });
  const tope = escalaBonita(Math.max(...barras.map((b) => Math.max(b.desde, b.hasta))));
  const suelo = Math.min(0, ...barras.map((b) => Math.min(b.desde, b.hasta)));
  const y = (v) => margen.arriba + util.alto - ((v - suelo) / (tope - suelo)) * util.alto;

  const svg = lienzo(ancho, alto,
    `Puente del resultado ${ejercicio}: del presupuestado al real, por causa de la desviación`);
  const paso = util.ancho / barras.length;
  const grosor = Math.min(56, paso * 0.62);

  barras.forEach((barra, i) => {
    const x = margen.izquierda + paso * i + (paso - grosor) / 2;
    const arriba = y(Math.max(barra.desde, barra.hasta));
    const alturaBarra = Math.max(1.5, Math.abs(y(barra.desde) - y(barra.hasta)));
    const color = barra.total ? "var(--serie-1)"
      : barra.valor < 0 ? "var(--desfavorable)" : "var(--favorable)";
    svg.appendChild(nodo("rect", { x, y: arriba, width: grosor, height: alturaBarra, rx: 2, fill: color }));

    // Conector con la barra siguiente, al nivel en que esta termina.
    if (i < barras.length - 1) {
      svg.appendChild(nodo("line", {
        x1: x + grosor, x2: x + paso, y1: y(barra.hasta), y2: y(barra.hasta),
        stroke: "var(--linea-fuerte)", "stroke-dasharray": "3 3",
      }));
    }

    const texto = barra.total ? millones(barra.valor) : millones(barra.valor, true);
    svg.appendChild(nodo("text", {
      x: x + grosor / 2, y: arriba - 8, "text-anchor": "middle",
      "font-family": "var(--texto)", "font-size": 13, "font-weight": 600,
      fill: barra.total ? "var(--tinta)" : color,
    }, texto));

    const etiqueta = nodo("text", { class: "marca-eje centro", x: x + grosor / 2, y: alto - 30 });
    barra.rotulo.forEach((linea, n) => {
      etiqueta.appendChild(nodo("tspan", { x: x + grosor / 2, dy: n ? 14 : 0 }, linea));
    });
    svg.appendChild(etiqueta);
  });
  svg.appendChild(nodo("line", {
    class: "linea-eje", x1: margen.izquierda, x2: ancho - margen.derecha, y1: y(0), y2: y(0),
  }));
  return svg;
}

function montarPuente(datos) {
  const figura = document.getElementById("grafico-puente");
  const botones = document.getElementById("ejercicio-puente");
  if (!figura || !botones) return;
  const ejercicios = [...new Set(datos.desviacion_grupos.map((g) => g.ejercicio))].sort();
  let elegido = ejercicios[0];

  const pintar = () => {
    figura.replaceChildren(graficoPuente(puente(datos, elegido), elegido));
    for (const boton of botones.querySelectorAll("button")) {
      boton.setAttribute("aria-pressed", String(Number(boton.dataset.ejercicio) === elegido));
    }
    const titulo = document.getElementById("titulo-puente");
    const fila = (clave) => datos.escenarios.find((e) => e.escenario_clave === clave);
    if (titulo) {
      titulo.textContent =
        `Del ${pct(fila(`P${elegido}`).margen_pct)} presupuestado al ` +
        `${pct(fila(`R${elegido}`).margen_pct)} real · ${elegido}`;
    }
  };

  botones.replaceChildren();
  for (const ejercicio of ejercicios) {
    const boton = crear("button", null, String(ejercicio));
    boton.type = "button";
    boton.dataset.ejercicio = String(ejercicio);
    boton.addEventListener("click", () => { elegido = ejercicio; pintar(); });
    botones.appendChild(boton);
  }
  pintar();
}

/** Miles con signo, para importes de centro: «−477 k» se lee mejor que «−0,5 M». */
function milesConSigno(valor) {
  const texto = `${ENTERO.format(Math.round(Math.abs(valor) / 1e3))} k`;
  return valor < 0 ? `−${texto}` : `+${texto}`;
}

function celdaCifra(fila, valor, { signo = false, favorable = null, enMiles = false } = {}) {
  const td = fila.insertCell();
  td.className = "cifra";
  td.textContent = enMiles ? milesConSigno(valor) : millones(valor, signo);
  if (favorable !== null) td.classList.add(favorable ? "var-bien" : "var-mal");
  return td;
}

function cabecera(tabla, titulos) {
  const fila = tabla.createTHead().insertRow();
  for (const titulo of titulos) {
    const th = crear("th", null, titulo);
    th.scope = "col";
    fila.appendChild(th);
  }
}

/** Partidas frente al presupuesto flexible: barras divergentes, sin el ingreso.
 *
 *  El ingreso ya esta en el puente; aqui se ve que partida de coste explica el
 *  resto de la brecha. */
function graficoPartidas(datos, ejercicio) {
  const figura = document.getElementById("grafico-partidas");
  if (!figura) return;
  const filas = datos.desviacion_grupos
    .filter((g) => g.ejercicio === ejercicio && g.naturaleza !== "Ingreso")
    .map((g) => ({ ...g, valor: g.real - g.presupuesto_flexible }))
    .sort((a, b) => Math.abs(b.valor) - Math.abs(a.valor))
    .slice(0, 8);
  const ancho = 560, altoFila = 34, arriba = 8;
  const alto = filas.length * altoFila + arriba + 8;
  const etiqueta = 190, centro = etiqueta + (ancho - etiqueta) / 2;
  const tope = Math.max(...filas.map((f) => Math.abs(f.valor)));
  const escala = (ancho - etiqueta) / 2 - 50;
  const svg = lienzo(ancho, alto, `Desviación de cada partida frente al presupuesto flexible en ${ejercicio}`);
  svg.appendChild(nodo("line", { class: "linea-eje", x1: centro, x2: centro, y1: 0, y2: alto }));
  filas.forEach((f, i) => {
    const y = arriba + i * altoFila;
    const largo = Math.max(2, (Math.abs(f.valor) / tope) * escala);
    const color = f.valor < 0 ? "var(--desfavorable)" : "var(--favorable)";
    svg.appendChild(nodo("text", {
      x: 0, y: y + 21, "font-family": "var(--texto)", "font-size": 12.5, fill: "var(--tinta)",
    }, f.naturaleza === "Variable" ? `${f.grupo} ·  var.` : f.grupo));
    svg.appendChild(nodo("rect", {
      x: f.valor < 0 ? centro - largo : centro, y: y + 8, width: largo, height: 18, rx: 2, fill: color,
    }));
    svg.appendChild(nodo("text", {
      x: f.valor < 0 ? centro - largo - 6 : centro + largo + 6, y: y + 21,
      "text-anchor": f.valor < 0 ? "end" : "start",
      "font-family": "var(--texto)", "font-size": 12, "font-weight": 600, fill: color,
    }, millones(f.valor, true)));
  });
  figura.replaceChildren(svg);

  // Título de lectura: la conclusión del gráfico en una frase, como en un reporte.
  const clave = document.getElementById("clave-partidas");
  if (clave) {
    const peor = filas.reduce((a, b) => (b.valor < a.valor ? b : a));
    const variable = datos.desviacion_grupos
      .filter((g) => g.ejercicio === ejercicio && g.naturaleza === "Variable")
      .reduce((t, g) => t + g.real - g.presupuesto_flexible, 0);
    clave.textContent =
      `La partida que más se desvió es ${peor.grupo.toLowerCase()} (${millones(peor.valor, true)}). ` +
      `Sumadas, las partidas variables gastaron ${millones(Math.abs(variable))} de más.`;
  }
}

/** Un centro por barra, ordenados por desviacion: se ve de un golpe que la
 *  brecha es de la red entera y no de un punto. */
function graficoCentros(datos, ejercicio) {
  const figura = document.getElementById("grafico-centros");
  if (!figura) return;
  const centros = datos.desviacion_centros
    .filter((c) => c.ejercicio === ejercicio)
    .sort((a, b) => a.desviacion - b.desviacion);
  const ancho = 560, alto = 250, margen = { arriba: 16, abajo: 16 };
  const tope = Math.max(...centros.map((c) => Math.abs(c.desviacion)));
  const medio = margen.arriba + (alto - margen.arriba - margen.abajo) / 2;
  const escala = (alto - margen.arriba - margen.abajo) / 2 / tope;
  const paso = ancho / centros.length;
  const svg = lienzo(ancho, alto, `Desviación del resultado de cada centro de coste en ${ejercicio}`);
  centros.forEach((c, i) => {
    const largo = Math.max(1, Math.abs(c.desviacion) * escala);
    svg.appendChild(nodo("rect", {
      x: i * paso + 0.5, width: Math.max(1, paso - 1.5),
      y: c.desviacion < 0 ? medio : medio - largo, height: largo,
      fill: c.desviacion < 0 ? "var(--desfavorable)" : "var(--favorable)",
    }));
  });
  svg.appendChild(nodo("line", { class: "linea-eje", x1: 0, x2: ancho, y1: medio, y2: medio }));
  const bajo = centros.filter((c) => c.desviacion < 0).length;
  svg.appendChild(nodo("text", {
    x: 4, y: margen.arriba + 4, "font-family": "var(--texto)", "font-size": 13, "font-weight": 600,
    fill: "var(--desfavorable)",
  }, `${bajo} centros por debajo`));
  svg.appendChild(nodo("text", {
    x: ancho - 4, y: alto - 4, "text-anchor": "end", "font-family": "var(--texto)", "font-size": 13,
    "font-weight": 600, fill: "var(--favorable)",
  }, `${centros.length - bajo} por encima`));
  figura.replaceChildren(svg);

  const resumen = document.getElementById("resumen-centros");
  if (resumen) {
    const brecha = suma(centros, "desviacion");
    const top = suma(centros.slice(0, 10), "desviacion");
    resumen.textContent =
      `Los 10 peores suman el ${pct(100 * top / brecha)} de la desviación total (${millones(brecha, true)}).`;
  }
  const clave = document.getElementById("clave-centros");
  if (clave) clave.textContent = `${bajo} de ${centros.length} centros quedaron por debajo de su presupuesto.`;
}

/** Los diez centros que mas se alejan de su presupuesto, y su peso en la brecha. */
function tablaCentros(datos, ejercicio) {
  const tabla = document.getElementById("tabla-centros");
  if (!tabla) return;
  tabla.replaceChildren();
  cabecera(tabla, ["Centro de coste", "Unidad", "Δ Ingreso", "Δ Coste", "Δ Resultado"]);
  const cuerpo = tabla.createTBody();
  const centros = datos.desviacion_centros
    .filter((c) => c.ejercicio === ejercicio)
    .sort((a, b) => a.desviacion - b.desviacion)
    .slice(0, 10);
  for (const c of centros) {
    const tr = cuerpo.insertRow();
    const nombre = tr.insertCell();
    nombre.textContent = `${c.ceco_codigo} · ${c.ceco_nombre}`;
    nombre.style.textAlign = "left";
    tr.insertCell().textContent = c.unidad_negocio ?? "Sin unidad";
    const dIngreso = c.ingresos_real - c.ingresos_presupuesto;
    // El coste se publica en positivo: gastar menos que el presupuesto es favorable.
    const dCoste = c.costes_presupuesto - c.costes_real;
    celdaCifra(tr, dIngreso, { enMiles: true, favorable: dIngreso >= 0 });
    celdaCifra(tr, dCoste, { enMiles: true, favorable: dCoste >= 0 });
    celdaCifra(tr, c.desviacion, { enMiles: true, favorable: c.desviacion >= 0 });
  }
}

function montarTablas(datos) {
  const botones = document.getElementById("ejercicio-tablas");
  if (!botones) return;
  const ejercicios = [...new Set(datos.desviacion_centros.map((c) => c.ejercicio))].sort();
  let elegido = ejercicios[0];
  const pintar = () => {
    graficoPartidas(datos, elegido);
    graficoCentros(datos, elegido);
    tablaCentros(datos, elegido);
    for (const boton of botones.querySelectorAll("button")) {
      boton.setAttribute("aria-pressed", String(Number(boton.dataset.ejercicio) === elegido));
    }
  };
  botones.replaceChildren();
  for (const ejercicio of ejercicios) {
    const boton = crear("button", null, String(ejercicio));
    boton.type = "button";
    boton.dataset.ejercicio = String(ejercicio);
    boton.addEventListener("click", () => { elegido = ejercicio; pintar(); });
    botones.appendChild(boton);
  }
  pintar();
}

/** Las cifras que el texto cita, calculadas aqui desde los bloques publicados. */
function cifrasDelTexto(datos) {
  const esc = Object.fromEntries(datos.escenarios.map((e) => [e.escenario_clave, e]));
  const cifras = {};
  for (const ejercicio of [2025, 2026]) {
    const r = esc[`R${ejercicio}`], p = esc[`P${ejercicio}`];
    const pasos = puente(datos, ejercicio);
    const centros = datos.desviacion_centros.filter((c) => c.ejercicio === ejercicio);
    const ordenados = [...centros].sort((a, b) => a.desviacion - b.desviacion);
    const brecha = r.resultado - p.resultado;
    const red = centros.filter((c) => c.unidad_negocio === "Red de Sucursales");
    const s = String(ejercicio).slice(2);

    Object.assign(cifras, {
      [`margen_r${s}`]: pct(r.margen_pct),
      [`margen_p${s}`]: pct(p.margen_pct),
      [`res_r${s}`]: millones(r.resultado),
      [`res_p${s}`]: millones(p.resultado),
      [`desv_res${s}`]: millones(brecha, true),
      // En valor absoluto: el texto ya dice «por debajo» o «bajó».
      [`desv_ing${s}`]: millones(Math.abs(r.ingresos - p.ingresos)),
      [`desv_ing_pct${s}`]: pct(Math.abs(100 * (r.ingresos / p.ingresos - 1))),
      [`desv_cos${s}`]: millones(Math.abs(r.costes - p.costes)),
      [`desv_cos_pct${s}`]: pct(100 * (r.costes / p.costes - 1), true),
      [`absorcion${s}`]: pct(100 * (p.costes - r.costes) / (p.ingresos - r.ingresos)),
      [`absorcion_cien${s}`]: `S/ ${ENTERO.format(Math.round(100 * (p.costes - r.costes) / (p.ingresos - r.ingresos)))}`,
      [`flex_var${s}`]: millones(pasos[2].valor, true),
      [`efic_var${s}`]: millones(pasos[3].valor, true),
      [`mo${s}`]: millones(pasos[4].valor, true),
      [`actividad${s}`]: millones(pasos[1].valor + pasos[2].valor, true),
      [`centros_bajo${s}`]: ENTERO.format(centros.filter((c) => c.desviacion < 0).length),
      [`centros_total${s}`]: ENTERO.format(centros.length),
      [`top10_pct${s}`]: pct(100 * suma(ordenados.slice(0, 10), "desviacion") / brecha),
      [`red_margen_p${s}`]: pct(100 * suma(red, "resultado_presupuesto") / suma(red, "ingresos_presupuesto")),
      [`red_margen_r${s}`]: pct(100 * suma(red, "resultado_real") / suma(red, "ingresos_real")),
      [`red_peso${s}`]: pct(100 * suma(red, "ingresos_real") / r.ingresos),
      [`red_centros${s}`]: ENTERO.format(red.length),
    });
  }
  const r25 = esc.R2025, r26 = esc.R2026;
  const periodos = datos.reconciliacion_periodo;
  Object.assign(cifras, {
    desv_ing_pct_signo25: pct(100 * (esc.R2025.ingresos / esc.P2025.ingresos - 1), true),
    periodos_cuadran: `${periodos.filter((f) => Math.abs(f.diferencia) <= f.tolerancia).length} de ${periodos.length}`,
    crec_ing26: pct(100 * (r26.ingresos / r25.ingresos - 1), true),
    var_cos26: pct(100 * (r26.costes / r25.costes - 1), true),
    sube_ing26: pct(Math.abs(100 * (r26.ingresos / r25.ingresos - 1))),
    baja_cos26: pct(Math.abs(100 * (r26.costes / r25.costes - 1))),
    multiplo26: `×${UNO.format(r26.resultado / r25.resultado)}`,
  });
  return cifras;
}

function rellenarTexto(datos) {
  const cifras = cifrasDelTexto(datos);
  for (const hueco of document.querySelectorAll("[data-cifra]")) {
    const valor = cifras[hueco.dataset.cifra];
    if (valor !== undefined) hueco.textContent = valor;
  }
}

/** Una tarjeta de cifra como en un reporte de gestión: el dato grande, la
 *  variación con su color y una barra de viñeta del real contra la referencia. */
function tarjeta({ etiqueta, valor, tono = "", delta, tonoDelta = tono, bala, pie }) {
  const div = crear("div", "kpi");
  div.appendChild(crear("p", "etiqueta", etiqueta));
  div.appendChild(crear("p", `valor ${tono}`.trim(), valor));
  if (delta) div.appendChild(crear("p", `delta ${tonoDelta}`.trim(), delta));
  if (bala) {
    const tope = Math.max(bala.real, bala.referencia ?? 0, bala.tope ?? 0) * 1.08;
    const barra = crear("div", "bala");
    barra.setAttribute("aria-hidden", "true");
    const relleno = crear("i", bala.tono ?? "");
    relleno.style.width = `${(100 * Math.max(0, bala.real)) / tope}%`;
    barra.appendChild(relleno);
    if (bala.referencia !== undefined) {
      const marca = crear("b");
      marca.style.left = `calc(${(100 * bala.referencia) / tope}% - 1px)`;
      barra.appendChild(marca);
    }
    div.appendChild(barra);
    const rotulos = crear("p", "bala-rotulos");
    rotulos.innerHTML = bala.rotulos.map((r) => `<span>${r}</span>`).join("");
    div.appendChild(rotulos);
  }
  if (pie) div.appendChild(crear("p", "pie", pie));
  return div;
}

const flecha = (v) => (v < 0 ? "▼" : "▲");
const pp = (v) => `${UNO.format(Math.abs(v))} pp`;

function pintarKpis(datos) {
  const esc = Object.fromEntries(datos.escenarios.map((e) => [e.escenario_clave, e]));
  const { R2025: r25, P2025: p25, R2026: r26, P2026: p26 } = esc;
  const centros25 = datos.desviacion_centros.filter((c) => c.ejercicio === 2025);
  const bajo = centros25.filter((c) => c.desviacion < 0).length;
  const brecha25 = r25.resultado - p25.resultado, brecha26 = r26.resultado - p26.resultado;

  const fila1 = document.getElementById("kpis-caso");
  fila1?.replaceChildren(
    tarjeta({
      etiqueta: "Margen neto 2025", valor: pct(r25.margen_pct), tono: "mal",
      delta: `${flecha(-1)} ${pp(r25.margen_pct - p25.margen_pct)} vs presupuesto`,
      bala: { real: r25.margen_pct, referencia: p25.margen_pct, tono: "mal",
              rotulos: [`Real <strong>${pct(r25.margen_pct)}</strong>`, `Presupuesto <strong>${pct(p25.margen_pct)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Resultado 2025", valor: `S/ ${millones(r25.resultado)}`, tono: "mal",
      delta: `${flecha(brecha25)} ${millones(Math.abs(brecha25))} · ${pct(100 * brecha25 / p25.resultado, true)} vs presupuesto`,
      bala: { real: r25.resultado, referencia: p25.resultado, tono: "mal",
              rotulos: [`Real <strong>${millones(r25.resultado)}</strong>`, `Presupuesto <strong>${millones(p25.resultado)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Ingresos 2025", valor: `S/ ${millones(r25.ingresos)}`,
      delta: `${flecha(-1)} ${pct(Math.abs(100 * (r25.ingresos / p25.ingresos - 1)))} vs presupuesto`, tonoDelta: "mal",
      bala: { real: r25.ingresos, referencia: p25.ingresos,
              rotulos: [`Real <strong>${millones(r25.ingresos)}</strong>`, `Presupuesto <strong>${millones(p25.ingresos)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Centros bajo presupuesto", valor: `${bajo} de ${centros25.length}`,
      delta: `${pct(100 * bajo / centros25.length)} de la red en 2025`, tonoDelta: "mal",
      bala: { real: bajo, tope: centros25.length / 1.08, tono: "mal",
              rotulos: ["Es la red, no un centro"] },
    }),
  );

  const fila2 = document.getElementById("kpis-2026");
  fila2?.replaceChildren(
    tarjeta({
      etiqueta: "Ingresos 2026", valor: `S/ ${millones(r26.ingresos)}`,
      delta: `▲ ${pct(100 * (r26.ingresos / r25.ingresos - 1))} vs 2025`, tonoDelta: "bien",
      bala: { real: r26.ingresos, referencia: r25.ingresos, tono: "bien",
              rotulos: [`2026 <strong>${millones(r26.ingresos)}</strong>`, `2025 <strong>${millones(r25.ingresos)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Costes 2026", valor: `S/ ${millones(r26.costes)}`,
      delta: `▼ ${pct(Math.abs(100 * (r26.costes / r25.costes - 1)))} vs 2025`, tonoDelta: "bien",
      bala: { real: r26.costes, referencia: r25.costes,
              rotulos: [`2026 <strong>${millones(r26.costes)}</strong>`, `2025 <strong>${millones(r25.costes)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Margen neto 2026", valor: pct(r26.margen_pct), tono: "bien",
      delta: `▲ ${pp(r26.margen_pct - r25.margen_pct)} vs 2025`,
      bala: { real: r26.margen_pct, referencia: r25.margen_pct, tono: "bien",
              rotulos: [`2026 <strong>${pct(r26.margen_pct)}</strong>`, `2025 <strong>${pct(r25.margen_pct)}</strong>`] },
    }),
    tarjeta({
      etiqueta: "Desviación vs presupuesto", valor: millones(brecha26, true), tono: "mal",
      delta: `▲ ${millones(Math.abs(brecha26 - brecha25))} mejor que 2025`, tonoDelta: "bien",
      bala: { real: Math.abs(brecha26), referencia: Math.abs(brecha25), tono: "mal",
              rotulos: [`2026 <strong>${millones(brecha26, true)}</strong>`, `2025 <strong>${millones(brecha25, true)}</strong>`] },
    }),
  );
}

async function arrancar() {
  const datos = await cargarDatos("cifras.json", null);
  if (!datos?.desviacion_grupos) return;
  rellenarTexto(datos);
  pintarKpis(datos);
  montarPuente(datos);
  montarTablas(datos);
}

arrancar();
