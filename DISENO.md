# Sistema de diseño del portafolio (D7)

Estilo sobrio financiero: la página se lee como un informe de gestión. Jerarquía por tipografía y alineación, no por cajas. Todo va alineado a la izquierda.

## Archivos

| Archivo | Qué tiene | Quién lo usa |
|---|---|---|
| `docs/assets/css/tokens.css` | `@font-face` y variables: color, escala tipográfica, espacio, radios, movimiento | todas las páginas |
| `docs/assets/css/componentes.css` | base, cabecera, botones, chips, sección con título al margen, cifras, estado de cifras, pasos, línea de tiempo, grupos, pie | todas las páginas |
| `docs/assets/css/hub.css` | portada (texto, cascada del P&L, franja de cifras del CV), cabecera e índice de Proyectos, filas de proyectos, bloque de contacto; en el hub `--ancho-max` sube a 96rem | solo `index.html` |
| `docs/assets/js/hub.js` | menú móvil, fecha del CV (`cv.json`), cascada de la portada (SVG dibujado desde su tabla «Ver datos»; horizontal en < 480 px), filas e índice de proyectos (`proyectos.json`) | solo `index.html` |
| `docs/assets/fonts/` | Newsreader (opsz + wght) y Archivo (wght + wdth), subconjunto latino, OFL en `licencias/` | `tokens.css` |
| `docs/assets/css/tablero.css` | tablero interactivo: barra del informe, segmentadores, rejilla de 12 columnas, KPI, tablas «Ver datos», semáforo, pestañas; **paleta de datos** (`--serie-1…4`, `--serie-contexto`, `--color-alerta`, validada para daltonismo) | páginas de caso |
| `docs/assets/css/caso.css` | cabecera del caso con animación, resumen y 3 KPI, hallazgos, recomendación, código DAX, controles, descargas, cierre | páginas de caso |
| `docs/assets/js/caso.js` | menú, vídeo en bucle (pausa fuera de pantalla; botón con movimiento reducido), tabla de controles (`tablero:control`), siguiente caso | páginas de caso |
| `docs/assets/js/tablero/` | motor del tablero (`modelo.js`, `visuales.js`, `tablero.js`); API en `LEEME.md`, formato de datos en `CONTRATO.md` | páginas de caso |
| `docs/assets/vendor/echarts-5.6.0.min.js` | ECharts sin cambios (Apache 2.0), carga diferida | `tablero.js` |

Una página de caso carga `tokens.css` + `componentes.css` + `tablero.css` + `caso.css`, con rutas relativas (`../../assets/...`). Se crea desde `plantillas/caso/` (ejemplo funcionando: `docs/proyectos/_ejemplo/`).

## Color

| Token | Valor | Uso |
|---|---|---|
| `--color-papel` | `#FAFBFC` | fondo (blanco frío, no crema) |
| `--color-hoja` / `--color-banda` | `#FFFFFF` / `#F1F4F8` | superficies tipo hoja / secciones alternas |
| `--color-marino` | `#1F3A5F` | titulares, cifras, botón principal |
| `--color-marino-oscuro` | `#152A45` | bloque de contacto y pie |
| `--color-grafito` | `#4B5563` | texto corrido (7,3:1) |
| `--color-laton` | `#C29B3E` | **solo** rayas, marcas y foco sobre marino; nunca texto sobre claro |
| `--color-laton-texto` | `#7D5F1A` | latón para texto sobre claro (6,0:1) |
| `--color-positivo` / `--color-negativo` | `#2F7A4F` / `#B3402F` | **solo** variaciones y semáforos (`.variacion--positiva`, `.variacion--negativa`) |

## Tipografía

- Titulares: **Newsreader** (`--fuente-titulares`), peso 500, tamaño óptico automático.
- Texto y cifras: **Archivo** (`--fuente-texto`). El `body` ya activa `tabular-nums`; las cifras usan `.cifra` (semicondensada al 87,5 %, peso 600, marino).
- Escala clásica: `--t-12` … `--t-72` (12 · 14 · 16 · 18 · 21 · 24 · 36 · 48 · 60 · 72 px). Texto corrido 16 px, interlínea 1,6, medida ≤ 40rem.
- Sin versalitas ni mayúsculas en etiquetas, sin destacar una sola palabra de un titular.

## Componentes

| Clase | Para qué |
|---|---|
| `.contenedor` | ancho máximo 82rem (`--ancho-max`) con margen lateral fluido; el tablero sale hasta 100rem (`--ancho-amplio`) en ≥ 80rem |
| `.cabecera`, `.marca`, `.nav` (`data-abierto`), `.nav__menu` | barra fija; en < 52rem el menú se pliega |
| `.boton`, `.boton--principal`, `.boton--compacto`; dentro de `.sobre-marino` cambian solos | acciones (el texto dice lo que pasa: «Descargar CV») |
| `.chips`, `.chip`, `.chip--sector` | sector, rol y stack |
| `.seccion`, `.seccion--banda`, `.seccion__rejilla`, `.seccion__cabecera`, `.seccion__titulo`, `.seccion__entrada` | sección con el título al margen izquierdo en ≥ 64rem; `.seccion__rejilla--ancha` pone el título encima y da todo el ancho al contenido (Proyectos, Método) |
| `.cifra` | cualquier número |
| `.estado` (tabla) + `.doble-raya` en `tfoot` + `.estado__nota` | estado de cifras con la doble raya contable de cierre |
| `.pasos` / `.paso` (`__numero`, `__glifo`, `__titulo`, `__texto`, `__control`, `__visto`) | **solo** secuencias reales (p. ej. dato → decisión); `.pasos--cadena` + `data-cadena` traza el hilo y los vistos al entrar en pantalla |
| `.trayectoria` / `.cargo` / `.logro` | línea de tiempo con fechas tabulares |
| `.grupos--2`, `.grupos--3`, `.grupos--4`, `.grupo__titulo`, `.grupo__lista` | listas agrupadas (`--4`: 2 columnas en ≥ 48rem y 4 en ≥ 80rem) |
| `.aviso`, `.solo-lectores`, `.saltar` | notas, texto para lectores de pantalla, salto al contenido |

## Reglas

1. Lo protagonista son las animaciones de los casos (`animacion-ligera.mp4`, 1280 px, ≤ 1,6 MB): arrancan solas al verse y se pausan fuera de pantalla, con `preload="none"`; sin autoplay con movimiento reducido o ahorro de datos. Lo demás, sobrio. Tras `herramientas/animar.py`, la versión ligera se saca de su `animacion.mp4` (que git ignora) con `ffmpeg -i animacion.mp4 -vf "scale=1280:800:flags=lanczos,fps=24" -c:v libx264 -preset veryslow -tune animation -crf 30 -pix_fmt yuv420p -movflags +faststart -an animacion-ligera.mp4` (subir `-crf` si pasa de 1,6 MB).
2. Movimiento no provocado: los vídeos, la cascada de la portada (se traza una vez al cargar) y la cadena de «Método de trabajo y controles» (una sola vez). Todo lo demás responde a una acción. Se respeta `prefers-reduced-motion`.
3. Los números de paso solo van en secuencias reales.
4. La sección Trayectoria lleva `data-auditoria="trayectoria"`: es la única con empleadores reales (D3) y `auditar.py` la exceptúa.
5. Calidad mínima: 375 px sin desborde horizontal, foco visible, contraste ≥ 4,5:1 en texto.
