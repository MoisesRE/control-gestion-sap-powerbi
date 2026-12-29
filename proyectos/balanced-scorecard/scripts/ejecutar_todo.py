"""Ejecuta el proceso de datos completo: CSV -> BSC_QoriValle -> validaciones -> docs.

  python scripts/ejecutar_todo.py              repite el proceso (la base se crea si falta)
  python scripts/ejecutar_todo.py --recrear    elimina BSC_QoriValle y la reconstruye desde cero
  python scripts/ejecutar_todo.py --prueba     reconstruye desde cero dos veces y compara todo

--recrear y --prueba piden escribir el nombre de la base antes de borrarla (--sin-preguntar lo omite).

En cada ejecución la carga se corre dos veces seguidas para probar que no duplica filas.
Requisitos: sqlcmd, un controlador ODBC de SQL Server, pandas, numpy y pyodbc.
"""
import argparse
import hashlib
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import numpy as np
import pandas as pd
import pyodbc

import documentar

RAIZ = Path(__file__).resolve().parent.parent
SERVIDOR, BASE = "localhost", "BSC_QoriValle"
SCRIPTS = ["00_crear_bd", "01_esquemas", "02_staging", "03_dimensiones", "04_hechos", "05_carga",
           "06_indicadores", "07_cumplimiento", "08_vistas_rpt", "09_validaciones"]
TABLAS = {  # CSV -> tabla final
    "unidades": "dim.Unidad", "estados": "dim.Estado", "perspectivas": "dim.Perspectiva", "objetivos": "dim.Objetivo",
    "responsables": "dim.Responsable", "indicadores": "dim.Indicador", "indicador_unidad": "dim.IndicadorUnidad",
    "iniciativas": "dim.Iniciativa", "iniciativa_indicador": "dim.IniciativaIndicador", "resultados": "fact.Resultado",
    "ventas_apertura": "fact.VentaApertura", "ventas_historicas": "fact.VentaHistorica", "capital_trabajo": "fact.CapitalTrabajo",
    "operacion": "fact.Operacion", "indicadores_medidos": "fact.IndicadorMedido", "metas": "fact.Meta",
    "avance_iniciativas": "fact.AvanceIniciativa",
}


def conectar():
    driver = next(d for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server") if d in pyodbc.drivers())
    return pyodbc.connect(f"DRIVER={{{driver}}};SERVER={SERVIDOR};DATABASE={BASE};Trusted_Connection=yes;"
                          "Encrypt=yes;TrustServerCertificate=yes", autocommit=True)


def ejecutar_sql(nombre):
    print("  sql/" + nombre + ".sql")
    r = subprocess.run(["sqlcmd", "-S", SERVIDOR, "-E", "-C", "-b", "-I", "-f", "65001", "-i", str(RAIZ / "sql" / f"{nombre}.sql")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"Error en {nombre}.sql:\n{r.stdout}\n{r.stderr}")


def leer_csv(nombre):
    return pd.read_csv(RAIZ / "data" / f"{nombre}.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")


def cargar_staging(cn):
    cur = cn.cursor()
    cur.fast_executemany = True
    for nombre in TABLAS:
        df = leer_csv(nombre)
        cur.execute(f"TRUNCATE TABLE stg.{nombre}")
        filas = [[v if v != "" else None for v in f] for f in df.itertuples(index=False)]
        cur.executemany(f"INSERT stg.{nombre} ({', '.join(df.columns)}) VALUES ({', '.join('?' * len(df.columns))})", filas)


def ejecutar_carga(cn):
    cur = cn.cursor()
    cur.execute("SET NOCOUNT ON; DECLARE @id INT; EXEC audit.usp_EjecutarCarga @id_carga = @id OUTPUT; SELECT @id;")
    while cur.description is None:
        if not cur.nextset():
            raise RuntimeError("La carga no devolvió identificador")
    return cur.fetchone()[0]


def registrar(cn, id_carga, codigo, grupo, descripcion, esperado, obtenido):
    cn.cursor().execute("EXEC audit.usp_RegistrarValidacion ?, ?, ?, ?, ?, ?", id_carga, codigo, grupo, descripcion, str(esperado), str(obtenido))


def normal(v):
    """Texto comparable: 0.50, 0.5 y Decimal('0.5000') son el mismo valor."""
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return str(int(v))
    s = str(v)
    try:
        return format(Decimal(s).normalize(), "f")
    except InvalidOperation:
        return s.strip()


def comparar_csv(cn):
    """Compara todas las celdas de los CSV con la base. Devuelve (filas comparadas, filas distintas)."""
    total = distintas = 0
    for nombre, tabla in TABLAS.items():
        df = leer_csv(nombre)
        a = sorted(tuple(normal(v) for v in f) for f in df.itertuples(index=False))
        b = sorted(tuple(normal(v) for v in f) for f in cn.cursor().execute(f"SELECT {', '.join(df.columns)} FROM {tabla}").fetchall())
        total += len(a)
        distintas += abs(len(a) - len(b)) + sum(x != y for x, y in zip(a, b))
    return total, distintas


def recalcular(cn):
    """Rehace la consolidación en pandas desde las vistas rpt y la compara con SQL (diferencias > 0.00001)."""
    q = lambda s: pd.DataFrame.from_records(*(lambda c: (c.fetchall(), None, None, [d[0] for d in c.description]))(cn.cursor().execute(s)))
    ind, hec = q("SELECT * FROM rpt.Indicador").set_index("indicador"), q("SELECT * FROM rpt.IndicadorMensual")
    ref = q("SELECT corte, alcance, nivel, codigo, cumplimiento FROM fact.Cumplimiento")
    ref = {(str(r.corte), r.alcance, r.nivel, r.codigo.strip()): r.cumplimiento for r in ref.itertuples()}
    hec["mes"] = pd.to_datetime(hec["mes"])
    meses = sorted(hec["mes"].unique())
    campos = ["numerador", "denominador", "meta_numerador", "meta_denominador"]
    # KPI y alcance -> matriz mes × componente; NaN donde no hay medición
    series = {}
    for alcance in ["GRUPO", "ALI", "BEB", "HOG", "COR"]:
        sub = hec if alcance == "GRUPO" else hec[hec["unidad"] == alcance]
        for kpi, g in sub.groupby("indicador"):
            series[alcance, kpi] = g.groupby("mes")[campos].sum().reindex(meses).to_numpy(dtype=float)
    fichas = {k.Index: k for k in ind.itertuples()}
    propio = {}

    def valor(m, regla):
        """Acumulado (real, meta) de las filas con dato, según la regla del KPI."""
        with np.errstate(divide="ignore", invalid="ignore"):
            if regla == "PROMEDIO":
                return (m[:, 0] / m[:, 1]).mean(), (m[:, 2] / m[:, 3]).mean()
            s = m[-1] if regla == "ULTIMO" else m.sum(axis=0)
            return (s[0], s[2]) if regla == "SUMA" else (s[0] / s[1], s[2] / s[3])

    def pond(xs):
        return sum(w * c for w, c in xs) / sum(w for w, _ in xs)

    for (alcance, kpi), m in series.items():
        k = fichas[kpi]
        for i, corte in enumerate(meses):
            tramo = m[i // 12 * 12:i + 1]
            tramo = tramo[~np.isnan(tramo[:, 0])]
            if not len(tramo):
                continue
            real, meta = valor(tramo, k.regla)
            if not (np.isfinite(real) and np.isfinite(meta)):
                continue
            if meta == 0:
                c = (1.0 if real <= 0 else 0.0) if k.sentido == "Inverso" else (1.2 if real > 0 else 1.0 if real == 0 else 0.0)
            else:
                c = real / meta if k.sentido == "Directo" else (1.2 if real <= 0 else meta / real)
            propio[(str(corte.date()), alcance, "KPI", kpi)] = min(1.2, max(0.0, c))
    padre_o = {k.Index: (k.objetivo, k.indicador_peso) for k in fichas.values()}
    padre_p = {k.objetivo: (k.perspectiva, k.objetivo_peso) for k in fichas.values()}
    padre_t = {k.perspectiva: ("TOTAL", k.perspectiva_peso) for k in fichas.values()}
    for nivel, arriba, padres in (("KPI", "OBJETIVO", padre_o), ("OBJETIVO", "PERSPECTIVA", padre_p), ("PERSPECTIVA", "TOTAL", padre_t)):
        grupos = {}
        for (corte, alcance, n, cod), c in propio.items():
            if n == nivel:
                p, w = padres[cod]
                grupos.setdefault((corte, alcance, arriba, p), []).append((w, c))
        propio.update({k: pond(xs) for k, xs in grupos.items()})
    distintos = sum(1 for k in ref.keys() | propio.keys() if k not in ref or k not in propio or abs(ref[k] - propio[k]) > 1e-5)
    return len(ref), distintos


def huellas(cn, id_carga):
    return {t: (n, h) for t, n, h in cn.cursor().execute("SELECT tabla, filas, huella FROM audit.Huella WHERE id_carga = ?", id_carga)}


def proceso(recrear):
    print("1. Datos sintéticos")
    subprocess.run([sys.executable, "-B", str(RAIZ / "scripts" / "generar_datos.py")], check=True, stdout=subprocess.DEVNULL)
    print("2. Base de datos")
    for s in (["99_eliminar_bd"] if recrear else []) + SCRIPTS:
        ejecutar_sql(s)
    print("3. Carga, dos veces seguidas")
    cn = conectar()
    cargar_staging(cn)
    id1 = ejecutar_carga(cn)
    cargar_staging(cn)
    id2 = ejecutar_carga(cn)
    print("4. Validaciones externas")
    total, mal = comparar_csv(cn)
    registrar(cn, id2, "V26", "CSV = base", f"Filas distintas entre los CSV y la base, celda por celda ({total} filas en {len(TABLAS)} archivos)", 0, mal)
    n, mal = recalcular(cn)
    registrar(cn, id2, "V27", "Cumplimiento", f"Diferencias entre la consolidación de SQL y un recálculo independiente en Python ({n} resultados)", 0, mal)
    h1, h2 = huellas(cn, id1), huellas(cn, id2)
    registrar(cn, id2, "V28", "Idempotencia", f"Tablas que cambian de filas o de contenido al cargar por segunda vez, de {len(h2)}", 0,
              sum(h1.get(t) != h2.get(t) for t in h1.keys() | h2.keys()))
    csvs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((RAIZ / "data").glob("*.csv"))}
    return cn, id2, h2, csvs


def confirma_borrado():
    """Pide escribir el nombre de la base antes de borrarla. Sin consola, no confirma."""
    print(f"ATENCIÓN: se borrará la base {BASE} de {SERVIDOR} y se volverá a crear.")
    try:
        return input(f"Para seguir, escribe el nombre de la base ({BASE}): ").strip().lower() == BASE.lower()
    except EOFError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recrear", action="store_true", help="elimina y reconstruye BSC_QoriValle")
    ap.add_argument("--prueba", action="store_true", help="reconstruye desde cero dos veces y compara")
    ap.add_argument("--sin-preguntar", action="store_true", help="no pide confirmación antes de borrar la base")
    a = ap.parse_args()
    if (a.recrear or a.prueba) and not a.sin_preguntar and not confirma_borrado():
        print("Cancelado: no se tocó la base.")
        sys.exit(2)
    repetido = None
    if a.prueba:
        print("=== Primera ejecución desde cero ===")
        cn, _, h_a, c_a = proceso(True)
        cn.close()
        print("=== Segunda ejecución desde cero ===")
    cn, id_carga, h, c = proceso(a.recrear or a.prueba)
    if a.prueba:
        repetido = sum(h_a.get(t) != h.get(t) for t in h_a.keys() | h.keys()) + sum(c_a.get(f) != c.get(f) for f in c_a.keys() | c.keys())
        registrar(cn, id_carga, "V29", "Repetibilidad", f"Tablas ({len(h)}) y CSV ({len(c)}) distintos entre dos ejecuciones completas desde cero", 0, repetido)
    documentar.supuestos(RAIZ / "docs" / "supuestos.md")
    documentar.validacion(cn, id_carga, RAIZ / "docs" / "validacion_sql.md")
    filas = cn.cursor().execute("SELECT codigo, resultado, descripcion, esperado, obtenido FROM audit.Validacion WHERE id_carga = ? ORDER BY codigo", id_carga).fetchall()
    fallas = [f for f in filas if f.resultado != "OK"]
    print(f"\n{len(filas) - len(fallas)} de {len(filas)} validaciones correctas")
    for f in fallas:
        print(f"  FALLA {f.codigo}: {f.descripcion}. Esperado {f.esperado}, obtenido {f.obtenido}")
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
