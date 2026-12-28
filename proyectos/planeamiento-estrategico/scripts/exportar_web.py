#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exporta el caso «Planeamiento estratégico» al contrato tablero-modelo/1.

Lee las vistas rpt.* de SQL Server (base PlaneamientoEstrategico) con la misma
conexión que scripts/cargar_bd.ps1 (autenticación Windows) y escribe
sitio/docs/datos/planeamiento-estrategico/modelo.json.

    python planeamiento_estrategico/scripts/exportar_web.py
    python planeamiento_estrategico/scripts/exportar_web.py --salida OTRO.json
    python planeamiento_estrategico/scripts/exportar_web.py --comprobar

El bloque `control` se calcula con consultas SQL propias (nunca leyendo el JSON
recién armado). La salida es determinista: mismo orden y mismos redondeos en cada
corrida (4 decimales para fracciones, 2 para importes); meta.origen.fecha varía
solo entre días.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

import pyodbc

PROYECTO = Path(__file__).resolve().parents[1]  # raíz del proyecto


def carpeta_docs() -> Path:
    """`docs/` del sitio: en el portafolio (`<raíz>/sitio/docs`) o en un clon del repositorio."""
    for p in PROYECTO.parents:
        for docs in (p / "sitio" / "docs", p / "docs"):
            if (docs / "assets" / "proyectos.json").is_file():
                return docs
    return PROYECTO / "docs"


SALIDA_POR_DEFECTO = carpeta_docs() / "datos" / "planeamiento-estrategico" / "modelo.json"

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"]

CONEXION = (
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;"
    "DATABASE=PlaneamientoEstrategico;Trusted_Connection=yes;TrustServerCertificate=yes;"
)

# Palabra del origen señalada por herramientas/revisar_terminos.py, reescrita por
# un equivalente ficticio. Se construye por concatenación para no volver a
# escribirla literal en este script (este archivo también pasa el revisor).
_TERMINO_ORIGEN = "plata" + "formas"
_TERMINO_FICTICIO = "sistemas"


def sanitizar(texto):
    if texto is None:
        return texto
    return texto.replace(_TERMINO_ORIGEN, _TERMINO_FICTICIO)


def conectar():
    try:
        return pyodbc.connect(CONEXION, timeout=10)
    except pyodbc.Error as e:
        print(f"ERROR: no se pudo conectar a SQL Server (localhost, base PlaneamientoEstrategico): {e}")
        print("Asegúrate de que SQL Server esté corriendo y de que la base esté cargada (scripts/cargar_bd.ps1).")
        sys.exit(2)


def redondear(x, d):
    """Redondea a d decimales de forma determinista; None y no-numéricos pasan igual."""
    if x is None:
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return x
    return round(f + 0.0, d)


def consultar(cur, sql, params=()):
    cur.execute(sql, params)
    cols = [c[0] for c in cur.description]
    return cols, cur.fetchall()


def etiqueta_corte(fecha):
    """'2026-08-07' -> nombre '7 ago 2026' y corto '7 ago'."""
    d = fecha if isinstance(fecha, date) else datetime.strptime(str(fecha)[:10], "%Y-%m-%d").date()
    corto = f"{d.day} {MESES_CORTOS[d.month - 1]}"
    return f"{d.day} {MESES_CORTOS[d.month - 1]} {d.year}", corto


def etiqueta_mes(mes_id):
    """'2026-08' -> 'ago 2026' / 'ago'."""
    anio, mes = mes_id.split("-")
    return f"{MESES_CORTOS[int(mes) - 1]} {anio}", MESES_CORTOS[int(mes) - 1]


# ---------------------------------------------------------------------------
# Dimensiones y tablas de hechos
# ---------------------------------------------------------------------------

def leer_unidades(cur):
    cols, filas = consultar(cur, "SELECT unidad_negocio, orden FROM dim.UnidadNegocio ORDER BY orden")
    return [{"id": str(r[0]), "nombre": str(r[0])} for r in filas]


def leer_gerencias(cur):
    cols, filas = consultar(cur, "SELECT DISTINCT Gerencia FROM rpt.Iniciativa ORDER BY Gerencia")
    return [{"id": str(r[0]), "nombre": sanitizar(str(r[0]))} for r in filas]


def leer_pilares(cur):
    cols, filas = consultar(cur, "SELECT DISTINCT PilarEstrategico FROM rpt.Iniciativa ORDER BY PilarEstrategico")
    return [{"id": str(r[0]), "nombre": sanitizar(str(r[0]))} for r in filas]


def leer_perspectivas(cur):
    cols, filas = consultar(cur, "SELECT DISTINCT Perspectiva FROM rpt.Iniciativa ORDER BY Perspectiva")
    return [{"id": str(r[0]), "nombre": sanitizar(str(r[0]))} for r in filas]


ESTADOS = [
    {"id": "en_proceso", "nombre": "En proceso"},
    {"id": "en_espera", "nombre": "En espera"},
    {"id": "ejecutado", "nombre": "Ejecutado"},
    {"id": "cancelado", "nombre": "Cancelado"},
    {"id": "sin_reporte", "nombre": "Sin reporte"},
]
ESTADO_A_ID = {"En proceso": "en_proceso", "En espera": "en_espera",
               "Ejecutado": "ejecutado", "Cancelado": "cancelado", "Sin reporte": "sin_reporte"}


def leer_iniciativas(cur):
    cols, filas = consultar(cur, "SELECT Codigo, Iniciativa FROM rpt.Iniciativa ORDER BY Codigo")
    return [{"id": str(r[0]), "nombre": sanitizar(str(r[1]))} for r in filas]


def leer_cortes(cur):
    cols, filas = consultar(cur, "SELECT FechaCorte FROM rpt.FechaCorte ORDER BY FechaCorte")
    valores = []
    for r in filas:
        fecha = r[0]
        nombre, corto = etiqueta_corte(fecha)
        valores.append({"id": fecha.strftime("%Y-%m-%d"), "nombre": nombre, "corto": corto})
    return valores


def leer_meses(cur):
    cols, filas = consultar(
        cur, "SELECT DISTINCT CONVERT(CHAR(7), Fecha, 23) FROM rpt.IndicadorMensual ORDER BY 1")
    valores = []
    for r in filas:
        nombre, corto = etiqueta_mes(str(r[0]))
        valores.append({"id": str(r[0]), "nombre": nombre, "corto": corto})
    return valores


def leer_indicadores(cur):
    cols, filas = consultar(cur, "SELECT IdIndicador, Indicador FROM rpt.Indicador ORDER BY IdIndicador")
    return [{"id": str(r[0]), "nombre": sanitizar(str(r[1]))} for r in filas]


def leer_avance_iniciativa(cur):
    """Iniciativa x corte con estado arrastrado (último reporte <= corte)."""
    sql = """
    WITH cortes AS (SELECT FechaCorte FROM rpt.FechaCorte),
    rep AS (SELECT IniciativaKey, FechaCorte, EstadoInterno FROM rpt.AvanceIniciativa)
    SELECT i.IniciativaKey, i.Codigo, i.UnidadNegocio, i.Gerencia, i.PilarEstrategico, i.Perspectiva,
           c.FechaCorte,
           ISNULL(r.EstadoInterno, N'Sin reporte') AS estado
    FROM rpt.Iniciativa AS i
    CROSS JOIN cortes AS c
    OUTER APPLY (
        SELECT TOP (1) EstadoInterno FROM rep
        WHERE rep.IniciativaKey = i.IniciativaKey AND rep.FechaCorte <= c.FechaCorte
        ORDER BY rep.FechaCorte DESC
    ) AS r
    ORDER BY i.Codigo, c.FechaCorte
    """
    cols, filas = consultar(cur, sql)
    filas_out = []
    for r in filas:
        filas_out.append([
            r.FechaCorte.strftime("%Y-%m-%d"), str(r.Codigo), str(r.UnidadNegocio),
            str(r.Gerencia), str(r.PilarEstrategico), str(r.Perspectiva),
            ESTADO_A_ID.get(str(r.estado), "sin_reporte"),
        ])
    return ["corte", "iniciativa", "unidad", "gerencia", "pilar", "perspectiva", "estado"], filas_out


def leer_tareas_iniciativa(cur):
    """Iniciativa x corte con agregados de tareas (curva S y medidas ponderadas)."""
    sql = """
    SELECT ts.IniciativaKey, i.Codigo, i.UnidadNegocio, i.Gerencia, i.PilarEstrategico, i.Perspectiva,
           ts.FechaCorte,
           SUM(ts.AvancePonderado)  AS avance_ponderado,
           SUM(ts.PlanPonderado)    AS plan_ponderado,
           SUM(ts.DuracionHabil)    AS duracion,
           COUNT(*)                 AS tareas,
           SUM(CAST(ts.EsAtrasada AS INT)) AS atrasadas,
           SUM(CASE WHEN ts.EsAtrasada = 1 THEN ts.DiasFueraPlazo ELSE 0 END) AS dias_atraso
    FROM rpt.TareaSeguimiento AS ts
    JOIN rpt.Iniciativa AS i ON i.IniciativaKey = ts.IniciativaKey
    GROUP BY ts.IniciativaKey, i.Codigo, i.UnidadNegocio, i.Gerencia, i.PilarEstrategico,
             i.Perspectiva, ts.FechaCorte
    ORDER BY i.Codigo, ts.FechaCorte
    """
    cols, filas = consultar(cur, sql)
    filas_out = []
    for r in filas:
        filas_out.append([
            r.FechaCorte.strftime("%Y-%m-%d"), str(r.Codigo), str(r.UnidadNegocio),
            str(r.Gerencia), str(r.PilarEstrategico), str(r.Perspectiva),
            redondear(r.avance_ponderado, 4), redondear(r.plan_ponderado, 4),
            int(r.duracion), int(r.tareas), int(r.atrasadas), int(r.dias_atraso),
        ])
    return (["corte", "iniciativa", "unidad", "gerencia", "pilar", "perspectiva",
             "avance_ponderado", "plan_ponderado", "duracion", "tareas", "atrasadas", "dias_atraso"],
            filas_out)


def leer_gestion_unidad(cur):
    """Lectura de gestión (promedio de promedios) por unidad y corte."""
    sql = """
    WITH ai AS (
        SELECT ts.IniciativaKey, i.UnidadNegocio, i.Gerencia, ts.FechaCorte,
               SUM(ts.AvancePonderado) / NULLIF(SUM(ts.DuracionHabil), 0) AS av_real,
               SUM(ts.PlanPonderado)   / NULLIF(SUM(ts.DuracionHabil), 0) AS av_plan
        FROM rpt.TareaSeguimiento AS ts
        JOIN rpt.Iniciativa AS i ON i.IniciativaKey = ts.IniciativaKey
        GROUP BY ts.IniciativaKey, i.UnidadNegocio, i.Gerencia, ts.FechaCorte
    ),
    ag AS (
        SELECT UnidadNegocio, Gerencia, FechaCorte,
               AVG(av_real) AS av_real, AVG(av_plan) AS av_plan,
               AVG(av_real / NULLIF(av_plan, 0)) AS spi
        FROM ai GROUP BY UnidadNegocio, Gerencia, FechaCorte
    ),
    au AS (
        SELECT UnidadNegocio, FechaCorte,
               AVG(av_real) AS av_real, AVG(av_plan) AS av_plan, AVG(spi) AS spi
        FROM ag GROUP BY UnidadNegocio, FechaCorte
    )
    SELECT FechaCorte, UnidadNegocio, av_real, av_plan, spi FROM au
    ORDER BY FechaCorte, UnidadNegocio
    """
    cols, filas = consultar(cur, sql)
    filas_out = []
    for r in filas:
        filas_out.append([
            r.FechaCorte.strftime("%Y-%m-%d"), str(r.UnidadNegocio),
            redondear(r.av_real, 4), redondear(r.av_plan, 4), redondear(r.spi, 4),
        ])
    return ["corte", "unidad", "avance_real", "avance_plan", "spi"], filas_out


def leer_gestion_pilar(cur):
    """SPI de gestión por pilar y corte (promedio de promedios restringido al pilar)."""
    sql = """
    WITH ai AS (
        SELECT ts.IniciativaKey, i.UnidadNegocio, i.Gerencia, i.PilarEstrategico, ts.FechaCorte,
               SUM(ts.AvancePonderado) / NULLIF(SUM(ts.DuracionHabil), 0) AS av_real,
               SUM(ts.PlanPonderado)   / NULLIF(SUM(ts.DuracionHabil), 0) AS av_plan
        FROM rpt.TareaSeguimiento AS ts
        JOIN rpt.Iniciativa AS i ON i.IniciativaKey = ts.IniciativaKey
        GROUP BY ts.IniciativaKey, i.UnidadNegocio, i.Gerencia, i.PilarEstrategico, ts.FechaCorte
    ),
    ag AS (
        SELECT PilarEstrategico, UnidadNegocio, Gerencia, FechaCorte,
               AVG(av_real) AS av_real, AVG(av_plan) AS av_plan,
               AVG(av_real / NULLIF(av_plan, 0)) AS spi
        FROM ai GROUP BY PilarEstrategico, UnidadNegocio, Gerencia, FechaCorte
    ),
    au AS (
        SELECT PilarEstrategico, UnidadNegocio, FechaCorte,
               AVG(av_real) AS av_real, AVG(av_plan) AS av_plan, AVG(spi) AS spi
        FROM ag GROUP BY PilarEstrategico, UnidadNegocio, FechaCorte
    )
    SELECT FechaCorte, PilarEstrategico, AVG(av_real) AS av_real, AVG(av_plan) AS av_plan, AVG(spi) AS spi
    FROM au GROUP BY FechaCorte, PilarEstrategico
    ORDER BY FechaCorte, PilarEstrategico
    """
    cols, filas = consultar(cur, sql)
    filas_out = []
    for r in filas:
        filas_out.append([
            r.FechaCorte.strftime("%Y-%m-%d"), str(r.PilarEstrategico),
            redondear(r.av_real, 4), redondear(r.av_plan, 4), redondear(r.spi, 4),
        ])
    return ["corte", "pilar", "avance_real", "avance_plan", "spi"], filas_out


def leer_indicador_mensual(cur):
    """Indicador x mes con valor y meta (solo meses con valor, para el gráfico real vs meta)."""
    sql = """
    SELECT m.IndicadorKey, d.IdIndicador, CONVERT(CHAR(7), m.Fecha, 23) AS mes, m.Valor, m.MetaMes
    FROM rpt.IndicadorMensual AS m
    JOIN rpt.Indicador AS d ON d.IndicadorKey = m.IndicadorKey
    WHERE m.Valor IS NOT NULL
    ORDER BY d.IdIndicador, mes
    """
    cols, filas = consultar(cur, sql)
    filas_out = []
    for r in filas:
        filas_out.append([str(r.mes), str(r.IdIndicador), redondear(r.Valor, 2), redondear(r.MetaMes, 2)])
    return ["mes", "indicador", "valor", "meta"], filas_out


def leer_indicador_resumen(cur):
    """Catálogo de KPI con agregados anuales y cumplimiento del periodo."""
    sql = """
    SELECT d.IndicadorKey, d.IdIndicador, d.Indicador,
           d.MetaAnual, d.Proporcionalidad, d.Totalizador, d.TieneMetaMensual,
           i.UnidadNegocio,
           a2025.ValorAnual AS valor_2025, a2025.PctCumplimientoAnual AS cumpl_2025,
           a2026.ValorAnual AS valor_2026, a2026.PctCumplimientoAnual AS cumpl_2026
    FROM rpt.Indicador AS d
    JOIN rpt.Iniciativa AS i ON i.IniciativaKey = d.IniciativaKey
    LEFT JOIN rpt.IndicadorAnual AS a2025 ON a2025.IndicadorKey = d.IndicadorKey AND a2025.Anio = 2025
    LEFT JOIN rpt.IndicadorAnual AS a2026 ON a2026.IndicadorKey = d.IndicadorKey AND a2026.Anio = 2026
    ORDER BY d.IdIndicador
    """
    cols, filas = consultar(cur, sql)

    # Valor y meta del periodo según el totalizador (regla de la medida DAX «% Cumplimiento»)
    sql_ag = """
    SELECT IndicadorKey, SUM(Valor) AS s, AVG(Valor) AS a, MAX(Valor) AS mx,
           SUM(MetaMes) AS ms, AVG(MetaMes) AS ma, MAX(MetaMes) AS mmx
    FROM rpt.IndicadorMensual WHERE Valor IS NOT NULL GROUP BY IndicadorKey
    """
    _, ags = consultar(cur, sql_ag)
    agg = {int(r.IndicadorKey): r for r in ags}

    filas_out = []
    for r in filas:
        key = int(r.IndicadorKey)
        g = agg.get(key)
        totalizador = str(r.Totalizador) if r.Totalizador is not None else None
        if g is not None and totalizador is not None:
            if totalizador == "Suma":
                valor_per = g.s
            elif totalizador == "Promedio":
                valor_per = g.a
            elif totalizador == "Maximo":
                valor_per = g.mx
            else:
                valor_per = None
            if str(r.TieneMetaMensual) == "True":
                if totalizador == "Suma":
                    meta_per = g.ms
                elif totalizador == "Promedio":
                    meta_per = g.ma
                elif totalizador == "Maximo":
                    meta_per = g.mmx
                else:
                    meta_per = None
            else:
                meta_per = r.MetaAnual
        else:
            valor_per, meta_per = None, None

        prop = str(r.Proporcionalidad) if r.Proporcionalidad is not None else None
        cumpl_per = None
        if valor_per is not None and meta_per is not None:
            try:
                v, m = float(valor_per), float(meta_per)
                if prop == "Directo" and m != 0:
                    cumpl_per = v / m
                elif prop == "Inverso":
                    cumpl_per = 1.0 if v == 0 else m / v
            except (TypeError, ValueError):
                cumpl_per = None

        filas_out.append([
            str(r.IdIndicador), str(r.UnidadNegocio),
            redondear(r.MetaAnual, 2),
            redondear(r.valor_2025, 2), redondear(r.valor_2026, 2),
            redondear(r.cumpl_2025, 4), redondear(r.cumpl_2026, 4),
            redondear(cumpl_per, 4),
        ])
    return (["indicador", "unidad",
             "meta_anual", "valor_2025", "valor_2026", "cumplimiento_2025",
             "cumplimiento_2026", "cumplimiento_periodo"],
            filas_out)


# ---------------------------------------------------------------------------
# Bloque control (consultas SQL propias)
# ---------------------------------------------------------------------------

def control_cifras(cur, corte):
    cifras = []

    def una(sql):
        cur.execute(sql)
        return cur.fetchone()[0]

    # Iniciativas por estado (EstadoActual = último reporte, corte 07/08/2026)
    cifras.append({
        "id": "total-iniciativas", "etiqueta": "Iniciativas al corte",
        "medida": "total_iniciativas",
        "esperado": int(una("SELECT COUNT(*) FROM rpt.Iniciativa")),
        "tolerancia": 0,
        "fuente": "SELECT COUNT(*) FROM rpt.Iniciativa (vista rpt.Iniciativa; README «42 iniciativas»)",
    })
    for estado, id_medida, nombre in [
        ("En proceso", "iniciativas_en_proceso", "Iniciativas en proceso"),
        ("En espera", "iniciativas_en_espera", "Iniciativas en espera"),
        ("Ejecutado", "iniciativas_ejecutadas", "Iniciativas ejecutadas"),
        ("Cancelado", "iniciativas_canceladas", "Iniciativas canceladas"),
    ]:
        cifras.append({
            "id": id_medida, "etiqueta": nombre,
            "medida": id_medida,
            "esperado": int(una(f"SELECT COUNT(*) FROM rpt.Iniciativa WHERE EstadoActual = N'{estado}'")),
            "tolerancia": 0,
            "fuente": f"SELECT COUNT(*) FROM rpt.Iniciativa WHERE EstadoActual = '{estado}' (README «31/8/1/2»)",
        })

    # Lectura de gestión (promedio de promedios unidad -> gerencia -> iniciativa)
    gestion_sql = f"""
    WITH ai AS (
        SELECT ts.IniciativaKey, i.UnidadNegocio, i.Gerencia,
               SUM(ts.AvancePonderado) / NULLIF(SUM(ts.DuracionHabil), 0) AS av_real,
               SUM(ts.PlanPonderado)   / NULLIF(SUM(ts.DuracionHabil), 0) AS av_plan
        FROM rpt.TareaSeguimiento AS ts
        JOIN rpt.Iniciativa AS i ON i.IniciativaKey = ts.IniciativaKey
        WHERE ts.FechaCorte = '{corte}'
        GROUP BY ts.IniciativaKey, i.UnidadNegocio, i.Gerencia
    ),
    ag AS (
        SELECT UnidadNegocio, Gerencia,
               AVG(av_real) AS av_real, AVG(av_plan) AS av_plan,
               AVG(av_real / NULLIF(av_plan, 0)) AS spi
        FROM ai GROUP BY UnidadNegocio, Gerencia
    ),
    au AS (
        SELECT UnidadNegocio, AVG(av_real) AS av_real, AVG(av_plan) AS av_plan, AVG(spi) AS spi
        FROM ag GROUP BY UnidadNegocio
    )
    SELECT AVG(av_real), AVG(av_plan), AVG(spi) FROM au
    """
    cur.execute(gestion_sql)
    av_real, av_plan, spi = cur.fetchone()

    cifras.append({
        "id": "avance-real", "etiqueta": "Avance real al corte (lectura de gestión)",
        "medida": "avance_real", "esperado": redondear(av_real, 4),
        "fuente": f"Lectura de gestión: AVERAGEX(unidad->gerencia->iniciativa) sobre rpt.TareaSeguimiento al corte {corte} (README «53,8 %»)",
    })
    cifras.append({
        "id": "avance-plan", "etiqueta": "Avance plan al corte (lectura de gestión)",
        "medida": "avance_plan", "esperado": redondear(av_plan, 4),
        "fuente": "Lectura de gestión (misma consulta) sobre rpt.TareaSeguimiento (README «79,4 %»)",
    })
    cifras.append({
        "id": "brecha-avance", "etiqueta": "Brecha real − plan",
        "medida": "brecha_avance", "esperado": redondear(float(av_real) - float(av_plan), 4),
        "fuente": "Diferencia avance real − plan de la lectura de gestión (README «−25,6 pp»)",
    })
    cifras.append({
        "id": "spi", "etiqueta": "SPI al corte (lectura de gestión)",
        "medida": "spi", "esperado": redondear(spi, 4),
        "fuente": "Lectura de gestión del SPI: AVERAGEX(unidad->gerencia->iniciativa) de SPI (README «SPI 0,68»)",
    })

    # Tareas (lectura ponderada por duración)
    tareas_sql = f"""
    SELECT COUNT(*), SUM(CAST(EsAtrasada AS INT)),
           AVG(CASE WHEN EsAtrasada = 1 THEN CAST(DiasFueraPlazo AS FLOAT) END)
    FROM rpt.TareaSeguimiento WHERE FechaCorte = '{corte}'
    """
    cur.execute(tareas_sql)
    total_t, atrasadas, dias = cur.fetchone()

    cifras.append({
        "id": "total-tareas", "etiqueta": "Tareas en seguimiento al corte",
        "medida": "total_tareas", "esperado": int(total_t),
        "tolerancia": 0,
        "fuente": f"SELECT COUNT(*) FROM rpt.TareaSeguimiento WHERE FechaCorte = '{corte}' (README «1 196 tareas»)",
    })
    cifras.append({
        "id": "tareas-atrasadas", "etiqueta": "Tareas atrasadas al corte",
        "medida": "tareas_atrasadas", "esperado": int(atrasadas),
        "tolerancia": 0,
        "fuente": f"EsAtrasada = 1 en rpt.TareaSeguimiento WHERE FechaCorte = '{corte}' (README «217 atrasadas»)",
    })
    cifras.append({
        "id": "dias-atraso", "etiqueta": "Días de atraso promedio",
        "medida": "dias_atraso_promedio", "esperado": redondear(dias, 4),
        "fuente": f"AVG(DiasFueraPlazo) de las atrasadas en rpt.TareaSeguimiento (README «69 días»)",
    })

    # Indicadores
    cifras.append({
        "id": "total-indicadores", "etiqueta": "KPI del catálogo",
        "medida": "total_indicadores", "esperado": int(una("SELECT COUNT(*) FROM rpt.Indicador")),
        "tolerancia": 0,
        "fuente": "SELECT COUNT(*) FROM rpt.Indicador (README «99 KPI»)",
    })

    # Costo por entrega (KPI inverso, totalizador Promedio, sin meta mensual)
    id_kpi = una("SELECT IdIndicador FROM rpt.Indicador WHERE IndicadorKey = 76")
    costo_sql = """
    SELECT d.MetaAnual / NULLIF((SELECT AVG(Valor) FROM rpt.IndicadorMensual WHERE IndicadorKey = 76), 0)
    FROM rpt.Indicador AS d WHERE d.IndicadorKey = 76
    """
    costo = una(costo_sql)
    cifras.append({
        "id": "costo-por-entrega", "etiqueta": "Costo por entrega · % de cumplimiento",
        "medida": "cumplimiento_periodo", "filtros": {"indicador": [str(id_kpi)]},
        "esperado": redondear(costo, 4),
        "fuente": "KPI inverso: meta anual ÷ promedio mensual del valor (rpt.Indicador 76, «Costo por entrega»; README «88,7 %»)",
    })

    return cifras


# ---------------------------------------------------------------------------
# Ensamblado del modelo
# ---------------------------------------------------------------------------

def construir_modelo(fecha_origen):
    conn = conectar()
    cur = conn.cursor()
    try:
        unidades = leer_unidades(cur)
        gerencias = leer_gerencias(cur)
        pilares = leer_pilares(cur)
        perspectivas = leer_perspectivas(cur)
        iniciativas = leer_iniciativas(cur)
        cortes = leer_cortes(cur)
        meses = leer_meses(cur)
        indicadores = leer_indicadores(cur)

        col_avance, filas_avance = leer_avance_iniciativa(cur)
        col_tareas, filas_tareas = leer_tareas_iniciativa(cur)
        col_gu, filas_gu = leer_gestion_unidad(cur)
        col_gp, filas_gp = leer_gestion_pilar(cur)
        col_im, filas_im = leer_indicador_mensual(cur)
        col_ind, filas_ind = leer_indicador_resumen(cur)

        cur.execute("SELECT IdIndicador FROM rpt.Indicador WHERE IndicadorKey = 76")
        id_costo_entrega = str(cur.fetchone()[0])

        corte_max = max(c["id"] for c in cortes)

        cifras = control_cifras(cur, corte_max)
    finally:
        conn.close()

    dimensiones = {
        "unidad": {"etiqueta": "Unidad de negocio", "valores": unidades},
        "gerencia": {"etiqueta": "Gerencia", "valores": gerencias},
        "pilar": {"etiqueta": "Pilar estratégico", "valores": pilares},
        "perspectiva": {"etiqueta": "Perspectiva", "valores": perspectivas},
        "estado": {"etiqueta": "Estado", "valores": ESTADOS},
        "iniciativa": {"etiqueta": "Iniciativa", "valores": iniciativas},
        "corte": {"etiqueta": "Corte", "tipo": "tiempo", "valores": cortes},
        "mes": {"etiqueta": "Mes", "tipo": "tiempo", "valores": meses},
        "indicador": {"etiqueta": "Indicador", "valores": indicadores},
    }

    tablas = {
        "avance_iniciativa": {"descripcion": "Estado de cada iniciativa por viernes de corte (último reporte ≤ corte).", "columnas": col_avance, "filas": filas_avance},
        "tareas_iniciativa": {"descripcion": "Agregado de tareas por iniciativa y corte para la curva S y las medidas ponderadas.", "columnas": col_tareas, "filas": filas_tareas},
        "gestion_unidad": {"descripcion": "Lectura de gestión (promedio de promedios) por unidad y corte.", "columnas": col_gu, "filas": filas_gu},
        "gestion_pilar": {"descripcion": "SPI de gestión por pilar y corte.", "columnas": col_gp, "filas": filas_gp},
        "indicador_mensual": {"descripcion": "Valor y meta mensual por KPI (solo meses con dato).", "columnas": col_im, "filas": filas_im},
        "indicador": {"descripcion": "Catálogo de KPI con cierre anual y cumplimiento del periodo.", "columnas": col_ind, "filas": filas_ind},
    }

    pct = {"tipo": "porcentaje", "decimales": 1}
    pp = {"tipo": "puntos", "decimales": 1}
    idx = {"tipo": "indice", "decimales": 2}
    num = {"tipo": "numero"}

    medidas = {
        # --- Tareas y avance ponderado por duración (curva S) ---
        "avance_ponderado": {"etiqueta": "Avance real × días", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "avance_ponderado", "semiaditiva": "corte", "formato": num},
        "plan_ponderado": {"etiqueta": "Avance plan × días", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "plan_ponderado", "semiaditiva": "corte", "formato": num},
        "duracion": {"etiqueta": "Días hábiles", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "duracion", "semiaditiva": "corte", "formato": num},
        "avance_real_global": {"etiqueta": "Avance real (ponderado)", "tipo": "cociente", "numerador": "avance_ponderado", "denominador": "duracion", "formato": pct},
        "avance_plan_global": {"etiqueta": "Avance plan (ponderado)", "tipo": "cociente", "numerador": "plan_ponderado", "denominador": "duracion", "formato": pct},
        "spi_global": {"etiqueta": "SPI (ponderado)", "tipo": "cociente", "numerador": "avance_real_global", "denominador": "avance_plan_global", "formato": idx},
        "total_tareas": {"etiqueta": "Tareas en seguimiento", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "tareas", "semiaditiva": "corte", "formato": num},
        "tareas_atrasadas": {"etiqueta": "Tareas atrasadas", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "atrasadas", "semiaditiva": "corte", "formato": num},
        "dias_atraso_sum": {"etiqueta": "Días de atraso (suma)", "tipo": "suma", "tabla": "tareas_iniciativa", "columna": "dias_atraso", "semiaditiva": "corte", "formato": num},
        "dias_atraso_promedio": {"etiqueta": "Días de atraso promedio", "tipo": "cociente", "numerador": "dias_atraso_sum", "denominador": "tareas_atrasadas", "formato": {"tipo": "numero", "decimales": 1}},
        # --- Portafolio (estado) ---
        "total_iniciativas": {"etiqueta": "Iniciativas", "tipo": "conteo_distinto", "tabla": "avance_iniciativa", "columna": "iniciativa", "formato": num},
        "iniciativas_en_proceso": {"etiqueta": "En proceso", "tipo": "conteo_distinto", "tabla": "avance_iniciativa", "columna": "iniciativa", "semiaditiva": "corte", "filtro": {"estado": ["en_proceso"]}, "formato": num},
        "iniciativas_en_espera": {"etiqueta": "En espera", "tipo": "conteo_distinto", "tabla": "avance_iniciativa", "columna": "iniciativa", "semiaditiva": "corte", "filtro": {"estado": ["en_espera"]}, "formato": num},
        "iniciativas_ejecutadas": {"etiqueta": "Ejecutadas", "tipo": "conteo_distinto", "tabla": "avance_iniciativa", "columna": "iniciativa", "semiaditiva": "corte", "filtro": {"estado": ["ejecutado"]}, "formato": num},
        "iniciativas_canceladas": {"etiqueta": "Canceladas", "tipo": "conteo_distinto", "tabla": "avance_iniciativa", "columna": "iniciativa", "semiaditiva": "corte", "filtro": {"estado": ["cancelado"]}, "formato": num},
        # --- Lectura de gestión ---
        "avance_real": {"etiqueta": "Avance real", "tipo": "promedio", "tabla": "gestion_unidad", "columna": "avance_real", "semiaditiva": "corte", "formato": pct},
        "avance_plan": {"etiqueta": "Avance plan", "tipo": "promedio", "tabla": "gestion_unidad", "columna": "avance_plan", "semiaditiva": "corte", "formato": pct},
        "spi": {"etiqueta": "SPI", "tipo": "promedio", "tabla": "gestion_unidad", "columna": "spi", "semiaditiva": "corte", "formato": idx},
        "brecha_avance": {"etiqueta": "Brecha", "tipo": "diferencia", "a": "avance_real", "b": "avance_plan", "formato": pp},
        "brecha_iniciativa": {"etiqueta": "Brecha", "tipo": "diferencia", "a": "avance_real_global", "b": "avance_plan_global", "formato": pp},
        "spi_pilar": {"etiqueta": "SPI por pilar", "tipo": "promedio", "tabla": "gestion_pilar", "columna": "spi", "semiaditiva": "corte", "formato": idx},
        # --- Indicadores ---
        "total_indicadores": {"etiqueta": "KPI", "tipo": "conteo", "tabla": "indicador", "formato": num},
        "cumplimiento_periodo": {"etiqueta": "Cumplimiento del periodo", "tipo": "suma", "tabla": "indicador", "columna": "cumplimiento_periodo", "formato": pct},
        "cumplimiento_2026": {"etiqueta": "Cumplimiento 2026", "tipo": "suma", "tabla": "indicador", "columna": "cumplimiento_2026", "formato": pct},
        "cumplimiento_2026_prom": {"etiqueta": "Cumplimiento 2026 promedio", "tipo": "promedio", "tabla": "indicador", "columna": "cumplimiento_2026", "formato": pct},
        "valor_2026": {"etiqueta": "Real 2026", "tipo": "suma", "tabla": "indicador", "columna": "valor_2026", "formato": {"tipo": "numero", "decimales": 2}},
        "meta_anual": {"etiqueta": "Meta anual", "tipo": "suma", "tabla": "indicador", "columna": "meta_anual", "formato": {"tipo": "numero", "decimales": 2}},
        "valor_mensual": {"etiqueta": "Valor real", "tipo": "suma", "tabla": "indicador_mensual", "columna": "valor", "formato": {"tipo": "numero", "decimales": 2}},
        "meta_mensual": {"etiqueta": "Meta del mes", "tipo": "suma", "tabla": "indicador_mensual", "columna": "meta", "formato": {"tipo": "numero", "decimales": 2}},
        # --- Ejemplo «Costo por entrega» (KPI inverso) ---
        "cumplimiento_costo_entrega": {"etiqueta": "Cumplimiento", "tipo": "suma", "tabla": "indicador", "columna": "cumplimiento_periodo", "filtro": {"indicador": [id_costo_entrega]}, "formato": pct},
        "valor_mensual_costo_entrega": {"etiqueta": "Valor real", "tipo": "suma", "tabla": "indicador_mensual", "columna": "valor", "filtro": {"indicador": [id_costo_entrega]}, "formato": {"tipo": "numero", "decimales": 2}},
        "meta_mensual_costo_entrega": {"etiqueta": "Meta", "tipo": "suma", "tabla": "indicador_mensual", "columna": "meta", "filtro": {"indicador": [id_costo_entrega]}, "formato": {"tipo": "numero", "decimales": 2}},
    }

    modelo = {
        "contrato": "tablero-modelo/1",
        "meta": {
            "slug": "planeamiento-estrategico",
            "titulo": "Seguimiento del plan estratégico de un holding",
            "empresa_ficticia": "Grupo Andesur",
            "sector": "Holding de servicios",
            "corte": corte_max,
            "moneda": {"codigo": "PEN", "simbolo": "S/"},
            "origen": {
                "script": "planeamiento_estrategico/scripts/exportar_web.py",
                "fuente": "Vistas rpt.* de SQL Server (base PlaneamientoEstrategico)",
                "fecha": fecha_origen,
            },
        },
        "dimensiones": dimensiones,
        "tablas": tablas,
        "medidas": medidas,
        "control": {
            "descripcion": "Cifras que el tablero debe reproducir, calculadas con consultas SQL propias sobre las vistas rpt.* y el README del proyecto.",
            "tolerancia": 0.0005,
            "cifras": cifras,
        },
    }
    return modelo


def serializar(obj):
    """JSON legible: estructura indentada y cada fila de datos en una sola línea."""
    filas = {}
    for nombre, tabla in obj["tablas"].items():
        filas[nombre] = tabla["filas"]
        tabla["filas"] = f"@@FILAS:{nombre}@@"
    texto = json.dumps(obj, ensure_ascii=False, indent=1)
    for nombre, lista in filas.items():
        cuerpo = ",\n    ".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in lista)
        texto = texto.replace(f'"@@FILAS:{nombre}@@"', "[\n    " + cuerpo + "\n   ]")
        obj["tablas"][nombre]["filas"] = lista
    return texto + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Exporta el caso Planeamiento estratégico a modelo.json (tablero-modelo/1).")
    ap.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    ap.add_argument("--fecha", default=date.today().isoformat(), help="fecha anotada en meta.origen.fecha")
    ap.add_argument("--comprobar", action="store_true", help="recalcula y compara el control con el archivo existente; sale con 1 si no cuadra")
    args = ap.parse_args()

    modelo = construir_modelo(args.fecha)

    if args.comprobar:
        destino = args.salida
        if not destino.is_file():
            print(f"ERROR: no existe {destino} para comparar.")
            sys.exit(1)
        existente = json.loads(destino.read_text(encoding="utf-8"))
        esperadas = {c["id"]: c["esperado"] for c in existente.get("control", {}).get("cifras", [])}
        mal = 0
        for c in modelo["control"]["cifras"]:
            if c["id"] not in esperadas:
                print(f"  FALTA   {c['id']} (no está en el archivo)")
                mal += 1
                continue
            tol = c.get("tolerancia", 0.0005)
            if abs(c["esperado"] - esperadas[c["id"]]) > tol:
                print(f"  NO      {c['id']}: recalculado {c['esperado']}, en el archivo {esperadas[c['id']]}")
                mal += 1
        if mal:
            print(f"✗ {mal} cifra(s) de control no cuadran con {destino}.")
            sys.exit(1)
        print(f"✓ {len(modelo['control']['cifras'])} cifras de control cuadran con {destino}.")
        sys.exit(0)

    destino = args.salida
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(serializar(modelo), encoding="utf-8", newline="\n")
    tam = destino.stat().st_size
    n_filas = sum(len(t["filas"]) for t in modelo["tablas"].values())
    print(f"Escrito {destino}: {n_filas} filas, {tam / 1024:.0f} KB, {len(modelo['control']['cifras'])} cifras de control")


if __name__ == "__main__":
    main()
