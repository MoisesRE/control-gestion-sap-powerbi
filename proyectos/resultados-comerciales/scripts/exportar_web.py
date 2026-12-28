# -*- coding: utf-8 -*-
"""Exportador web del caso «resultados-comerciales» (D4).

Genera `sitio/docs/datos/resultados-comerciales/modelo.json` (contrato
`tablero-modelo/1`) a partir de las vistas `rpt.*` de SQL Server
(`RutaAndina_DW`), con las medidas del modelo semántico (TMDL) y un bloque
`control` con las cifras de la Fase 8.1 calculadas con SQL propio (consultas
independientes del JSON ya armado).

Uso:
    python scripts/exportar_web.py                 # escribe el modelo.json
    python scripts/exportar_web.py --salida OTRO    # otra ruta de salida
    python scripts/exportar_web.py --comprobar      # valida las cifras de control
    python scripts/exportar_web.py --fecha AAAA-MM-DD

Salida determinista: dos corridas sin argumentos dejan un modelo.json idéntico
(la fecha de `meta.origen` es fija por defecto). `--comprobar` recalcula las
cifras de control a partir del JSON generado y sale con 0 si todas cuadran.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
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


SALIDA_POR_DEFECTO = carpeta_docs() / "datos" / "resultados-comerciales" / "modelo.json"

CN = (
    "DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost;"
    "DATABASE=RutaAndina_DW;Trusted_Connection=yes;Encrypt=no"
)

SLUG = "resultados-comerciales"
CORTE = "2026-11-14"  # rpt.vw_parametros; los datos no pasan de esta fecha
FECHA_ORIGEN_POR_DEFECTO = "2026-12-20"

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"]

# canal_venta (SQL, dim_canal_venta) -> (id, nombre de presentación)
CANALES = [
    ("transporte", "Transporte y Distribución"),
    ("almacenaje", "Almacenaje"),
    ("comex", "Comex"),
    ("agencias", "Agencias"),
    ("televentas", "Televentas"),
    ("web", "Web"),
    ("asistente-virtual", "Asistente Virtual"),
    ("marketplaces", "Marketplaces"),
    ("field-sales", "Field Sales"),
]
CANAL_POR_NOMBRE = {
    "Transporte y Distribucion": "transporte",
    "Almacenaje": "almacenaje",
    "Comex": "comex",
    "Agencias": "agencias",
    "Televentas": "televentas",
    "Web": "web",
    "Asistente Virtual": "asistente-virtual",
    "Marketplaces": "marketplaces",
    "Field Sales": "field-sales",
}

TOP_CLIENTES = 20

SOLES_M = {"tipo": "moneda", "escala": "M", "decimales": 1}
SOLES = {"tipo": "moneda", "escala": "M", "decimales": 2}
PORC = {"tipo": "porcentaje", "decimales": 1}
PRECIO = {"tipo": "numero", "decimales": 2, "sufijo": "\u00a0S/kg"}


def conectar():
    return pyodbc.connect(CN, timeout=30)


def r2(x):
    return round(float(x), 2)


def r3(x):
    return round(float(x), 3)


def r4(x):
    return round(float(x), 4)


def meses_rango():
    """23 meses: 2025-01 .. 2026-11."""
    out = []
    for anio in (2025, 2026):
        limite = 12 if anio == 2025 else 11
        for m in range(1, limite + 1):
            out.append((anio, m))
    return out


def cargar_dimensiones(conn):
    meses = [
        {
            "id": f"{anio}-{m:02d}",
            "nombre": f"{MESES_CORTOS[m - 1]} {anio}",
            "corto": MESES_CORTOS[m - 1],
        }
        for anio, m in meses_rango()
    ]
    return {
        "anio": {
            "etiqueta": "Año",
            "valores": [{"id": "2025", "nombre": "2025"}, {"id": "2026", "nombre": "2026"}],
        },
        "mes": {"etiqueta": "Mes", "tipo": "tiempo", "valores": meses},
        "canal": {
            "etiqueta": "Canal",
            "valores": [{"id": cid, "nombre": cnom} for cid, cnom in CANALES],
        },
        "cliente": {"etiqueta": "Cliente", "valores": []},
    }


def cargar_laborables(conn):
    """(anio, mes) -> (transcurridos, total) de días laborables hasta la fecha de corte."""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT anio, mes,
               SUM(CAST(es_laborable AS INT)) AS total,
               SUM(CASE WHEN fecha <= ? THEN CAST(es_laborable AS INT) ELSE 0 END) AS transcurridos
        FROM rpt.dim_fecha
        GROUP BY anio, mes
        """,
        (CORTE,),
    )
    # SELECT devuelve (anio, mes, total, transcurridos); guardamos (transcurridos, total)
    return {(int(a), int(m)): (int(tr), int(tot)) for a, m, tot, tr in cur.fetchall()}


def cargar_venta(conn):
    """Venta contable agregada por (anio, mes, canal) con real, peso, y año anterior."""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT d.anio, d.mes, c.canal_venta,
               COALESCE(SUM(v.venta_contable), 0) AS real, COALESCE(SUM(v.peso_kg), 0) AS peso
        FROM rpt.fact_venta_contable v
        JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key
        JOIN rpt.dim_canal_venta c ON c.canal_key = v.canal_key
        WHERE (d.anio = 2025) OR (d.anio = 2026 AND d.mes <= 11)
        GROUP BY d.anio, d.mes, c.canal_venta
        """
    )
    actual = {}
    for anio, mes, canal, real, peso in cur.fetchall():
        actual[(int(anio), int(mes), CANAL_POR_NOMBRE[canal])] = (r2(real), r3(peso))
    return actual


def cargar_produccion(conn):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT d.anio, d.mes, c.canal_venta, COALESCE(SUM(p.venta_produccion), 0) AS real
        FROM rpt.fact_venta_produccion p
        JOIN rpt.dim_fecha d ON d.fecha_key = p.fecha_emision_key
        JOIN rpt.dim_canal_venta c ON c.canal_key = p.canal_key
        WHERE (d.anio = 2025) OR (d.anio = 2026 AND d.mes <= 11)
        GROUP BY d.anio, d.mes, c.canal_venta
        """
    )
    out = {}
    for anio, mes, canal, real in cur.fetchall():
        out[(int(anio), int(mes), CANAL_POR_NOMBRE[canal])] = r2(real)
    return out


def cargar_presupuesto(conn):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT d.anio, d.mes, c.canal_venta, COALESCE(SUM(f.monto_presupuesto), 0) AS monto
        FROM rpt.fact_presupuesto_venta f
        JOIN rpt.dim_fecha d ON d.fecha_key = f.fecha_key
        JOIN rpt.dim_canal_venta c ON c.canal_key = f.canal_key
        WHERE (d.anio = 2025) OR (d.anio = 2026 AND d.mes <= 11)
        GROUP BY d.anio, d.mes, c.canal_venta
        """
    )
    out = {}
    for anio, mes, canal, monto in cur.fetchall():
        out[(int(anio), int(mes), CANAL_POR_NOMBRE[canal])] = r2(monto)
    return out


def cargar_clientes(conn):
    """Top 20 clientes por venta YTD 2026 + «Otros» (el resto)."""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT cl.cliente_nombre, SUM(v.venta_contable) AS venta
        FROM rpt.fact_venta_contable v
        JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key
        JOIN rpt.dim_cliente cl ON cl.cliente_key = v.cliente_key
        WHERE d.anio = 2026 AND d.mes <= 11 AND cl.cliente_id <> -1
        GROUP BY cl.cliente_nombre
        ORDER BY SUM(v.venta_contable) DESC
        """
    )
    filas = [(n, r2(v)) for n, v in cur.fetchall()]
    top = filas[:TOP_CLIENTES]
    total = sum(v for _, v in filas)
    top_total = sum(v for _, v in top)
    otros = r2(total - top_total)
    valores = []
    filas_cli = []
    for i, (nombre, venta) in enumerate(top, start=1):
        cid = f"c{i:02d}"
        valores.append({"id": cid, "nombre": nombre})
        filas_cli.append([cid, venta])
    if otros > 0:
        valores.append({"id": "otros", "nombre": "Otros clientes"})
        filas_cli.append(["otros", otros])
    return valores, filas_cli, total


def cifras_control(conn):
    """Las 8 cifras de la Fase 8.1 con SQL propio (consultas independientes)."""
    def una(query, params=()):
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.fetchone()[0]

    vc25 = una(
        "SELECT SUM(v.venta_contable) FROM rpt.fact_venta_contable v "
        "JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key WHERE d.anio = 2025"
    )
    vc26 = una(
        "SELECT SUM(v.venta_contable) FROM rpt.fact_venta_contable v "
        "JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key WHERE d.anio = 2026 AND d.mes <= 11"
    )
    vp25 = una(
        "SELECT SUM(p.venta_produccion) FROM rpt.fact_venta_produccion p "
        "JOIN rpt.dim_fecha d ON d.fecha_key = p.fecha_emision_key WHERE d.anio = 2025"
    )
    vp26 = una(
        "SELECT SUM(p.venta_produccion) FROM rpt.fact_venta_produccion p "
        "JOIN rpt.dim_fecha d ON d.fecha_key = p.fecha_emision_key WHERE d.anio = 2026 AND d.mes <= 11"
    )
    pp25 = una(
        "SELECT SUM(f.monto_presupuesto) FROM rpt.fact_presupuesto_venta f "
        "JOIN rpt.dim_fecha d ON d.fecha_key = f.fecha_key WHERE d.anio = 2025"
    )
    pp26 = una(
        "SELECT SUM(f.monto_presupuesto) FROM rpt.fact_presupuesto_venta f "
        "JOIN rpt.dim_fecha d ON d.fecha_key = f.fecha_key WHERE d.anio = 2026 AND d.mes <= 11"
    )
    peso25 = una(
        "SELECT SUM(v.peso_kg) FROM rpt.fact_venta_contable v "
        "JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key WHERE d.anio = 2025"
    )
    peso26 = una(
        "SELECT SUM(v.peso_kg) FROM rpt.fact_venta_contable v "
        "JOIN rpt.dim_fecha d ON d.fecha_key = v.fecha_contabilizacion_key WHERE d.anio = 2026 AND d.mes <= 11"
    )

    def fu(cifra):
        return f"SQL propio sobre rpt.* de RutaAndina_DW: {cifra}"

    return [
        {"id": "venta-contable-2025", "etiqueta": "Venta contable, 2025 completo",
         "medida": "venta_real", "filtros": {"anio": ["2025"]}, "esperado": r2(vc25),
         "fuente": fu("SUM(venta_contable) WHERE anio=2025")},
        {"id": "venta-contable-2026", "etiqueta": "Venta contable, ene–nov 2026",
         "medida": "venta_real", "filtros": {"anio": ["2026"]}, "esperado": r2(vc26),
         "fuente": fu("SUM(venta_contable) WHERE anio=2026 AND mes<=11")},
        {"id": "venta-produccion-2025", "etiqueta": "Venta producción, 2025 completo",
         "medida": "venta_produccion", "filtros": {"anio": ["2025"]}, "esperado": r2(vp25),
         "fuente": fu("SUM(venta_produccion) WHERE anio=2025")},
        {"id": "venta-produccion-2026", "etiqueta": "Venta producción, ene–nov 2026",
         "medida": "venta_produccion", "filtros": {"anio": ["2026"]}, "esperado": r2(vp26),
         "fuente": fu("SUM(venta_produccion) WHERE anio=2026 AND mes<=11")},
        {"id": "presupuesto-2025", "etiqueta": "Presupuesto, 2025 completo",
         "medida": "venta_presupuesto", "filtros": {"anio": ["2025"]}, "esperado": r2(pp25),
         "fuente": fu("SUM(monto_presupuesto) WHERE anio=2025")},
        {"id": "presupuesto-2026", "etiqueta": "Presupuesto, ene–nov 2026",
         "medida": "venta_presupuesto", "filtros": {"anio": ["2026"]}, "esperado": r2(pp26),
         "fuente": fu("SUM(monto_presupuesto) WHERE anio=2026 AND mes<=11")},
        {"id": "tarifa-2025", "etiqueta": "Precio medio (S/kg), 2025 completo",
         "medida": "tarifa", "filtros": {"anio": ["2025"]}, "esperado": r4(float(vc25) / float(peso25)),
         "tolerancia": 0.0005, "fuente": fu("SUM(venta_contable)/SUM(peso_kg) WHERE anio=2025")},
        {"id": "tarifa-2026", "etiqueta": "Precio medio (S/kg), ene–nov 2026",
         "medida": "tarifa", "filtros": {"anio": ["2026"]}, "esperado": r4(float(vc26) / float(peso26)),
         "tolerancia": 0.0005, "fuente": fu("SUM(venta_contable)/SUM(peso_kg) WHERE anio=2026 AND mes<=11")},
    ]


def armar_modelo(fecha_origen):
    conn = conectar()
    try:
        dimensiones = cargar_dimensiones(conn)
        laborables = cargar_laborables(conn)
        venta = cargar_venta(conn)
        produccion = cargar_produccion(conn)
        presupuesto = cargar_presupuesto(conn)
        valores_cliente, filas_cli, _ = cargar_clientes(conn)
        control = cifras_control(conn)
    finally:
        conn.close()

    dimensiones["cliente"]["valores"] = valores_cliente

    filas_venta = []
    filas_prod = []
    filas_pres = []
    for anio, m in meses_rango():
        mes = f"{anio}-{m:02d}"
        for cid, _ in CANALES:
            v = venta.get((anio, m, cid))
            real = v[0] if v else None
            peso = v[1] if v else None
            # Año anterior: mismo mes del año previo (solo existe para 2026)
            vaa = venta.get((anio - 1, m, cid)) if anio == 2026 else None
            aa = vaa[0] if vaa else None
            peso_aa = vaa[1] if vaa else None
            if real is not None or aa is not None:
                filas_venta.append([str(anio), mes, cid, real, aa, peso, peso_aa])

            p = produccion.get((anio, m, cid))
            if p is not None:
                filas_prod.append([str(anio), mes, cid, p])

            pr = presupuesto.get((anio, m, cid))
            if pr is not None:
                tr, tot = laborables.get((anio, m), (0, 0))
                factor = (tr / tot) if tot else 1.0
                prorrateado = r2(pr * factor)
                filas_pres.append([str(anio), mes, cid, pr, prorrateado])

    medidas = {
        "venta_real": {"etiqueta": "Venta real", "tipo": "suma", "tabla": "venta", "columna": "real", "formato": SOLES_M},
        "venta_aa": {"etiqueta": "Venta año anterior", "tipo": "suma", "tabla": "venta", "columna": "aa", "formato": SOLES_M},
        "venta_produccion": {"etiqueta": "Venta producción", "tipo": "suma", "tabla": "produccion", "columna": "real", "formato": SOLES_M},
        "venta_presupuesto": {"etiqueta": "Presupuesto", "tipo": "suma", "tabla": "presupuesto", "columna": "monto", "formato": SOLES_M},
        "presupuesto_ytd": {"etiqueta": "Presupuesto a la fecha", "tipo": "suma", "tabla": "presupuesto", "columna": "monto_fecha", "formato": SOLES_M},
        "peso": {"etiqueta": "Volumen (kg)", "tipo": "suma", "tabla": "venta", "columna": "peso", "formato": {"tipo": "numero", "escala": "M", "decimales": 1}},
        "peso_aa": {"etiqueta": "Volumen año anterior (kg)", "tipo": "suma", "tabla": "venta", "columna": "peso_aa", "formato": {"tipo": "numero", "escala": "M", "decimales": 1}},
        "tarifa": {"etiqueta": "Precio medio (S/kg)", "tipo": "cociente", "numerador": "venta_real", "denominador": "peso", "formato": PRECIO},
        "tarifa_aa": {"etiqueta": "Precio medio AA (S/kg)", "tipo": "cociente", "numerador": "venta_aa", "denominador": "peso_aa", "formato": PRECIO},
        "desvio_ytd": {"etiqueta": "Desvío YTD", "tipo": "diferencia", "a": "venta_real", "b": "presupuesto_ytd", "formato": SOLES},
        "cumplimiento": {"etiqueta": "% Cumplimiento YTD", "tipo": "cociente", "numerador": "venta_real", "denominador": "presupuesto_ytd", "formato": PORC},
        "var_aa": {"etiqueta": "% Var vs año anterior", "tipo": "variacion", "a": "venta_real", "b": "venta_aa", "formato": PORC},
        "venta_cliente": {"etiqueta": "Venta YTD", "tipo": "suma", "tabla": "cliente", "columna": "venta", "formato": SOLES_M},
        "produccion_por_contabilizar": {"etiqueta": "Producción por contabilizar", "tipo": "diferencia", "a": "venta_produccion", "b": "venta_real", "formato": SOLES},
    }

    return {
        "contrato": "tablero-modelo/1",
        "meta": {
            "slug": SLUG,
            "titulo": "Resultados comerciales: venta real frente a presupuesto",
            "empresa_ficticia": "Grupo Comercial Andes S.A.C.",
            "sector": "Distribución comercial multicanal",
            "corte": CORTE,
            "moneda": {"codigo": "PEN", "simbolo": "S/"},
            "origen": {
                "script": "reporte_de_resultados/scripts/exportar_web.py",
                "fuente": "Vistas rpt.* de SQL Server (RutaAndina_DW); datos anonimizados",
                "fecha": fecha_origen,
            },
            "notas": "Grano mes × canal. El presupuesto a la fecha prorratea el mes de corte "
                     "(2026-11) por días laborables transcurridos. Cifras en soles.",
        },
        "dimensiones": dimensiones,
        "tablas": {
            "venta": {
                "descripcion": "Venta contable mensual por canal (S/), con año anterior y volumen.",
                "columnas": ["anio", "mes", "canal", "real", "aa", "peso", "peso_aa"],
                "filas": filas_venta,
            },
            "produccion": {
                "descripcion": "Venta de producción mensual por canal (S/).",
                "columnas": ["anio", "mes", "canal", "real"],
                "filas": filas_prod,
            },
            "presupuesto": {
                "descripcion": "Presupuesto mensual por canal (S/), completo y prorrateado a la fecha.",
                "columnas": ["anio", "mes", "canal", "monto", "monto_fecha"],
                "filas": filas_pres,
            },
            "cliente": {
                "descripcion": "Venta YTD 2026 por cliente: top 20 y «Otros».",
                "columnas": ["cliente", "venta"],
                "filas": filas_cli,
            },
        },
        "medidas": medidas,
        "control": {
            "tolerancia": 0.0005,
            "cifras": control,
        },
    }


def serializar(obj):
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


# ----------------------------------------------------------------------
# --comprobar: recalcula las cifras de control desde el JSON generado.
# ----------------------------------------------------------------------
def evaluar_py(medidas, tablas, dims, mid, filtros):
    mdef = medidas[mid]
    f = dict(filtros)
    if mdef.get("filtro"):
        for d, ids in mdef["filtro"].items():
            f[d] = ids
    t = mdef["tipo"]
    if t == "cociente":
        a = evaluar_py(medidas, tablas, dims, mdef["numerador"], f)
        b = evaluar_py(medidas, tablas, dims, mdef["denominador"], f)
        return None if (a is None or b is None or b == 0) else a / b
    if t == "diferencia":
        a = evaluar_py(medidas, tablas, dims, mdef["a"], f)
        b = evaluar_py(medidas, tablas, dims, mdef["b"], f)
        return None if (a is None and b is None) else (a or 0) - (b or 0)
    if t == "variacion":
        a = evaluar_py(medidas, tablas, dims, mdef["a"], f)
        b = evaluar_py(medidas, tablas, dims, mdef["b"], f)
        return None if (a is None or b is None or b == 0) else (a - b) / abs(b)
    # base
    tabla = tablas[mdef["tabla"]]
    col = tabla["columnas"].index(mdef["columna"])
    valores = []
    for fila in tabla["filas"]:
        ok = True
        for d, ids in f.items():
            if d in tabla["columnas"]:
                ci = tabla["columnas"].index(d)
                if fila[ci] not in ids:
                    ok = False
                    break
        if not ok:
            continue
        v = fila[col]
        if v is not None:
            valores.append(v)
    if not valores:
        return None
    if t == "suma":
        return sum(valores)
    if t == "promedio":
        return sum(valores) / len(valores)
    if t == "minimo":
        return min(valores)
    if t == "maximo":
        return max(valores)
    if t == "conteo":
        return len(valores)
    if t == "conteo_distinto":
        return len(set(valores))
    raise ValueError(f"tipo no soportado: {t}")


def comprobar(modelo):
    dims = set(modelo["dimensiones"].keys())
    tol_base = modelo["control"].get("tolerancia", 0.0005)
    errores = 0
    for c in modelo["control"]["cifras"]:
        obtenido = evaluar_py(modelo["medidas"], modelo["tablas"], dims, c["medida"], c.get("filtros", {}))
        tol = c.get("tolerancia", tol_base)
        dif = None if obtenido is None else obtenido - c["esperado"]
        ok = dif is not None and abs(dif) <= tol
        estado = "OK " if ok else "ERR"
        print(f"  {estado} {c['id']}: esperado {c['esperado']}, obtenido {obtenido}, diferencia {dif}")
        if not ok:
            errores += 1
    print(f"\n{'✓ ' if not errores else '✗ '} {len(modelo['control']['cifras'])} cifras de control; {errores} errores.")
    return 1 if errores else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    ap.add_argument("--fecha", default=FECHA_ORIGEN_POR_DEFECTO, help="fecha anotada en meta.origen")
    ap.add_argument("--comprobar", action="store_true", help="recalcula las cifras de control y sale con 0 si cuadran")
    args = ap.parse_args()

    modelo = armar_modelo(args.fecha)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(serializar(modelo), encoding="utf-8", newline="\n")

    filas = sum(len(t["filas"]) for t in modelo["tablas"].values())
    tam = args.salida.stat().st_size
    print(f"Escrito {args.salida}: {filas} filas, {tam / 1024:.0f} KB, "
          f"{len(modelo['control']['cifras'])} cifras de control")

    if args.comprobar:
        # Releer el JSON (no el objeto en memoria) para validar lo realmente escrito
        texto = args.salida.read_text(encoding="utf-8")
        leido = json.loads(texto)
        return comprobar(leido)
    return 0


if __name__ == "__main__":
    sys.exit(main())
