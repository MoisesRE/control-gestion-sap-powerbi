"""
validar_contra_csv.py
Contraste independiente: recalcula con pandas, directamente desde los CSV de
data/anonimizado/, las métricas clave del modelo y las compara con lo que
devuelven las vistas rpt.* de SQL Server. Si algo no cuadra, sale con código 1.

Uso:  python scripts/validar_contra_csv.py [--servidor localhost] [--datos <carpeta>]
Requiere: pandas, numpy, pyodbc y ODBC Driver 17/18 for SQL Server.
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyodbc

warnings.filterwarnings("ignore", category=UserWarning)  # aviso de pandas por usar pyodbc sin SQLAlchemy
TOL = 1e-4  # tolerancia numérica (SQL guarda 6 decimales)


def leer(datos: Path, nombre: str) -> pd.DataFrame:
    return pd.read_csv(datos / nombre, dtype=str, keep_default_na=False).replace("", np.nan)


def tipo_oracion(s: pd.Series) -> pd.Series:
    s = s.str.strip()
    return s.str[:1].str.upper() + s.str[1:].str.lower()


def viernes(d: pd.Series) -> pd.Series:
    return d - pd.to_timedelta(d.dt.dayofweek, unit="D") + pd.Timedelta(days=4)


def dias_habiles(ini: pd.Series, fin: pd.Series) -> np.ndarray:
    a = ini.values.astype("datetime64[D]")
    b = fin.values.astype("datetime64[D]") + np.timedelta64(1, "D")
    return np.where(b > a, np.busday_count(a, np.maximum(a, b)), 0)


def conectar(servidor: str):
    drivers = [d for d in pyodbc.drivers() if "ODBC Driver" in d and "SQL Server" in d]
    if not drivers:
        sys.exit("No hay ODBC Driver for SQL Server instalado.")
    return pyodbc.connect(
        f"DRIVER={{{sorted(drivers)[-1]}}};SERVER={servidor};DATABASE=PlaneamientoEstrategico;"
        "Trusted_Connection=yes;TrustServerCertificate=yes"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--servidor", default="localhost")
    ap.add_argument("--datos", default=str(Path(__file__).resolve().parents[1] / "data" / "anonimizado"))
    args = ap.parse_args()
    datos = Path(args.datos)
    cn = conectar(args.servidor)
    sql = lambda q: pd.read_sql(q, cn)

    resultados = []

    def comparar(metrica, csv_val, sql_val, tol=0.0):
        if isinstance(csv_val, (int, float, np.number)) and isinstance(sql_val, (int, float, np.number)):
            ok = abs(float(csv_val) - float(sql_val)) <= tol
            fmt = (lambda v: f"{v:,.4f}") if tol else (lambda v: f"{int(v):,}")
            resultados.append((metrica, fmt(csv_val), fmt(sql_val), ok))
        else:
            resultados.append((metrica, str(csv_val), str(sql_val), csv_val == sql_val))

    # ------------------------------------------------------------ Iniciativas
    ini = leer(datos, "iniciativas.csv")
    av = leer(datos, "avance_iniciativas.csv")
    av["fecha_revision"] = pd.to_datetime(av["fecha_revision"])
    av["estado"] = tipo_oracion(av["estado_interno"])
    ult = av.sort_values("fecha_revision").groupby("codigo").tail(1)
    estados_csv = ult["estado"].value_counts().sort_index()
    estados_sql = sql("SELECT EstadoActual, n = COUNT(*) FROM rpt.Iniciativa GROUP BY EstadoActual") \
        .set_index("EstadoActual")["n"].sort_index()
    comparar("Iniciativas (dim)", len(ini), int(sql("SELECT n=COUNT(*) FROM rpt.Iniciativa")["n"][0]))
    for estado in sorted(set(estados_csv.index) | set(estados_sql.index)):
        comparar(f"Iniciativas con estado actual «{estado}»",
                 int(estados_csv.get(estado, 0)), int(estados_sql.get(estado, 0)))

    # ------------------------------------------------------------------ Gantt
    g = leer(datos, "gantt_seguimiento.csv")
    g = g[g["fecha_revision"].notna() & g["codigo"].isin(ini["codigo"])].copy()
    for c in ["inicio_proyectado", "fin_proyectado", "fecha_revision", "fin_real"]:
        g[c] = pd.to_datetime(g[c])
    g.loc[g["fin_real"] < "2000-01-01", "fin_real"] = pd.NaT
    g["pct"] = pd.to_numeric(g["pct_avance"])
    g["dias"] = pd.to_numeric(g["dias_fuera_plazo"])
    g["corte"] = viernes(g["fecha_revision"])
    clave = ["codigo", "actividad", "tarea"]
    g = (g.sort_values(clave + ["corte", "fecha_revision", "pct", "dias", "fin_real"],
                       ascending=[True] * 4 + [False] * 4, na_position="last")
          .drop_duplicates(clave + ["corte"]))
    comparar("Filas de Gantt válidas (tras descartes y deduplicación)", len(g),
             int(sql("SELECT n=COUNT(*) FROM rpt.TareaSeguimiento WHERE EsRevisionSemana = 1")["n"][0]))
    ultima = g.sort_values("corte").groupby(clave).tail(1).copy()
    comparar("Tareas (dim)", len(ultima), int(sql("SELECT n=COUNT(*) FROM rpt.Tarea")["n"][0]))

    atr = ultima[(ultima["estado_cumplimiento"].str.lower() != "ejecutado") & (ultima["dias"] > 0)]
    atr_sql = sql("SELECT n=COUNT(*), prom=AVG(CAST(DiasFueraPlazo AS FLOAT)) FROM rpt.TareaSeguimiento "
                  "WHERE EsUltimoCorte = 1 AND EsAtrasada = 1")
    comparar("Tareas atrasadas (no ejecutadas, días > 0)", len(atr), int(atr_sql["n"][0]))
    comparar("Días de atraso promedio", atr["dias"].mean(), float(atr_sql["prom"][0]), TOL)

    # Avance real / plan ponderado por iniciativa con la última foto de cada tarea
    corte_final = g["corte"].max()
    ultima["dur"] = dias_habiles(ultima["inicio_proyectado"], ultima["fin_proyectado"])
    trans = dias_habiles(ultima["inicio_proyectado"], pd.Series(corte_final, index=ultima.index))
    ultima["plan"] = np.select(
        [corte_final < ultima["inicio_proyectado"], corte_final > ultima["fin_proyectado"], ultima["dur"] == 0],
        [0.0, 1.0, 1.0], default=trans / np.maximum(ultima["dur"], 1))
    ultima["real_x_dur"] = ultima["pct"].fillna(0) * ultima["dur"]
    ultima["plan_x_dur"] = ultima["plan"] * ultima["dur"]
    pond = ultima.groupby("codigo")[["real_x_dur", "plan_x_dur", "dur"]].sum()
    pond["real"] = pond["real_x_dur"] / pond["dur"]
    pond["plan"] = pond["plan_x_dur"] / pond["dur"]
    pond_sql = sql("""SELECT i.Codigo AS codigo,
                             real = SUM(s.AvancePonderado) / NULLIF(SUM(s.DuracionHabil), 0),
                             [plan] = SUM(s.PlanPonderado) / NULLIF(SUM(s.DuracionHabil), 0)
                      FROM rpt.TareaSeguimiento s JOIN rpt.Iniciativa i ON i.IniciativaKey = s.IniciativaKey
                      WHERE s.EsUltimoCorte = 1 GROUP BY i.Codigo""").set_index("codigo")
    m = pond.join(pond_sql, rsuffix="_sql")
    comparar("Iniciativas con Gantt", len(pond), len(pond_sql))
    comparar("Máx. diferencia % real ponderado por iniciativa", 0.0,
             float((m["real"] - m["real_sql"].astype(float)).abs().max()), TOL)
    comparar("Máx. diferencia % plan ponderado por iniciativa", 0.0,
             float((m["plan"] - m["plan_sql"].astype(float)).abs().max()), TOL)
    tot = pond[["real_x_dur", "plan_x_dur", "dur"]].sum()
    port_sql = sql("SELECT r = SUM(AvancePonderado)/SUM(DuracionHabil), s = SUM(AvancePonderado)/SUM(PlanPonderado) "
                   "FROM rpt.TareaSeguimiento WHERE EsUltimoCorte = 1")
    comparar("% real ponderado del portafolio", tot["real_x_dur"] / tot["dur"], float(port_sql["r"][0]), TOL)
    comparar("SPI del portafolio", tot["real_x_dur"] / tot["plan_x_dur"], float(port_sql["s"][0]), TOL)

    # -------------------------------------------------------------------- KPI
    ind = leer(datos, "indicadores.csv")
    metas = leer(datos, "metas_mensuales.csv")
    meses = [c for c in ind.columns if c.startswith("m_20")]
    k = ind.melt(id_vars=["id_indicador", "kpi_meta", "proporcionalidad", "totalizador"],
                 value_vars=meses, var_name="mes", value_name="valor")
    k["fecha"] = pd.to_datetime(k["mes"].str[2:].str.replace("_", "-") + "-01")
    k["valor"] = pd.to_numeric(k["valor"])
    metas["fecha"] = pd.to_datetime(metas["fecha"]).dt.to_period("M").dt.to_timestamp()
    metas["meta"] = pd.to_numeric(metas["meta"])
    k = k.merge(metas[["id_indicador", "fecha", "meta"]], on=["id_indicador", "fecha"], how="left")
    k["meta_mes"] = k["meta"].fillna(pd.to_numeric(k["kpi_meta"]))
    directo = k["valor"] / k["meta_mes"].replace(0, np.nan)
    inverso = np.where(k["valor"] == 0, 1.0, k["meta_mes"] / k["valor"].replace(0, np.nan))
    k["cumpl"] = np.select([k["proporcionalidad"] == "Directo", k["proporcionalidad"] == "Inverso"],
                           [directo, inverso], default=np.nan)
    k.loc[k["valor"].isna() | k["meta_mes"].isna(), "cumpl"] = np.nan

    ks = sql("""SELECT d.IdIndicador AS id_indicador, m.Fecha AS fecha, m.Valor, m.MetaMes, m.PctCumplimiento
                FROM rpt.IndicadorMensual m JOIN rpt.Indicador d ON d.IndicadorKey = m.IndicadorKey""")
    ks["fecha"] = pd.to_datetime(ks["fecha"])
    j = k.merge(ks, on=["id_indicador", "fecha"], how="outer", indicator=True)
    comparar("Filas KPI x mes", len(k), len(ks))
    comparar("Filas KPI x mes sin pareja entre CSV y SQL", 0, int((j["_merge"] != "both").sum()))
    comparar("KPI-mes con valor", int(k["valor"].notna().sum()), int(ks["Valor"].notna().sum()))
    comparar("KPI-mes con % de cumplimiento", int(k["cumpl"].notna().sum()), int(ks["PctCumplimiento"].notna().sum()))
    dif = (j["cumpl"] - j["PctCumplimiento"].astype(float)).abs()
    comparar("Máx. diferencia de % cumplimiento mensual", 0.0, float(dif.max(skipna=True)), TOL)

    # Muestra legible: 3 KPI (uno directo, uno inverso, uno con meta mensual)
    muestra = []
    for cond, etiqueta in [(j["proporcionalidad"] == "Directo", "directo"),
                           (j["proporcionalidad"] == "Inverso", "inverso"),
                           (j["meta"].notna(), "meta mensual")]:
        r = j[cond & j["cumpl"].notna()].sort_values(["id_indicador", "fecha"]).iloc[-1]
        comparar(f"% cumplimiento {r['id_indicador']} {r['fecha']:%Y-%m} ({etiqueta})",
                 float(r["cumpl"]), float(r["PctCumplimiento"]), TOL)

    # Totales anuales según totalizador
    k["anio"] = k["fecha"].dt.year
    agg = {"Suma": "sum", "Promedio": "mean", "Maximo": "max"}
    anual = (k.dropna(subset=["totalizador"])
              .groupby(["id_indicador", "anio", "totalizador"])["valor"]
              .agg(["sum", "mean", "max", "count"]).reset_index())
    anual["valor_anual"] = anual.apply(lambda r: r[agg[r["totalizador"]]] if r["count"] else np.nan, axis=1)
    an_sql = sql("""SELECT d.IdIndicador AS id_indicador, a.Anio AS anio, a.ValorAnual
                    FROM rpt.IndicadorAnual a JOIN rpt.Indicador d ON d.IndicadorKey = a.IndicadorKey""")
    ja = anual.merge(an_sql, on=["id_indicador", "anio"], how="left")
    comparar("KPI-año con valor anual (con totalizador)", int(anual["valor_anual"].notna().sum()),
             int(ja["ValorAnual"].notna().sum()))
    rel = ((ja["valor_anual"] - ja["ValorAnual"].astype(float)).abs() / ja["valor_anual"].abs().clip(lower=1))
    comparar("Máx. diferencia relativa de valor anual", 0.0, float(rel.max(skipna=True)), TOL)

    # ------------------------------------------------------------- Resultado
    print("| Métrica | CSV (pandas) | SQL (rpt) | Resultado |")
    print("|---|---:|---:|:---:|")
    for metrica, a, b, ok in resultados:
        print(f"| {metrica} | {a} | {b} | {'OK' if ok else 'FALLA'} |")
    fallas = sum(not r[3] for r in resultados)
    print(f"\n{len(resultados) - fallas} de {len(resultados)} comparaciones OK.")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
