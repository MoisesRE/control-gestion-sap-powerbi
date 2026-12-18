"""Auditoria minima de lo que publica git.

Los datos del proyecto son simulados, de modo que ya no hay nada que filtrar
dentro de los datos. El riesgo que queda es otro: el Excel real sigue en el
disco de quien trabaja aqui (fuera del repositorio, en `proyectos/datos/`), y un
nombre real -- un centro de coste, un documento, una taxonomia interna --
escrito a mano en la web, en un comentario o en una descripcion del modelo se
publicaria igual que si estuviera en una tabla.

Este script busca, en **todo el texto que git publicaria**, los terminos de una
lista local que git ignora:

    herramientas/terminos_prohibidos.txt     (uno por linea; `#` comenta)

La lista no se versiona porque seria la fuga misma. Se genero una vez desde el
mapa de reversion de la anonimizacion antiguo, antes de borrarlo; si falta, hay
que reconstruirla con los nombres reales que no pueden aparecer.

Ademas exige que **todo fichero publicable este cubierto**: el recorrido sale de
`git ls-files` y no de una lista de carpetas escrita a mano, asi que ningun
fichero de texto queda fuera, y un binario solo pasa si su extension esta en
`BINARIOS_PERMITIDOS` (imagenes y fuentes, que no contienen texto buscable).
Un binario nuevo hace fallar la auditoria hasta que alguien decida que es
inofensivo.

Por ultimo comprueba que ninguna particion del modelo de Power BI lea fuera de
los esquemas `core`, `pl` y `qa` de la base.

    python herramientas/auditar.py

Devuelve 1 si encuentra algo, para encadenarlo antes de publicar.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TERMINOS = RAIZ / "herramientas" / "terminos_prohibidos.txt"
MODELOS = (
    RAIZ / "proyectos" / "pl-sap-costes" / "powerbi" / "ResultadoFinanciero.SemanticModel",
)
ESQUEMAS_AUDITADOS = ("core", "pl", "qa")

#: Binarios que se publican y no tienen texto que buscar. El Excel simulado se
#: nombra por ruta exacta: cualquier otro libro seria un dato de origen.
BINARIOS_PERMITIDOS = (".png", ".ico", ".woff", ".woff2")
BINARIOS_POR_RUTA = ("proyectos/pl-sap-costes/datos/fuente_simulada.xlsx",)

sys.path.insert(0, str(RAIZ / "proyectos" / "pl-sap-costes" / "src"))

from finanzas_etl.logging_setup import configurar, logger  # noqa: E402

log = logger("auditar_publicable")


def ficheros_que_git_publicara() -> list[Path]:
    """Lo versionado mas lo nuevo no ignorado, que es lo que un push subiria."""
    salida = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=RAIZ, capture_output=True, text=True, check=True,
    ).stdout
    rutas = [RAIZ / nombre for nombre in salida.split("\0") if nombre]
    return sorted(p for p in rutas if p.is_file())


def leer_terminos(ruta: Path = TERMINOS) -> list[str]:
    terminos = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            terminos.append(linea)
    return terminos


def es_binario(ruta: Path) -> bool:
    """Heuristica de git: un byte nulo en la cabecera."""
    with ruta.open("rb") as f:
        return b"\0" in f.read(8192)


def clasificar(ficheros: list[Path]) -> tuple[list[Path], list[str]]:
    """Separa el texto auditable de los binarios sin permiso (que fallan)."""
    texto, sin_cubrir = [], []
    for ruta in ficheros:
        relativa = ruta.relative_to(RAIZ).as_posix()
        if not es_binario(ruta):
            texto.append(ruta)
        elif relativa in BINARIOS_POR_RUTA or ruta.suffix.lower() in BINARIOS_PERMITIDOS:
            continue
        else:
            sin_cubrir.append(relativa)
    return texto, sin_cubrir


def buscar_terminos(texto: list[Path], terminos: list[str]) -> list[str]:
    """Cada aparicion de un termino prohibido, como `ruta:linea`.

    Primero se busca sobre todo el texto concatenado y solo se localizan fichero
    y linea de los pocos terminos que aparecen: asi no se recorre cada fichero
    una vez por termino.
    """
    contenidos = {p: p.read_text(encoding="utf-8", errors="replace") for p in texto}
    todo = "\n".join(contenidos.values())
    fugas = []
    for termino in terminos:
        if termino not in todo:
            continue
        for ruta, contenido in contenidos.items():
            for numero, linea in enumerate(contenido.splitlines(), start=1):
                if termino in linea:
                    fugas.append(f"{ruta.relative_to(RAIZ).as_posix()}:{numero}: {termino!r}")
    return fugas


def auditar_origenes(modelo: Path) -> list[str]:
    """Ninguna particion del modelo lee fuera de los esquemas auditados."""
    sospechosas = []
    patron = re.compile(r"\b(?:from|join)\s+([a-zA-Z_][\w.]*)", re.IGNORECASE)
    for tmdl in sorted((modelo / "definition" / "tables").glob("*.tmdl")):
        texto = tmdl.read_text(encoding="utf-8")
        for consulta in re.findall(r'\[Query="(.+?)"\]\)', texto, re.S):
            for referencia in patron.findall(consulta):
                esquema = referencia.split(".")[0] if "." in referencia else ""
                if esquema not in ESQUEMAS_AUDITADOS:
                    sospechosas.append(
                        f"{tmdl.stem}: la consulta lee de {referencia!r}, fuera de "
                        f"los esquemas auditados {ESQUEMAS_AUDITADOS}"
                    )
    return sospechosas


def main() -> int:
    configurar()

    if not TERMINOS.is_file():
        log.error(
            "falta %s. Es la lista local de nombres reales que no pueden publicarse "
            "(uno por linea) y git la ignora a proposito: sin ella la auditoria no "
            "tiene contra que comparar.",
            TERMINOS.relative_to(RAIZ),
        )
        return 1
    terminos = leer_terminos()
    if not terminos:
        log.error("%s esta vacia: la auditoria no demostraria nada", TERMINOS.name)
        return 1

    ficheros = ficheros_que_git_publicara()
    if TERMINOS in ficheros:
        log.error("git publicaria %s: la lista de terminos prohibidos es la fuga", TERMINOS.name)
        return 1

    texto, sin_cubrir = clasificar(ficheros)
    fugas = buscar_terminos(texto, terminos)
    origenes = [aviso for m in MODELOS for aviso in auditar_origenes(m)]

    for fuga in fugas:
        log.error("FUGA %s", fuga)
    for aviso in origenes:
        log.error("ORIGEN NO AUDITADO %s", aviso)
    for ruta in sin_cubrir:
        log.error(
            "sin auditar: %s es un binario que la auditoria no puede leer. Si es "
            "inofensivo, anadir su extension a BINARIOS_PERMITIDOS.",
            ruta,
        )

    if fugas or origenes or sin_cubrir:
        log.error(
            "AUDITORIA FALLIDA: %d terminos prohibidos en el texto, %d origenes fuera "
            "de los esquemas auditados y %d binarios sin cubrir. No publicar.",
            len(fugas), len(origenes), len(sin_cubrir),
        )
        return 1

    log.info(
        "auditoria superada: %d ficheros de texto, %d terminos, ninguna aparicion",
        len(texto), len(terminos),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
