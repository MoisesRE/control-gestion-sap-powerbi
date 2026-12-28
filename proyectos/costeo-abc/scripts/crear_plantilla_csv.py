#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""crear_plantilla_csv.py — variante CSV del PBIP CostosABC.

Copia el PBIP original a plantilla_csv/CostosABC_CSV.* sin tocar el
original, vuelca cada partición SQL a un CSV (UTF-8, coma, punto decimal, fechas
ISO) y reescribe las particiones en M para que lean el CSV desde el parámetro
`CarpetaDatos`. No se modifica ningún archivo del PBIP original.

Opciones:
  --carpeta-datos RUTA   valor por defecto del parámetro CarpetaDatos
  --zip                  crea sitio/_releases/<slug>/<slug>-datos.zip
  --comprobar            solo verifica la copia existente (sin SQL)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
import zipfile
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

# ---------------------------------------------------------------- configuración
X = "CostosABC"
SLUG = "costeo-abc"
CARPETA_DATOS_DEFECTO = r"C:\Datos\costeo-abc"
SERVIDOR = os.environ.get("ABC_SERVIDOR", "localhost")
BASE_DATOS = "CostosABC_Portafolio"
EMPRESA = "Andes Cargo S.A.C."  # empresa ficticia del caso

RAIZ = Path(__file__).resolve().parents[1]  # carpeta del proyecto
DESTINO = RAIZ / "plantilla_csv"
DATOS = DESTINO / "datos"
PBIP_DIR = RAIZ / "powerbi"
PBIP = PBIP_DIR / f"{X}.pbip"

MARCA_50MB = 50 * 1024 * 1024


def carpeta_releases() -> Path:
    """`_releases/` del sitio: en el portafolio (`<raíz>/sitio`) o en un clon del repositorio."""
    for p in RAIZ.parents:
        for sitio in (p / "sitio", p):
            if (sitio / "docs" / "assets" / "proyectos.json").is_file():
                return sitio / "_releases"
    return RAIZ / "_releases"


ZIP_RUTA = carpeta_releases() / SLUG / f"{SLUG}-datos.zip"


# Dos particiones transforman la vista en Power Query. El CSV sale ya transformado, así que
# estas consultas repiten esos pasos; las demás tablas se vuelcan tal cual. Son vistas mensuales:
# no se exporta nada por documento.
CONSULTAS = {
    "Fecha": """SELECT fecha_key AS [Fecha Key], fecha AS [Fecha], anio AS [Año], mes AS [Mes], nombre_mes AS [Nombre Mes],
                       CONCAT(anio, '-', RIGHT(CONCAT('0', mes), 2)) AS [Año-Mes]
                FROM dw.dim_fecha ORDER BY fecha_key""",
    "Actividad": """SELECT a.*, COALESCE(TRY_CAST(LEFT(a.[Etapa], CHARINDEX('-', a.[Etapa] + '-') - 1) AS INT), 99) AS [Orden Etapa]
                    FROM rpt.vw_dim_actividad AS a ORDER BY a.[Actividad Key]""",
}
ALIAS: dict = {}


def reglas_de_publicacion() -> list[tuple[re.Pattern, str]]:
    """Cambios de texto privados que `sincronizar.py` aplica al publicar; en un clon no hacen falta."""
    ruta = os.environ.get("SUSTITUCIONES_CODIGO")
    candidatas = [Path(ruta)] if ruta else [p / "_plan_portafolio" / "sustituciones_codigo.json" for p in RAIZ.parents]
    for c in candidatas:
        if c.is_file():
            return [(re.compile(a), b) for a, b in json.loads(c.read_text(encoding="utf-8")).get(SLUG, [])]
    return []


REGLAS = reglas_de_publicacion()


# -------------------------------------------------------------------- utilidades
def _nivel(linea: str) -> int:
    """Número de tabuladores iniciales de una línea TMDL."""
    return len(linea) - len(linea.lstrip("\t"))


def descomillar(texto: str) -> str:
    """Quita las comillas simples de un nombre TMDL (p. ej. 'Venta Contable')."""
    t = texto.strip()
    if len(t) >= 2 and t[0] == "'" and t[-1] == "'":
        return t[1:-1].replace("''", "'")
    return t


def sha256_de_archivo(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def sha256_arbol(carpeta: Path) -> dict[str, str]:
    """SHA-256 de todos los archivos de una carpeta, salvo `.pbi` (cache.abf, etc.)."""
    if not carpeta.exists():
        return {}
    resultado: dict[str, str] = {}
    for p in sorted(carpeta.rglob("*")):
        if p.is_file() and ".pbi" not in p.parts:
            resultado[p.relative_to(carpeta).as_posix()] = sha256_de_archivo(p)
    return resultado


def _ignorar_pbi(dirpath, names):
    return {n for n in names if n == ".pbi"}


def copiar_arbol(origen: Path, destino: Path) -> None:
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(origen, destino, ignore=_ignorar_pbi)


# ------------------------------------------------------------------- análisis TMDL
def parsear_tmdl(ruta: Path):
    """Devuelve (nombre_tabla, columnas, particion).

    columnas: lista de dicts {sourceColumn, dataType, formatString}.
    particion: None si la tabla no tiene partición M; si la tiene, dict con
        {nombre, m} donde `m` es el texto M que sigue a `source =`.
    """
    texto = ruta.read_text(encoding="utf-8")
    lineas = texto.split("\n")
    n = len(lineas)

    nombre_tabla = None
    columnas: list[dict] = []
    particion = None

    i = 0
    while i < n:
        linea = lineas[i]

        m = re.match(r"^table\s+(.+?)\s*$", linea)
        if m:
            nombre_tabla = descomillar(m.group(1))
            i += 1
            continue

        m = re.match(r"^\tcolumn\s+(.+?)\s*$", linea)
        if m:
            dt = None
            sc = None
            fmt = None
            j = i + 1
            while j < n and _nivel(lineas[j]) >= 2:
                mm = re.match(r"^\t\tdataType:\s*(\w+)", lineas[j])
                if mm:
                    dt = mm.group(1)
                mm = re.match(r"^\t\tsourceColumn:\s*(.+?)\s*$", lineas[j])
                if mm:
                    sc = descomillar(mm.group(1))
                mm = re.match(r"^\t\tformatString:\s*(.+?)\s*$", lineas[j])
                if mm:
                    fmt = mm.group(1)
                j += 1
            if sc is not None and dt is not None:
                columnas.append({"sourceColumn": sc, "dataType": dt, "formatString": fmt})
            i = j
            continue

        m = re.match(r"^\tpartition\s+(.+?)\s*=\s*(m|calculated)\s*$", linea)
        if m and m.group(2) == "m":
            nombre_part = descomillar(m.group(1))
            idx_source = None
            j = i + 1
            while j < n:
                if re.match(r"^\t\tsource\s*=\s*", lineas[j]):
                    idx_source = j
                    break
                j += 1
            if idx_source is not None:
                particion = {"nombre": nombre_part, "m": "\n".join(lineas[idx_source + 1:])}
        i += 1

    return nombre_tabla, columnas, particion


def extraer_sql(m_code: str):
    """Extrae la consulta SQL de un bloque M de partición, o None si no lee SQL."""
    mm = re.search(r'\[Query="((?:[^"\\]|\\.)*)"\]', m_code)
    if mm:
        return mm.group(1)
    mm = re.search(r'\[Schema\s*=\s*"([^"]+)"\s*,\s*Item\s*=\s*"([^"]+)"\]', m_code)
    if mm:
        return f"SELECT * FROM [{mm.group(1)}].[{mm.group(2)}]"
    return None


def tipo_m(col: dict) -> str:
    dt = col["dataType"]
    if dt == "int64":
        return "Int64.Type"
    if dt == "double":
        return "type number"
    if dt == "decimal":
        return "Currency.Type"
    if dt == "boolean":
        return "type logical"
    if dt == "string":
        return "type text"
    if dt in ("dateTime", "date"):
        fmt = col.get("formatString") or ""
        if re.search(r"[hH]", fmt):
            return "type datetime"
        return "type date"
    return "type text"


def formatear(valor, data_type: str) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, float):
        if valor != valor or valor in (float("inf"), float("-inf")):
            return ""
        s = repr(valor)
        if "e" in s or "E" in s:
            s = f"{valor:.15f}".rstrip("0").rstrip(".")
        return s
    if isinstance(valor, Decimal):
        s = format(valor, "f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    if isinstance(valor, datetime):
        if valor.time() == time(0, 0, 0):
            return valor.strftime("%Y-%m-%d")
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valor, date):
        return valor.strftime("%Y-%m-%d")
    return str(valor)


def generar_m(nombre_archivo: str, columnas: list[dict], comprimido: bool) -> str:
    if comprimido:
        origen = (
            f'Csv.Document(Binary.Decompress(File.Contents(Carpeta & "{nombre_archivo}"), Compression.GZip), '
            f'[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv])'
        )
    else:
        origen = (
            f'Csv.Document(File.Contents(Carpeta & "{nombre_archivo}"), '
            f'[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv])'
        )
    tipos = ", ".join(
        '{"%s", %s}' % (c["sourceColumn"].replace('"', '""'), tipo_m(c)) for c in columnas
    )
    cuerpo = [
        "let",
        '    Carpeta = if Text.EndsWith(CarpetaDatos, "\\") then CarpetaDatos else CarpetaDatos & "\\",',
        f"    Origen = {origen},",
        "    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),",
        f'    Tipos = Table.TransformColumnTypes(Encabezados, {{{tipos}}}, "en-US")',
        "in",
        "    Tipos",
    ]
    return "\n".join("\t\t\t" + l for l in cuerpo)


# ------------------------------------------------------------------- SQL -> CSV
def conectar():
    import pyodbc

    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};SERVER="
        + SERVIDOR
        + ";DATABASE="
        + BASE_DATOS
        + ";Trusted_Connection=yes;TrustServerCertificate=yes",
        timeout=60,
    )


def volcar_tabla(nombre_tabla: str, columnas: list[dict], sql: str, destino_datos: Path):
    """Ejecuta la consulta y escribe <Tabla>.csv (o .csv.gz si supera 50 MB)."""
    nombre_archivo = f"{nombre_tabla}.csv"
    ruta_csv = destino_datos / nombre_archivo
    cn = conectar()
    cur = cn.cursor()
    cur.execute(sql)
    col_sql = [d[0] for d in cur.description]
    indice = {c.lower(): i for i, c in enumerate(col_sql)}

    posiciones = []
    for c in columnas:
        sc = ALIAS.get((nombre_tabla, c["sourceColumn"]), c["sourceColumn"])
        if sc in indice:
            posiciones.append(indice[sc])
        elif sc.lower() in indice:
            posiciones.append(indice[sc.lower()])
        else:
            cn.close()
            raise SystemExit(
                f"La columna {sc!r} de {nombre_tabla} no está en el resultado de SQL."
            )

    cabecera = [c["sourceColumn"] for c in columnas]
    tipos = [c["dataType"] for c in columnas]
    textos = [i for i, t in enumerate(tipos) if t == "string"]

    destino_datos.mkdir(parents=True, exist_ok=True)
    filas = 0
    with ruta_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=",", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        w.writerow(cabecera)
        for fila in cur:
            valores = [formatear(fila[p], t) for p, t in zip(posiciones, tipos)]
            for i in textos:
                for patron, reemplazo in REGLAS:
                    valores[i] = patron.sub(reemplazo, valores[i])
            w.writerow(valores)
            filas += 1
    cn.close()

    peso = ruta_csv.stat().st_size
    comprimido = peso > MARCA_50MB
    if comprimido:
        gz = destino_datos / f"{nombre_tabla}.csv.gz"
        with ruta_csv.open("rb") as src, gzip.GzipFile(
            filename=str(gz), mode="wb", compresslevel=6, mtime=0
        ) as dst:
            shutil.copyfileobj(src, dst)
        ruta_csv.unlink()
        peso = gz.stat().st_size
        nombre_archivo = f"{nombre_tabla}.csv.gz"
    return filas, peso, comprimido, nombre_archivo


# -------------------------------------------------------------------- expresiones
def escribir_expresiones(carpeta_datos: str) -> None:
    modelo = DESTINO / f"{X}_CSV.SemanticModel"
    ruta = modelo / "definition" / "expressions.tmdl"
    valor = carpeta_datos.replace("/", "\\")
    if not valor.endswith("\\"):
        valor += "\\"
    contenido = (
        "/// Carpeta local donde están los CSV de datos (los que vienen en el ZIP de datos). "
        "Cámbiala por la ruta donde extrajiste el ZIP.\n"
        f'expression CarpetaDatos = "{valor}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {uuid.uuid4()}\n"
    )
    ruta.write_text(contenido, encoding="utf-8", newline="\n")

    # El orden de consultas (annotation PBI_QueryOrder) nombraba los parámetros de SQL Server.
    ruta = modelo / "definition" / "model.tmdl"
    texto = ruta.read_text(encoding="utf-8")
    nuevo = texto.replace('["Servidor","BaseDatos",', '["CarpetaDatos",')
    if nuevo == texto:
        raise SystemExit("model.tmdl no trae el orden de consultas esperado")
    ruta.write_text(nuevo, encoding="utf-8", newline="\n")


# -------------------------------------------------------------------- guía
def escribir_guia() -> None:
    contenido = f"""# Cómo usar la plantilla de datos — {EMPRESA}

Este paquete trae los **datos** que el informe necesita para refrescarse, listos
para abrirlos sin SQL Server: agregados mensuales por cliente, canal, agencia, ruta y
actividad. La empresa es ficticia y los datos están anonimizados.

## Requisitos
- Windows 10 u 11.
- [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (gratis).

## Pasos
1. **Descarga y descomprime** `{SLUG}-datos.zip`. Te queda una carpeta con los
   archivos `.csv` (algunos `.csv.gz`, que el informe lee comprimidos: no los
   descomprimas) y este documento.
2. **Abre** la plantilla (el archivo `.pbit`, o el proyecto `.pbip`).
3. Te pregunta por el parámetro **`CarpetaDatos`**. Pega ahí la **ruta completa**
   de la carpeta donde quedaron los CSV, por ejemplo: `C:\\Datos\\{SLUG}\\`
4. Pulsa **Cargar**. Power BI lee los CSV y el informe queda listo.

## Cambiar la carpeta después
1. En Power BI: **Transformar datos → Editar parámetros**.
2. Cambia `CarpetaDatos` por la nueva ruta y acepta.
3. **Actualiza** el informe (Inicio → Actualizar).

## Problemas comunes
- **«No se encontró el archivo … .csv»**: la ruta de `CarpetaDatos` está mal
  copiada o no apunta a la carpeta que contiene los `.csv`.
- **Moviste los CSV**: ponlos en una carpeta y repite «Cambiar la carpeta».
- **Los `.csv.gz` no se descomprimen**: es normal. El informe los lee así,
  comprimidos. No los descomprimas ni los renombres.
- **Los números salen raros**: no edites los CSV; el informe fija la cultura
  `en-US` para leer los decimales con punto.

## Nota
La empresa es **ficticia** y los datos están **anonimizados**: los nombres y los montos
no describen a ninguna organización real. No se incluye el detalle por documento.
"""
    (DESTINO / "COMO_USAR.md").write_text(contenido, encoding="utf-8", newline="\n")


# -------------------------------------------------------------------- copia
def copiar_pbip() -> dict:
    """Copia el PBIP a <X>_CSV.* y corrige las referencias. Devuelve el SHA previo."""
    antes: dict = {}
    antes[f"{X}.pbip"] = {"_file": sha256_de_archivo(PBIP)}
    antes[f"{X}.SemanticModel"] = sha256_arbol(PBIP_DIR / f"{X}.SemanticModel")
    antes[f"{X}.Report"] = sha256_arbol(PBIP_DIR / f"{X}.Report")

    DESTINO.mkdir(parents=True, exist_ok=True)

    pbip_dst = DESTINO / f"{X}_CSV.pbip"
    shutil.copy2(PBIP, pbip_dst)
    texto = pbip_dst.read_text(encoding="utf-8")
    texto = texto.replace(f"{X}.Report", f"{X}_CSV.Report")
    pbip_dst.write_text(texto, encoding="utf-8", newline="\n")

    copiar_arbol(PBIP_DIR / f"{X}.SemanticModel", DESTINO / f"{X}_CSV.SemanticModel")
    copiar_arbol(PBIP_DIR / f"{X}.Report", DESTINO / f"{X}_CSV.Report")

    pbir = DESTINO / f"{X}_CSV.Report" / "definition.pbir"
    texto = pbir.read_text(encoding="utf-8")
    texto = texto.replace(f"{X}.SemanticModel", f"{X}_CSV.SemanticModel")
    pbir.write_text(texto, encoding="utf-8", newline="\n")

    return antes


def aplicar_reglas() -> int:
    """Lleva al modelo y al informe copiados los mismos cambios de texto que a los CSV: las
    medidas y los filtros comparan etiquetas, y deben coincidir con las de los datos."""
    cambiados = 0
    for ruta in sorted(DESTINO.rglob("*")):
        if not ruta.is_file() or ruta.suffix.lower() not in {".tmdl", ".json"} or DATOS in ruta.parents:
            continue
        texto = nuevo = ruta.read_text(encoding="utf-8")
        for patron, reemplazo in REGLAS:
            nuevo = patron.sub(reemplazo, nuevo)
        if nuevo != texto:
            ruta.write_text(nuevo, encoding="utf-8", newline="\n")
            cambiados += 1
    return cambiados


def verificar_sha(antes: dict) -> bool:
    despues: dict = {}
    despues[f"{X}.pbip"] = {"_file": sha256_de_archivo(PBIP)}
    despues[f"{X}.SemanticModel"] = sha256_arbol(PBIP_DIR / f"{X}.SemanticModel")
    despues[f"{X}.Report"] = sha256_arbol(PBIP_DIR / f"{X}.Report")
    if antes == despues:
        print("✓ SHA-256 del PBIP original idéntico antes y después.")
        return True
    print("⚠ El SHA-256 del PBIP original cambió durante la ejecución:")
    for clave in antes:
        if antes[clave] != despues.get(clave):
            print(f"  - {clave} difiere")
    return False


# -------------------------------------------------------------------- comprobar
def comprobar() -> int:
    errores = []
    pbip = DESTINO / f"{X}_CSV.pbip"
    sem = DESTINO / f"{X}_CSV.SemanticModel"
    rep = DESTINO / f"{X}_CSV.Report"
    for nombre, ruta in (
        (f"{X}_CSV.pbip", pbip),
        (f"{X}_CSV.SemanticModel", sem),
        (f"{X}_CSV.Report", rep),
    ):
        if not ruta.exists():
            errores.append(f"falta {nombre}")

    if pbip.exists() and f"{X}_CSV.Report" not in pbip.read_text(encoding="utf-8"):
        errores.append("el .pbip no apunta al reporte _CSV")
    if rep.exists():
        pbir = rep / "definition.pbir"
        if pbir.exists() and f"{X}_CSV.SemanticModel" not in pbir.read_text(encoding="utf-8"):
            errores.append("definition.pbir no apunta al modelo _CSV")

    expr = sem / "definition" / "expressions.tmdl"
    if expr.exists():
        if "CarpetaDatos" not in expr.read_text(encoding="utf-8"):
            errores.append("falta el parámetro CarpetaDatos")
    else:
        errores.append("falta expressions.tmdl")

    for archivo in sorted(DESTINO.rglob("*")):
        if not archivo.is_file() or archivo.suffix.lower() in {".csv", ".gz", ".zip"}:
            continue
        try:
            contenido = archivo.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        for p in ("Sql.Database", "Sql.Databases", "localhost"):
            if p.lower() in contenido:
                errores.append(f"{archivo.name} contiene {p!r}")

    if errores:
        print("✗ La copia no está correcta:")
        for e in errores:
            print("  -", e)
        return 1
    print("✓ La copia en plantilla_csv está correcta (sin SQL, con CarpetaDatos).")
    return 0


# -------------------------------------------------------------------- principal
def principal(args) -> int:
    if args.comprobar:
        return comprobar()
    if args.reglas:
        print(f"Etiquetas aplicadas en {aplicar_reglas()} archivo(s).")
        return 0

    print(f"=== {X} -> plantilla_csv ({SLUG}) ===")
    antes = copiar_pbip()
    escribir_expresiones(args.carpeta_datos or CARPETA_DATOS_DEFECTO)

    tables_dir = DESTINO / f"{X}_CSV.SemanticModel" / "definition" / "tables"
    resultados = []

    for ruta in sorted(tables_dir.glob("*.tmdl")):
        nombre_tabla, columnas, particion = parsear_tmdl(ruta)
        if particion is None or not columnas:
            continue
        sql = CONSULTAS.get(nombre_tabla) or extraer_sql(particion["m"])
        if sql is None:
            continue

        filas, peso, comprimido, nombre_archivo = volcar_tabla(
            nombre_tabla, columnas, sql, DATOS
        )
        resultados.append((nombre_tabla, filas, peso, comprimido, nombre_archivo))

        nuevo_m = generar_m(nombre_archivo, columnas, comprimido)
        texto = ruta.read_text(encoding="utf-8")
        lineas = texto.split("\n")

        idx_part = None
        for idx, l in enumerate(lineas):
            mm = re.match(r"^\tpartition\s+(.+?)\s*=", l)
            if mm and descomillar(mm.group(1)) == particion["nombre"]:
                idx_part = idx
                break
        if idx_part is None:
            raise SystemExit(f"No se localizó la partición de {nombre_tabla}")

        idx_source = None
        for j in range(idx_part + 1, len(lineas)):
            if re.match(r"^\t\tsource\s*=\s*", lineas[j]):
                idx_source = j
                break
        if idx_source is None:
            raise SystemExit(f"No se localizó `source =` de {nombre_tabla}")

        nivel_src = _nivel(lineas[idx_source])
        fin = idx_source + 1
        while fin < len(lineas) and _nivel(lineas[fin]) > nivel_src:
            fin += 1
        nuevas = lineas[:idx_source] + [lineas[idx_source]] + nuevo_m.split("\n") + lineas[fin:]
        ruta.write_text("\n".join(nuevas), encoding="utf-8", newline="\n")

    escribir_guia()
    if REGLAS:
        print(f"Etiquetas de publicación aplicadas en {aplicar_reglas()} archivo(s) del modelo y del informe.")

    print("\n| Tabla | Filas SQL | Filas CSV | Peso del CSV |")
    print("|---|---:|---:|---:|")
    for nombre_tabla, filas, peso, comprimido, nombre_archivo in resultados:
        peso_h = f"{peso / 1024 / 1024:.2f} MB" if comprimido else f"{peso:,} B"
        print(f"| {nombre_tabla} | {filas:,} | {filas:,} | {peso_h} |")

    sha_ok = verificar_sha(antes)

    if args.zip:
        ZIP_RUTA.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(ZIP_RUTA, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(DESTINO / "COMO_USAR.md", arcname="COMO_USAR.md")
            for archivo in sorted(DATOS.glob("*")):
                if archivo.is_file():
                    z.write(archivo, arcname=f"datos/{archivo.name}")
        print(f"ZIP creado: {ZIP_RUTA}")

    print("\nListo. plantilla_csv actualizado en", DESTINO)
    return 0 if sha_ok else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--carpeta-datos", help="valor por defecto del parámetro CarpetaDatos")
    ap.add_argument("--reglas", action="store_true", help="solo aplica las etiquetas de publicación a la copia existente")
    ap.add_argument("--zip", action="store_true", help="crea el ZIP de datos")
    ap.add_argument("--comprobar", action="store_true", help="solo verifica la copia existente")
    sys.exit(principal(ap.parse_args()))
