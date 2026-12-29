# Sistema de diseño del portafolio

Informe ejecutivo en verde petróleo sobre blanco cálido, con cobre en detalles puntuales y una sola familia tipográfica. Casi todo es claro: la portada y el cierre de cada página llevan una escena del universo en petróleo muy oscuro y cobre, y el petróleo pleno queda para la consulta SQL. Las capturas de Power BI conservan sus colores. Sustituye al estilo marino y turquesa (2026-12-28, a pedido del usuario) y este, al marino y latón con serif de la primera versión (D7).

## Archivos

| Archivo | Qué tiene | Quién lo usa |
|---|---|---|
| `docs/assets/css/tokens.css` | `@font-face` y variables: color, escala tipográfica, espacio, radios, movimiento | todas las páginas |
| `docs/assets/css/componentes.css` | base, cabecera con desplegable, subnavegación, migas, volver arriba, botones, chips, sección con título al margen, cifras, pasos, línea de tiempo, grupos, pie | todas las páginas |
| `docs/assets/css/hub.css` | portada, franja de indicadores, búsqueda y tarjetas de proyectos, plegables, habilidades y formación, contacto; en el hub `--ancho-max` sube a 88rem | solo `index.html` |
| `docs/assets/css/escena.css`, `docs/assets/js/escena.js` | animación «Datos, Modelo, Análisis, Decisión» de la portada (HTML, CSS y SVG, sin librerías) | solo `index.html` |
| `docs/assets/css/cascada.css`, `docs/assets/js/cascada.js` | cascada «Resultado 2025: del presupuesto al real», SVG dibujado desde su tabla «Ver datos»; horizontal en < 480 px | solo el caso P&L |
| `docs/assets/js/sitio.js` | menú móvil, desplegable «Proyectos» (clic, flechas, Inicio, Fin, Escape, clic fuera), sección activa en la navegación, volver arriba, abrir el plegable al que apunta un enlace (`#metodo`, `#portafolio`) | todas las páginas |
| `docs/assets/js/hub.js` | detalle del CV junto a su enlace (`cv.json`), cadena del método, búsqueda y filtro de tarjetas, vídeo de la tarjeta al pasar el cursor | solo `index.html` |
| `docs/assets/proyectos.json` | registro único de proyectos: orden, títulos, categoría, etiquetas, problema y hallazgo de la tarjeta, palabras de búsqueda, medios y recursos | `generar_bloques.py` |
| `docs/assets/fonts/` | Archivo (wght + wdth), subconjunto latino, OFL en `licencias/` | `tokens.css` |
| `docs/assets/css/tablero.css` | tablero interactivo: barra del informe, segmentadores, rejilla de 12 columnas, KPI, tablas «Ver datos», semáforo, mapa de calor, pestañas; **paleta de datos** (`--serie-1…4`, `--serie-contexto`, `--viz-total`, `--color-alerta`, y `--calor-1…5` para el mapa de calor, validadas para daltonismo) | páginas de caso |
| `docs/assets/css/caso.css` | cabecera del caso, resumen e indicadores, lectura del controller, recomendaciones, recursos y capturas, anexo técnico, proyecto anterior y siguiente | páginas de caso |
| `docs/assets/js/caso.js` | vídeo en bucle (pausa fuera de pantalla; botón con movimiento reducido) y tabla de controles (`tablero:control`) | páginas de caso |
| `docs/assets/js/tablero/` | motor del tablero (`modelo.js`, `visuales.js`, `tablero.js`); API en `LEEME.md`, formato de datos en `CONTRATO.md` | páginas de caso |
| `docs/assets/vendor/echarts-5.6.0.min.js` | ECharts sin cambios (Apache 2.0), carga diferida | `tablero.js` |

Una página de caso carga `tokens.css` + `componentes.css` + `tablero.css` + `caso.css`, con rutas relativas (`../../assets/...`). Se crea desde `plantillas/caso/` (ejemplo funcionando: `docs/proyectos/_ejemplo/`).

## Bloques compartidos

El menú, las tarjetas, las migas, la subnavegación, las descargas, «anterior y siguiente», el contacto y el pie se escriben una vez y van como HTML estático en cada página (funcionan sin JavaScript y los leen los buscadores). Están entre `<!-- bloque:nombre -->` y `<!-- /bloque:nombre -->` y **no se editan a mano**:

```
python herramientas/generar_bloques.py              # reescribe los bloques de todas las páginas
python herramientas/generar_bloques.py --comprobar  # falla si alguno quedó viejo (también lo revisa auditar.py)
```

Para cambiar una tarjeta, un recurso o el orden, se edita `docs/assets/proyectos.json` y se corre el script.

## Página principal

Portada (`#inicio`) → indicadores (`#indicadores`) → proyectos (`#proyectos`) → experiencia (`#trayectoria`) → habilidades (`#habilidades`) → contacto (`#contacto`). «Qué trae cada caso y de dónde salen los datos» (`#portafolio`) y «Método de trabajo y controles» (`#metodo`) son plegables dentro de Proyectos; sus enlaces los abren.

- **Titular de la portada** (`.titular__linea`). Tres especialidades, una por línea y solo texto: sin guiones, puntos ni otros separadores (decidido por el usuario el 2026-12-29). El título de la pestaña y el de compartir van en una sola frase.
- **Animación de la portada.** 12 s por vuelta (3,2 + 2,6 + 3,2 + 3,0), dos vueltas y se detiene en «Decisión». Cada paso es un botón que lleva a su escena y pausa. Se detiene fuera de pantalla; con movimiento reducido o sin JavaScript queda quieto el tablero de «Análisis». Todas sus cifras salen de `docs/datos/pl-centros-de-coste/modelo.json` (datos simulados, y así lo dice el pie): si cambia el modelo, se revisan.
- **Universo** (`.universo`; elegido por el usuario el 2026-12-28 en lugar de la trama de circuitos). En la portada, el amanecer de un planeta detrás de la tarjeta, con estrellas, un planeta pequeño junto al nombre, una luna y una roca. Al final de cada página (`.con-atardecer`, en `componentes.css`), el mismo planeta al ponerse el sol: espejo de la portada, con nubes y ciudades, sin aurora (la quitó el usuario); en los proyectos es más baja (`caso.css`) y no se mueve. En el cierre de todas las páginas (inicio y proyectos), desde 64rem, el planeta grande y el sol quedan quietos (pedido del usuario): el sol es el de la imagen, sin nada encima, y solo tiemblan unos rayos tenues (`.universo__alba`, dos capas desiguales), flotan el planeta pequeño y la roca, pasan dos estrellas fugaces cada 11 y 16 s, y titilan las estrellas, que no pasan por detrás de los textos porque sobre una letra parecen tildes. Se mueve solo con la sección a la vista (`data-cielo` en `sitio.js`) y con un botón de pausa en la esquina (`.pausa-cielo`). Los estilos están una sola vez, en `componentes.css`; `caso.css` solo cambia las medidas (`--escena`, `--suelo`, `--franja`, `--fugaz-y`, `--fugaz-1`, `--fugaz-2`), y el HTML de los proyectos lo escribe `generar_bloques.py`. `--sol-x` corre la imagen para que el sol se vea en todos los anchos. Las imágenes (`docs/assets/img/universo/`) son propias y salen de `python herramientas/escena_universo.py`; se puede pedir una sola pieza, por ejemplo `atardecer`. En la portada todo se coloca desde el centro de la página; en el atardecer, desde el borde inferior: `--suelo` es el alto libre bajo los textos, y `--escena` y `--cielo`, el ancho y el alto de la imagen. El cielo de la portada titila, los astros flotan y pasan dos estrellas fugaces por vuelta (`.universo__fugaz`); se mueve solo desde 64rem y mientras corre la tarjeta («Pausar» detiene las dos cosas); con movimiento reducido, en móvil o al imprimir no hay movimiento. Si cambia un texto o un margen, se revisa el contraste de 320 a 2560 px: los más exigentes son la entrada de los proyectos en escritorio y la fila «Ubicación» en móvil.
- **Indicadores.** Cada cifra lleva debajo su sector y sus años, porque vienen de empleos distintos. No se junta ninguna con otra ni se nombra al empleador fuera de Experiencia.
- **Tarjetas.** Nombre, sector, problema, un hallazgo con cifra, herramientas y «Explorar proyecto». Problema y hallazgo salen de `proyectos.json`; el hallazgo tiene que estar en el caso.

## Orden de una página de caso

Cabecera → **Resumen** (`#resumen`: contexto, problema, objetivo e indicadores principales) → **Tablero interactivo** (`#tablero`) → **Lectura del controller** (`#hallazgos`: hallazgo principal, desviación relevante, riesgo para el negocio) → **Recomendaciones** (`#recomendaciones`) → **Archivos descargables** (`#descargas`) → **Cómo está hecho** (`#como-esta-hecho`, anexo técnico con `#controles`) → proyecto anterior y siguiente → contacto. Los `id` son públicos: no se cambian.

En la lectura, «Resultado observado» (borde continuo) sale del modelo e «Interpretación» (borde discontinuo) es criterio propio. Lo que se propone hacer va aparte, en Recomendaciones.

## Color

| Token | Valor | Uso |
|---|---|---|
| `--color-papel` | `#F7F5F0` | fondo de página, blanco cálido |
| `--color-hoja` / `--color-banda` | `#FFFFFF` | tarjetas y controles / secciones alternas |
| `--color-petroleo` | `#164E45` | titulares, cifras, botón principal (8,7:1 sobre papel) |
| `--color-petroleo-oscuro` | `#0F3A33` | consulta SQL y texto sobre cobre |
| `--color-noche`, `--color-noche-clara` | `#031216`, `#07262B` | cielo de la portada, cierre de cada página y pie |
| `--color-sobre-noche`, `--color-sobre-noche-suave` | `#FBF6EC`, `#DCE5DF` | titulares y textos sobre el cielo |
| `--color-petroleo-suave` | `#E6ECE7` | estados: cursor encima, elegido, hallazgo principal |
| `--color-linea` / `--color-linea-fuerte` | `#E3DFD6` / `#A9BDB0` | filetes / salvia: bordes con intención y bloque de la foto |
| `--color-borde-control` | `#7F8A83` | campos y filtros (3,3:1) |
| `--color-grafito` / `--color-tinta` | `#4A5450` / `#252B29` | texto corrido (7,2:1) / máximo énfasis |
| `--color-acento` | `#B77946` | cobre para trazos, marcas e iconos (3,3:1); no para texto |
| `--color-acento-texto` | `#8A5323` | cobre para texto sobre claro (5,8:1) |
| `--color-acento-brillo` | `#E0AE7C` | cobre claro sobre petróleo: botón principal, foco, trazos (6,3:1) |
| `--color-positivo` / `--color-negativo` | `#4C7A1E` / `#AE2F2A` | **solo** variaciones y semáforos |

En los tableros, `--serie-1` (real) es `#00836E` y `--serie-2` (plan) `#C27B32`: el petróleo y el cobre de la marca, tal cual, no pasan la prueba de daltonismo. El mapa de calor usa un solo tono, el petróleo de `--calor-1` (poco) a `--calor-5` (mucho); «No aplica» lleva trama y «n/a», nunca otro color.

Radios por jerarquía: `--radio-chip` 6, `--radio-boton` y `--radio-medio` 8, `--radio-tarjeta` 12 px. Sombra solo en lo que flota o responde (`--sombra-media`, `--sombra-panel`).

## Tipografía

- Una familia variable, **Archivo**: los titulares van algo expandidos (`--ancho-titulares` 110 %, peso 640) y las cifras semicondensadas (`.cifra`, `--ancho-cifras` 90 %, peso 600). El `body` ya activa `tabular-nums`.
- Escala: `--t-12` … `--t-60` (12 · 14 · 16 · 18 · 21 · 24 · 30 · 36 · 48 · 60 px). Texto corrido 16 px, interlínea 1,6, medida ≤ 42rem.
- Sin versalitas ni mayúsculas en etiquetas, sin destacar una sola palabra de un titular.

## Componentes

| Clase | Para qué |
|---|---|
| `.contenedor` | ancho máximo 82rem (`--ancho-max`) con margen lateral fluido; el tablero sale hasta 100rem (`--ancho-amplio`) en ≥ 80rem |
| `.cabecera`, `.marca`, `.nav` (`data-abierto`), `.nav__grupo` (`data-abierto`, `data-activo`), `.submenu` | barra fija; en ≤ 60rem el menú se pliega y los proyectos quedan dentro |
| `.subnav`, `.migas`, `.volver-arriba` | secciones del caso (fija), ruta de navegación, botón flotante |
| `.tarjeta` (`__vista`, `__texto`, `__sector`, `__titulo`, `__problema`, `__hallazgo`, `__herramientas`, `__boton`), `.buscador`, `.filtro` | proyectos en 3, 2 o 1 columna; `subgrid` alinea las franjas de cada fila |
| `.universo` > `.universo__sol`, `.universo__astro` | escena de la portada y del cierre de cada página |
| `.con-atardecer` | cierre con el atardecer: `.cierre` en el inicio y `.caso-cierre` en los proyectos |
| `.demo` (`data-escena`, `data-estado`), `.escena` | animación de la portada |
| `.logros`, `.desplegable`, `.habilidad` | indicadores, plegables y grupos de habilidades del inicio |
| `.lectura__bloque--principal/--desviacion/--riesgo`, `.lectura__tipo`, `.acciones-gestion` | lectura del controller y recomendaciones |
| `.recursos__grupo`, `.recurso`, `.captura` | descargas agrupadas por tipo |
| `.boton`, `.boton--principal`, `.boton--compacto`; dentro de `.sobre-petroleo` cambian solos | acciones (el texto dice lo que pasa: «Descargar CV») |
| `.chips`, `.chip`, `.chip--sector` | sector, rol y stack |
| `.seccion`, `.seccion--banda`, `.seccion__rejilla`, `.seccion__cabecera`, `.seccion__titulo`, `.seccion__entrada` | sección con el título al margen izquierdo en ≥ 64rem; `.seccion__rejilla--ancha` pone el título encima y da todo el ancho al contenido (Proyectos, Método) |
| `.cifra` | cualquier número |
| `.pasos` / `.paso` (`__numero`, `__glifo`, `__titulo`, `__texto`, `__control`, `__visto`) | **solo** secuencias reales (p. ej. dato → decisión); `.pasos--cadena` + `data-cadena` traza el hilo y los vistos al entrar en pantalla |
| `.trayectoria` / `.cargo` (`__alcance`, `__detalle`) / `.logro` | línea de tiempo: alcance y logro a la vista, responsabilidades en «Ver responsabilidades» |
| `.grupos--2`, `.grupos--3`, `.grupos--4`, `.grupo__titulo`, `.grupo__lista` | listas agrupadas (`--4`: 2 columnas en ≥ 48rem y 4 en ≥ 80rem) |
| `.aviso`, `.solo-lectores`, `.saltar` | notas, texto para lectores de pantalla, salto al contenido |

## Reglas

1. Lo protagonista son las animaciones de los casos (`animacion-ligera.mp4`, 1280 px, ≤ 1,6 MB): arrancan solas al verse y se pausan fuera de pantalla, con `preload="none"`; sin autoplay con movimiento reducido o ahorro de datos. Lo demás, sobrio. Tras `herramientas/animar.py`, la versión ligera se saca de su `animacion.mp4` (que git ignora) con `ffmpeg -i animacion.mp4 -vf "scale=1280:800:flags=lanczos,fps=24" -c:v libx264 -preset veryslow -tune animation -crf 30 -pix_fmt yuv420p -movflags +faststart -an animacion-ligera.mp4` (subir `-crf` si pasa de 1,6 MB).
2. Movimiento no provocado: los vídeos, la animación de la portada (con pausa, dos vueltas), el cielo de la portada (se detiene con ella), el cielo del cierre de cada página (solo a la vista y con pausa), la cascada del P&L (se traza una vez al verse) y la cadena de «Método de trabajo y controles» (una sola vez). Todo lo demás responde a una acción. Se respeta `prefers-reduced-motion`.
3. Los números de paso solo van en secuencias reales.
4. La sección Experiencia lleva `data-auditoria="trayectoria"`: es la única con empleadores reales (D3) y `auditar.py` la exceptúa.
5. Calidad mínima: 375 px sin desborde horizontal, foco visible, contraste ≥ 4,5:1 en texto.
