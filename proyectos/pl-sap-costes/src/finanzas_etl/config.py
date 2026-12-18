"""Rutas del proyecto. La conexion a SQL Server vive en `carga_sqlserver`."""

from __future__ import annotations

from pathlib import Path

#: Raiz de este proyecto: `proyectos/<nombre>/` dentro del repositorio.
RAIZ = Path(__file__).resolve().parents[2]
#: Raiz del repositorio, que aloja la web y todos los proyectos.
RAIZ_REPO = RAIZ.parents[1]
#: Carpeta que sirve GitHub Pages. El proyecto no edita sus paginas: solo
#: deposita en ella lo que la web lee, las cifras y las capturas del informe.
WEB = RAIZ_REPO / "docs"
