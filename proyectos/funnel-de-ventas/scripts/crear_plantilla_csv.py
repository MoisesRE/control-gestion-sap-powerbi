"""Crea plantilla_csv/: el mismo modelo e informe, pero leyendo CSV en lugar de SQL Server.

  python scripts/crear_plantilla_csv.py               vuelca las vistas rpt y crea FunnelVentas_CSV
  python scripts/crear_plantilla_csv.py --comprobar   revisa la copia existente, sin SQL

Copia powerbi/ sin modificarlo y cambia solo dos cosas: el origen de cada tabla y los parámetros, que pasan
a ser uno, CarpetaDatos. Las medidas, las relaciones y las páginas quedan idénticas.
"""
import argparse
import csv
import re
import shutil
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from ejecutar_todo import conectar

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN, DESTINO = RAIZ / "powerbi", RAIZ / "plantilla_csv"
X, Y, SLUG = "FunnelVentas", "FunnelVentas_CSV", "funnel-de-ventas"
CARPETA = rf"C:\Datos\{SLUG}" + "\\"

# Dos tablas se transforman en Power Query. Su CSV sale ya transformado; las demás se vuelcan tal cual.
CONSULTAS = {
    "Fecha": "SELECT *, TRIM(mes_corto) AS mes_corto_limpio FROM rpt.Fecha",
    "Etapa": "SELECT e.*, m.observada_ventas, m.observada_casos, m.observada_convertidos, m.observada_tasa "
             "FROM rpt.Etapa AS e LEFT JOIN rpt.FunnelEtapa AS m ON m.etapa = e.etapa",
}
ALIAS = {("Fecha", "mes_corto"): "mes_corto_limpio"}
TIPOS = {"int64": "Int64.Type", "double": "type number", "decimal": "Currency.Type", "boolean": "type logical", "string": "type text", "dateTime": "type date"}


def leer_tabla(texto):
    """Nombre de la tabla, columnas que llegan del origen y vista que lee (None si no lee SQL)."""
    nombre = re.search(r"^table (.+)", texto, re.M).group(1).strip("'")
    columnas = []
    for bloque in re.split(r"\n(?=\t\S)", texto):
        tipo, origen = re.search(r"\n\t\tdataType: (\w+)", bloque), re.search(r"\n\t\tsourceColumn: (.+)", bloque)
        if re.search(r"^\tcolumn ", bloque, re.M) and tipo and origen and not origen.group(1).startswith("["):
            columnas.append((origen.group(1).strip().strip("'"), tipo.group(1)))
    vista = re.search(r'\[Schema = "rpt", Item = "(\w+)"\]', texto)
    orden = ["string", "dateTime", "boolean", "int64", "decimal", "double"]     # en el CSV: textos, fechas, sí/no y números
    return nombre, sorted(columnas, key=lambda c: orden.index(c[1])), vista and vista.group(1)


def texto_csv(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, datetime):
        v = v.date()
    return v.isoformat() if isinstance(v, date) else repr(v) if isinstance(v, float) else str(v)


def volcar(cn, nombre, columnas, vista):
    c = cn.cursor().execute(CONSULTAS.get(nombre, f"SELECT * FROM rpt.{vista}"))
    pos = {d[0]: i for i, d in enumerate(c.description)}
    elegidas = [pos[ALIAS.get((nombre, col), col)] for col, _ in columnas]
    filas = sorted([texto_csv(f[i]) for i in elegidas] for f in c.fetchall())
    with open(DESTINO / "datos" / f"{nombre}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([col for col, _ in columnas])
        w.writerows(filas)
    return len(filas)


def consulta_m(nombre, columnas):
    tipos = ", ".join(f'{{"{c}", {TIPOS[t]}}}' for c, t in columnas)
    return "\n".join("\t\t\t\t" + x for x in [
        "let",
        '\tCarpeta = if Text.EndsWith(CarpetaDatos, "\\") then CarpetaDatos else CarpetaDatos & "\\",',
        f'\tOrigen = Csv.Document(File.Contents(Carpeta & "{nombre}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "\tEncabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),",
        '\tVacios = Table.ReplaceValue(Encabezados, "", null, Replacer.ReplaceValue, Table.ColumnNames(Encabezados)),',
        f'\tTipos = Table.TransformColumnTypes(Vacios, {{{tipos}}}, "en-US")',
        "in", "\tTipos"])


def cambiar(ruta, viejo, nuevo):
    t = ruta.read_text(encoding="utf-8")
    if viejo not in t:
        sys.exit(f"{ruta.name} no contiene {viejo!r}")
    ruta.write_text(t.replace(viejo, nuevo), encoding="utf-8", newline="\n")


def crear():
    # Solo se reemplaza lo que genera este script; un .pbix o .pbit guardado aquí se conserva
    for parte in ("SemanticModel", "Report"):
        shutil.rmtree(DESTINO / f"{Y}.{parte}", ignore_errors=True)
        shutil.copytree(ORIGEN / f"{X}.{parte}", DESTINO / f"{Y}.{parte}", ignore=shutil.ignore_patterns(".pbi"))
    shutil.rmtree(DESTINO / "datos", ignore_errors=True)
    (DESTINO / "datos").mkdir()
    shutil.copy2(ORIGEN / f"{X}.pbip", DESTINO / f"{Y}.pbip")
    cambiar(DESTINO / f"{Y}.pbip", f"{X}.Report", f"{Y}.Report")
    cambiar(DESTINO / f"{Y}.Report" / "definition.pbir", f"{X}.SemanticModel", f"{Y}.SemanticModel")
    for parte in ("SemanticModel", "Report"):
        cambiar(DESTINO / f"{Y}.{parte}" / ".platform", f'"{X}"', f'"{Y}"')
    modelo = DESTINO / f"{Y}.SemanticModel" / "definition"
    cambiar(modelo / "model.tmdl", '["Servidor", "BaseDatos", ', '["CarpetaDatos", ')
    (modelo / "expressions.tmdl").write_text(
        "/// Carpeta donde están los CSV. Cámbiala por la ruta donde descomprimiste los datos.\n"
        f'expression CarpetaDatos = "{CARPETA}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        "\tlineageTag: 6f0f5f0e-9b1c-5b0e-8a51-0d3c7b1f2a64\n\n\tannotation PBI_ResultType = Text\n", encoding="utf-8", newline="\n")
    with conectar() as cn:
        for ruta in sorted((modelo / "tables").glob("*.tmdl")):
            t = ruta.read_text(encoding="utf-8")
            nombre, columnas, vista = leer_tabla(t)
            if vista:
                n = volcar(cn, nombre, columnas, vista)
                nuevo, veces = re.subn(r"(\n\t\tsource =\n).*?(?=\n\n\t\S|\Z)", lambda m: m.group(1) + consulta_m(nombre, columnas), t, flags=re.S)
                if veces != 1:
                    sys.exit(f"{ruta.name}: se esperaba un origen y hay {veces}")
                ruta.write_text(nuevo, encoding="utf-8", newline="\n")
                print(f"  {nombre}.csv: {n} filas, {len(columnas)} columnas")
    return comprobar()


def comprobar():
    fallos = []
    modelo = DESTINO / f"{Y}.SemanticModel" / "definition"
    for ruta in DESTINO.rglob("*"):
        if ruta.suffix in (".tmdl", ".json", ".pbir", ".pbip", ".pbism") and ".pbi" not in ruta.parts:
            for p in ("Sql.Database", "localhost", "FunnelVentas_Portafolio", "Users\\"):
                if p in ruta.read_text(encoding="utf-8"):
                    fallos.append(f"{ruta.name} contiene {p}")
    if f"{Y}.Report" not in (DESTINO / f"{Y}.pbip").read_text(encoding="utf-8"):
        fallos.append("el .pbip no apunta al informe CSV")
    if f"{Y}.SemanticModel" not in (DESTINO / f"{Y}.Report" / "definition.pbir").read_text(encoding="utf-8"):
        fallos.append("el informe no apunta al modelo CSV")
    tablas = 0
    for ruta in (modelo / "tables").glob("*.tmdl"):
        t, base = ruta.read_text(encoding="utf-8"), (ORIGEN / f"{X}.SemanticModel" / "definition" / "tables" / ruta.name).read_text(encoding="utf-8")
        corte = lambda x: re.sub(r"\n\t\tsource =\n.*?(?=\n\n\t\S|\Z)", "", x, flags=re.S)
        if corte(t) != corte(base):
            fallos.append(f"{ruta.name}: cambia algo más que el origen; vuelve a crear la plantilla")
        archivo = re.search(r'Carpeta & "([^"]+)"', t)
        if archivo:
            tablas += 1
            _, columnas, _ = leer_tabla(t)
            csv_ = DESTINO / "datos" / archivo.group(1)
            if not csv_.exists():
                fallos.append(f"falta {csv_.name}")
            elif next(csv.reader(csv_.read_text(encoding="utf-8").splitlines())) != [c for c, _ in columnas]:
                fallos.append(f"{csv_.name}: el encabezado no coincide con el modelo")
    huella = lambda b, n: {r.relative_to(b / f"{n}.Report" / "definition"): r.read_bytes() for r in (b / f"{n}.Report" / "definition").rglob("*") if r.is_file()}
    if huella(ORIGEN, X) != huella(DESTINO, Y):
        fallos.append("las páginas no son iguales a las de powerbi/; vuelve a crear la plantilla")
    print("\n".join("✕ " + f for f in fallos) or f"✓ Plantilla correcta: {tablas} tablas leen CSV, sin referencias a SQL Server; medidas y páginas idénticas.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comprobar", action="store_true")
    a = ap.parse_args()
    DESTINO.mkdir(exist_ok=True)
    sys.exit(comprobar() if a.comprobar else crear())
