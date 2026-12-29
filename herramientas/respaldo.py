"""Copia de seguridad de lo que otro script va a reemplazar y no está guardado en Git.

Lo usan sincronizar.py y generar_bloques.py: los dos reescriben archivos, y una edición hecha
a mano en el lugar equivocado se perdería. Lo que ya está en un commit no se copia.

Las copias van a ../_plan_portafolio/respaldo/reemplazados/<fecha>/, fuera del repositorio.
"""
from __future__ import annotations

import shutil
import subprocess
from datetime import datetime
from pathlib import Path

SITIO = Path(__file__).resolve().parents[1]
DESTINO = SITIO.parent / "_plan_portafolio" / "respaldo" / "reemplazados"


def sin_guardar(carpeta: Path) -> set[Path] | None:
    """Archivos de la carpeta con cambios que no están en un commit; None si Git no responde."""
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(SITIO), "status", "--porcelain", "-z",
                            "--no-renames", "--untracked-files=all", "--ignored=matching", "--", str(carpeta)],
                           capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    rutas = {SITIO / x[3:] for x in r.stdout.decode("utf-8", "surrogateescape").split("\0") if x}
    return {a for p in rutas for a in ([p] if p.is_file() else p.rglob("*") if p.is_dir() else []) if a.is_file()}


def respaldar(archivos: list[Path], carpeta: Path) -> Path | None:
    """Copia los archivos que se perderían y avisa. Devuelve dónde quedaron."""
    pendientes = sin_guardar(carpeta)
    perdidos = [a for a in archivos if "__pycache__" not in a.parts and (pendientes is None or a in pendientes)]
    if not perdidos:
        return None
    base = DESTINO / datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    for a in perdidos:
        copia = base / a.relative_to(SITIO)
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a, copia)
    print(f"  AVISO  {len(perdidos)} archivo(s) con cambios sin guardar en Git se van a reemplazar. Copia en {base}:")
    for a in perdidos[:20]:
        print(f"           {a.relative_to(SITIO).as_posix()}")
    if len(perdidos) > 20:
        print(f"           … y {len(perdidos) - 20} más")
    return base
