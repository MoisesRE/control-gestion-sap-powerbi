#!/usr/bin/env python3
"""Revisa que ningún archivo publicable contenga términos de la lista privada.

    python herramientas/revisar_terminos.py                  # revisa docs/
    python herramientas/revisar_terminos.py docs/datos/<slug> docs/proyectos/<slug> proyectos/<slug>
    python herramientas/revisar_terminos.py --lista RUTA ...  # otra lista
    python herramientas/revisar_terminos.py --archivos-de LISTA.txt  # rutas (relativas a sitio/), una por línea

La lista NO está en este repositorio: por defecto se busca en
../_plan_portafolio/privado/terminos_prohibidos.txt (o en la variable de entorno
PORTAFOLIO_TERMINOS). Si no se encuentra, el script falla: nunca da un falso «limpio».

Reglas (las mismas de la cabecera de la lista):
  * Se compara sin mayúsculas ni tildes y como palabra completa: el término no puede ir
    pegado a una letra o a un dígito.
  * [identificadores]: números completos (no se cortan 1.234.567 ni 12,5).
  * [empleadores]: permitidos solo en docs/cv/ y dentro del elemento HTML con
    data-auditoria="trayectoria".
  * [genericos]: solo avisan; el resto bloquea.
  * También se revisan los nombres de archivos y carpetas.
  * Las bibliotecas de terceros listadas con su hash oficial (TERCEROS_VERIFICADOS) se
    revisan solo por nombre.
  * Los comprimidos (.zip, .gz, .7z, .rar…) NO se revisan por dentro: cada uno sale como
    AVISO para que se descomprima y se revise su contenido aparte.

La salida nunca muestra el término: solo ruta:línea:columna, la sección y su longitud.
Sale con 0 si no hay hallazgos que bloqueen, 1 si los hay y 2 si falta la lista.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LISTA_POR_DEFECTO = RAIZ.parent / "_plan_portafolio" / "privado" / "terminos_prohibidos.txt"

BINARIOS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".bmp", ".tif", ".tiff",
    ".mp4", ".webm", ".mov", ".mp3", ".wav", ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".pdf", ".zip", ".gz", ".7z", ".rar", ".pbix", ".pbit", ".abf", ".xlsx", ".xls", ".docx",
    ".pptx", ".parquet", ".db", ".sqlite", ".exe", ".dll", ".pyc",
}
COMPRIMIDOS = {".zip", ".gz", ".tgz", ".7z", ".rar", ".bz2", ".xz", ".tar"}
CARPETAS_OMITIDAS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
# Bibliotecas de terceros sin cambios: su contenido se omite solo si el hash coincide con el oficial
# (coincidencias de palabras sueltas en código ajeno no son una fuga). Si el archivo cambia, se revisa.
TERCEROS_VERIFICADOS = {
    "echarts-5.6.0.min.js": "bf4a223524e40b77c304bec67e1222cf551f14880cf42c69dc046558e11c07b1",
}
SECCIONES_AVISO = {"genericos"}
TOKEN = re.compile(r"[^\W_]+")
NUMERO = re.compile(r"(?<!\d)(?<!\d[.,])\d+(?!\d)(?![.,]\d)")
TRAYECTORIA = re.compile(r"data-auditoria\s*=\s*[\"']trayectoria[\"']")


def normalizar_caracter(c: str) -> str:
    d = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x))
    d = d.lower()
    return d if len(d) == 1 else c.lower() if len(c.lower()) == 1 else c


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, conservando la longitud (columna = posición original)."""
    return "".join(normalizar_caracter(c) for c in texto)


def leer_lista(ruta: Path) -> dict[str, object]:
    secciones: dict[str, list[str]] = {}
    actual = None
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            m = re.fullmatch(r"\[([a-z_]+)\]", linea)
            if m:
                actual = m.group(1)
                secciones.setdefault(actual, [])
                continue
            if actual:
                secciones[actual].append(linea)

    indice: dict[str, dict[str, list[tuple[str, ...]]]] = {}
    identificadores: set[str] = set()
    for seccion, terminos in secciones.items():
        if seccion == "identificadores":
            identificadores.update(t for t in terminos if t.isdigit())
            continue
        porprimero: dict[str, set[tuple[str, ...]]] = {}
        for t in terminos:
            tokens = tuple(TOKEN.findall(normalizar(t)))
            if tokens:
                porprimero.setdefault(tokens[0], set()).add(tokens)
        indice[seccion] = {k: sorted(v) for k, v in porprimero.items()}
    return {"indice": indice, "identificadores": identificadores, "conteo": {k: len(v) for k, v in secciones.items()}}


def rangos_trayectoria(texto: str) -> list[tuple[int, int]]:
    """Rangos de caracteres del elemento (y sus hijos) que lleva data-auditoria="trayectoria"."""
    rangos = []
    for m in TRAYECTORIA.finditer(texto):
        inicio = texto.rfind("<", 0, m.start())
        nombre = re.match(r"<([a-zA-Z][a-zA-Z0-9-]*)", texto[inicio:])
        if inicio < 0 or not nombre:
            continue
        etiqueta = nombre.group(1).lower()
        patron = re.compile(r"<(/?)" + re.escape(etiqueta) + r"(?=[\s>/])", re.IGNORECASE)
        nivel, fin = 0, len(texto)
        for t in patron.finditer(texto, inicio):
            nivel += -1 if t.group(1) else 1
            if nivel == 0:
                fin = texto.find(">", t.end()) + 1 or len(texto)
                break
        rangos.append((inicio, fin))
    return rangos


def buscar_en_linea(linea_norm: str, lista: dict, saltar_identificadores: bool = False):
    """Devuelve (columna, sección, longitud) de cada término de la lista en la línea."""
    hallazgos = []
    tokens = [(m.group(0), m.start(), m.end()) for m in TOKEN.finditer(linea_norm)]
    palabras = [t[0] for t in tokens]
    for seccion, porprimero in lista["indice"].items():
        for i, palabra in enumerate(palabras):
            for candidato in porprimero.get(palabra, ()):
                n = len(candidato)
                if tuple(palabras[i:i + n]) == candidato:
                    hallazgos.append((tokens[i][1], seccion, tokens[i + n - 1][2] - tokens[i][1]))
    if not saltar_identificadores and lista["identificadores"]:
        for m in NUMERO.finditer(linea_norm):
            if 6 <= len(m.group(0)) <= 22 and m.group(0) in lista["identificadores"]:
                hallazgos.append((m.start(), "identificadores", len(m.group(0))))
    return hallazgos


def codificacion(ruta: Path) -> str:
    """utf-8 si el archivo lo es (se prueba por bloques, sin cargarlo entero); si no, cp1252."""
    with ruta.open("rb") as f:
        decodificador = __import__("codecs").getincrementaldecoder("utf-8")()
        try:
            for bloque in iter(lambda: f.read(1 << 20), b""):
                decodificador.decode(bloque)
            decodificador.decode(b"", final=True)
            return "utf-8"
        except UnicodeDecodeError:
            return "cp1252"


def leer_texto(ruta: Path) -> str:
    # newline="" para que las posiciones coincidan con las de lineas() (archivos con CRLF)
    with ruta.open(encoding=codificacion(ruta), errors="replace", newline="") as f:
        return f.read()


def lineas(ruta: Path):
    """Línea a línea, para que los CSV grandes no se carguen enteros en memoria."""
    with ruta.open(encoding=codificacion(ruta), errors="replace", newline="") as f:
        yield from f


def es_binario(ruta: Path) -> bool:
    if ruta.suffix.lower() in BINARIOS:
        return True
    with ruta.open("rb") as f:
        return b"\0" in f.read(8192)


def archivos(rutas: list[Path]):
    """(archivo, nombre que se revisa): la carpeta pedida y lo que cuelga de ella, no la ruta absoluta."""
    for r in rutas:
        if r.is_file():
            yield r, r.name
        elif r.is_dir():
            base = r.resolve().parent
            for dirpath, dirnames, filenames in os.walk(r):
                dirnames[:] = sorted(d for d in dirnames if d not in CARPETAS_OMITIDAS)
                for f in sorted(filenames):
                    archivo = Path(dirpath) / f
                    yield archivo, archivo.resolve().relative_to(base).as_posix()


def relativa(ruta: Path) -> str:
    try:
        return ruta.resolve().relative_to(RAIZ.parent).as_posix()
    except ValueError:
        return ruta.as_posix()


def permite_empleadores(ruta: Path) -> bool:
    partes = [p.lower() for p in ruta.resolve().parts]
    return any(partes[i] == "docs" and i + 1 < len(partes) and partes[i + 1] == "cv" for i in range(len(partes)))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Revisa archivos contra la lista privada de términos (sin mostrarlos).")
    ap.add_argument("rutas", nargs="*", help="archivos o carpetas (por defecto, docs/)")
    ap.add_argument("--lista", help="ruta a terminos_prohibidos.txt")
    ap.add_argument("--archivos-de", metavar="LISTA",
                    help="archivo de texto con rutas relativas a sitio/, una por línea (lo usa auditar.py); "
                         "el nombre que se revisa es la ruta relativa completa")
    args = ap.parse_args()

    ruta_lista = Path(args.lista or os.environ.get("PORTAFOLIO_TERMINOS") or LISTA_POR_DEFECTO)
    if not ruta_lista.is_file():
        print(f"ERROR: no encuentro la lista privada de términos ({ruta_lista}).")
        print("       Indícala con --lista o con la variable PORTAFOLIO_TERMINOS. Sin lista no hay revisión.")
        return 2
    lista = leer_lista(ruta_lista)
    if not lista["indice"].get("prohibidos") or not lista["identificadores"]:
        print("ERROR: la lista no tiene las secciones [prohibidos] e [identificadores]; revisa el archivo.")
        return 2

    explicitos: list[tuple[Path, str]] = []
    if args.archivos_de:
        for linea in Path(args.archivos_de).read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea:
                explicitos.append((RAIZ / linea, linea))
    rutas = [Path(r) for r in args.rutas] or ([] if explicitos else [RAIZ / "docs"])
    faltan = [r for r in rutas if not r.exists()] + [a for a, _ in explicitos if not a.is_file()]
    for r in faltan:
        print(f"ERROR: no existe {r}")
    if faltan:
        return 2

    bloqueos, avisos, revisados, binarios, terceros, comprimidos = 0, 0, 0, 0, 0, 0
    por_seccion: dict[str, int] = {}

    def reportar(donde: str, seccion: str, longitud: int, extra: str = ""):
        nonlocal bloqueos, avisos
        nivel = "AVISO " if seccion in SECCIONES_AVISO else "BLOQUEA"
        if seccion in SECCIONES_AVISO:
            avisos += 1
        else:
            bloqueos += 1
        por_seccion[seccion] = por_seccion.get(seccion, 0) + 1
        print(f"  {nivel} {donde} [{seccion}] (longitud {longitud}){extra}")

    for archivo, nombre in list(archivos(rutas)) + explicitos:
        rel = relativa(archivo)
        # 1. El nombre del archivo y de sus carpetas (desde la carpeta pedida)
        for col, seccion, largo in buscar_en_linea(normalizar(nombre), lista, saltar_identificadores=False):
            if seccion == "empleadores" and permite_empleadores(archivo):
                continue
            reportar(f"{rel}:0:0", seccion, largo, f" en el nombre del archivo o carpeta (columna {col + 1} de la ruta revisada)")
        # 2. El contenido
        if archivo.suffix.lower() in COMPRIMIDOS:
            comprimidos += 1
            avisos += 1
            print(f"  AVISO  {rel}: comprimido, su contenido NO se revisa; descomprímelo y revisa los archivos de dentro")
            continue
        if es_binario(archivo):
            binarios += 1
            continue
        if archivo.name in TERCEROS_VERIFICADOS and TERCEROS_VERIFICADOS[archivo.name] == hashlib.sha256(archivo.read_bytes()).hexdigest():
            terceros += 1
            continue
        revisados += 1
        permitidos = permite_empleadores(archivo)
        rangos = []
        if archivo.suffix.lower() in {".html", ".htm"}:
            rangos = rangos_trayectoria(leer_texto(archivo))
        desplazamiento = 0
        for numero, linea in enumerate(lineas(archivo), start=1):
            for col, seccion, largo in buscar_en_linea(normalizar(linea), lista):
                if seccion == "empleadores":
                    pos = desplazamiento + col
                    if permitidos or any(a <= pos < b for a, b in rangos):
                        continue
                reportar(f"{rel}:{numero}:{col + 1}", seccion, largo)
            desplazamiento += len(linea)

    resumen = ", ".join(f"{k}: {v}" for k, v in sorted(por_seccion.items())) or "ninguno"
    print(f"\nRevisados {revisados} archivos de texto ({binarios} binarios, {comprimidos} comprimidos y {terceros} de terceros verificados, solo por nombre). Hallazgos: {resumen}.")
    if bloqueos:
        print(f"✗ {bloqueos} hallazgo(s) que bloquean la publicación. Abre cada ruta:línea:columna y reemplaza el término por uno ficticio.")
        return 1
    print("✓ Sin términos prohibidos" + (f" ({avisos} aviso(s): términos genéricos o comprimidos sin revisar por dentro; revísalos)." if avisos else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
