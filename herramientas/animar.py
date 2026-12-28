#!/usr/bin/env python3
"""animar.py — genera la animación en bucle de un caso del portafolio.

A partir de capturas del informe (PNG/JPG) y un guion JSON (`animacion-guion/1`)
produce un vídeo en bucle (mp4 + webm), un póster (webp) y una imagen social (png)
con tomas de zoom/paneo, rótulos, resaltes y fundidos.

Uso:
    python herramientas/animar.py proyectos/<slug>/animacion/guion.json [opciones]

Requisitos: Python 3.12 (solo stdlib + fontTools + brotli) y ffmpeg/ffprobe en el
PATH o en la variable FFMPEG. Sin Pillow ni otras dependencias.

Especificación: herramientas/animar.especificacion.md
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    HAS_FONTTOOLS = True
except Exception:  # pragma: no cover - entorno sin fontTools
    HAS_FONTTOOLS = False

# ---------------------------------------------------------------- constantes
CONTRATO = "animacion-guion/1"
MARINO = "#1F3A5F"
LATON = "#C29B3E"
PAPEL = "#FAFBFC"
FONDO_POR_DEFECTO = "#FAFBFC"

LIENZO_POR_DEFECTO = {"ancho": 1600, "alto": 1000, "fps": 30, "fondo": FONDO_POR_DEFECTO}
SALIDA_POR_DEFECTO = {"max_mb": 4, "crf_mp4": 28, "crf_webm": 36}

POSICIONES_ROTULO = {"abajo-izquierda", "arriba-izquierda", "abajo-derecha"}
TIPOS_MOVIMIENTO = {"fijo", "zoom", "paneo"}
TIPOS_TRANSICION = {"fundido", "corte"}
CURVAS = {"suave", "lineal", "salida"}
MIN_TOMAS, MAX_TOMAS = 2, 8
MIN_TOTAL, MAX_TOTAL = 20.0, 35.0
MIN_ANCHO_IMAGEN = 1600
MAX_ESCALA = 3.0
MAX_TEXTO = 70
FONT_WOFF2 = "docs/assets/fonts/archivo-latin-wght-wdth.woff2"
FONT_RESPALDO = "C:/Windows/Fonts/seguisb.ttf"


class ErrorAnimacion(Exception):
    """Error con un mensaje pensado para el usuario."""


# ---------------------------------------------------------------- utilidades
def _redondar_par(n: float) -> int:
    """Entero par más cercano (ffmpeg pide dimensiones pares para yuv420p)."""
    v = int(round(n))
    return v if v % 2 == 0 else v + 1


def _crear_temp() -> Path:
    """Carpeta temporal única dentro de tempfile.gettempdir().

    Se crea con Path.mkdir() (modo por defecto) en lugar de tempfile.mkdtemp(),
    cuyo modo 0o700 deja la carpeta sin escritura en algunos entornos con sandbox.
    """
    base = Path(tempfile.gettempdir())
    for _ in range(100):
        carpeta = base / f"animar_{os.getpid()}_{secrets.token_hex(6)}"
        try:
            carpeta.mkdir()
            return carpeta
        except FileExistsError:
            continue
    raise ErrorAnimacion("no pude crear una carpeta temporal para el render.")


def hallar_ffmpeg() -> tuple[str, str]:
    """Devuelve (ffmpeg, ffprobe) desde la variable FFMPEG o el PATH."""
    env = os.environ.get("FFMPEG", "").strip()
    if env:
        base = Path(env)
        if base.suffix:  # apunta al binario ffmpeg
            ffmpeg = str(base)
            ffprobe = str(base.with_name("ffprobe" + base.suffix))
        else:
            ffmpeg = str(base / "ffmpeg.exe" if os.name == "nt" else base / "ffmpeg")
            ffprobe = str(base / "ffprobe.exe" if os.name == "nt" else base / "ffprobe")
        return ffmpeg, ffprobe
    return shutil.which("ffmpeg") or "ffmpeg", shutil.which("ffprobe") or "ffprobe"


def _ejecutar(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    """Ejecuta un comando capturando stdout/stderr y falla con mensaje claro."""
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ErrorAnimacion(f"no pude ejecutar '{cmd[0]}': {exc}. "
                             "Revisa que ffmpeg/ffprobe estén en el PATH o en la variable FFMPEG.") from exc
    if proc.returncode != 0:
        cola = (proc.stderr or proc.stdout or "").strip().splitlines()[-6:]
        raise ErrorAnimacion(f"'{' '.join(cmd[:2])}' falló (código {proc.returncode}):\n"
                             + "\n".join(cola))
    return proc


def _ffprobe_json(ruta: str, ffprobe: str, *args: str) -> dict:
    cmd = [ffprobe, "-v", "error", "-print_format", "json", *args, ruta]
    proc = _ejecutar(cmd)
    return json.loads(proc.stdout or "{}")


def info_imagen(ruta: str, ffprobe: str) -> dict:
    """Ancho, alto y códec del primer flujo de vídeo de una imagen."""
    datos = _ffprobe_json(ruta, ffprobe, "-select_streams", "v:0",
                          "-show_entries", "stream=width,height,codec_name")
    flujos = datos.get("streams") or []
    if not flujos:
        raise ErrorAnimacion(f"no hay flujo de vídeo en '{ruta}'")
    s = flujos[0]
    return {"ancho": int(s["width"]), "alto": int(s["height"]), "codec": s.get("codec_name", "")}


def info_video(ruta: str, ffprobe: str) -> dict:
    """Duración (s), ancho y alto de un vídeo."""
    datos = _ffprobe_json(ruta, ffprobe, "-select_streams", "v:0",
                          "-show_entries", "stream=width,height,duration,nb_frames,r_frame_rate:format=duration")
    flujos = datos.get("streams") or []
    if not flujos:
        raise ErrorAnimacion(f"no hay flujo de vídeo en '{ruta}'")
    s = flujos[0]
    duracion = s.get("duration") or (datos.get("format") or {}).get("duration")
    try:
        dur = float(duracion) if duracion not in (None, "N/A") else 0.0
    except ValueError:
        dur = 0.0
    return {"duracion": dur, "ancho": int(s["width"]), "alto": int(s["height"])}


def medir_texto(ttf_path: str, texto: str, fontsize: float) -> float:
    """Ancho del texto en píxeles a un tamaño dado, usando la métrica del TTF."""
    if not HAS_FONTTOOLS:
        return len(texto) * fontsize * 0.62
    font = TTFont(ttf_path)
    try:
        upm = font["head"].unitsPerEm
        cmap = font.getBestCmap()
        hmtx = font["hmtx"].metrics
        total = 0.0
        for ch in texto:
            gid = cmap.get(ord(ch))
            if gid is None:
                gid = cmap.get(ord("?"), 0)
            total += hmtx[gid][0]
        return total * fontsize / upm
    finally:
        font.close()


# ---------------------------------------------------------------- curvas
def curva_lineal(t: float) -> float:
    return t


def curva_suave(t: float) -> float:
    """Smoothstep: acelera y frena."""
    return t * t * (3.0 - 2.0 * t)


def curva_salida(t: float) -> float:
    """Ease-out cuadrático: frena al final."""
    return 1.0 - (1.0 - t) * (1.0 - t)


def evaluar_curva(nombre: str, t: float) -> float:
    if nombre == "suave":
        return curva_suave(t)
    if nombre == "lineal":
        return curva_lineal(t)
    if nombre == "salida":
        return curva_salida(t)
    raise ValueError(nombre)


def expr_curva(nombre: str, var: str) -> str:
    """Expresión ffmpeg (fórmula cerrada) de la curva, con `var` en [0,1]."""
    if nombre == "suave":
        return f"({var})*({var})*(3-2*({var}))"
    if nombre == "lineal":
        return f"({var})"
    if nombre == "salida":
        return f"(1-(1-({var}))*(1-({var})))"
    raise ValueError(nombre)


# ---------------------------------------------------------------- duración
def duracion_transicion(toma: dict) -> float:
    tr = toma.get("transicion") or {}
    if tr.get("tipo", "fundido") == "corte":
        return 0.0
    return float(tr.get("duracion", 0.6))


def duracion_total(guion: dict) -> float:
    """Suma de duraciones menos todas las transiciones (incluida la del cierre)."""
    tomas = guion["tomas"]
    return sum(float(t["duracion"]) for t in tomas) - sum(duracion_transicion(t) for t in tomas)


# ---------------------------------------------------------------- validación
def movimiento_de(toma: dict) -> tuple[dict, dict, str]:
    """Devuelve (desde, hasta, curva) con los valores por defecto aplicados."""
    mov = toma.get("movimiento") or {}
    tipo = mov.get("tipo", "fijo")
    if tipo == "fijo":
        base = {"x": 0.5, "y": 0.5, "escala": 1.0}
        return base, base, "suave"
    curva = mov.get("curva", "suave")
    desde = dict(mov.get("desde") or {"x": 0.5, "y": 0.5, "escala": 1.0})
    hasta = dict(mov.get("hasta") or {"x": 0.5, "y": 0.5, "escala": 1.0})
    desde.setdefault("escala", 1.0)
    hasta.setdefault("escala", 1.0)
    return desde, hasta, curva


def _rango_valido(escala: float, encuadre: str) -> tuple[float, float]:
    """Rango válido de x/y para que la vista no salga de la imagen (encuadre 'contener')."""
    if encuadre == "cubrir":
        # con 'cubrir' el recorte es intencional; se exige que la vista mantenga
        # la imagen cubriendo el lienzo (no se valida el borde como en 'contener').
        return (0.0, 1.0)
    mitad = 1.0 / (2.0 * escala)
    return (mitad, 1.0 - mitad)


def validar(guion: dict, guion_dir: Path) -> list[str]:
    """Validación estructural (sin leer imágenes). Devuelve la lista de errores."""
    errores: list[str] = []

    if guion.get("contrato") != CONTRATO:
        errores.append(f"contrato inválido: esperaba '{CONTRATO}', recibí {guion.get('contrato')!r}.")

    slug = guion.get("slug")
    carpeta = guion_dir.parent.name if guion_dir.parent != guion_dir else ""
    if not isinstance(slug, str) or not slug:
        errores.append("falta el campo 'slug'.")
    elif slug != carpeta:
        errores.append(f"el 'slug' ({slug!r}) no coincide con la carpeta del guion ({carpeta!r}).")

    tomas = guion.get("tomas")
    if not isinstance(tomas, list) or not tomas:
        errores.append("faltan las 'tomas' (debe ser una lista).")
        return errores
    if not (MIN_TOMAS <= len(tomas) <= MAX_TOMAS):
        errores.append(f"debe haber entre {MIN_TOMAS} y {MAX_TOMAS} tomas; hay {len(tomas)}.")

    # lienzo
    lienzo = dict(LIENZO_POR_DEFECTO)
    lienzo.update(guion.get("lienzo") or {})
    ancho, alto, fps = lienzo["ancho"], lienzo["alto"], lienzo["fps"]
    for k, v in (("ancho", ancho), ("alto", alto)):
        if not isinstance(v, int) or v <= 0 or v % 2 != 0:
            errores.append(f"lienzo.{k} debe ser un entero par positivo; recibí {v!r}.")
    if not isinstance(fps, (int, float)) or fps <= 0:
        errores.append(f"lienzo.fps debe ser positivo; recibí {fps!r}.")

    # salida
    salida = dict(SALIDA_POR_DEFECTO)
    salida.update(guion.get("salida") or {})
    if not isinstance(salida.get("max_mb"), (int, float)) or salida["max_mb"] <= 0:
        errores.append(f"salida.max_mb debe ser positivo; recibí {salida.get('max_mb')!r}.")
    for k in ("crf_mp4", "crf_webm"):
        if not isinstance(salida.get(k), (int, float)) or not (0 < salida[k] < 64):
            errores.append(f"salida.{k} debe estar entre 0 y 64; recibí {salida.get(k)!r}.")

    ids = []
    duraciones = []
    for i, toma in enumerate(tomas):
        if not isinstance(toma, dict):
            errores.append(f"toma {i} no es un objeto.")
            continue
        tid = toma.get("id", f"toma-{i}")
        ids.append(tid)
        dur = toma.get("duracion")
        if not isinstance(dur, (int, float)) or not (2 <= dur <= 10):
            errores.append(f"toma '{tid}': duracion debe estar entre 2 y 10 s; recibí {dur!r}.")
            dur = 2.0
        duraciones.append(float(dur))

        enc = toma.get("encuadre", "contener")
        if enc not in ("contener", "cubrir"):
            errores.append(f"toma '{tid}': encuadre debe ser 'contener' o 'cubrir'; recibí {enc!r}.")
            enc = "contener"

        imagen = toma.get("imagen")
        if not isinstance(imagen, str) or not imagen:
            errores.append(f"toma '{tid}': falta la 'imagen'.")

        mov = toma.get("movimiento") or {}
        tipo = mov.get("tipo", "fijo")
        if tipo not in TIPOS_MOVIMIENTO:
            errores.append(f"toma '{tid}': movimiento.tipo debe ser 'fijo', 'zoom' o 'paneo'; recibí {tipo!r}.")
            tipo = "fijo"
        desde, hasta, curva = movimiento_de(toma)
        if curva not in CURVAS:
            errores.append(f"toma '{tid}': movimiento.curva debe ser suave, lineal o salida; recibí {curva!r}.")

        for nombre, extremo in (("desde", desde), ("hasta", hasta)):
            e = extremo.get("escala", 1.0)
            x, y = extremo.get("x", 0.5), extremo.get("y", 0.5)
            if not isinstance(e, (int, float)) or not (1.0 <= e <= MAX_ESCALA):
                errores.append(f"toma '{tid}': {nombre}.escala debe estar entre 1 y {MAX_ESCALA}; recibí {e!r}.")
                continue
            if not isinstance(x, (int, float)) or not (0.0 <= x <= 1.0):
                errores.append(f"toma '{tid}': {nombre}.x debe estar entre 0 y 1; recibí {x!r}.")
                continue
            if not isinstance(y, (int, float)) or not (0.0 <= y <= 1.0):
                errores.append(f"toma '{tid}': {nombre}.y debe estar entre 0 y 1; recibí {y!r}.")
                continue
            if enc == "contener":
                rango_x = _rango_valido(e, enc)
                rango_y = _rango_valido(e, enc)
                if not (rango_x[0] - 1e-9 <= x <= rango_x[1] + 1e-9) or \
                   not (rango_y[0] - 1e-9 <= y <= rango_y[1] + 1e-9):
                    errores.append(
                        f"toma '{tid}': la vista sale de la imagen en {nombre} "
                        f"(escala {e}). x debe estar en [{rango_x[0]:.3f}, {rango_x[1]:.3f}] "
                        f"y y en [{rango_y[0]:.3f}, {rango_y[1]:.3f}]; recibí x={x}, y={y}."
                    )
        if tipo == "paneo" and abs(desde.get("escala", 1.0) - hasta.get("escala", 1.0)) > 1e-9:
            errores.append(f"toma '{tid}': un paneo debe mantener la misma escala en 'desde' y 'hasta'.")

        # rótulo
        rot = toma.get("rotulo")
        if rot is not None:
            if not isinstance(rot, dict):
                errores.append(f"toma '{tid}': 'rotulo' debe ser un objeto.")
            else:
                texto = rot.get("texto", "")
                if not isinstance(texto, str) or not texto.strip():
                    errores.append(f"toma '{tid}': el rótulo no tiene texto.")
                elif len(texto) > MAX_TEXTO:
                    errores.append(f"toma '{tid}': el rótulo supera {MAX_TEXTO} caracteres ({len(texto)}).")
                elif "\n" in texto or "\r" in texto:
                    errores.append(f"toma '{tid}': el rótulo no puede tener saltos de línea.")
                pos = rot.get("posicion", "abajo-izquierda")
                if pos not in POSICIONES_ROTULO:
                    errores.append(f"toma '{tid}': posición de rótulo inválida ({pos!r}).")
                ap = rot.get("aparece", 0.0)
                de = rot.get("desaparece", float(dur))
                if not isinstance(ap, (int, float)) or not isinstance(de, (int, float)):
                    errores.append(f"toma '{tid}': aparece/desaparece del rótulo deben ser números.")
                else:
                    if not (0.0 <= ap < de <= float(dur)):
                        errores.append(f"toma '{tid}': el rótulo debe cumplir 0 ≤ aparece < desaparece ≤ duracion ({dur}); "
                                       f"recibí aparece={ap}, desaparece={de}.")
                    elif de - ap < 1.5:
                        errores.append(f"toma '{tid}': el rótulo debe estar visible al menos 1,5 s; "
                                       f"recibí {de - ap:.2f} s.")

        # resaltes
        res = toma.get("resaltes") or []
        if not isinstance(res, list):
            errores.append(f"toma '{tid}': 'resaltes' debe ser una lista.")
        else:
            if len(res) > 2:
                errores.append(f"toma '{tid}': máximo 2 resaltes; hay {len(res)}.")
            for j, r in enumerate(res):
                if not isinstance(r, dict):
                    errores.append(f"toma '{tid}': resalte {j} debe ser un objeto.")
                    continue
                for k in ("x", "y", "ancho", "alto"):
                    v = r.get(k)
                    if not isinstance(v, (int, float)) or not (0.0 <= v <= 1.0):
                        errores.append(f"toma '{tid}': resalte {j}.{k} debe estar entre 0 y 1; recibí {v!r}.")
                if isinstance(r.get("ancho"), (int, float)) and r["ancho"] <= 0:
                    errores.append(f"toma '{tid}': resalte {j}.ancho debe ser mayor que 0.")
                if isinstance(r.get("alto"), (int, float)) and r["alto"] <= 0:
                    errores.append(f"toma '{tid}': resalte {j}.alto debe ser mayor que 0.")

        # transición
        tr = toma.get("transicion") or {}
        tipo_tr = tr.get("tipo", "fundido")
        if tipo_tr not in TIPOS_TRANSICION:
            errores.append(f"toma '{tid}': transicion.tipo debe ser 'fundido' o 'corte'; recibí {tipo_tr!r}.")
        if tipo_tr == "fundido":
            dtr = tr.get("duracion", 0.6)
            if not isinstance(dtr, (int, float)) or not (0.3 <= dtr <= 1.2):
                errores.append(f"toma '{tid}': la transición de fundido debe durar entre 0,3 y 1,2 s; recibí {dtr!r}.")
            elif dtr >= dur / 2:
                errores.append(f"toma '{tid}': la transición ({dtr}s) debe ser menor que la mitad de la toma ({dur}s).")

    # duración total
    try:
        total = duracion_total(guion)
        if not (MIN_TOTAL - 1e-9 <= total <= MAX_TOTAL + 1e-9):
            errores.append(f"duración total {total:.2f}s fuera de rango: debe estar entre {MIN_TOTAL} y {MAX_TOTAL}s "
                           "(suma de duraciones menos las transiciones, incluida la del cierre del bucle).")
    except Exception:
        pass  # ya reportado en tomas

    # transición: la del cierre (última toma) debe ser fundido para cerrar el bucle
    if tomas and duracion_transicion(tomas[-1]) <= 0:
        errores.append("la última toma debe terminar con una transición 'fundido' para cerrar el bucle.")

    # póster
    poster = guion.get("poster") or {}
    if not isinstance(poster, dict):
        errores.append("'poster' debe ser un objeto.")
    else:
        pt = poster.get("toma", 0)
        if not isinstance(pt, int) or not (0 <= pt < len(tomas)):
            errores.append(f"poster.toma debe ser un entero entre 0 y {len(tomas) - 1}; recibí {pt!r}.")
        ps = poster.get("segundo", 0.0)
        if isinstance(ps, (int, float)) and isinstance(pt, int) and 0 <= pt < len(tomas):
            if not (0.0 <= ps <= duraciones[pt]):
                errores.append(f"poster.segundo ({ps}) debe estar dentro de la toma {pt} (0–{duraciones[pt]}s).")

    return errores


def validar_imagenes(guion: dict, guion_dir: Path, ffprobe: str) -> list[str]:
    """Comprueba que cada imagen existe, se lee y mide al menos 1600 px de ancho."""
    errores: list[str] = []
    for i, toma in enumerate(guion.get("tomas", [])):
        imagen = toma.get("imagen")
        tid = toma.get("id", f"toma-{i}")
        if not isinstance(imagen, str) or not imagen:
            continue
        ruta = (guion_dir / imagen).resolve()
        if not ruta.is_file():
            errores.append(f"toma '{tid}': no existe la imagen '{imagen}' (buscada en {ruta}).")
            continue
        try:
            info = info_imagen(str(ruta), ffprobe)
        except ErrorAnimacion as exc:
            errores.append(f"toma '{tid}': no pude leer la imagen '{imagen}' con ffprobe ({exc}).")
            continue
        if info["ancho"] < MIN_ANCHO_IMAGEN:
            errores.append(f"toma '{tid}': la imagen '{imagen}' mide {info['ancho']} px de ancho "
                           f"(mínimo {MIN_ANCHO_IMAGEN}).")
    return errores


# ---------------------------------------------------------------- fuente
def preparar_fuente(temp: Path, raiz: Path) -> tuple[str, str]:
    """Deja en `temp` un TTF con la fuente de los rótulos (wght=600, wdth=100).

    Devuelve (ruta_ttf, aviso). Si no se puede instanciar la del sitio, copia el
    respaldo de Windows al mismo sitio para poder referenciarlo por nombre relativo.
    """
    aviso = ""
    woff2 = raiz / FONT_WOFF2
    destino = temp / "archivo-semibold.ttf"
    if HAS_FONTTOOLS and woff2.is_file():
        try:
            fuente = TTFont(str(woff2))
            inst = instantiateVariableFont(fuente, {"wght": 600, "wdth": 100})
            # El woff2 de origen deja flavor="woff2": sin esto se guarda WOFF2 con
            # extensión .ttf, ffmpeg no lo entiende y dibuja con su fuente por defecto.
            inst.flavor = None
            inst.save(str(destino))
            fuente.close()
            if destino.is_file():
                cabecera = destino.read_bytes()[:4]
                if cabecera in (b"\x00\x01\x00\x00", b"true", b"OTTO"):
                    return str(destino), aviso
                aviso = (f"la fuente instanciada no es TTF/OTF (cabecera {cabecera!r}); "
                         f"uso {FONT_RESPALDO}.")
        except Exception as exc:
            aviso = f"no pude instanciar la fuente del sitio ({exc}); uso {FONT_RESPALDO}."
    else:
        aviso = f"sin fontTools o sin '{FONT_WOFF2}'; uso {FONT_RESPALDO}."
    respaldo = Path(FONT_RESPALDO)
    if not respaldo.is_file():
        raise ErrorAnimacion("no encuentro ninguna fuente para los rótulos "
                             f"(ni '{FONT_WOFF2}' convertida ni {FONT_RESPALDO}).")
    try:
        shutil.copyfile(str(respaldo), str(destino))
    except OSError as exc:
        raise ErrorAnimacion(f"no pude copiar la fuente de respaldo ({exc}).") from exc
    return str(destino), aviso


# ---------------------------------------------------------------- render
def _geometria_encuadre(iw: int, ih: int, fw: int, fh: int, encuadre: str) -> dict:
    """Dónde queda la imagen dentro del marco de trabajo (fw x fh)."""
    if encuadre == "cubrir":
        escala = max(fw / iw, fh / ih)
        w = _redondar_par(iw * escala)
        h = _redondar_par(ih * escala)
        return {"escala": escala, "w": w, "h": h,
                "izq": (fw - w) / 2, "arriba": (fh - h) / 2,
                "disp_w": w, "disp_h": h}
    escala = min(fw / iw, fh / ih)
    w = _redondar_par(iw * escala)
    h = _redondar_par(ih * escala)
    izq = (fw - w) / 2
    arriba = (fh - h) / 2
    return {"escala": escala, "w": w, "h": h, "izq": izq, "arriba": arriba,
            "disp_w": w, "disp_h": h}


def _cadena_zoompan(toma: dict, lienzo: dict, geo: dict, fps: float) -> str:
    """Cadena del filtro zoompan para una toma."""
    desde, hasta, curva = movimiento_de(toma)
    e0 = float(desde["escala"]); e1 = float(hasta["escala"])
    x0 = float(desde["x"]); x1 = float(hasta["x"])
    y0 = float(desde["y"]); y1 = float(hasta["y"])
    W, H = lienzo["ancho"], lienzo["alto"]
    fw, fh = 4 * W, 4 * H
    dur = float(toma["duracion"])
    n = max(1, int(round(dur * fps)))
    izq, arriba = geo["izq"], geo["arriba"]
    dw, dh = geo["disp_w"], geo["disp_h"]

    tvar = f"on/{n - 1}" if n > 1 else "0"
    facil = expr_curva(curva, tvar)

    z = f"({e0}+({e1}-{e0})*{facil})"
    cx = f"({x0}+({x1}-{x0})*{facil})"
    cy = f"({y0}+({y1}-{y0})*{facil})"
    cxp = f"({izq}+({cx})*{dw})"
    cyp = f"({arriba}+({cy})*{dh})"
    xx = f"({cxp}-({fw})/(2*{z}))"
    yy = f"({cyp}-({fh})/(2*{z}))"
    return (f"zoompan=z='{z}':x='{xx}':y='{yy}':d={n}:s={W}x{H}:fps={fps}")


def _tamano_placa(ttf: str, texto: str, fontsize: int) -> tuple[int, int]:
    """Ancho y alto de la placa del rótulo en píxeles."""
    ancho_texto = medir_texto(ttf, texto, fontsize)
    margen_x = 26  # margen interior horizontal
    barra = 4      # raya latón a la izquierda
    alto = fontsize + 36  # 18 px arriba y abajo
    return int(round(ancho_texto)) + 2 * margen_x + barra + 6, alto


def _posicion_placa(posicion: str, placa_w: int, placa_h: int, W: int, H: int) -> tuple[int, int]:
    """Esquina superior izquierda de la placa (48 px desde los bordes)."""
    borde = 48
    if posicion == "arriba-izquierda":
        return borde, borde
    if posicion == "abajo-derecha":
        return W - borde - placa_w, H - borde - placa_h
    return borde, H - borde - placa_h  # abajo-izquierda (defecto)


def render_toma(i: int, toma: dict, guion_dir: Path, lienzo: dict, temp: Path,
                ttf: str, ffmpeg: str, ffprobe: str) -> tuple[str, dict]:
    """Renderiza una toma a un clip intermedio. Devuelve (ruta, meta)."""
    W, H = lienzo["ancho"], lienzo["alto"]
    fps = lienzo["fps"]
    fondo = lienzo.get("fondo", FONDO_POR_DEFECTO)
    enc = toma.get("encuadre", "contener")
    imagen = (guion_dir / toma["imagen"]).resolve()
    info = info_imagen(str(imagen), ffprobe)

    fw, fh = 4 * W, 4 * H
    geo = _geometria_encuadre(info["ancho"], info["alto"], fw, fh, enc)

    # preparación: escala + encuadre + resaltes
    if enc == "cubrir":
        prep = (f"scale={geo['w']}:{geo['h']}:flags=lanczos,"
                f"crop={fw}:{fh}:(in_w-{fw})/2:(in_h-{fh})/2")
    else:
        prep = (f"scale={geo['w']}:{geo['h']}:flags=lanczos,"
                f"pad={fw}:{fh}:{int(geo['izq'])}:{int(geo['arriba'])}:color={fondo}")

    for r in (toma.get("resaltes") or []):
        x = geo["izq"] + r["x"] * geo["disp_w"]
        y = geo["arriba"] + r["y"] * geo["disp_h"]
        w = r["ancho"] * geo["disp_w"]
        h = r["alto"] * geo["disp_h"]
        grosor = 12  # 3 px al lienzo × 4
        prep += f",drawbox=x={x:.0f}:y={y:.0f}:w={w:.0f}:h={h:.0f}:color={LATON}:t={grosor}"

    cadena = f"[0:v]{prep}[prep{i}];[prep{i}]{_cadena_zoompan(toma, lienzo, geo, fps)}"

    rot = toma.get("rotulo")
    n = max(1, int(round(float(toma["duracion"]) * fps)))
    dur_clip = n / fps
    if rot:
        texto = rot["texto"]
        fontsize = max(10, int(round(30 * W / 1600)))
        placa_w, placa_h = _tamano_placa(ttf, texto, fontsize)
        px, py = _posicion_placa(rot.get("posicion", "abajo-izquierda"), placa_w, placa_h, W, H)
        txtfile = temp / f"rotulo_{i}.txt"
        txtfile.write_text(texto, encoding="utf-8")
        a = float(rot.get("aparece", 0.0))
        b = float(rot.get("desaparece", float(toma["duracion"])))
        # rutas relativas a la carpeta temporal (evitan ':' de C: y el escape)
        font_rel = Path(ttf).name
        txt_rel = txtfile.name
        # capa RGBA con la placa: marino al 94 %, raya latón y texto
        capa = (
            f"color=c={MARINO}@0.94:s={placa_w}x{placa_h}:r={fps}:d={dur_clip:.6f},"
            f"drawbox=x=0:y=0:w=4:h={placa_h}:color={LATON}:t=fill,"
            f"drawtext=fontfile={font_rel}:textfile={txt_rel}:"
            f"x=30:y=(h-text_h)/2:fontcolor={PAPEL}:fontsize={fontsize}:expansion=none,"
            f"format=rgba,"
            f"fade=t=in:st={a:.3f}:d=0.3:alpha=1,"
            f"fade=t=out:st={max(a, b - 0.3):.3f}:d=0.3:alpha=1[rot{i}]"
        )
        # desplazamiento vertical de 12 px al entrar y salir
        desp = (f"12*clip(1-(t-{a})/0.3,0,1)-12*clip((t-({b}-0.3))/0.3,0,1)")
        overlay = (f"[clip{i}][rot{i}]overlay=x={px}:y='{py}+{desp}':"
                   f"enable='between(t,{a},{b})'")
        cadena += f",format=yuv420p[clip{i}];{capa};{overlay}[v{i}]"
    else:
        cadena += f",format=yuv420p[v{i}]"

    filtro = temp / f"filtro_{i}.txt"
    filtro.write_text(cadena, encoding="utf-8")
    salida = temp / f"clip_{i}.mp4"
    cmd = [ffmpeg, "-y", "-i", str(imagen), "-filter_complex", cadena,
           "-map", f"[v{i}]", "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0",
           "-pix_fmt", "yuv420p", "-an", str(salida)]
    _ejecutar(cmd, cwd=str(temp))
    return str(salida), {"n": n, "dur": float(toma["duracion"])}


def _construir_final(clips: list[str], tomas: list[dict], fps: int, temp: Path,
                     ffmpeg: str) -> str:
    """Une los clips con xfade y cierra el bucle fundiendo al primer cuadro."""
    # primer cuadro del primer clip, copiado sin re-codificar (bit a bit) y sostenido
    # durante el fundido de cierre para que el último cuadro coincida con el primero.
    cierre = duracion_transicion(tomas[-1])
    primer_mp4 = temp / "primer_cuadro.mp4"
    _ejecutar([ffmpeg, "-y", "-i", clips[0], "-frames:v", "1", "-c:v", "copy",
               str(primer_mp4)], cwd=str(temp))
    clip_cierre = temp / "cierre.mp4"
    if cierre > 0:
        n_cierre = max(1, int(round(cierre * fps)))
        _ejecutar([ffmpeg, "-y", "-stream_loop", str(n_cierre - 1), "-i", str(primer_mp4),
                   "-c:v", "copy", "-an", str(clip_cierre)], cwd=str(temp))

    entradas: list[str] = []
    for c in clips:
        entradas += ["-i", c]
    if cierre > 0:
        entradas += ["-i", str(clip_cierre)]

    # duraciones de las tomas
    durs = [float(t["duracion"]) for t in tomas]
    # offsets de xfade
    totales = [durs[0]]
    for k in range(1, len(durs)):
        totales.append(totales[-1] + durs[k] - duracion_transicion(tomas[k - 1]))

    filtro = []
    etiqueta = "[0:v]"
    n = len(clips)
    for k in range(1, n):
        f_prev = duracion_transicion(tomas[k - 1])
        offset = totales[k - 1] - f_prev
        filtro.append(f"{etiqueta}[{k}:v]xfade=transition=fade:duration={f_prev:.3f}:offset={offset:.3f}[x{k}]")
        etiqueta = f"[x{k}]"
    if cierre > 0:
        # el fundido de cierre consume los últimos `cierre` segundos de la última
        # toma y los funde hacia el primer cuadro: offset = D_cadena - 2·cierre.
        offset = totales[-1] - 2 * cierre
        filtro.append(f"{etiqueta}[{n}:v]xfade=transition=fade:duration={cierre:.3f}:offset={offset:.3f}[fin]")
        etiqueta = "[fin]"

    script = temp / "xfade.txt"
    script.write_text(";\n".join(filtro), encoding="utf-8")
    salida = temp / "concat.mkv"
    grafo = ";".join(filtro)
    cmd = [ffmpeg, "-y", *entradas, "-filter_complex", grafo,
           "-map", etiqueta, "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0",
           "-pix_fmt", "yuv420p", "-an", str(salida)]
    _ejecutar(cmd, cwd=str(temp))
    return str(salida)


def _encodear_mp4(entrada: str, salida: str, crf: int, fps: int, ffmpeg: str, dur: float) -> None:
    gop = max(2, int(round(2 * fps)))
    n = max(1, int(round(dur * fps)))
    # fuerza un cuadro clave en el último cuadro para que coincida con el primero
    # (ambos I-frame) y el bucle cierre sin salto.
    cmd = [ffmpeg, "-y", "-i", entrada, "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
           "-g", str(gop), "-force_key_frames", f"expr:gte(n,{n - 1})",
           "-movflags", "+faststart", "-pix_fmt", "yuv420p", "-an", salida]
    _ejecutar(cmd)


def _encodear_webm(entrada: str, salida: str, crf: int, ffmpeg: str) -> None:
    cmd = [ffmpeg, "-y", "-i", entrada, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(crf),
           "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p",
           "-an", salida]
    _ejecutar(cmd)


def _ajustar_peso(entrada: str, salida: str, crf_inicial: int, max_mb: float,
                  ffmpeg: str, dur: float, fps: int | None = None,
                  webm: bool = False) -> int:
    """Sube el CRF de 2 en 2 (hasta 4 reintentos) hasta caber en max_mb."""
    crf = crf_inicial
    for _ in range(5):
        if webm:
            _encodear_webm(entrada, salida, crf, ffmpeg)
        else:
            _encodear_mp4(entrada, salida, crf, fps, ffmpeg, dur)
        mb = os.path.getsize(salida) / (1024 * 1024)
        if mb <= max_mb:
            return crf
        crf += 2
    mb = os.path.getsize(salida) / (1024 * 1024)
    raise ErrorAnimacion(
        f"'{Path(salida).name}' sigue pesando {mb:.2f} MB (> {max_mb} MB) tras subir el CRF a {crf}. "
        "Prueba con menos tomas, menos zoom o 24 fps.")


def _cuadro_poster(clips: list[str], poster: dict, temp: Path, ffmpeg: str) -> str:
    """Extrae el cuadro del póster del clip correspondiente. Devuelve la ruta PNG."""
    toma = poster.get("toma", 0)
    segundo = float(poster.get("segundo", 0.0))
    clip = clips[toma]
    png = temp / "poster_cuadro.png"
    cmd = [ffmpeg, "-y", "-ss", f"{segundo:.3f}", "-i", clip, "-frames:v", "1", str(png)]
    _ejecutar(cmd, cwd=str(temp))
    return str(png)


def render(guion: dict, guion_dir: Path, args: argparse.Namespace, raiz: Path) -> dict:
    """Renderiza según las opciones. Devuelve un dict con las cifras para el informe."""
    ffmpeg, ffprobe = hallar_ffmpeg()
    # comprobar ffmpeg disponible
    _ejecutar([ffmpeg, "-version"])

    lienzo = dict(LIENZO_POR_DEFECTO)
    lienzo.update(guion.get("lienzo") or {})
    salida_cfg = dict(SALIDA_POR_DEFECTO)
    salida_cfg.update(guion.get("salida") or {})
    slug = guion["slug"]

    if args.salida:
        destino = Path(args.salida)
        if not destino.is_absolute():
            destino = (Path.cwd() / destino).resolve()
    else:
        destino = raiz / "docs" / "media" / slug
    destino.mkdir(parents=True, exist_ok=True)
    final_mp4 = destino / ("_borrador.mp4" if args.borrador else "animacion.mp4")

    if args.borrador:
        lienzo = {"ancho": 800, "alto": 500, "fps": 15, "fondo": lienzo["fondo"]}

    temp = _crear_temp()
    resultado = {"destino": str(destino), "temp": str(temp), "borrador": bool(args.borrador)}
    try:
        ttf, aviso = preparar_fuente(temp, raiz)
        if aviso:
            print(f"aviso: {aviso}")

        # póster primero en --solo-poster: render solo la toma del póster
        poster = guion.get("poster") or {"toma": 0, "segundo": 0.0}

        if args.solo_poster:
            tomas_necesarias = {poster.get("toma", 0)}
            clips: dict[int, str] = {}
            for i in tomas_necesarias:
                clips[i], _ = render_toma(i, guion["tomas"][i], guion_dir, lienzo, temp, ttf, ffmpeg, ffprobe)
            orden = sorted(clips)
            lista_clips = [clips[i] for i in orden]
            # aquí solo se renderizó la toma del póster: es la única de la lista
            cuadro = _cuadro_poster(lista_clips, {**poster, "toma": 0}, temp, ffmpeg)
            _generar_poster_og(cuadro, guion, lienzo, destino, temp, ffmpeg, poster)
            resultado["modo"] = "solo-poster"
            return resultado

        # render de todas las tomas
        lista_clips: list[str] = []
        metas = []
        for i, toma in enumerate(guion["tomas"]):
            ruta, meta = render_toma(i, toma, guion_dir, lienzo, temp, ttf, ffmpeg, ffprobe)
            lista_clips.append(ruta)
            metas.append(meta)

        concat = _construir_final(lista_clips, guion["tomas"], int(lienzo["fps"]), temp, ffmpeg)
        dur_total = duracion_total(guion)

        if args.borrador:
            crf = _ajustar_peso(concat, str(final_mp4), int(salida_cfg["crf_mp4"]),
                                float(salida_cfg["max_mb"]), ffmpeg, dur_total,
                                fps=int(lienzo["fps"]))
            resultado["modo"] = "borrador"
            resultado["crf_mp4"] = crf
            resultado["archivos"] = [str(final_mp4)]
            return resultado

        # render final: mp4 + webm + póster + og
        crf_mp4 = _ajustar_peso(concat, str(destino / "animacion.mp4"),
                                int(salida_cfg["crf_mp4"]), float(salida_cfg["max_mb"]),
                                ffmpeg, dur_total, fps=int(lienzo["fps"]))
        crf_webm = _ajustar_peso(concat, str(destino / "animacion.webm"),
                                 int(salida_cfg["crf_webm"]), float(salida_cfg["max_mb"]),
                                 ffmpeg, dur_total, webm=True)

        cuadro = _cuadro_poster(lista_clips, poster, temp, ffmpeg)
        _generar_poster_og(cuadro, guion, lienzo, destino, temp, ffmpeg, poster)

        resultado["modo"] = "final"
        resultado["crf_mp4"] = crf_mp4
        resultado["crf_webm"] = crf_webm
        resultado["archivos"] = [str(destino / "animacion.mp4"), str(destino / "animacion.webm"),
                                 str(destino / "poster.webp"), str(destino / "og.png")]
        resultado["lienzo"] = dict(lienzo)
        resultado["duracion_total"] = duracion_total(guion)
        return resultado
    finally:
        if not args.conservar:
            shutil.rmtree(temp, ignore_errors=True)
        else:
            print(f"conservando temporales en {temp}")


def _generar_poster_og(cuadro: str, guion: dict, lienzo: dict, destino: Path,
                       temp: Path, ffmpeg: str, poster: dict) -> None:
    W, H = lienzo["ancho"], lienzo["alto"]
    # póster webp 1600×1000 (calidad 82). «-q:v» y no «-quality»: hay versiones de ffmpeg que
    # ignoran la segunda y dejan el póster borroso
    _ejecutar([ffmpeg, "-y", "-i", cuadro, "-vf", f"scale={W}:{H}:flags=lanczos",
               "-c:v", "libwebp", "-q:v", "82", str(destino / "poster.webp")], cwd=str(temp))

    # og.png 1200×630: recorte al centro del póster (o recorte 'og' del guion)
    og = guion.get("og")
    if isinstance(og, dict):
        ot = og.get("toma", 0)
        os_ = float(og.get("segundo", 0.0))
        ox = float(og.get("x", 0.5))
        oy = float(og.get("y", 0.5))
        # se recorta 1200×630 centrado en (x, y) de la toma indicada
        _ejecutar([ffmpeg, "-y", "-ss", f"{os_:.3f}", "-i", cuadro,
                   "-vf", f"crop=1200:630:{max(0, int(W * ox) - 600)}:{max(0, int(H * oy) - 315)}",
                   "-c:v", "png", str(destino / "og.png")], cwd=str(temp))
        return
    # recorte central del póster: 1600×840 -> 1200×630
    _ejecutar([ffmpeg, "-y", "-i", cuadro,
               "-vf", "scale=1600:1000:flags=lanczos,crop=1600:840:0:80,scale=1200:630:flags=lanczos",
               "-c:v", "png", str(destino / "og.png")], cwd=str(temp))


def _tabla_final(resultado: dict, guion: dict, ffprobe: str) -> None:
    print()
    print("| Archivo | Duración | Resolución | CRF | Peso |")
    print("|---|---|---|---|---|")
    for archivo in resultado.get("archivos", []):
        nombre = Path(archivo).name
        if nombre.endswith((".mp4", ".webm")):
            info = info_video(archivo, ffprobe)
            crf = resultado.get("crf_mp4") if nombre.endswith(".mp4") else resultado.get("crf_webm")
            print(f"| {nombre} | {info['duracion']:.2f} s | {info['ancho']}×{info['alto']} | "
                  f"{crf} | {os.path.getsize(archivo):,} B |")
        else:
            print(f"| {nombre} | — | — | — | {os.path.getsize(archivo):,} B |")


# ---------------------------------------------------------------- CLI
def _parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Genera la animación en bucle de un caso a partir de capturas y un guion JSON.")
    ap.add_argument("guion", help="ruta a proyectos/<slug>/animacion/guion.json")
    ap.add_argument("--borrador", action="store_true", help="render rápido 800×500 a 15 fps (solo mp4).")
    ap.add_argument("--solo-poster", action="store_true", help="solo poster.webp y og.png.")
    ap.add_argument("--comprobar", action="store_true", help="valida el guion y las imágenes sin renderizar.")
    ap.add_argument("--salida", metavar="CARPETA", help="carpeta de salida (por defecto docs/media/<slug>/).")
    ap.add_argument("--conservar", action="store_true", help="no borra la carpeta temporal.")
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = _parse_args(argv)
    guion_path = Path(args.guion)
    if not guion_path.is_file():
        print(f"ERROR: no existe el guion '{args.guion}'.", file=sys.stderr)
        return 1
    try:
        guion = json.loads(guion_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: el guion no es JSON válido: {exc}", file=sys.stderr)
        return 1

    guion_dir = guion_path.resolve().parent
    raiz = _raiz(guion_dir)

    errores = validar(guion, guion_dir)
    if not errores:
        _, ffprobe = hallar_ffmpeg()
        errores += validar_imagenes(guion, guion_dir, ffprobe)

    if errores:
        for e in errores:
            print(f"✗ {e}")
        print(f"\n{len(errores)} error(es). Corrige el guion y vuelve a ejecutar.")
        return 1

    if args.comprobar:
        print("✓ El guion es válido: "
              f"{len(guion['tomas'])} tomas, {duracion_total(guion):.2f} s, "
              f"{guion['lienzo'].get('ancho', 1600)}×{guion['lienzo'].get('alto', 1000)} "
              f"a {guion['lienzo'].get('fps', 30)} fps.")
        return 0

    _, ffprobe = hallar_ffmpeg()
    resultado = render(guion, guion_dir, args, raiz)
    _tabla_final(resultado, guion, ffprobe)
    print(f"\nListo. Salidas en {resultado['destino']}")
    return 0


def _raiz(guion_dir: Path) -> Path:
    """Raíz del sitio: dos niveles por encima de proyectos/<slug>/animacion."""
    # guion_dir = .../proyectos/<slug>/animacion  →  raíz = .../
    return guion_dir.parent.parent.parent


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ErrorAnimacion as exc:
        print(f"✗ {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\ninterrumpido.", file=sys.stderr)
        sys.exit(130)
