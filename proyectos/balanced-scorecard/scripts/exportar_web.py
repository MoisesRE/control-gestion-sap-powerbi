#!/usr/bin/env python3
"""Exporta el Balanced Scorecard a modelo.json (contrato tablero-modelo/1) para el tablero web.

Solo lee la base BSC_QoriValle: las vistas rpt.* y audit.vw_ReferenciaCumplimiento.

El tablero web no sabe consolidar KPI → objetivo → perspectiva → total, con tope de 120 % y
reparto del peso de lo que falta. Por eso se exporta el cumplimiento ya calculado de cada KPI
con su peso efectivo en el total. Con esos pesos, Σ(peso × cumplimiento) / Σ(peso) da el valor
exacto del total, de cada perspectiva y de cada objetivo. No vale para una gerencia, porque el
modelo de Power BI reparte ahí los pesos de otra forma: esa vista no se ofrece en la web.

Uso:  python scripts/exportar_web.py [--salida RUTA] [--comprobar]
      BSC_SERVIDOR cambia el servidor (por defecto localhost)
"""
import argparse
import json
import os
import sys
from calendar import monthrange
from collections import defaultdict
from datetime import date
from pathlib import Path

import pyodbc

SLUG = "balanced-scorecard"
SERVIDOR = os.environ.get("BSC_SERVIDOR", "localhost")
BASE = "BSC_QoriValle"
PROYECTO = Path(__file__).resolve().parents[1]
GRUPO = "GRUPO"
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Setiembre",
         "Octubre", "Noviembre", "Diciembre"]
# Unidad de medida del KPI -> (cómo se muestra, factor sobre el valor de la base)
ESCALAS = {"%": ("%", 100), "S/": ("S/ M", 1e-6)}
PLAZOS = {"terminada": "Terminada", "en_plazo": "En plazo", "retraso": "Con retraso", "vencida": "Vencida"}


def carpeta_docs() -> Path:
    """`docs/` del sitio: en el portafolio (`<raíz>/sitio/docs`) o en un clon del repositorio."""
    for p in PROYECTO.parents:
        for docs in (p / "sitio" / "docs", p / "docs"):
            if (docs / "assets" / "proyectos.json").is_file():
                return docs
    return PROYECTO / "docs"


SALIDA_POR_DEFECTO = carpeta_docs() / "datos" / SLUG / "modelo.json"


def conectar():
    driver = next(d for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server") if d in pyodbc.drivers())
    return pyodbc.connect(f"DRIVER={{{driver}}};SERVER={SERVIDOR};DATABASE={BASE};Trusted_Connection=yes;"
                          "TrustServerCertificate=yes", timeout=15)


def consultar(cn, sql, *parametros):
    cur = cn.cursor().execute(sql, *parametros)
    columnas = [d[0] for d in cur.description]
    return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def r(valor, decimales):
    return None if valor is None else round(float(valor), decimales)


def id_mes(d):
    return f"{d.year}-{d.month:02d}"


def hace_un_anio(mes):
    return f"{int(mes[:4]) - 1}{mes[4:]}"


def nombre_kpi(k):
    """Nombre con su unidad, porque la tabla del tablero mezcla soles, días y porcentajes."""
    unidad = ESCALAS.get(k["unidad_medida"], (k["unidad_medida"], 1))[0]
    nombre = k["indicador_nombre"].removesuffix(" %")
    if unidad == "%":
        return f"{nombre} %"
    return nombre if unidad.lower() in nombre.lower().split() else f"{nombre} ({unidad})"


def plazo(fila, fin_de_mes):
    """Misma regla que la medida DAX «Estado de plazo»."""
    if fila["avance_real"] >= 0.99995:
        return "terminada"
    if fila["fecha_fin"] < fin_de_mes:
        return "vencida"
    return "retraso" if fila["avance_real"] < fila["avance_plan"] - 0.05 else "en_plazo"


def construir(cn, fecha):
    indicadores = consultar(cn, "SELECT * FROM rpt.Indicador ORDER BY perspectiva_orden, objetivo_orden, indicador_orden")
    unidades = consultar(cn, "SELECT unidad, unidad_nombre FROM rpt.Unidad ORDER BY orden")
    estados = consultar(cn, "SELECT estado, estado_nombre FROM rpt.Estado ORDER BY orden")
    fichas = {k["indicador"]: k for k in indicadores}
    referencia = consultar(cn, """SELECT v.corte, v.alcance, v.codigo, v.valor_real, v.valor_meta, v.cumplimiento, v.peso_efectivo,
                                         e.estado
                                  FROM audit.vw_ReferenciaCumplimiento AS v JOIN rpt.Estado AS e ON e.estado_nombre = v.estado
                                  WHERE v.nivel = 'KPI' ORDER BY v.corte, v.alcance, v.codigo""")
    kpi = {}
    for f in referencia:
        kpi[id_mes(f["corte"]), f["alcance"].strip(), f["codigo"].strip()] = f
    cortes = sorted({c for c, _, _ in kpi})
    alcances = [GRUPO] + [u["unidad"] for u in unidades]

    # ---- KPI por corte y unidad
    filas_kpi, tendencia = [], defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    ultimo_anio = cortes[-1][:4]
    for corte in cortes:
        for alcance in alcances:
            for codigo, k in fichas.items():
                f, previo = kpi.get((corte, alcance, codigo)), kpi.get((hace_un_anio(corte), alcance, codigo))
                if f is None and previo is None:
                    continue
                peso = f["peso_efectivo"] if f else None
                logro = f["peso_efectivo"] * f["cumplimiento"] if f else None
                peso_ant = previo["peso_efectivo"] if previo else None
                logro_ant = previo["peso_efectivo"] * previo["cumplimiento"] if previo else None
                if corte[:4] == ultimo_anio:
                    t = tendencia[corte[5:], alcance, k["perspectiva"], k["objetivo"]]
                    for i, v in enumerate((logro, peso, logro_ant, peso_ant)):
                        t[i] += v or 0
                if f is None:
                    continue
                factor = ESCALAS.get(k["unidad_medida"], ("", 1))[1]
                filas_kpi.append([corte, alcance, k["perspectiva"], k["objetivo"], codigo, f["estado"],
                                  r(peso, 8), r(logro, 8), r(max(0.0, peso - logro), 8),
                                  r(f["valor_real"] * factor, 4), r(f["valor_meta"] * factor, 4),
                                  r(peso_ant, 8), r(logro_ant, 8)])
    filas_tendencia = [[*clave, *(r(v, 8) if v else None for v in valores)] for clave, valores in sorted(tendencia.items())]

    # ---- EBITDA y capital de trabajo: acumulado del año (EBITDA) o promedio de los meses (caja)
    mensual = consultar(cn, """SELECT m.mes, m.unidad, m.indicador, m.numerador, m.meta_numerador, m.impacto_soles
                               FROM rpt.IndicadorMensual AS m JOIN rpt.Indicador AS i ON i.indicador = m.indicador
                               WHERE i.impacto_en_total = 1 OR m.indicador = 'FIN-05'""")
    componentes = {k: f for k, f in fichas.items() if f["impacto_en_total"]}
    filas_ebitda, filas_puente, filas_caja = [], [], []
    for corte in cortes:
        del_anio = [m for m in mensual if m["mes"].year == int(corte[:4]) and id_mes(m["mes"]) <= corte]
        for alcance in alcances:
            sub = [m for m in del_anio if alcance in (GRUPO, m["unidad"])]
            e = [m for m in sub if m["indicador"] == "FIN-05"]
            if e:
                filas_ebitda.append([corte, alcance, r(sum(m["numerador"] for m in e), 2), r(sum(m["meta_numerador"] for m in e), 2)])
            for codigo, k in componentes.items():
                propios = [m for m in sub if m["indicador"] == codigo and m["impacto_soles"] is not None]
                if not propios:
                    continue
                total = sum(m["impacto_soles"] for m in propios)
                if k["impacto_tipo"] == "EBITDA":
                    filas_puente.append([corte, alcance, codigo, r(total, 2)])
                else:      # en la base, positivo es caja liberada; aquí, positivo es capital de más
                    filas_caja.append([corte, alcance, codigo, r(-total / len({m["mes"] for m in propios}), 2)])

    # ---- Iniciativas ya iniciadas a cada corte
    avances = consultar(cn, """SELECT a.mes, a.iniciativa, i.unidad, a.avance_real, a.avance_plan, a.ejecutado_acumulado,
                                      i.presupuesto, i.fecha_fin, EOMONTH(a.mes) AS fin_de_mes
                               FROM rpt.AvanceIniciativa AS a JOIN rpt.Iniciativa AS i ON i.iniciativa = a.iniciativa
                               ORDER BY a.mes, a.iniciativa""")
    filas_iniciativa = []
    for a in avances:
        for alcance in (GRUPO, a["unidad"]):
            filas_iniciativa.append([id_mes(a["mes"]), alcance, a["iniciativa"], plazo(a, a["fin_de_mes"]), r(a["presupuesto"], 2),
                                     r(a["ejecutado_acumulado"], 2), r(a["avance_real"] * a["presupuesto"], 2),
                                     r(a["avance_plan"] * a["presupuesto"], 2)])

    def unicos(campo, nombre):
        return [{"id": i, "nombre": n} for i, n in dict.fromkeys((k[campo], k[nombre]) for k in indicadores)]

    dimensiones = {
        "corte": {"etiqueta": "Mes de corte", "tipo": "tiempo", "valores": [
            {"id": c, "nombre": f"{MESES[int(c[5:]) - 1].lower()} {c[:4]}", "corto": f"{MESES[int(c[5:]) - 1][:3].lower()} {c[2:4]}"} for c in cortes]},
        "mes": {"etiqueta": "Mes", "tipo": "tiempo", "valores": [
            {"id": f"{i:02d}", "nombre": m, "corto": m[:3]} for i, m in enumerate(MESES, 1)]},
        "unidad": {"etiqueta": "Unidad de negocio", "valores": [{"id": GRUPO, "nombre": "Todo el Grupo"}]
                   + [{"id": u["unidad"], "nombre": u["unidad_nombre"]} for u in unidades]},
        "perspectiva": {"etiqueta": "Perspectiva", "valores": unicos("perspectiva", "perspectiva_nombre")},
        "objetivo": {"etiqueta": "Objetivo", "valores": unicos("objetivo", "objetivo_nombre")},
        "indicador": {"etiqueta": "KPI", "valores": [{"id": k["indicador"], "nombre": nombre_kpi(k)} for k in indicadores]},
        "estado": {"etiqueta": "Estado del KPI", "valores": [{"id": e["estado"], "nombre": e["estado_nombre"]} for e in estados]},
        "puente": {"etiqueta": "Componente del EBITDA", "valores": [
            {"id": "FIN-01", "nombre": "Ventas"}, {"id": "FIN-04", "nombre": "Margen bruto"}, {"id": "FIN-06", "nombre": "Gasto operativo"}]},
        "caja": {"etiqueta": "Componente del capital de trabajo", "valores": [
            {"id": "FIN-07", "nombre": "Cobro a clientes"}, {"id": "FIN-08", "nombre": "Inventario"}, {"id": "FIN-09", "nombre": "Pago a proveedores"}]},
        "iniciativa": {"etiqueta": "Iniciativa", "valores": [
            {"id": i["iniciativa"], "nombre": i["iniciativa_nombre"]} for i in consultar(cn, "SELECT iniciativa, iniciativa_nombre FROM rpt.Iniciativa ORDER BY iniciativa")]},
        "plazo": {"etiqueta": "Estado de plazo", "valores": [{"id": k, "nombre": v} for k, v in PLAZOS.items()]},
    }
    for tipo, dimension in (("EBITDA", "puente"), ("Caja", "caja")):
        if {k for k, f in componentes.items() if f["impacto_tipo"] == tipo} != {v["id"] for v in dimensiones[dimension]["valores"]}:
            sys.exit(f"Los componentes de {tipo} cambiaron en la base: revisa la dimensión «{dimension}».")

    tablas = {
        "kpi": {"columnas": ["corte", "unidad", "perspectiva", "objetivo", "indicador", "estado", "peso", "logro", "resta",
                             "real", "meta", "peso_ant", "logro_ant"], "filas": filas_kpi},
        "tendencia": {"columnas": ["mes", "unidad", "perspectiva", "objetivo", "logro", "peso", "logro_ant", "peso_ant"], "filas": filas_tendencia},
        "ebitda": {"columnas": ["corte", "unidad", "real", "ppto"], "filas": filas_ebitda},
        "puente_ebitda": {"columnas": ["corte", "unidad", "puente", "impacto"], "filas": filas_puente},
        "capital": {"columnas": ["corte", "unidad", "caja", "exceso"], "filas": filas_caja},
        "iniciativas": {"columnas": ["corte", "unidad", "iniciativa", "plazo", "presupuesto", "ejecutado", "real_pond", "plan_pond"],
                        "filas": filas_iniciativa},
    }

    pct, pp = {"tipo": "porcentaje", "decimales": 1}, {"tipo": "puntos", "decimales": 1}
    num, millones = {"tipo": "numero", "decimales": 0}, {"tipo": "moneda", "escala": "M", "decimales": 1}
    valor = {"tipo": "numero", "decimales": 1}

    def suma(etiqueta, tabla, columna, formato, **extra):
        return {"etiqueta": etiqueta, "tipo": "suma", "tabla": tabla, "columna": columna, "formato": formato, **extra}

    def cociente(etiqueta, a, b, formato=pct):
        return {"etiqueta": etiqueta, "tipo": "cociente", "numerador": a, "denominador": b, "formato": formato}

    medidas = {
        "peso": suma("Peso efectivo", "kpi", "peso", pct),
        "logro": suma("Peso × cumplimiento", "kpi", "logro", pct),
        "cumplimiento": cociente("Cumplimiento", "logro", "peso"),
        "peso_ant": suma("Peso efectivo, año anterior", "kpi", "peso_ant", pct),
        "logro_ant": suma("Peso × cumplimiento, año anterior", "kpi", "logro_ant", pct),
        "cumplimiento_ant": cociente("Cumplimiento del año anterior", "logro_ant", "peso_ant"),
        "variacion_anual": {"etiqueta": "Contra el año anterior", "tipo": "diferencia", "a": "cumplimiento", "b": "cumplimiento_ant", "formato": pp},
        "resta": suma("Puntos que resta al total", "kpi", "resta", {"tipo": "puntos", "decimales": 2}),
        "real": suma("Real", "kpi", "real", valor),
        "meta": suma("Meta", "kpi", "meta", valor),
        "kpi_evaluados": {"etiqueta": "KPI evaluados", "tipo": "conteo", "tabla": "kpi", "formato": num},
        "kpi_en_meta": {"etiqueta": "KPI en meta", "tipo": "conteo", "tabla": "kpi", "filtro": {"estado": ["CUM", "SOB"]}, "formato": num},
        **{f"kpi_{i.lower()}": {"etiqueta": n, "tipo": "conteo", "tabla": "kpi", "filtro": {"estado": [i]}, "formato": num}
           for i, n in ((e["estado"], e["estado_nombre"]) for e in estados)},
        "t_logro": suma("Peso × cumplimiento", "tendencia", "logro", pct),
        "t_peso": suma("Peso efectivo", "tendencia", "peso", pct),
        "t_logro_ant": suma("Peso × cumplimiento, año anterior", "tendencia", "logro_ant", pct),
        "t_peso_ant": suma("Peso efectivo, año anterior", "tendencia", "peso_ant", pct),
        "tendencia_actual": cociente(f"Cumplimiento {ultimo_anio}", "t_logro", "t_peso"),
        "tendencia_anterior": cociente(f"Cumplimiento {int(ultimo_anio) - 1}", "t_logro_ant", "t_peso_ant"),
        "ebitda_real": suma("EBITDA", "ebitda", "real", millones),
        "ebitda_ppto": suma("EBITDA presupuestado", "ebitda", "ppto", millones),
        "ebitda_brecha": {"etiqueta": "Impacto en EBITDA", "tipo": "diferencia", "a": "ebitda_real", "b": "ebitda_ppto", "formato": millones},
        "impacto_ebitda": suma("Impacto en EBITDA", "puente_ebitda", "impacto", millones),
        "capital_exceso": suma("Capital de trabajo sobre la meta", "capital", "exceso", millones),
        "presupuesto": suma("Presupuesto", "iniciativas", "presupuesto", millones),
        "ejecutado": suma("Ejecutado", "iniciativas", "ejecutado", millones),
        "ejecucion": cociente("Presupuesto ejecutado", "ejecutado", "presupuesto"),
        "real_pond": suma("Avance real × presupuesto", "iniciativas", "real_pond", num),
        "plan_pond": suma("Avance plan × presupuesto", "iniciativas", "plan_pond", num),
        "avance_real": cociente("Avance real", "real_pond", "presupuesto"),
        "avance_plan": cociente("Avance planificado", "plan_pond", "presupuesto"),
        "avance_brecha": {"etiqueta": "Contra el plan", "tipo": "diferencia", "a": "avance_real", "b": "avance_plan", "formato": pp},
        "iniciativas": {"etiqueta": "Iniciativas iniciadas", "tipo": "conteo", "tabla": "iniciativas", "formato": num},
        "iniciativas_atrasadas": {"etiqueta": "Iniciativas atrasadas", "tipo": "conteo", "tabla": "iniciativas",
                                  "filtro": {"plazo": ["retraso", "vencida"]}, "formato": num},
    }

    ultimo = cortes[-1]
    return {
        "contrato": "tablero-modelo/1",
        "meta": {"slug": SLUG, "titulo": "Balanced Scorecard de un grupo de consumo masivo", "empresa_ficticia": "Grupo Qori Valle",
                 "sector": "Consumo masivo", "corte": f"{ultimo}-{monthrange(int(ultimo[:4]), int(ultimo[5:]))[1]}", "moneda": {"codigo": "PEN", "simbolo": "S/"},
                 "origen": {"script": "balanced_scorecard/scripts/exportar_web.py",
                            "fuente": f"Vistas rpt.* y audit.vw_ReferenciaCumplimiento de SQL Server (base {BASE})", "fecha": fecha}},
        "dimensiones": dimensiones,
        "tablas": tablas,
        "medidas": medidas,
        "control": {"descripcion": "Cifras que el tablero debe reproducir, calculadas con consultas propias sobre la base.",
                    "tolerancia": 0.00001, "cifras": controles(cn, ultimo)},
    }


def controles(cn, corte):
    """Cifras calculadas en SQL por otra vía: niveles ya consolidados y hechos sin pasar por los KPI."""
    dia, anio = f"{corte}-01", int(corte[:4])
    anterior = f"{hace_un_anio(corte)}-01"
    cifras = []

    def nivel(nivel_, codigo, alcance, fecha):
        return consultar(cn, """SELECT cumplimiento AS v FROM audit.vw_ReferenciaCumplimiento
                                WHERE nivel = ? AND codigo = ? AND alcance = ? AND corte = ?""", nivel_, codigo, alcance, fecha)[0]["v"]

    def valor(sql, *p):
        return float(consultar(cn, sql, *p)[0]["v"])

    def agregar(id_, etiqueta, medida, esperado, fuente, **filtros):
        cifras.append({"id": id_, "etiqueta": etiqueta, "medida": medida, "filtros": {"corte": [corte], "unidad": [GRUPO], **filtros},
                       "esperado": esperado, "fuente": fuente})

    ref = "audit.vw_ReferenciaCumplimiento"
    agregar("total", "Cumplimiento total 2026", "cumplimiento", nivel("TOTAL", "TOTAL", GRUPO, dia), f"{ref}, nivel TOTAL")
    agregar("total-anterior", "Cumplimiento total 2025", "cumplimiento_ant", nivel("TOTAL", "TOTAL", GRUPO, anterior), f"{ref}, nivel TOTAL, 2025")
    for codigo, nombre in (("ALI", "Alimentos"), ("BEB", "Bebidas"), ("HOG", "Cuidado del Hogar"), ("COR", "Corporativo")):
        agregar(f"total-{codigo.lower()}", f"Cumplimiento de {nombre}", "cumplimiento", nivel("TOTAL", "TOTAL", codigo, dia), f"{ref}, nivel TOTAL", unidad=[codigo])
    for codigo, nombre in (("FIN", "Financiera"), ("CLI", "Cliente"), ("PRO", "Procesos"), ("APR", "Aprendizaje")):
        agregar(f"perspectiva-{codigo.lower()}", f"Perspectiva {nombre}", "cumplimiento", nivel("PERSPECTIVA", codigo, GRUPO, dia), f"{ref}, nivel PERSPECTIVA", perspectiva=[codigo])
    agregar("internacionalizacion", "Objetivo Internacionalización", "cumplimiento", nivel("OBJETIVO", "CLI-C", GRUPO, dia), f"{ref}, nivel OBJETIVO", objetivo=["CLI-C"])
    agregar("kpi-en-meta", "KPI en meta, de 45", "kpi_en_meta",
            valor("SELECT COUNT(*) AS v FROM audit.vw_ReferenciaCumplimiento WHERE nivel = 'KPI' AND alcance = 'GRUPO' AND corte = ? AND cumplimiento >= 0.95", dia),
            f"{ref}, KPI con cumplimiento ≥ 95 %")
    agregar("ebitda", "EBITDA real", "ebitda_real",
            valor("SELECT SUM(ventas_netas - costo_ventas - gasto_operativo) AS v FROM fact.Resultado WHERE escenario = 'REAL' AND YEAR(mes) = ?", anio), "fact.Resultado, escenario REAL")
    agregar("ebitda-ppto", "EBITDA presupuestado", "ebitda_ppto",
            valor("SELECT SUM(ventas_netas - costo_ventas - gasto_operativo) AS v FROM fact.Resultado WHERE escenario = 'PPTO' AND YEAR(mes) = ?", anio), "fact.Resultado, escenario PPTO")
    agregar("capital", "Capital de trabajo sobre la meta", "capital_exceso",
            -valor("""SELECT SUM(impacto_soles) AS v FROM audit.vw_ReferenciaCumplimiento
                      WHERE nivel = 'KPI' AND alcance = 'GRUPO' AND corte = ? AND codigo IN ('FIN-07', 'FIN-08', 'FIN-09')""", dia), f"{ref}, impacto en caja")
    agregar("iniciativas", "Iniciativas iniciadas", "iniciativas", valor("SELECT COUNT(*) AS v FROM rpt.Iniciativa WHERE fecha_inicio <= EOMONTH(?)", dia), "rpt.Iniciativa por fecha de inicio")
    agregar("atrasadas", "Iniciativas atrasadas", "iniciativas_atrasadas",
            valor("""SELECT COUNT(*) AS v FROM rpt.AvanceIniciativa AS a JOIN rpt.Iniciativa AS i ON i.iniciativa = a.iniciativa
                     WHERE a.mes = ? AND a.avance_real < 0.99995 AND (i.fecha_fin < EOMONTH(a.mes) OR a.avance_real < a.avance_plan - 0.05)""", dia),
            "rpt.AvanceIniciativa: vencidas o con más de 5 pp de retraso")
    return cifras


def serializar(modelo):
    """JSON legible: estructura indentada y cada fila de datos en una sola línea."""
    filas = {n: t["filas"] for n, t in modelo["tablas"].items()}
    copia = {**modelo, "tablas": {n: {**t, "filas": f"@@{n}@@"} for n, t in modelo["tablas"].items()}}
    texto = json.dumps(copia, ensure_ascii=False, indent=1)
    for nombre, lista in filas.items():
        cuerpo = ",\n    ".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in lista)
        texto = texto.replace(f'"@@{nombre}@@"', "[\n    " + cuerpo + "\n   ]")
    return texto + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    ap.add_argument("--fecha", default=date.today().isoformat(), help="fecha anotada en meta.origen.fecha")
    ap.add_argument("--comprobar", action="store_true", help="no escribe: sale con 1 si el archivo no coincide con la base")
    a = ap.parse_args()
    try:
        cn = conectar()
    except pyodbc.Error as e:
        sys.exit(f"No se pudo conectar a {SERVIDOR}/{BASE}: {e.args[-1]}\nCrea la base antes con scripts/ejecutar_todo.py.")
    with cn:
        modelo = construir(cn, a.fecha)
    if a.comprobar:
        if not a.salida.is_file():
            sys.exit(f"No existe {a.salida}")
        existente = json.loads(a.salida.read_text(encoding="utf-8"))
        existente["meta"]["origen"]["fecha"] = a.fecha
        if existente != json.loads(serializar(modelo)):
            sys.exit(f"✗ {a.salida} no coincide con la base")
        print(f"✓ {a.salida.name} coincide con la base ({len(modelo['control']['cifras'])} cifras de control)")
        return
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(serializar(modelo), encoding="utf-8", newline="\n")
    print(f"Escrito {a.salida}: {a.salida.stat().st_size / 1024:,.0f} KB")
    for nombre, tabla in modelo["tablas"].items():
        print(f"  {nombre:<14} {len(tabla['filas']):>6} filas")
    for c in modelo["control"]["cifras"]:
        print(f"  {c['etiqueta']:<36} {c['esperado']:>16,.6f}")


if __name__ == "__main__":
    main()
