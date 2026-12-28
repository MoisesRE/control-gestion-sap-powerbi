# -*- coding: utf-8 -*-
"""Captura las páginas del informe de Power BI para la galería publicada.

Adaptado de PL-sap-costes/scripts/capturar_informe.py para este proyecto.
Captura cada página del .Report (PBIR) con `powerbi-report-author preview
--screenshot --all-pages`, que requiere Power BI Desktop abierto con el informe
y el modelo actualizado.

    python scripts/capturar_informe.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # raíz del proyecto
INFORME = RAIZ / "powerbi" / "Reporte_Resultados_Comercial.Report"
PAGINAS = INFORME / "definition" / "pages"
DESTINO = RAIZ / "docs" / "capturas"
INDICE = DESTINO / "indice.json"
CLI = "powerbi-report-author"


def sanear(nombre: str) -> str:
    plano = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", plano.lower())).strip("-")


def paginas_declaradas() -> list[dict]:
    orden = json.loads((PAGINAS / "pages.json").read_text(encoding="utf-8"))["pageOrder"]
    declaradas = []
    for identificador in orden:
        definicion = json.loads((PAGINAS / identificador / "page.json").read_text(encoding="utf-8"))
        declaradas.append({
            "id": identificador,
            "nombre": definicion.get("displayName", identificador),
            "oculta": definicion.get("visibility", "Always") != "Always",
        })
    return declaradas


def capturar() -> list[dict]:
    DESTINO.mkdir(parents=True, exist_ok=True)
    for viejo in DESTINO.glob("*.png"):
        viejo.unlink()

    ejecutable = shutil.which(CLI)
    if ejecutable is None:
        print(f"ERROR: no se encuentra {CLI} en el PATH", file=sys.stderr)
        raise SystemExit(1)

    proceso = subprocess.run(
        [
            ejecutable, "preview", str(INFORME), "--host", "desktop", "--headless",
            "--screenshot", str(DESTINO), "--all-pages", "--scale", "2",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=RAIZ,
    )
    if proceso.returncode != 0:
        print("ERROR: el CLI falló.", file=sys.stderr)
        print((proceso.stderr or proceso.stdout).strip(), file=sys.stderr)
        raise SystemExit(1)

    salida = json.loads(proceso.stdout)["data"]
    if not salida.get("ok") or salida.get("failures"):
        print(f"ERROR: el CLI no capturó todas las páginas: {salida.get('failures')}", file=sys.stderr)
        raise SystemExit(1)
    return salida["screenshots"]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not (PAGINAS / "pages.json").is_file():
        print(f"ERROR: no existe {PAGINAS / 'pages.json'}", file=sys.stderr)
        return 1

    capturadas = {sanear(c["pageDisplayName"]): Path(c["path"]) for c in capturar()}

    indice = []
    faltan = []
    for pagina in paginas_declaradas():
        clave = sanear(pagina["nombre"])
        origen = capturadas.get(clave)
        if origen is None or not origen.is_file():
            faltan.append(pagina["nombre"])
            continue
        fichero = f"{clave}.png"
        origen.replace(DESTINO / fichero)
        indice.append({"fichero": fichero, "nombre": pagina["nombre"], "oculta": pagina["oculta"]})

    if faltan:
        print(f"ERROR: faltan capturas de {len(faltan)} páginas: {', '.join(faltan)}", file=sys.stderr)
        return 1

    INDICE.write_text(
        json.dumps({"capturado_utc": datetime.now(UTC).isoformat(timespec="seconds"), "paginas": indice},
                   ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    total = sum((DESTINO / p["fichero"]).stat().st_size for p in indice)
    print(f"{len(indice)} páginas capturadas en {DESTINO} ({total / 1024 / 1024:.1f} MB). Mirarlas antes de publicar.")
    for p in indice:
        print(f"  {p['fichero']}  ({p['nombre']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
