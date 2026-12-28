"""Contrasta las medidas DAX del modelo con la referencia de SQL y escribe docs/validacion_dax.md.

  python scripts/validar_dax.py                consulta el modelo tal como está cargado
  python scripts/validar_dax.py --actualizar   antes vuelve a cargar los datos desde SQL Server

Requisitos: powerbi/BSC_QoriValle.pbip abierto en Power BI Desktop, PowerShell 7, pandas, numpy y pyodbc.
Compara los 24 cortes, el Grupo y las 4 unidades en los niveles KPI, objetivo, perspectiva y total.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

import ejecutar_todo as base

RAIZ = Path(__file__).resolve().parent.parent
UNIDADES = ["ALI", "BEB", "HOG", "COR"]
ALCANCES = ["GRUPO"] + UNIDADES
NOMBRE = {"GRUPO": "Grupo", "ALI": "Alimentos", "BEB": "Bebidas", "HOG": "Cuidado del Hogar", "COR": "Corporativo"}
TOL_C, TOL_REL, TOL_SOLES = 0.0000015, 0.00000001, 0.01   # cumplimiento redondeado a 6 decimales · real y meta · S/
CONTROLES = []


# ------------------------------------------------------------------ consultas
def consultas():
    corte, unidad, kpi = "Corte[Fecha de corte]", "Unidad[Código de unidad]", "Indicador[Código de KPI]"
    niveles = {"KPI": kpi, "OBJETIVO": "Indicador[Código de objetivo]", "PERSPECTIVA": "Indicador[Código de perspectiva]"}
    nucleo = '"cumpl", [Cumplimiento], "estado", [Estado del semáforo]'
    q = {}
    for alcance, u in (("G", ""), ("U", f"{unidad}, ")):
        for nivel, col in niveles.items():
            extra = ', "real", [Real], "meta", [Meta], "impacto", [Impacto en S/]' if nivel == "KPI" else ""
            q[f"{nivel}_{alcance}"] = f"EVALUATE SUMMARIZECOLUMNS({corte}, {u}{col}, {nucleo}{extra})"
            q[f"peso_{nivel}_{alcance}"] = f'EVALUATE SUMMARIZECOLUMNS({corte}, {u}{col}, "peso", [Peso efectivo], "neta", [Brecha neta])'
        # En el total se filtra por año y nombre de mes, como lo harán los segmentadores
        q[f"TOTAL_{alcance}"] = (f"EVALUATE SUMMARIZECOLUMNS(Corte[Año de corte], Corte[Número de mes de corte], Corte[Mes de corte], {u}{nucleo}, "
                                 '"kpis", [KPI evaluados], "cri", [KPI críticos], "rie", [KPI en riesgo], "cum", [KPI cumplidos], "sob", [KPI sobresalientes], '
                                 '"enmeta", [KPI en meta], "ebitda", [EBITDA], "ebitda_p", [EBITDA presupuestado], "ventas", [Ventas netas], '
                                 '"ventas_p", [Ventas netas presupuestadas], "imp_e", [Impacto en EBITDA], "imp_c", [Impacto en capital de trabajo], '
                                 '"anterior", [Cumplimiento del año anterior])')
        q[f"proy_{alcance}"] = (f'EVALUATE SUMMARIZECOLUMNS({corte}, {u}{kpi}, "proy", [Proyección de cierre], "metac", [Meta de cierre], '
                                '"cproy", [Cumplimiento proyectado], "cierre", [Cierre real], "ccierre", [Cumplimiento de cierre real])')
        q[f"proyT_{alcance}"] = f'EVALUATE SUMMARIZECOLUMNS({corte}, {u}"cproy", [Cumplimiento proyectado], "ccierre", [Cumplimiento de cierre real])'
        # Filtros: gerencia, estado y ambos, en cuatro cortes
        q[f"filtros_{alcance}"] = (f'EVALUATE SUMMARIZECOLUMNS({corte}, {u}ROLLUPADDISSUBTOTAL(Indicador[Gerencia], "todasG"), '
                                   f"TREATAS({{DATE(2025,3,1), DATE(2025,12,1), DATE(2026,6,1), DATE(2026,12,1)}}, {corte}), "
                                   '"cumpl", [Cumplimiento], "kpis", [KPI evaluados], "neta", [Brecha neta])')
        q[f"estados_{alcance}"] = (f"EVALUATE SUMMARIZECOLUMNS({corte}, {u}Estado[Código de estado], "
                                   f'ROLLUPADDISSUBTOTAL(Indicador[Gerencia], "todasG"), TREATAS({{DATE(2025,3,1), DATE(2025,12,1), DATE(2026,6,1), DATE(2026,12,1)}}, {corte}), '
                                   '"cumpl", [Cumplimiento], "kpis", [KPI evaluados])')
    q["defecto"] = 'EVALUATE ROW("mes", [Mes evaluado], "cumpl", [Cumplimiento], "texto", [Texto del corte])'
    sep = 'Corte[Año de corte] = 2026, Corte[Mes de corte] = "Setiembre"'
    q["serie"] = f'EVALUATE CALCULATETABLE(SUMMARIZECOLUMNS(Fecha[Número de mes], "cumpl", [Cumplimiento], "anterior", [Cumplimiento del año anterior]), {sep})'
    q["serie24"] = f'EVALUATE CALCULATETABLE(SUMMARIZECOLUMNS(Fecha[Inicio de mes], "cumpl", [Cumplimiento]), {sep})'
    q["serie_estado"] = f'EVALUATE CALCULATETABLE(SUMMARIZECOLUMNS(Fecha[Número de mes], "cumpl", [Cumplimiento], "anterior", [Cumplimiento del año anterior]), {sep}, Estado[Estado] = "En riesgo")'
    q["mensual"] = f'EVALUATE SUMMARIZECOLUMNS(Fecha[Inicio de mes], {kpi}, "real", [Real del mes], "meta", [Meta del mes])'
    q["iniciativas"] = (f'EVALUATE SUMMARIZECOLUMNS({corte}, "n", [Iniciativas], "sin", [Iniciativas sin iniciar], "ppto", [Presupuesto de iniciativas], '
                        '"ejec", [Ejecutado de iniciativas], "real", [Avance real], "plan", [Avance planificado], "term", [Iniciativas terminadas], "atras", [Iniciativas atrasadas])')
    q["errores"] = 'EVALUATE SELECTCOLUMNS(FILTER(INFO.MEASURES(), [State] <> 1), "medida", [Name], "error", [ErrorMessage])'
    q["medidas"] = 'EVALUATE ROW("todas", COUNTROWS(INFO.MEASURES()), "visibles", COUNTROWS(FILTER(INFO.MEASURES(), NOT [IsHidden])))'
    return q


def consultar(actualizar, modelo):
    """Reparte las consultas en cuatro procesos. Devuelve nombre -> DataFrame."""
    guion = Path(__file__).with_name("consulta_dax.ps1")

    def correr(q, *extra):
        with tempfile.TemporaryDirectory() as t:
            ent, sal = Path(t) / "q.json", Path(t) / "r.json"
            ent.write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["pwsh", "-NoProfile", "-File", str(guion), "-Consultas", str(ent), "-Salida", str(sal), "-Modelo", modelo, *extra],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                sys.exit(f"Error al consultar el modelo:\n{r.stdout}\n{r.stderr}")
            return json.loads(sal.read_text(encoding="utf-8-sig"))

    if actualizar:
        print("Actualización completa del modelo")
        correr({}, "-Actualizar")
    todas = consultas()
    pesadas = sorted(todas, key=lambda n: not n.startswith(("peso_KPI", "proy_", "KPI")))
    grupos = [{n: todas[n] for n in pesadas[i::4]} for i in range(4)]
    print(f"{len(todas)} consultas DAX")
    res = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(correr, grupos):
            res.update(r)
    tablas = {}
    for n, r in res.items():
        cols = [c.split("[")[-1].rstrip("]") for c in r["columnas"]]
        d = pd.DataFrame(r["filas"], columns=cols)
        tablas[n] = d.rename(columns={"Fecha de corte": "corte", "Código de unidad": "alcance", "Código de KPI": "codigo",
                                      "Código de objetivo": "codigo", "Código de perspectiva": "codigo"})
    return tablas, max(r["ms"] for r in res.values())


# ------------------------------------------------------------------ comparación
def control(cod, grupo, que, comparados, diferencias, muestra=None):
    CONTROLES.append((cod, grupo, que, comparados, diferencias, [] if muestra is None else list(muestra)[:10]))


def distinto(a, b, tol, rel=False):
    na, nb = pd.isna(a), pd.isna(b)
    if na or nb:
        return na != nb
    return abs(a - b) > (tol * max(1, abs(b)) if rel else tol)


def unir(t, nombre):
    """Junta el Grupo con las unidades en una sola tabla."""
    g = t[f"{nombre}_G"].assign(alcance="GRUPO")
    return pd.concat([g, t[f"{nombre}_U"]], ignore_index=True)


def leer(cn, sql):
    c = cn.cursor().execute(sql)
    filas = [[float(v) if isinstance(v, Decimal) else v for v in f] for f in c.fetchall()]
    return pd.DataFrame(filas, columns=[d[0] for d in c.description])


def cumplimiento(real, meta, sentido):
    if meta == 0:
        c = (1.0 if real <= 0 else 0.0) if sentido == "Inverso" else (1.2 if real > 0 else 1.0 if real == 0 else 0.0)
    else:
        c = real / meta if sentido == "Directo" else (1.2 if real <= 0 else meta / real)
    return round(min(1.2, max(0.0, c)), 6)


def consolidar(filas, ficha):
    """filas: {kpi: cumplimiento}. Total ponderado, con el peso de lo que falta repartido."""
    if not filas:
        return None
    arbol = {}
    for k, c in filas.items():
        f = ficha.loc[k]
        arbol.setdefault((f.perspectiva, f.perspectiva_peso), {}).setdefault((f.objetivo, f.objetivo_peso), []).append((f.indicador_peso, c))
    pond = lambda xs: sum(w * c for w, c in xs) / sum(w for w, _ in xs)
    return round(pond([(pp, pond([(po, pond(ks)) for (_, po), ks in objs.items()])) for (_, pp), objs in arbol.items()]), 6)


def proyectar(hechos, ficha, corte):
    """Rehace la proyección de un alcance. Los datos reales posteriores al corte se eliminan antes de empezar."""
    anio, mes = int(corte[:4]), int(corte[5:7])
    reales = hechos[hechos.mes <= corte]
    # Del futuro solo se conserva el plan: la meta de presupuesto o de suma, y la tasa de la meta propia
    plan = hechos[hechos.mes.str[:4] == str(anio)].drop(columns=["numerador", "denominador"])
    res = {}

    def acumulado(g, regla, n, d):
        s = g.groupby("mes")[[n, d]].sum()
        if not len(s):
            return None
        if regla == "SUMA":
            return s[n].sum()
        if regla == "PROMEDIO":
            return (s[n] / s[d]).mean()
        s = s.iloc[-1] if regla == "ULTIMO" else s.sum()
        return s[n] / s[d] if s[d] else None

    por_kpi_plan = dict(tuple(plan.groupby("indicador")))
    for k, g in reales.groupby("indicador"):
        f, tramo = ficha.loc[k], g[g.mes.str[:4] == str(anio)]
        real = acumulado(tramo, f.regla, "numerador", "denominador")
        meta = acumulado(tramo, f.regla, "meta_numerador", "meta_denominador")
        if real is None or meta is None:
            continue
        p = por_kpi_plan[k]
        if mes == 12 or (f.regla == "RATIO" and f.origen_meta != "Presupuesto"):
            metac = meta
        elif f.regla == "ULTIMO":
            ult, fin = tramo[tramo.mes == tramo.mes.max()], p[p.mes == p.mes.max()].set_index("unidad")
            tasa = (fin.meta_numerador / fin.meta_denominador).reindex(ult.unidad).to_numpy()
            metac = (tasa * ult.meta_denominador.to_numpy()).sum() / ult.meta_denominador.sum()
        else:
            metac = acumulado(p, f.regla, "meta_numerador", "meta_denominador")
        previo = g[g.mes.str[:4] == str(anio - 1)]
        a_fecha = acumulado(previo[previo.mes <= f"{anio - 1}{corte[4:]}"], f.regla, "numerador", "denominador")
        a_cierre = acumulado(previo, f.regla, "numerador", "denominador")
        if mes == 12:
            y = real
        elif f.regla == "SUMA":
            y = real * a_cierre / a_fecha if a_fecha else real * metac / meta if meta else real * 12 / mes
        else:
            y = real + (a_cierre - a_fecha if a_fecha is not None else metac - meta)
        if mes < 12:
            y = max(0, y) if f.sentido == "Inverso" else min(1, y) if f.unidad_medida == "%" else y
        res[k] = (y, metac, cumplimiento(y, metac, f.sentido))
    return res


def proyectar_alcance(args):
    hechos, ficha, cortes = args
    return {co: proyectar(hechos, ficha, co) for co in cortes}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actualizar", action="store_true", help="recarga el modelo desde SQL Server antes de comparar")
    ap.add_argument("--modelo", default="BSC_QoriValle", help="nombre de la ventana de Power BI Desktop, si se abrió el proyecto con otro nombre")
    a = ap.parse_args()
    t, lenta = consultar(a.actualizar, a.modelo)
    print("Comparación con SQL")
    cn = base.conectar()
    ref = leer(cn, "SELECT CONVERT(CHAR(10), corte, 23) AS corte, alcance, nivel, codigo, valor_real, valor_meta, cumplimiento, estado, peso_efectivo, kpi_con_dato, impacto_soles "
                   "FROM audit.vw_ReferenciaCumplimiento")
    ref["codigo"] = ref.codigo.str.strip()
    ficha = leer(cn, "SELECT * FROM rpt.Indicador").set_index("indicador")
    hechos = leer(cn, "SELECT CONVERT(CHAR(10), mes, 23) AS mes, indicador, unidad, numerador, denominador, meta_numerador, meta_denominador FROM rpt.IndicadorMensual")
    cortes = sorted(ref.corte.unique())
    clave = ["corte", "alcance", "codigo"]

    err = t["errores"]
    med = t["medidas"].iloc[0]
    control("D01", "Modelo", "Medidas con error de sintaxis o de referencia", int(med.todas), len(err), err.medida)

    # 1. Referencia por nivel
    exc_impacto = 0
    for i, nivel in enumerate(["KPI", "OBJETIVO", "PERSPECTIVA", "TOTAL"]):
        d = unir(t, nivel)
        if nivel == "TOTAL":
            d["corte"] = [f"{int(x)}-{int(m):02d}-01" for x, m in zip(d["Año de corte"], d["Número de mes de corte"])]
            d["codigo"] = "TOTAL"
        else:
            d = d.merge(unir(t, f"peso_{nivel}")[clave + ["peso"]], on=clave, how="left")
        j = ref[ref.nivel == nivel].merge(d, on=clave, how="outer", indicator="origen", suffixes=("", "_dax"))
        # Una fila sin cumplimiento en DAX equivale a que no exista en SQL
        sin_ref = j.origen == "right_only"
        if nivel == "KPI":
            exc_impacto = int((sin_ref & j.cumpl.isna() & j.impacto.notna()).sum())
        mal = j[(sin_ref & j.cumpl.notna()) | ((j.origen == "both") & np.array([distinto(x, y, TOL_C) for x, y in zip(j.cumpl, j.cumplimiento)])) | (j.origen == "left_only")]
        etiqueta = {"KPI": "KPI", "OBJETIVO": "objetivo", "PERSPECTIVA": "perspectiva", "TOTAL": "total"}[nivel]
        j2, n = j[~sin_ref], int((~sin_ref).sum())
        quien = lambda m: (m.corte + " " + m.alcance + " " + m.codigo).tolist()
        base_cod = 2 + i * 3
        control(f"D{base_cod:02d}", etiqueta.capitalize() if nivel != "KPI" else "KPI", f"Cumplimiento por {etiqueta}, incluidas filas de más o de menos", n, len(mal), quien(mal))
        m = j2[j2.estado != j2.estado_dax]
        control(f"D{base_cod + 1:02d}", etiqueta.capitalize() if nivel != "KPI" else "KPI", f"Estado del semáforo por {etiqueta}", n, len(m), quien(m))
        if nivel != "TOTAL":
            m = j2[[distinto(x, y, TOL_C) for x, y in zip(j2.peso, j2.peso_efectivo)]]
            control(f"D{base_cod + 2:02d}", etiqueta.capitalize() if nivel != "KPI" else "KPI", f"Peso efectivo en el total, por {etiqueta}", n, len(m), quien(m))
        else:
            m = j2[j2.kpis != j2.kpi_con_dato]
            control(f"D{base_cod + 2:02d}", "Total", "Número de KPI evaluados", n, len(m), quien(m))
        if nivel == "KPI":
            k_ref = j2
        if nivel == "TOTAL":
            total = d

    for cod, col, sql, tol, rel, que in (("D14", "real", "valor_real", TOL_REL, True, "Real"), ("D15", "meta", "valor_meta", TOL_REL, True, "Meta"),
                                         ("D16", "impacto", "impacto_soles", TOL_SOLES, False, "Impacto en S/")):
        m = k_ref[[distinto(x, y, tol, rel) for x, y in zip(k_ref[col], k_ref[sql])]]
        control(cod, "KPI", f"{que} por KPI", len(k_ref), len(m), quien(m))

    # 2. Conteos, impacto y cifras en soles, contra los hechos base
    kref = ref[ref.nivel == "KPI"]
    c = kref.pivot_table(index=["corte", "alcance"], columns="estado", values="codigo", aggfunc="count", fill_value=0)
    m = [f"{r.corte} {r.alcance}" for r in total.itertuples() if tuple(int(x) for x in (r.cri, r.rie, r.cum, r.sob, r.enmeta)) !=
         tuple(int(c.loc[(r.corte, r.alcance)].get(e, 0)) for e in ("Crítico", "En riesgo", "Cumplido", "Sobresaliente")) + (int(c.loc[(r.corte, r.alcance)].get("Cumplido", 0) + c.loc[(r.corte, r.alcance)].get("Sobresaliente", 0)),)]
    control("D17", "Conteos", "KPI por estado y KPI en meta", len(total), len(m), m)
    r = leer(cn, "SELECT CONVERT(CHAR(10), mes, 23) AS mes, unidad, escenario, CONVERT(FLOAT, ventas_netas) AS ventas, CONVERT(FLOAT, ebitda) AS ebitda FROM fact.Resultado")
    m1, m2 = [], []
    for f in total.itertuples():
        s = r[(r.mes >= f.corte[:4]) & (r.mes <= f.corte) & ((r.unidad == f.alcance) | (f.alcance == "GRUPO"))].groupby("escenario")[["ventas", "ebitda"]].sum()
        esperado = (s.ventas["REAL"], s.ventas["PPTO"]) if f.alcance != "COR" else (0, 0)
        if any(distinto(0 if pd.isna(x) else x, y, TOL_SOLES) for x, y in zip((f.ventas, f.ventas_p, f.ebitda, f.ebitda_p), esperado + (s.ebitda["REAL"], s.ebitda["PPTO"]))):
            m1.append(f"{f.corte} {f.alcance}")
        if distinto(f.imp_e, s.ebitda["REAL"] - s.ebitda["PPTO"], 0.5):
            m2.append(f"{f.corte} {f.alcance}")
    control("D18", "Soles", "Ventas netas y EBITDA, real y presupuesto, contra fact.Resultado (en Corporativo, que no vende, vacío equivale a 0)", len(total), len(m1), m1)
    control("D19", "Soles", "Impacto en EBITDA = EBITDA real − presupuestado (tolerancia S/ 0.50 por redondeo del acumulado)", len(total), len(m2), m2)
    caja = kref[kref.codigo.isin(["FIN-07", "FIN-08", "FIN-09"])].groupby(["corte", "alcance"]).impacto_soles.sum()
    m = [f"{f.corte} {f.alcance}" for f in total.itertuples() if distinto(f.imp_c, caja.get((f.corte, f.alcance)), 1.5 * TOL_SOLES + 1e-6)]
    control("D20", "Soles", "Impacto en capital de trabajo = cobro + inventario + pago (tolerancia S/ 0.015: SQL guarda cada uno redondeado a céntimos)", len(total), len(m), m)
    p = unir(t, "peso_KPI").groupby(["corte", "alcance"]).neta.sum()
    m = [f"{f.corte} {f.alcance}" for f in total.itertuples() if distinto(p[(f.corte, f.alcance)], (1 - f.cumpl) * 100, 0.0002)]
    control("D21", "Brechas", "La suma de las brechas netas es 100 % menos el cumplimiento total", len(total), len(m), m)

    # 3. Tiempo
    tot_ref = ref[ref.nivel == "TOTAL"].set_index(["corte", "alcance"]).cumplimiento
    m = [f"{f.corte} {f.alcance}" for f in total.itertuples() if distinto(f.anterior, tot_ref.get((f"{int(f.corte[:4]) - 1}{f.corte[4:]}", f.alcance)), TOL_C)]
    control("D22", "Tiempo", "Cumplimiento del año anterior; vacío en 2025", len(total), len(m), m)
    d = t["defecto"].iloc[0]
    control("D23", "Tiempo", "Sin selección, el corte es diciembre de 2026", 1, int(d.mes != cortes[-1] or distinto(d.cumpl, tot_ref[(cortes[-1], "GRUPO")], TOL_C)))
    s = t["serie"].set_index("Número de mes")
    m = [f"mes {i}" for i in range(1, 13) if distinto(s.cumpl.get(i), tot_ref[(f"2026-{i:02d}-01", "GRUPO")] if i <= 9 else None, TOL_C)
         or distinto(s.anterior.get(i), tot_ref[(f"2025-{i:02d}-01", "GRUPO")] if i <= 9 else None, TOL_C)]
    s = t["serie24"].set_index("Inicio de mes").cumpl
    m += [x for x in cortes if distinto(s.get(x), tot_ref[(x, "GRUPO")] if x <= "2026-09-01" else None, TOL_C)]
    control("D24", "Tiempo", "Con corte en setiembre de 2026, la serie muestra enero–setiembre y nada después (eje de meses y eje de 24 meses)", 36, len(m), m)
    k = {(x.corte, x.alcance, x.codigo): (x.cumplimiento, x.estado) for x in kref.itertuples()}
    fijos = [x for x in ficha.index if k.get(("2026-09-01", "GRUPO", x), (0, ""))[1] == "En riesgo"]
    s, m = t["serie_estado"].set_index("Número de mes"), []
    for i in range(1, 13):
        for col, anio in (("cumpl", 2026), ("anterior", 2025)):
            esp = consolidar({x: k[(f"{anio}-{i:02d}-01", "GRUPO", x)][0] for x in fijos if (f"{anio}-{i:02d}-01", "GRUPO", x) in k}, ficha) if i <= 9 else None
            if distinto(s[col].get(i), esp, TOL_C):
                m.append(f"{anio}-{i:02d}")
    control("D25", "Tiempo", f"Con filtro «En riesgo», la serie sigue a los mismos {len(fijos)} KPI que tienen ese estado al corte", 24, len(m), m)
    h = hechos.groupby(["mes", "indicador"])[["numerador", "denominador", "meta_numerador", "meta_denominador"]].sum()
    d = t["mensual"].rename(columns={"Inicio de mes": "mes"}).set_index(["mes", "codigo"])
    m = []
    for (mes_, x), f in h.iterrows():
        suma = ficha.regla[x] == "SUMA"
        for col, n, de in (("real", f.numerador, f.denominador), ("meta", f.meta_numerador, f.meta_denominador)):
            if (mes_, x) not in d.index or distinto(d[col][(mes_, x)], n if suma else n / de, TOL_REL, True):
                m.append(f"{mes_} {x} {col}")
    control("D26", "Tiempo", "Real y meta del mes, sin acumular, contra los hechos", 2 * len(h), len(m) + len(d.index.difference(h.index)), m)

    # 4. Filtros de gerencia y estado
    m1, m2, m3, n1, n2 = [], [], [], 0, 0
    por = {}
    for (co, al, x), v in k.items():
        por.setdefault((co, al), {})[x] = v
    nom_est = {"CRI": "Crítico", "RIE": "En riesgo", "CUM": "Cumplido", "SOB": "Sobresaliente"}
    for f in unir(t, "filtros").itertuples():
        sub = {x: v[0] for x, v in por[(f.corte, f.alcance)].items() if f.todasG or ficha.gerencia[x] == f.Gerencia}
        n1 += 1
        if distinto(f.cumpl, consolidar(sub, ficha), TOL_C) or int(f.kpis or 0) != len(sub):
            m1.append(f"{f.corte} {f.alcance} {f.Gerencia or 'todas'}")
        if sub and distinto(f.neta, (1 - f.cumpl) * 100, 0.0002):
            m3.append(f"{f.corte} {f.alcance} {f.Gerencia or 'todas'}")
    e = unir(t, "estados").rename(columns={"Código de estado": "est"})
    vistos = {(f.corte, f.alcance, f.est, None if f.todasG else f.Gerencia): (f.cumpl, f.kpis) for f in e.itertuples()}
    for (co, al) in {(f.corte, f.alcance) for f in e.itertuples()}:
        for es, nombre in nom_est.items():
            for ge in [None] + sorted(ficha.gerencia.unique()):
                sub = {x: v[0] for x, v in por[(co, al)].items() if v[1] == nombre and (ge is None or ficha.gerencia[x] == ge)}
                cu, nk = vistos.get((co, al, es, ge), (None, 0))
                n2 += 1
                if distinto(cu, consolidar(sub, ficha), TOL_C) or int(0 if pd.isna(nk) else nk) != len(sub):
                    m2.append(f"{co} {al} {nombre} {ge or 'todas'}")
    control("D27", "Filtros", "Gerencia: cumplimiento y número de KPI, en 4 cortes y 5 alcances", n1, len(m1), m1)
    control("D28", "Filtros", "Estado, solo y combinado con gerencia: cumplimiento y número de KPI", n2, len(m2), m2)
    control("D29", "Filtros", "Con filtro de gerencia, las brechas netas suman 100 % menos el cumplimiento de esa gerencia", n1, len(m3), m3)

    # 5. Proyección
    d = unir(t, "proy").set_index(clave)
    dt = unir(t, "proyT").set_index(["corte", "alcance"])
    m1, m2, m3, m4, n, nd = [], [], [], [], 0, 0
    # Solo se proyecta con un año anterior completo: los cortes de 2026
    con_previo = [co for co in cortes if co >= "2026"]
    with ProcessPoolExecutor(5) as ex:
        recalculo = dict(zip(ALCANCES, ex.map(proyectar_alcance, [(hechos if al == "GRUPO" else hechos[hechos.unidad == al], ficha, con_previo) for al in ALCANCES])))
    for al in ALCANCES:
        for co in con_previo:
            y = recalculo[al][co]
            for x, (pr, mc, cp) in y.items():
                n += 1
                f = d.loc[(co, al, x)] if (co, al, x) in d.index else None
                if f is None or distinto(f.proy, pr, 1e-7, True) or distinto(f.metac, mc, 1e-7, True) or distinto(f.cproy, cp, TOL_C):
                    m1.append(f"{co} {al} {x}")
                if co.endswith("-12-01"):
                    nd += 1
                    q = kref[(kref.corte == co) & (kref.alcance == al) & (kref.codigo == x)].iloc[0]
                    if distinto(f.proy, q.valor_real, TOL_REL, True) or distinto(f.cproy, q.cumplimiento, TOL_C):
                        m3.append(f"{co} {al} {x}")
            if distinto(dt.cproy[(co, al)], consolidar({x: v[2] for x, v in y.items()}, ficha), TOL_C):
                m2.append(f"{co} {al}")
            if co.endswith("-12-01") and distinto(dt.cproy[(co, al)], tot_ref[(co, al)], TOL_C):
                m4.append(f"{co} {al}")
    sobra = int(d.proy.notna().sum()) - n
    control("D30", "Proyección", "Proyección, meta y cumplimiento de cierre por KPI, contra un recálculo en Python que no recibe datos reales posteriores al corte", n, len(m1) + abs(sobra), m1)
    control("D31", "Proyección", "Cumplimiento total proyectado, contra el mismo recálculo", len(dt), len(m2), m2)
    control("D32", "Proyección", "En diciembre la proyección es igual al real, por KPI y total", nd + len(ALCANCES), len(m3) + len(m4), m3 + m4)
    m = [f"{i} {c}" for tabla in (d, dt) for c in ("proy", "metac", "cproy", "cierre", "ccierre") if c in tabla
         for i in tabla.index[tabla[c].notna()] if str(i[0]) < "2026"]
    control("D34", "Proyección", "La proyección y su contraste están vacíos en los cortes de 2025, por KPI y total", (len(cortes) - len(con_previo)) * len(ALCANCES), len(m), m)

    # 6. Iniciativas
    ini = leer(cn, "SELECT iniciativa, CONVERT(CHAR(10), fecha_fin, 23) AS fin, presupuesto FROM rpt.Iniciativa").set_index("iniciativa")
    av = leer(cn, "SELECT CONVERT(CHAR(10), mes, 23) AS mes, iniciativa, avance_plan, avance_real, ejecutado_acumulado FROM rpt.AvanceIniciativa")
    m = []
    for f in t["iniciativas"].itertuples():
        x = av[av.mes == f.corte].join(ini, on="iniciativa")
        fin_mes = str((pd.Timestamp(f.corte) + pd.offsets.MonthEnd(0)).date())
        ter = x.avance_real >= 0.99995
        atr = ~ter & ((x.fin < fin_mes) | (x.avance_real < x.avance_plan - 0.05))
        pp = x.presupuesto.sum()
        esp = (len(x), len(ini) - len(x), pp, x.ejecutado_acumulado.sum(), (x.avance_real * x.presupuesto).sum() / pp, (x.avance_plan * x.presupuesto).sum() / pp, ter.sum(), atr.sum())
        if any(distinto(0 if pd.isna(v) else v, w, 1e-6, True) for v, w in zip((f.n, f.sin, f.ppto, f.ejec, f.real, f.plan, f.term, f.atras), esp)):
            m.append(f.corte)
    control("D33", "Iniciativas", "Cantidad, presupuesto, ejecutado, avance, terminadas y atrasadas por corte", len(t["iniciativas"]), len(m), m)

    escribir(ficha, d, dt, tot_ref, med, exc_impacto, lenta)
    malos = [c for c in CONTROLES if c[4]]
    print(f"\n{len(CONTROLES) - len(malos)} de {len(CONTROLES)} controles correctos · {sum(c[3] for c in CONTROLES):,} comparaciones")
    for c in malos:
        print(f"  FALLA {c[0]} {c[2]}: {c[4]} de {c[3]} · {c[5]}")
    sys.exit(1 if malos else 0)


# ------------------------------------------------------------------ documento
def es(x, d=1, signo=False):
    s = f"{x:+,.{d}f}" if signo else f"{x:,.{d}f}"
    return s.replace("-", "−")


def escribir(ficha, d, dt, tot, med, exc, lenta):
    ok = sum(1 for c in CONTROLES if not c[4])
    L = ["# Validación de las medidas DAX", "",
         f"Generado por `scripts/validar_dax.py` el {datetime.now():%d/%m/%Y %H:%M}, contra el modelo abierto en Power BI Desktop ({int(med.todas)} medidas, {int(med.visibles)} visibles).", "",
         f"**Resultado: {ok} de {len(CONTROLES)} controles correctos**, con {es(sum(c[3] for c in CONTROLES), 0)} comparaciones. "
         + ("No hay diferencias." if ok == len(CONTROLES) else "Las diferencias se detallan abajo."), "",
         "Cubre los 24 cortes, el Grupo y las 4 unidades. Tolerancias: 0.0000015 en cumplimiento (redondeado a 6 decimales), una cienmillonésima relativa en real y meta, y S/ 0.01 en impacto, salvo donde se indica.", "",
         "| Código | Grupo | Qué comprueba | Comparados | Diferencias | Resultado |", "| --- | --- | --- | ---: | ---: | --- |"]
    L += [f"| {c[0]} | {c[1]} | {c[2]} | {es(c[3], 0)} | {c[4]} | {'OK' if not c[4] else 'FALLA'} |" for c in CONTROLES]
    malos = [c for c in CONTROLES if c[4]]
    if malos:
        L += ["", "### Diferencias (hasta 10 por control)", ""] + [f"- **{c[0]}:** {'; '.join(map(str, c[5]))}" for c in malos]
    L += ["", f"**Diferencia de alcance conocida.** En Corporativo, «Gasto operativo sobre ventas» no se evalúa porque la unidad no vende, así que SQL no guarda esa fila. DAX deja en blanco su real, meta y cumplimiento, "
          f"pero sí muestra su impacto en S/ ({exc} cortes), porque ese gasto forma parte del EBITDA del Grupo. Sin él, la suma de las unidades no daría el impacto del Grupo.", "",
          "## Precisión de la proyección de cierre en 2026", "",
          "Se compara lo que el modelo habría proyectado en cada corte con el cierre real de diciembre. «Sin proyectar» es el error de tomar el cumplimiento del corte como si fuera el cierre.", "",
          "### Cumplimiento total", "",
          "| Alcance | Cierre real | Proyección a junio | Error | Sin proyectar | Proyección a setiembre | Error | Sin proyectar |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for al in ALCANCES:
        fin = tot[("2026-12-01", al)]
        celdas = []
        for co in ("2026-06-01", "2026-09-01"):
            y = dt.cproy[(co, al)]
            celdas += [f"{es(y * 100)} %", f"{es((y - fin) * 100, 1, True)} pp", f"{es((tot[(co, al)] - fin) * 100, 1, True)} pp"]
        L.append(f"| {NOMBRE[al]} | {es(fin * 100)} % | " + " | ".join(celdas) + " |")
    g = d.reset_index()
    g = g[(g.alcance == "GRUPO") & g.corte.isin(["2026-06-01", "2026-09-01"]) & g.proy.notna()].copy()
    g["regla"] = g.codigo.map(ficha.regla)
    g["ev"] = (g.proy / g.cierre - 1).abs() * 100
    g["ec"] = (g.cproy - g.ccierre) * 100
    g["ea"] = g.ec.abs()
    L += ["", "### Por regla de acumulación, KPI del Grupo", "",
          "Error absoluto del valor (en % del cierre real) y del cumplimiento (en puntos).", "",
          "| Regla | KPI | Valor, junio: media | Mediana | Cumpl., junio: media | Valor, set.: media | Mediana | Cumpl., set.: media |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for nombre, regla in (("Suma", "SUMA"), ("Ratio", "RATIO"), ("Último valor", "ULTIMO"), ("Promedio", "PROMEDIO"), ("**Todos**", None)):
        fila = []
        for co in ("2026-06-01", "2026-09-01"):
            s = g[(g.corte == co) & ((g.regla == regla) | (regla is None))]
            fila += [f"{es(s.ev.mean())} %", f"{es(s.ev.median())} %", f"{es(s.ea.mean())} pp"]
        L.append(f"| {nombre} | {len(s)} | " + " | ".join(fila) + " |")
    L += ["", "### KPI con mayor error de cumplimiento a junio", "", "| KPI | Cumpl. proyectado | Cierre real | Error a junio | Error a setiembre |", "| --- | ---: | ---: | ---: | ---: |"]
    sep = g[g.corte == "2026-09-01"].set_index("codigo").ec
    for f in g[g.corte == "2026-06-01"].sort_values("ea", ascending=False).head(6).itertuples():
        L.append(f"| {ficha.indicador_nombre[f.codigo]} | {es(f.cproy * 100)} % | {es(f.ccierre * 100)} % | {es(f.ec, 1, True)} pp | {es(sep[f.codigo], 1, True)} pp |")
    L += ["", "El método se explica en [medidas.md](medidas.md). El error se mide con un solo año, así que orienta sobre el método, pero no garantiza la misma precisión en otro año.", "",
          "## Cómo repetirlo", "", "Con `powerbi/BSC_QoriValle.pbip` abierto en Power BI Desktop:", "",
          "```powershell", "python scripts/validar_dax.py --actualizar", "```", "",
          f"La consulta más lenta tardó {es(lenta / 1000)} s.", ""]
    (RAIZ / "docs" / "validacion_dax.md").write_text("\n".join(L), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
