# Motor del tablero interactivo

Réplica en el navegador de un informe de Power BI. Lee dos JSON, calcula las medidas con
un motor de contexto de filtro pequeño (parecido a DAX) y las pinta con ECharts. No necesita
servidor ni compilación.

El formato de los dos JSON está en [CONTRATO.md](CONTRATO.md). Antes de publicar un caso,
corre el verificador:

```
node herramientas/verificar_tablero.js --slug <slug>
```

## Archivos

| Archivo | Qué hace |
|---|---|
| `modelo.js` | Núcleo sin DOM: valida los contratos, crea el modelo, evalúa medidas, formatea cifras y calcula los datos de cada visual. Funciona igual en el navegador (`window.Tablero.modelo`) y en Node (`require`). |
| `visuales.js` | Traduce los datos calculados a opciones de ECharts (líneas, barras, cascada, Pareto, funnel), lee la paleta desde CSS y arma las tablas «Ver datos». |
| `tablero.js` | Monta el tablero en la página: barra del informe, segmentadores, rejilla de visuales, pestañas de página, filtrado cruzado, anuncios para lectores de pantalla y línea de control. Pinta las tablas y el mapa de calor, que son HTML y no ECharts. |
| `../../css/tablero.css` | Estilos del tablero y paleta de datos (variables `--serie-*` y `--calor-*`). |
| `../../vendor/echarts-5.6.0.min.js` | ECharts 5.6.0 sin cambios (licencia Apache 2.0). Se carga solo cuando el tablero se acerca a la pantalla. |

Orden de carga (con `defer`, al final del `<head>`):

```html
<link rel="stylesheet" href="../../assets/css/tablero.css?v=2">
<script src="../../assets/js/tablero/modelo.js?v=2" defer></script>
<script src="../../assets/js/tablero/visuales.js?v=2" defer></script>
<script src="../../assets/js/tablero/tablero.js?v=2" defer></script>
```

Al cambiar uno de estos cuatro archivos, sube su `?v=` en todas las páginas de caso, en `_ejemplo`
y en `plantillas/caso/`: quien ya visitó la web vería el archivo viejo. `auditar.py` lo comprueba.
ECharts lleva la versión en el nombre, y los JSON se piden siempre revalidando la copia guardada.

## Uso en una página

```html
<div class="tablero" data-tablero="tablero.json" data-controles="#controles">
  <noscript>El tablero necesita JavaScript. Las capturas del informe están en la sección anterior.</noscript>
</div>
```

`tablero.js` monta solo cada `[data-tablero]` al cargar la página.

| Atributo | Para qué |
|---|---|
| `data-tablero` | Ruta a la vista (`tablero.json`), relativa a la página. La vista indica dónde está el modelo. |
| `data-controles` | Opcional. Ancla de la sección de controles; la línea «Las N cifras de control cuadran» enlaza ahí. |
| `data-echarts` | Opcional. Otra ruta a ECharts (por defecto, `assets/vendor/echarts-5.6.0.min.js`). |

### Montaje desde código

```js
const t = Tablero.montar(nodo, {
  vista: 'tablero.json',   // si no, data-tablero
  echarts: '…/echarts.min.js',
  controles: '#controles',
  inmediato: true,         // monta ya, sin esperar a que se vea
  animar: false            // sin animación de entrada
});
```

### Ciclo de carga

1. A 800 px de la pantalla descarga la vista, el modelo y ECharts (≈ 335 KB comprimido).
2. Con el modelo cargado recalcula el bloque `control` y emite `tablero:control`, aunque el
   tablero aún no se vea.
3. Cuando el 12 % del tablero está a la vista, lo pinta y lo anima una sola vez.

Si algo falla, el tablero muestra en su lugar un aviso que dice qué pasó (archivo que no
carga, contrato con N problemas, página abierta como `file://`) y el detalle va a la consola.

## Métodos de la instancia

`nodo._tablero` guarda la instancia.

| Método | Qué hace |
|---|---|
| `irAPagina(i)` | Cambia a la página `i` (0, 1…). |
| `fijarSegmentador(dimension, ids)` | Fija un segmentador de la página actual; `null` o `[]` lo deja en «todos». |
| `seleccionar(visualId, ids)` | Selección cruzada desde un visual, como un clic. `null` la quita. |
| `quitarFiltros()` | Vuelve la página a su estado inicial (botón «Restablecer filtros»). |
| `quitarSegmentador(dimension)` | Vuelve un segmentador a su valor inicial. |
| `estadoPublico()` | `{ pagina, segmentadores, seleccion }`. Si se eligió una celda del mapa de calor, `seleccion.cruce` trae la segunda dimensión: `{ dimension, valores }`. |
| `destruir()` | Libera los gráficos y vacía el nodo. |
| `modelo` | El modelo: `modelo.evaluar('venta_real', { unidad: ['SUR'] })`, `modelo.controlar()`. |

## Eventos

Se emiten en el nodo y suben por el DOM.

| Evento | `detail` |
|---|---|
| `tablero:control` | `{ resultados: [{ id, etiqueta, fuente, esperado, obtenido, diferencia, tolerancia, ok, esperadoTexto, obtenidoTexto }], modelo }` |
| `tablero:listo` | `{ instancia }` |
| `tablero:pagina` | `{ pagina }` |
| `tablero:filtro` | `estadoPublico()` tras cada cambio de filtro |

`assets/js/caso.js` escucha `tablero:control` para llenar la tabla de la sección
«Controles» (`[data-controles-tabla]` y `[data-controles-resumen]`).

## Comportamiento, como en Power BI

- **Segmentadores** por página: botones (uno o más) o desplegable. El modo `hasta`
  convierte un mes en «acumulado a ese mes».
- **Interacciones por visual**: `"ignora": ["mes"]` hace que ese visual no responda a los
  filtros de esa dimensión (como «Ninguno» en «Editar interacciones»).
- **Combinado**: en `barras`, una serie con `"tipo": "linea"` se dibuja como línea, y con
  `"eje": "secundario"` usa un eje a la derecha.
- **Filtrado cruzado**: un clic en una barra, un mes o una fila filtra el resto de la página.
  El visual de origen no se filtra: atenúa lo no elegido. Ctrl o Mayús suman elementos; un
  clic fuera del área de datos o la tecla Esc quitan la selección. Los visuales con
  `"filtra": false` no filtran a los demás, pero sí se filtran.
- **Funnel**: elegir una etapa filtra por ella. El detalle dice cuánto llegó, qué parte es de la
  primera etapa y cuánto pasa a la siguiente. Si los importes no caben (móvil), se abrevian: «S/ 6,9 M».
- **Mapa de calor**: se puede elegir una fila, una columna o una celda; la celda filtra por las dos
  dimensiones a la vez. Cabecera, nombres y totales quedan fijos al deslizar, y las cabeceras se
  ponen en vertical si no caben. Las cifras van en una sola unidad, que dice la leyenda («en miles
  de S/»); el valor completo está en el detalle y en «Ver datos».
- Un filtro sobre una dimensión que una tabla no tiene no la afecta (igual que una
  relación inexistente en el modelo).
- **Filtros aplicados**: cada segmentador distinto de su valor inicial y la selección cruzada
  salen como etiquetas debajo de los segmentadores; se quitan una por una o todas con
  «Restablecer filtros».
- **Sin datos**: si una combinación de filtros no deja filas, el visual lo dice y ofrece
  restablecer; las tarjetas KPI muestran «—» y «Sin datos con estos filtros».
- **Ayuda**: con el campo `ayuda`, el título lleva un «?» que explica cómo se calcula. Se abre
  con el cursor, clic o teclado; Esc la cierra.
- **Tooltips**: valor primero y en negrita; en líneas, la cruz recorre el mes completo.
- **«Ver datos»** en cada gráfico muestra la tabla con las mismas cifras; sus filas tienen
  botones para filtrar, de modo que todo se puede hacer con teclado. Al filtrar u ordenar, el foco
  se queda en el mismo botón y la tabla no pierde lo desplazado.
- Las tablas ordenan al pulsar la cabecera y fijan su primera columna; si no caben, lo indican con
  una sombra y «Desliza la tabla para ver más columnas».

## Accesibilidad

- Pestañas con `role="tablist"` (flechas, Inicio y Fin); segmentadores con `aria-pressed`.
- Cada cambio de filtro se anuncia por una región `aria-live` («Filtrado por Sur»).
- Cada gráfico lleva un resumen en texto y su tabla «Ver datos».
- El mapa de calor es una tabla (`role="grid"`) con una sola parada de tabulador. Flechas para
  moverse, Inicio y Fin para ir al borde de la fila, Ctrl + Inicio y Ctrl + Fin a las esquinas,
  RePág y AvPág de diez en diez filas, Intro o Espacio para filtrar y Esc para quitar el filtro.
  Cada celda lee su estado completo: cifra y nivel, «No aplica» o «Sin dato».
- La identidad de las series nunca depende solo del color: leyenda, estilo de línea y
  etiquetas directas. El semáforo usa icono, color y texto. En el mapa de calor, cada celda escribe
  su cifra, «n/a» sobre trama o «s/d».
- **Movimiento reducido**: con `prefers-reduced-motion: reduce` no hay animación de entrada
  ni transiciones; los gráficos aparecen ya dibujados.
- En modo de alto contraste (`forced-colors`) los marcos y estados usan colores del sistema. Las celdas del mapa de calor conservan su tono, porque es el dato.

## Paleta de datos

Definida en `tablero.css` y validada para daltonismo sobre blanco (todas las pruebas pasan):

| Variable | Color | Uso |
|---|---|---|
| `--serie-1` | `#00836E` | Serie principal (real) |
| `--serie-2` | `#C27B32` | Segunda serie (presupuesto, plan) |
| `--serie-3` | `#5A78C8` | Tercera serie |
| `--serie-4` | `#8E3F6E` | Cuarta serie |
| `--serie-contexto` | `#A9AFA9` | Contexto (año anterior, «Resto») |
| `--viz-total` | `#46524D` | Totales de la cascada |
| `--color-positivo` / `--color-negativo` | tokens del sitio | Cascada: suma / resta al resultado |
| `--color-alerta` | `#915A10` | Semáforo «en riesgo» (siempre con icono y texto) |
| `--viz-rejilla` / `--viz-eje` | `#ECE8E0` / `#B5BAB3` | Rejilla y ejes, recesivos |
| `--calor-1` … `--calor-5` | `#E4EFEB` `#86C1B3` `#4A9F8E` `#157A68` `#0B4A40` | Mapa de calor: un solo tono, de poco a mucho. El 1 es casi blanco y se apoya en su cifra; del 2 al 5 pasan la prueba de escala ordenada |
| `--calor-trama` | trama diagonal | Mapa de calor: «No aplica» |

En la vista, cada serie elige `color`: `serie-1` … `serie-4` o `contexto`. Máximo 4 series
por visual; un quinto concepto va a otra página o se agrupa en «Otros».

## Presupuesto de peso

| Recurso | Límite |
|---|---|
| `modelo.json` | ≤ 800 KB recomendado; 1,5 MB máximo (el verificador falla por encima) |
| `tablero.json` | ≤ 30 KB |
| Motor (`modelo.js` + `visuales.js` + `tablero.js`) | ≈ 150 KB sin comprimir |
| ECharts | 1 MB sin comprimir, ≈ 335 KB con gzip; se carga diferido |

La carga inicial de la página (sin tablero ni vídeo) queda muy por debajo de 3 MB.

## Qué no hace (todavía)

- Medidas con lógica de tiempo distinta de `acumulado` y `semiaditiva` (p. ej. mismo
  periodo del año anterior): se precalculan en el script como columnas o medidas aparte.
- Jerarquías con drill-down, mapas y matrices con subtotales anidados (sí hay matriz simple de
  dos ejes: `tabla` con `pivote`).
- Gantt, proyecciones de cierre (ritmo × días que faltan) ni cascada precio-volumen-mix: se
  precalculan en el exportador o quedan en las capturas.
- Más de una selección cruzada simultánea en visuales distintos (Power BI tampoco lo hace
  por defecto).

Las peticiones de funciones nuevas van en la sección «Solicitudes al motor» del informe de
cada prompt; el motor solo se cambia en una sesión de Claude.
