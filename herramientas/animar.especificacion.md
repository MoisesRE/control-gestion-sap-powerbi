# `herramientas/animar.py`: especificación

Genera la animación en bucle de cada caso a partir de capturas del informe de Power BI y un
guion JSON: tomas con zoom y paneo, rótulos, resaltes y fundidos. La usan la cabecera de la
página del caso y la tarjeta del hub (que la reproduce al pasar el mouse).

Esta especificación la implementa el prompt D2. Lo que no está aquí lo decide quien lo
implementa, sin cambiar el guion ni las salidas.

## 1. Uso

```
python herramientas/animar.py proyectos/<slug>/animacion/guion.json
python herramientas/animar.py proyectos/<slug>/animacion/guion.json --borrador
python herramientas/animar.py proyectos/<slug>/animacion/guion.json --solo-poster
python herramientas/animar.py proyectos/<slug>/animacion/guion.json --comprobar
```

| Opción | Qué hace |
|---|---|
| (ninguna) | Render final: mp4, webm, póster y og.png en `docs/media/<slug>/`. |
| `--borrador` | 800 × 500, 15 fps, preset rápido, solo mp4, en `docs/media/<slug>/_borrador.mp4` (ignorado por git). Para revisar encuadres en segundos. |
| `--solo-poster` | Solo `poster.webp` y `og.png`. |
| `--comprobar` | Valida el guion y las imágenes sin renderizar. |
| `--salida CARPETA` | Otra carpeta de salida (para pruebas). |
| `--conservar` | No borra la carpeta temporal (para depurar el filtro de ffmpeg). |

Requisitos: Python 3.12 (solo biblioteca estándar, más `fontTools` y `brotli`, ya instalados)
y `ffmpeg`/`ffprobe` en el PATH o en la variable `FFMPEG`. Sin Pillow ni otras dependencias.
Sale con 0 si todo está bien y 1 con un mensaje que dice qué corregir.

## 2. Guion (`animacion-guion/1`)

Vive en `proyectos/<slug>/animacion/guion.json`, con las capturas en `capturas/` al lado.
Las rutas de imagen son relativas al guion. Ejemplo comentado: `plantillas/animacion/guion.json`.

```json
{
  "contrato": "animacion-guion/1",
  "slug": "planeamiento-estrategico",
  "lienzo": { "ancho": 1600, "alto": 1000, "fps": 30, "fondo": "#FAFBFC" },
  "salida": { "max_mb": 4, "crf_mp4": 28, "crf_webm": 36 },
  "poster": { "toma": 0, "segundo": 1.2 },
  "tomas": [
    {
      "id": "vista-general",
      "imagen": "capturas/01_vista_principal.png",
      "duracion": 6,
      "encuadre": "contener",
      "movimiento": {
        "tipo": "zoom",
        "desde": { "x": 0.5, "y": 0.5, "escala": 1.0 },
        "hasta": { "x": 0.28, "y": 0.30, "escala": 1.8 },
        "curva": "suave"
      },
      "rotulo": { "texto": "Avance real 53,8 % frente a un plan de 79,4 %", "posicion": "abajo-izquierda", "aparece": 1.2, "desaparece": 5.2 },
      "resaltes": [ { "x": 0.18, "y": 0.22, "ancho": 0.20, "alto": 0.16, "aparece": 2.0, "desaparece": 5.2 } ],
      "transicion": { "tipo": "fundido", "duracion": 0.6 }
    }
  ]
}
```

### Campos

| Campo | Regla |
|---|---|
| `lienzo` | Por defecto 1600 × 1000 (16:10, igual al póster del hub), 30 fps, fondo papel `#FAFBFC`. `ancho` y `alto` pares. |
| `salida.max_mb` | Límite por archivo de vídeo (4 MB). |
| `salida.crf_*` | Calidad inicial; ver §5. |
| `poster` | Toma y segundo (dentro de la toma) del cuadro que se usa como póster. Que muestre el informe completo y legible, no un zoom. |
| `tomas[].imagen` | PNG o JPG. Las capturas del informe son 3034 × 1624 aprox.; se aceptan desde 1600 px de ancho. |
| `tomas[].duracion` | Segundos, de 2 a 10. |
| `tomas[].encuadre` | `contener` (toda la imagen, con márgenes de fondo; por defecto) o `cubrir` (llena el lienzo y recorta). |
| `movimiento.tipo` | `fijo`, `zoom` (cambia la escala y puede mover el centro) o `paneo` (misma escala, mueve el centro). |
| `desde`, `hasta` | `x`, `y`: centro de la vista, normalizado a la imagen (0 a 1). `escala`: aumento sobre el encuadre (1 = encuadre completo; máximo 3). |
| `movimiento.curva` | `suave` (aceleración y frenado, por defecto), `lineal` o `salida` (frena al final). |
| `rotulo` | Opcional. `texto` ≤ 70 caracteres, una línea; `posicion` = `abajo-izquierda` (por defecto), `arriba-izquierda` o `abajo-derecha`; `aparece` y `desaparece` en segundos dentro de la toma. |
| `resaltes` | Opcional, hasta 2 por toma. Rectángulo en coordenadas normalizadas **de la imagen** (siguen al zoom). |
| `transicion` | Hacia la toma siguiente: `fundido` (por defecto, 0,6 s) o `corte`. Duración de 0,3 a 1,2 s y menor que la mitad de cada toma vecina. |

### Validaciones (error claro, sin renderizar)

- `contrato` correcto; `slug` igual a la carpeta del guion; 2 a 8 tomas.
- **Duración total entre 20 y 35 s**: suma de duraciones menos las transiciones (incluida la
  del cierre del bucle, §4).
- Cada imagen existe, se puede leer (`ffprobe`) y mide al menos 1600 px de ancho.
- La vista nunca sale de la imagen: si `x`, `y` y `escala` dejan la vista fuera, error con
  el rango válido de `x` y `y` para esa escala (no se recorta en silencio).
- `0 ≤ aparece < desaparece ≤ duracion`, y al menos 1,5 s visibles para un rótulo.
- Rótulos y resaltes no comparten toma con más de un rótulo; texto sin saltos de línea.

## 3. Aspecto

Coincide con el sitio (`sitio/DISENO.md`):

- **Rótulo**: placa marino `#1F3A5F` al 94 %, con una raya latón `#C29B3E` de 4 px a la
  izquierda; texto papel `#FAFBFC` en Archivo semibold, 30 px a 1600 de ancho (escala con el
  lienzo); margen interior 18 × 26 px; esquinas de 6 px; a 48 px de los bordes del lienzo.
  Entra y sale con fundido de 0,3 s y un desplazamiento vertical de 12 px.
- **Resalte**: marco latón `#C29B3E` de 3 px, esquinas de 6 px, sin relleno; aparece con
  fundido de 0,3 s. Sigue el zoom, porque se dibuja sobre la imagen antes de mover la cámara.
- Sin cursores, flechas, logos, sonido ni textos en mayúsculas. La cifra del rótulo debe
  verse también en la captura y venir del modelo o del README: el rótulo no inventa cifras.

Tipografía: convertir `docs/assets/fonts/archivo-latin-wght-wdth.woff2` a TTF en la carpeta
temporal con `fontTools` (instanciar `wght=600`, `wdth=100` con `fontTools.varLib.instancer`).
Si falla, usar `C:/Windows/Fonts/seguisb.ttf` y avisarlo en la salida.

## 4. Render con ffmpeg

Recomendado (otra técnica vale si cumple los criterios de §6):

1. **Cada toma** se prepara a 4 × el lienzo: la imagen se escala con `lanczos` a su encuadre,
   se pinta sobre el fondo y se le dibujan los resaltes. Trabajar a 4 × elimina el temblor de
   `zoompan`, que redondea la posición a píxeles enteros.
2. **Cámara**: `zoompan` (o `crop` con expresiones en coma flotante) sobre la imagen grande,
   con `x`, `y` y `zoom` calculados por cuadro con la curva elegida, y salida a tamaño de
   lienzo con `d` = cuadros de la toma. Escribir las expresiones con la fórmula cerrada de la
   curva (no acumular incrementos por cuadro).
3. **Rótulos**: `drawtext` con `textfile=` (UTF-8, evita escapar `:` `%` `'`), `expansion=none`,
   y la placa con `drawbox`, o mejor una capa RGBA aparte (`color=…@0.94` + `drawtext` + `fade`
   con `alpha=1`) superpuesta con `overlay` y `enable='between(t,a,b)'`.
4. **Unión**: `xfade=transition=fade` entre tomas con los desfases calculados.
5. **Bucle sin salto**: la última toma termina con un fundido hacia el primer cuadro de la
   primera toma, de modo que el último cuadro del vídeo ≈ el primero.
6. En Windows, escribir el grafo en un archivo (`-filter_complex_script`) y correr ffmpeg con
   la carpeta temporal como directorio de trabajo, para no escapar rutas con `C:`.

## 5. Salidas y presupuesto

En `docs/media/<slug>/`:

| Archivo | Formato |
|---|---|
| `animacion.mp4` | H.264 High, `yuv420p`, `-preset slow`, `-crf` (inicial 28), GOP de 2 s, `-movflags +faststart`, sin audio (`-an`). |
| `animacion.webm` | VP9, `-b:v 0 -crf` (inicial 36), `-row-mt 1`, `-deadline good -cpu-used 2`, sin audio. |
| `poster.webp` | Cuadro de `poster`, 1600 × 1000, calidad 82. |
| `og.png` | 1200 × 630 para LinkedIn y WhatsApp: el póster recortado al centro (o `og` en el guion, con `{ "toma", "segundo", "x", "y" }`). |

- Cada vídeo ≤ `max_mb` (4 MB). Si se pasa, subir el CRF de ese formato en 2 y repetir, hasta
  4 veces; si aún se pasa, fallar sugiriendo menos tomas, menos zoom o 24 fps.
- Al terminar, imprimir una tabla: archivo, duración (`ffprobe`), resolución, CRF final y peso.
- Los temporales van a una carpeta de `tempfile` que se borra al terminar (salvo `--conservar`).
- `_borrador*` ya está ignorado en el `.gitignore` del sitio (`docs/media/**/_borrador*`).

## 6. Criterios de aceptación

1. Las pruebas `python -m unittest herramientas/pruebas/test_animar.py` pasan. Usan imágenes
   sintéticas creadas con ffmpeg (`testsrc2`, `drawgrid`) en una carpeta temporal y cubren:
   validaciones (duración fuera de rango, imagen inexistente, vista fuera de la imagen,
   rótulo fuera de tiempo), curvas (0 → 0, 1 → 1, monótonas), cálculo de la duración total
   con transiciones y un render `--borrador` de 20 s.
2. Render final de un guion de prueba de 3 tomas y 24 s: duración ± 0,1 s, 1600 × 1000,
   30 fps, cada vídeo ≤ 4 MB, póster y og.png con su tamaño.
3. Sin temblor: en una toma de zoom, la posición del centro de la vista avanza de forma
   monótona cuadro a cuadro (comprobado con una imagen de rejilla y `ffmpeg … -vf
   cropdetect` o comparando cuadros; describir el método en el informe).
4. Bucle: el primer y el último cuadro se parecen (PSNR ≥ 30 dB con el filtro `psnr`).
5. El texto con tildes, «ñ», «%» y «:» se ve bien (revisar un cuadro exportado a PNG).
6. El mp4 se reproduce en el navegador integrado con `autoplay muted loop playsinline`.

## 7. Preparar las capturas

- Sin datos reales: solo capturas de informes con datos simulados o anonimizados. Antes de
  usar una captura, mirarla entera: `revisar_terminos.py` no lee imágenes.
- Exportar a 3034 × 1624 o mayor (ventana de Power BI Desktop maximizada, zoom 100 %, sin
  paneles de campos ni filtros abiertos).
- Para la página del caso, además del vídeo, se pueden publicar capturas fijas en
  `docs/media/<slug>/capturas/*.webp` (calidad 80, ancho 1600):
  `ffmpeg -i entrada.png -vf scale=1600:-2 -c:v libwebp -quality 80 salida.webp`.
