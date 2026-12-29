# Contrato de datos del tablero

Cada caso publica dos JSON:

| Archivo | Contrato | Quién lo escribe |
|---|---|---|
| `docs/datos/<slug>/modelo.json` | `tablero-modelo/1` | **Un script** del proyecto, a partir de las vistas `rpt.*` o equivalentes. Nunca a mano. |
| `docs/proyectos/<slug>/tablero.json` | `tablero-vista/1` | A mano: páginas, segmentadores y visuales, como el diseño del informe. |

El ejemplo completo está en `docs/datos/_ejemplo/modelo.json` (lo genera
`herramientas/datos_ejemplo.py`) y `docs/proyectos/_ejemplo/tablero.json`.

Comprobación obligatoria antes de publicar:

```
node herramientas/verificar_tablero.js --slug <slug>
```

Valida los dos contratos, el peso, las cifras de control y calcula cada visual con cada
valor de cada segmentador y cada selección cruzada (en un mapa de calor, también cada celda).

---

## 1. Modelo (`tablero-modelo/1`)

Es un modelo en estrella **aplanado**: cada tabla de hechos lleva, como columnas, los ids
de las dimensiones por las que se puede filtrar.

```json
{
  "contrato": "tablero-modelo/1",
  "meta": {
    "slug": "pl-centros-de-coste",
    "titulo": "P&L por centro de coste",
    "empresa_ficticia": "Nombre ficticio S.A.C.",
    "sector": "Distribución",
    "corte": "2026-11-30",
    "moneda": { "codigo": "PEN", "simbolo": "S/" },
    "origen": { "script": "scripts/exportar_web.py", "fuente": "Vistas rpt.* de SQL Server", "fecha": "2026-12-20T10:15:00" }
  },
  "dimensiones": {
    "mes":    { "etiqueta": "Mes", "tipo": "tiempo",
                "valores": [ { "id": "2026-01", "nombre": "enero 2026", "corto": "ene" } ] },
    "unidad": { "etiqueta": "Unidad de negocio",
                "valores": [ { "id": "NOR", "nombre": "Norte" } ] }
  },
  "tablas": {
    "pl": {
      "columnas": ["mes", "unidad", "linea", "real", "ppto"],
      "filas": [ ["2026-01", "NOR", "ING", 1850000.0, 1900000.0] ]
    }
  },
  "medidas": {
    "venta_real": { "etiqueta": "Venta real", "tipo": "suma", "tabla": "pl", "columna": "real",
                    "filtro": { "linea": ["ING"] },
                    "formato": { "tipo": "moneda", "escala": "M", "decimales": 1 } }
  },
  "control": {
    "tolerancia": 0.0005,
    "cifras": [
      { "id": "venta-real", "etiqueta": "Venta real ene–nov 2026", "medida": "venta_real",
        "esperado": 77812345.67, "fuente": "SELECT SUM(real) FROM rpt.PL WHERE linea='ING'" }
    ]
  }
}
```

### `meta`

| Campo | Regla |
|---|---|
| `slug` | Igual al nombre de la carpeta. Minúsculas y guiones. |
| `titulo`, `empresa_ficticia` | Obligatorios. Solo nombres ficticios; el sector (`sector`) es opcional. |
| `corte` | `AAAA-MM-DD`. El tablero muestra «Datos al 30 nov 2026». |
| `moneda` | `codigo` ISO y `simbolo` («S/»). |
| `origen` | `script` que lo generó, `fuente` (vistas o archivos) y `fecha` de generación. |

### `dimensiones`

- El id de la dimensión va en minúsculas, sin tildes (`centro_coste`).
- `tipo`: `tiempo` (meses, semanas; en orden cronológico) o `categoria` (por defecto).
- `valores`: lista ordenada, como se verá en ejes y segmentadores. `id` es texto estable
  (`2026-01`, `NOR`); `nombre` es lo que se lee; `corto` es opcional para ejes angostos.
- El orden de `valores` es el orden del eje y del modo «hasta».

### `tablas`

- `columnas`: las que son ids de dimensión llevan texto o `null`; las demás, números o `null`.
- Una tabla debe tener al menos una columna de dimensión.
- **Grano**: el más grueso que responda las preguntas del informe. Si una tabla pasa de
  unas 20 000 filas, agrega (por mes en vez de día, por grupo de cuentas en vez de cuenta).
- **Signo del P&L**: ingresos positivos y costos negativos, para que el resultado sea la
  suma simple y la cascada cuadre sin reglas especiales.
- Montos en la unidad de la moneda (soles), sin escalar: la escala la pone el formato.

### `medidas`

| `tipo` | Campos | Como en DAX |
|---|---|---|
| `suma`, `promedio`, `minimo`, `maximo` | `tabla`, `columna` | `SUM`, `AVERAGE`, `MIN`, `MAX` |
| `conteo` | `tabla` | `COUNTROWS` |
| `conteo_distinto` | `tabla`, `columna` (una dimensión) | `DISTINCTCOUNT` |
| `cociente` | `numerador`, `denominador` (ids de medidas) | `DIVIDE(a, b)`; vacío si b = 0 |
| `diferencia` | `a`, `b` | `a - b` |
| `variacion` | `a`, `b` | `DIVIDE(a - b, ABS(b))` |
| `negativo` | `a` | `-a` (p. ej. un egreso guardado en positivo; evita partir líneas en el exportador) |

Modificadores:

- `filtro: { dimension: [ids] }` reemplaza el contexto en esa dimensión, como
  `CALCULATE(…, linea = "ING")`. En las medidas compuestas se aplica a las dos partes.
- `semiaditiva: "<dimension de tiempo>"` toma solo el último valor de esa dimensión dentro
  del contexto, como `LASTNONBLANK`: para saldos, avances y porcentajes acumulados.
- El acumulado en el tiempo no es una medida: lo pide el visual (`"acumulado": true`).

`formato`:

| Campo | Valores |
|---|---|
| `tipo` | `numero`, `moneda`, `porcentaje` (valor en fracción: 0,538 → 53,8 %), `puntos` (fracción → pp), `indice` (SPI 0,84) |
| `decimales` | 0 a 4 |
| `escala` | `M` (millones), `mil` (miles) o `auto` |
| `prefijo`, `sufijo` | texto opcional (p. ej. `" d"` con espacio duro) |

Cifras con coma decimal, espacio fino como separador de miles, signo menos tipográfico
(«−S/ 1,2 M») y espacio duro antes de %, pp, M y mil.

### `control` (las cifras para conciliar)

Cada cifra se calcula **por separado** en el script exportador (con SQL o pandas sobre la
fuente, no con el JSON ya armado) y se guarda como `esperado`. El navegador y el verificador
la recalculan con el modelo publicado; si no cuadra, el tablero lo dice y el verificador falla.

| Campo | Regla |
|---|---|
| `id`, `etiqueta` | La etiqueta se lee en la tabla «Controles» de la página. |
| `medida` | Id de una medida. |
| `filtros` | Opcional, `{ dimension: [ids] }`. |
| `esperado` | Número sin redondear. |
| `fuente` | De dónde sale: vista y consulta, prueba SQL, página del informe o README. |
| `tolerancia` | Opcional; por defecto `control.tolerancia` o 0,0005 (relativa). |

Debe haber al menos una cifra y conviene cubrir: el total principal de cada tabla, el
resultado o indicador del titular, una cifra por dimensión clave y las cifras que el README
del proyecto declara.

---

## 2. Vista (`tablero-vista/1`)

```json
{
  "contrato": "tablero-vista/1",
  "modelo": "../../datos/<slug>/modelo.json",
  "titulo": "Nombre del informe, como en Power BI",
  "aviso_datos": "Empresa ficticia, datos simulados",
  "paginas": [
    {
      "id": "resultados",
      "titulo": "Resultados",
      "pregunta": "¿Qué línea explica la diferencia con el presupuesto?",
      "segmentadores": [
        { "dimension": "mes", "tipo": "desplegable", "modo": "hasta", "inicial": "ultimo", "etiqueta": "Acumulado a" },
        { "dimension": "unidad", "tipo": "botones", "multiple": true, "todos_texto": "Todas" }
      ],
      "visuales": [ { "id": "kpi-venta", "tipo": "kpi", "medida": "venta_real", "ancho": 3 } ]
    }
  ]
}
```

### Página

`id` (minúsculas y guiones), `titulo` (la pestaña), `pregunta` opcional (la pregunta de
negocio que responde la página), `segmentadores` y `visuales`.

### Segmentadores

| Campo | Valores |
|---|---|
| `dimension` | Id de una dimensión |
| `tipo` | `botones` o `desplegable` |
| `modo` | `igual` (por defecto) o `hasta` (solo desplegable: acumula desde el primer valor) |
| `inicial` | Un id, una lista de ids o `"ultimo"` |
| `multiple` | `true` para poder marcar más de un botón |
| `etiqueta`, `todos_texto` | Textos; por defecto la etiqueta de la dimensión y «Todos» |
| `obligatorio` | `true` para que no se pueda dejar en «todos» |

### Visuales: campos comunes

| Campo | Regla |
|---|---|
| `id` | Único en la página |
| `tipo` | `kpi`, `lineas`, `barras`, `cascada`, `pareto`, `funnel`, `tabla`, `calor` |
| `titulo`, `subtitulo` | `titulo` obligatorio salvo en `kpi`. Que el título diga la conclusión o la pregunta. |
| `ancho` | 2 a 12 columnas en escritorio (por defecto 6). En móvil todo ocupa el ancho, salvo las tarjetas KPI, de dos en dos. |
| `alto` | `s`, `m` o `l` (220, 300 o 380 px). Un `funnel` crece si no llega a 46 px por etapa; en `calor` es un tope (320, 440 o 600 px, y nunca más del 70 % de la ventana): con más filas, se desliza por dentro. |
| `ayuda` | Opcional, texto de una o dos frases: qué mide y cómo se calcula. Pone un «?» junto al título. Recomendado en todos los `kpi`. |
| `filtra` | `false` para que no filtre a los demás |
| `ignora` | Opcional, lista de dimensiones cuyos segmentadores y selecciones **no** filtran este visual (como «Editar interacciones → Ninguno» en Power BI; p. ej. `["mes"]` para que una curva S muestre siempre el año) |

### `kpi`

`medida`, `etiqueta` (opcional), `comparar` (otra medida), `delta` (`absoluto`, `porcentaje`
o `puntos`), `sentido` (`mayor_mejor` o `menor_mejor`, colorea la flecha), `comparar_texto`
(«frente al presupuesto»), `comparar_nombre` («Presupuesto», muestra su valor) y `tendencia`
(dimensión de tiempo para la línea de fondo).

### `lineas`

`eje` (dimensión, normalmente de tiempo), `series` (hasta 4: `{ medida, nombre, color, estilo }`,
`color` = `serie-1`…`serie-4` o `contexto`, `estilo` = `continua` o `discontinua`),
`acumulado` (curva S), `area`, `referencia` (`{ valor, etiqueta }`), `etiqueta_final`
(rotula el último punto; `false` para quitarlo) y `desde_cero` (por defecto el eje se ajusta a los datos).

### `barras`

`eje`, `series` (como en líneas, y además `tipo` = `barra` o `linea` y `eje` = `principal` o
`secundario` para un gráfico combinado: columnas con una línea, el eje secundario a la derecha;
solo en vertical y con al menos una serie de barras), `orientacion` (`vertical` u `horizontal`; horizontal para
nombres largos), `orden` (`dimension`, `desc` o `asc` por la primera serie), `top` y `otros`
(agrupa el resto en «Otros»), `referencia` y `etiquetas`. Las barras siempre parten de cero.

### `cascada` (puente del P&L)

```json
{ "inicio": { "medida": "resultado_ppto", "etiqueta": "Resultado presupuestado", "corto": "Ppto." },
  "pasos":  { "dimension": "linea", "medida": "impacto", "orden": "impacto", "maximo": 8 },
  "fin":    { "medida": "resultado_real", "etiqueta": "Resultado real", "corto": "Real" } }
```

`pasos.orden` = `impacto` ordena por tamaño; si no, sigue el orden de la dimensión. Con más
pasos que `maximo` el resto se agrupa en «Otros». **Inicio + pasos debe dar fin**: el
verificador falla si la cascada no cuadra (revisa el signo del P&L).

### `pareto`

`eje`, `medida`, `top` (15 por defecto; el resto va a «Resto»), `umbral` (0,8) y
`unidad_plural` («clientes»). Dibuja la participación en barras y el acumulado en línea, en
un solo eje de 0 a 100 %, y escribe «12 de 24 clientes concentran el 80 % del total».

### `funnel`

```json
{ "tipo": "funnel", "eje": "etapa", "medida": "ventas_etapa" }
```

| Campo | Regla |
|---|---|
| `eje` | Dimensión con las etapas **en orden** (al menos dos). |
| `medida` | Lo que **llegó** a cada etapa, en cantidad o en valor. |
| `nombre`, `formato` | Opcionales; por defecto, los de la medida. |
| `conversion` | `false` quita el porcentaje entre etapas. |

Entre dos etapas escribe qué parte pasa a la siguiente, resalta el paso donde más se pierde y lo
dice debajo («Donde más se pierde: de Propuesta a Revisión pasa el 48,2 %»). La conversión compara
siempre etapas vecinas de la dimensión.

**La medida cuenta lo que llegó, no lo que está ahora en la etapa.** El hecho lleva una fila por
venta y etapa alcanzada: una venta que llegó a la tercera etapa tiene tres filas. Con la etapa
actual de cada venta, los porcentajes no son conversiones; en ese caso, `"conversion": false`.
Una etapa sin filas vale 0. El verificador falla si una etapa es negativa y avisa si una supera a
la anterior.

### `tabla`

`filas` (dimensión), `columnas` (`{ medida, titulo, formato }`), `semaforo`
(`{ medida, umbrales: [bajo, alto], sentido, titulo, etiquetas: { bueno, alerta, malo } }`),
`orden` (`{ medida, sentido: "asc" | "desc" }`), `total` y `total_etiqueta`.

**Matriz de dos ejes** (`pivote`): en lugar de `columnas`, `"pivote": { "dimension": "mes",
"medida": "desvio", "formato": {…}, "total": true, "total_titulo": "Año" }`. Las filas son
`filas`, las columnas son los valores de `pivote.dimension` (respetando sus filtros) y, si
`total` no es `false`, una última columna con el total de la fila. `total` del visual agrega
la fila de totales. No admite `semaforo` ni `orden`; sin subtotales anidados.

### `calor` (mapa de calor)

```json
{ "tipo": "calor", "filas": "cuenta", "columnas": "servicio", "medida": "activos",
  "aplica": "aplicables", "umbrales": [1], "etiquetas": ["Por ofrecer", "Contratado"],
  "orden": "desc", "total": true, "ancho": 12, "alto": "l" }
```

| Campo | Regla |
|---|---|
| `filas`, `columnas` | Ids de dos dimensiones distintas. La más larga va en `filas`; hasta unas 12 columnas. |
| `medida` | La cifra de la celda y su color. |
| `nombre`, `formato` | Opcionales; por defecto, los de la medida. |
| `aplica` | Opcional, otra medida: donde vale 0 o no hay filas, la celda es «No aplica». |
| `umbrales` | Opcional, de 1 a 4 cortes en orden creciente. Cada nivel incluye su corte inferior: con `[1]`, «menos de 1» y «1 o más». |
| `etiquetas` | Opcional, el nombre de cada nivel: un texto más que `umbrales`. |
| `orden` | `dimension` (por defecto), `desc` o `asc` por el total de la fila. |
| `total` | `true` agrega la columna y la fila de totales, calculadas con la medida (no se suman las celdas). |

**Tres estados que no se confunden**, y ninguno depende solo del color:

| Celda | Se ve | Cuándo |
|---|---|---|
| Con cifra | Un tono, de claro a oscuro, y la cifra; el 0 también es una cifra | La medida tiene valor |
| No aplica | Trama diagonal y «n/a» | `aplica` vale 0 o no tiene filas |
| Sin dato | Blanco y «s/d» | La medida no tiene valor en ese cruce |

Para que «se puede ofrecer y no lo tiene» salga como 0 y no como «s/d», el hecho lleva una fila con
0 por cada cruce que aplica. Las filas sin ninguna cifra no se muestran.

Sin `umbrales`, la escala son tramos iguales y redondos, de hasta cinco niveles; el 0 tiene nivel
propio si no hay negativos, y los conteos de hasta cinco enteros seguidos llevan un nivel por
número. Se recalcula al filtrar: si los colores deben significar siempre lo mismo, fija
`umbrales`. También con negativos: la escala va de claro a oscuro, no de rojo a verde.

El verificador falla si una celda «No aplica» esconde una cifra, y avisa si todas las celdas caen
en un solo color o si hay negativos sin `umbrales`.

---

## 3. Dónde va cada cosa de un caso

| Qué | Dónde |
|---|---|
| Página | `docs/proyectos/<slug>/index.html` (desde `plantillas/caso/`) |
| Vista | `docs/proyectos/<slug>/tablero.json` |
| Modelo | `docs/datos/<slug>/modelo.json` |
| Animación y póster | `docs/media/<slug>/animacion-ligera.mp4` y `poster.webp` (`herramientas/animar.py` + paso ligero de DISENO.md) |
| Capturas | `docs/media/<slug>/capturas/*.webp` |
| Guion de la animación | `proyectos/<slug>/animacion/guion.json` (no se publica) |
| Descargas grandes | GitHub Releases, etiqueta `<slug>-v1`: `<Slug>_Plantilla.pbit`, `<Slug>_Demo.pbix` (solo datos anonimizados), `<slug>-datos.zip`. Mientras tanto, en `_releases/` (ignorado por git). |
| Código | `https://github.com/MoisesRE/control-gestion-sap-powerbi/tree/main/proyectos/<slug>` |

## 4. Reglas que no se negocian

- El modelo lo genera un script que se puede volver a correr; `meta.origen` dice cuál.
- Solo nombres ficticios de empresa, personas y clientes. Nada de `privado/`, `.env`, `.pbix`
  originales ni identificadores reales.
- Antes de publicar: `python herramientas/revisar_terminos.py docs/datos/<slug> docs/proyectos/<slug>`.
