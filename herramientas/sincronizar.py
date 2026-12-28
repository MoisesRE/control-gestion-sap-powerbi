"""Copia el código curado de cada proyecto a sitio/proyectos/<slug>/ (PLAN §4).

Lista blanca por proyecto (qué carpetas y archivos entran) más exclusiones globales
(nunca: .env, _original/, .pbi/, *.pbix, *.abf, datos crudos, verificar_confidencialidad.py…).
Los datos de origen solo entran si están revisados y nombrados uno a uno en «datos_revisados».
Borra lo que copió antes y vuelve a copiar; lo que ya está en proyectos/<slug>/animacion/
(guion de la animación) se mantiene.

Sustituciones: algunos textos del código fuente (nombres de líneas del P&L, comentarios)
coinciden con la lista privada de términos. Se reemplazan en la copia con las reglas de
_plan_portafolio/sustituciones_codigo.json (fuera del repo, porque nombra esos términos;
otra ruta con la variable SUSTITUCIONES_CODIGO). Luego, auditar.py comprueba el resultado.

Uso:  python herramientas/sincronizar.py [slug ...] [--simular]
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
from pathlib import Path

SITIO = Path(__file__).resolve().parents[1]
PORTAFOLIO = SITIO.parent
SUSTITUCIONES = Path(os.environ.get("SUSTITUCIONES_CODIGO",
                                    PORTAFOLIO / "_plan_portafolio" / "sustituciones_codigo.json"))
TEXTO = {".sql", ".py", ".ps1", ".js", ".md", ".txt", ".toml", ".json", ".tmdl", ".dax",
         ".pbip", ".pbir", ".pbism", ".svg", ".csv"}

# Por proyecto: carpeta fuente y entradas de primer nivel que se copian (archivo o carpeta),
# más exclusiones propias (patrones sobre la ruta relativa a la fuente).
PROYECTOS = {
    "planeamiento-estrategico": {
        "fuente": "planeamiento_estrategico",
        "incluir": ["README.md", "sql", "scripts", "powerbi", "plantilla_csv", "docs"],
        "excluir": ["docs/control_confidencialidad.md"],
        "datos_revisados": [
            "data/anonimizado/avance_iniciativas.csv", "data/anonimizado/gantt_seguimiento.csv",
            "data/anonimizado/indicadores.csv", "data/anonimizado/iniciativas.csv",
            "data/anonimizado/metas_mensuales.csv",
        ],
    },
    "pl-centros-de-coste": {
        "fuente": "PL-sap-costes",
        "incluir": ["README.md", "pyproject.toml", "sql_server", "scripts", "src", "tests",
                    "powerbi", "plantilla_csv"],
        "excluir": [],
        # El Excel no se copia: scripts/generar_excel.py lo rehace desde el catálogo
        "datos_revisados": [
            "datos/catalogo/centro.csv", "datos/catalogo/cuenta.csv",
            "datos/catalogo/escenario.csv", "datos/catalogo/tiempo.csv",
        ],
    },
    "resultados-comerciales": {
        "fuente": "reporte_de_resultados",
        "incluir": ["README.md", "sql", "etl", "scripts", "powerbi", "plantilla_csv", "docs"],
        # Sin «datos_revisados»: sus CSV de origen no se publican (lo explica su README)
        # El ETL 01–04 lee el .pbix original y la clave de anonimización: no se publica
        "excluir": ["docs/INFORME_EJECUCION.md", "etl/01_*", "etl/02_*", "etl/03_*", "etl/04_*"],
    },
    "balanced-scorecard": {
        "fuente": "balanced_scorecard",
        "incluir": ["README.md", "sql", "scripts", "powerbi", "plantilla_csv", "docs"],
        "excluir": ["docs/control_confidencialidad.md"],
        # Datos 100 % sintéticos: los crea scripts/generar_datos.py
        "datos_revisados": [f"data/{n}.csv" for n in (
            "avance_iniciativas", "capital_trabajo", "estados", "indicador_unidad", "indicadores",
            "indicadores_medidos", "iniciativa_indicador", "iniciativas", "metas", "objetivos",
            "operacion", "perspectivas", "responsables", "resultados", "unidades",
            "ventas_apertura", "ventas_historicas")],
    },
    "costeo-abc": {
        "fuente": "distribucion_de_costos",
        # Sin «datos_revisados»: los CSV
        # por documento no se publican, solo agregados mensuales (lo explica su README)
        "incluir": ["README.md", "sql", "scripts", "tools", "powerbi", "plantilla_csv", "docs", "img"],
        "excluir": [],
    },
}

# Se conservan en el destino (no los genera este script)
CONSERVAR = {"animacion"}

# Solo estas extensiones (texto del proyecto e imágenes de documentación)
EXTENSIONES = {
    ".sql", ".py", ".ps1", ".js", ".md", ".txt", ".toml", ".json", ".tmdl", ".dax",
    ".pbip", ".pbir", ".pbism", ".platform", ".png", ".svg", ".jpg", ".webp",
}
NOMBRES_SIN_EXTENSION = {".platform", ".gitignore"}

# Nunca, aunque estén dentro de una carpeta incluida
EXCLUIR_SIEMPRE = [
    "*.pbix", "*.pbit", "*.abf", ".env", ".env.*", "*.csv", "*.csv.gz", "*.gz", "*.zip",
    "*.xlsx", "*.xls", "*.parquet", "localSettings.json", "cache.abf",
    "verificar_confidencialidad.py", "PLAN_TRABAJO_*", "GUIA_OPENCODE.md",
]
CARPETAS_PROHIBIDAS = {
    ".pbi", "_original", "__pycache__", ".pytest_cache", ".ruff_cache", ".git", ".opencode",
    "sesiones", "datos", "data", "node_modules", ".venv", "venv",
}


def excluido(rel: Path, extra: list[str]) -> str | None:
    partes = rel.parts
    for p in partes[:-1]:
        if p in CARPETAS_PROHIBIDAS or p.startswith("_privado"):
            return f"carpeta {p}"
    nombre = partes[-1]
    if nombre.startswith("_privado"):
        return "_privado"
    for pat in EXCLUIR_SIEMPRE:
        if fnmatch.fnmatch(nombre, pat):
            return pat
    for pat in extra:
        if fnmatch.fnmatch(rel.as_posix(), pat):
            return pat
    if nombre not in NOMBRES_SIN_EXTENSION and Path(nombre).suffix.lower() not in EXTENSIONES:
        return f"extensión {Path(nombre).suffix or '(ninguna)'}"
    return None


def cargar_sustituciones() -> dict[str, list[tuple[re.Pattern, str]]]:
    if not SUSTITUCIONES.is_file():
        print(f"  AVISO  no existe {SUSTITUCIONES}: se copia sin sustituciones")
        return {}
    datos = json.loads(SUSTITUCIONES.read_text(encoding="utf-8"))
    return {k: [(re.compile(a), b) for a, b in v] for k, v in datos.items() if not k.startswith("_")}


def sincronizar(slug: str, simular: bool, reglas: list) -> tuple[int, int]:
    cfg = PROYECTOS[slug]
    fuente = PORTAFOLIO / cfg["fuente"]
    destino = SITIO / "proyectos" / slug
    if not fuente.is_dir():
        sys.exit(f"No existe la fuente {fuente}")

    archivos: list[Path] = []
    for entrada in cfg["incluir"]:
        p = fuente / entrada
        if p.is_file():
            archivos.append(p)
        elif p.is_dir():
            archivos += [f for f in p.rglob("*") if f.is_file()]
        else:
            print(f"  AVISO  {slug}: no existe {entrada}")

    copiar, saltados = [], 0
    for f in sorted(archivos):
        rel = f.relative_to(fuente)
        motivo = excluido(rel, cfg["excluir"])
        if motivo:
            saltados += 1
            continue
        copiar.append(rel)
    for nombre in cfg.get("datos_revisados", []):
        if not (fuente / nombre).is_file():
            sys.exit(f"Falta el dato de origen {fuente / nombre}")
        copiar.append(Path(nombre))

    if simular:
        for rel in copiar:
            print(f"  {slug}/{rel.as_posix()}")
        return len(copiar), saltados

    cambiados = [0]
    destino.mkdir(parents=True, exist_ok=True)
    for hijo in destino.iterdir():
        if hijo.name in CONSERVAR:
            continue
        shutil.rmtree(hijo) if hijo.is_dir() else hijo.unlink()
    for rel in copiar:
        d = destino / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fuente / rel, d)
        if reglas and rel.suffix.lower() in TEXTO:
            texto = d.read_text(encoding="utf-8", errors="surrogateescape")
            nuevo = texto
            for patron, reemplazo in reglas:
                nuevo = patron.sub(lambda _m: reemplazo, nuevo)
            if nuevo != texto:
                d.write_text(nuevo, encoding="utf-8", errors="surrogateescape", newline="")
                cambiados[0] += 1
    if cambiados[0]:
        print(f"  {slug}: sustituciones aplicadas en {cambiados[0]} archivo(s)")
    return len(copiar), saltados


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slugs", nargs="*", help="por defecto, todos")
    ap.add_argument("--simular", action="store_true", help="solo lista lo que copiaría")
    a = ap.parse_args()
    reglas = cargar_sustituciones()
    for slug in a.slugs or PROYECTOS:
        if slug not in PROYECTOS:
            sys.exit(f"Slug desconocido: {slug}")
        n, s = sincronizar(slug, a.simular, reglas.get(slug, []))
        print(f"{slug}: {n} archivo(s) copiados, {s} excluidos")
    if not a.simular:
        print("Ahora: python herramientas/auditar.py")


if __name__ == "__main__":
    main()
