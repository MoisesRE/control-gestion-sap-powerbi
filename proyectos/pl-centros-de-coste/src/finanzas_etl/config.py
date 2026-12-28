"""Rutas del proyecto. La conexion a SQL Server vive en `carga_sqlserver`."""

from __future__ import annotations

from pathlib import Path

#: Raiz de este proyecto, sea cual sea la carpeta que lo aloje.
RAIZ = Path(__file__).resolve().parents[2]
#: Salidas para la web (`cifras.json` y capturas del informe). Viven dentro del
#: proyecto; el sitio publicado lee otro fichero, el `modelo.json` que escribe
#: `scripts/exportar_web.py`.
WEB = RAIZ / "docs"
