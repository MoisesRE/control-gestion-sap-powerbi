#!/usr/bin/env python3
"""Exporta el costeo ABC de Andes Cargo a modelo.json (contrato tablero-modelo/1) para el tablero web.

Solo lee la base CostosABC_Portafolio (vistas rpt.*) y solo publica agregados mensuales: nada por
documento. Alcance: 2025 y 2026, igual que el informe; enero de 2027 tiene venta y todavía no costo.

El hecho mensual tiene 2,7 millones de filas. Aquí se resume en cinco tablas:
  resultado   mes × canal                         venta, costo (variable, fijo y hundido) y kilos
  puente      mes × canal × paso                  de la venta a la utilidad
  etapas      mes × canal × etapa                 costo de cada etapa
  transporte  mes × ruta × cliente                canal Transporte y Distribución
  agencias    mes × agencia                       canal Agencias
Rutas, clientes y agencias pequeños van agrupados por tamaño: su margen es muy volátil.

Uso:  python scripts/exportar_web.py [--salida RUTA] [--comprobar]
      ABC_SERVIDOR cambia el servidor (por defecto localhost)
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pyodbc

SLUG = "costeo-abc"
SERVIDOR = os.environ.get("ABC_SERVIDOR", "localhost")
BASE = "CostosABC_Portafolio"
PROYECTO = Path(__file__).resolve().parents[1]
ANIOS = (2025, 2026)
FIJO_MIXTO = 0.4          # supuesto del modelo: costo mixto 40 % fijo / 60 % variable
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre",
         "octubre", "noviembre", "diciembre"]
# Canal agrupado de la base -> (id, nombre). Los tres de venta mínima (S/ 0,2 M en total) van juntos.
CANALES = {"Transporte y Distribucion": "TYD", "Agencias": "AGE", "Televentas": "TEL",
           "Plataformas": "OTR", "Digital": "OTR", "Almacenaje": "OTR", "Costo Hundido": "HUN"}
NOMBRES_CANAL = {"TYD": "Transporte y Distribución", "AGE": "Agencias", "TEL": "Televentas",
                 "OTR": "Otros canales", "HUN": "Costo hundido"}
# La etapa se reconoce por su número (la base la guarda como «3-Troncales»)
ETAPAS = {"3": "Troncales", "4": "Recojo y reparto", "2": "Almacén central", "9": "Apoyo directo", "6": "Agencias y cedis",
          "1": "Administración", "10": "Costo hundido", "7": "Hub Sur", "5": "Estibas", "8": "Tipo de cambio"}
PASOS = {"variable": "Costo variable", "fijo": "Costo fijo", "hundido": "Costo hundido"}
VENTA_RUTA, VENTA_RUTA_MEDIA, VENTA_CLIENTE, VENTA_AGENCIA = 500_000, 50_000, 500_000, 200_000

BASE_SQL = f"""
WITH b AS (
    SELECT h.[Fecha Key] / 100 AS mes, c.[Canal Agrupado] AS canal, LEFT(a.[Etapa], CHARINDEX('-', a.[Etapa] + '-') - 1) AS etapa,
           h.[Cliente Key] AS cliente, h.[Agencia Key] AS agencia, h.[Origen Key] AS origen, h.[Destino Key] AS destino,
           h.[Venta] AS venta, h.[Costo] AS costo, h.[Peso Venta (kg)] AS kg,
           h.[Costo] * CASE a.[Comportamiento] WHEN N'3-Costo Variable' THEN 1 WHEN N'2-Costo Mixto' THEN {1 - FIJO_MIXTO} ELSE 0 END AS variable,
           h.[Costo] * CASE a.[Comportamiento] WHEN N'1-Costo Fijo' THEN 1 WHEN N'2-Costo Mixto' THEN {FIJO_MIXTO} ELSE 0 END AS fijo,
           CASE WHEN a.[Comportamiento] = N'4-Hundido' THEN h.[Costo] ELSE 0 END AS hundido
    FROM rpt.vw_fact_costo_mensual AS h
    JOIN rpt.vw_dim_canal AS c ON c.[Canal Key] = h.[Canal Key]
    JOIN rpt.vw_dim_actividad AS a ON a.[Actividad Key] = h.[Actividad Key]
    WHERE h.[Fecha Key] / 10000 IN ({ANIOS[0]}, {ANIOS[1]}))
"""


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


def id_mes(m):
    return f"{m // 100}-{m % 100:02d}"


def sumar(filas, claves, valores):
    """Agrupa y suma; devuelve [*claves, *valores], con los decimales de la base, sin filas en cero."""
    grupos = {}
    for f in filas:
        t = grupos.setdefault(tuple(f[c] for c in claves), [0] * len(valores))
        for i, v in enumerate(valores):
            t[i] += f[v]
    salida = [[*k, *(round(float(v), 5) for v in t)] for k, t in sorted(grupos.items())]
    return [f for f in salida if any(f[len(claves):])]


def construir(cn, fecha):
    # ---- Canal, etapa y puente
    filas = consultar(cn, BASE_SQL + """SELECT mes, canal, etapa, SUM(venta) AS venta, SUM(costo) AS costo, SUM(kg) AS kg,
                                               SUM(variable) AS variable, SUM(fijo) AS fijo, SUM(hundido) AS hundido
                                        FROM b GROUP BY mes, canal, etapa""")
    nuevos = {f["canal"] for f in filas} - set(CANALES) or {f["etapa"] for f in filas} - set(ETAPAS) - {"0"}
    if nuevos:
        sys.exit(f"Canales o etapas sin clasificar en el exportador: {sorted(nuevos)}")
    for f in filas:
        f["mes"], f["anio"], f["canal"] = id_mes(f["mes"]), str(f["mes"] // 100), CANALES[f["canal"]]
    resultado = sumar(filas, ("mes", "anio", "canal"), ("venta", "costo", "variable", "fijo", "hundido", "kg"))
    etapas = sumar([f for f in filas if f["etapa"] != "0"], ("mes", "anio", "canal", "etapa"), ("costo", "fijo", "variable"))
    puente = [[m, a, c, p, -v] for m, a, c, _, _, *partes, _ in resultado for p, v in zip(PASOS, partes) if v]

    # ---- Transporte y Distribución: ruta × cliente
    rutas = consultar(cn, BASE_SQL + """SELECT b.origen, b.destino, o.[Localidad] AS o, d.[Localidad] AS d, SUM(venta) AS venta
                                        FROM b JOIN rpt.vw_dim_localidad AS o ON o.[Localidad Key] = b.origen
                                               JOIN rpt.vw_dim_localidad AS d ON d.[Localidad Key] = b.destino
                                        WHERE canal = N'Transporte y Distribucion'
                                        GROUP BY b.origen, b.destino, o.[Localidad], d.[Localidad] ORDER BY venta DESC""")
    clientes = consultar(cn, BASE_SQL + """SELECT b.cliente, k.[Cliente] AS nombre, SUM(venta) AS venta
                                           FROM b JOIN rpt.vw_dim_cliente AS k ON k.[Cliente Key] = b.cliente
                                           WHERE canal = N'Transporte y Distribucion'
                                           GROUP BY b.cliente, k.[Cliente] ORDER BY venta DESC""")
    id_ruta, dim_ruta, cuenta = {}, [], {"MED": 0, "PEQ": 0}
    for f in rutas:
        clave = (f["origen"], f["destino"])
        if -1 in clave:
            id_ruta[clave] = "SIN"
        elif f["venta"] >= VENTA_RUTA:
            id_ruta[clave] = f"R{len(dim_ruta) + 1:02d}"
            dim_ruta.append({"id": id_ruta[clave], "nombre": f"{f['o']} → {f['d']}"})
        else:
            id_ruta[clave] = "MED" if f["venta"] >= VENTA_RUTA_MEDIA else "PEQ"
            cuenta[id_ruta[clave]] += 1
    dim_ruta += [{"id": "MED", "nombre": f"{cuenta['MED']} rutas medianas"}, {"id": "PEQ", "nombre": f"{cuenta['PEQ']} rutas pequeñas"}]
    if "SIN" in id_ruta.values():
        dim_ruta.append({"id": "SIN", "nombre": "Sin ruta asignada"})
    grandes = {f["cliente"]: f["nombre"] for f in clientes if f["venta"] >= VENTA_CLIENTE and f["cliente"] != -1}
    id_cliente = {k: f"C{n.split()[-1]}" for k, n in grandes.items()}
    dim_cliente = [{"id": id_cliente[k], "nombre": n} for k, n in grandes.items()]
    dim_cliente.append({"id": "OTR", "nombre": f"Otros {len(clientes) - len(grandes)} clientes"})
    detalle = consultar(cn, BASE_SQL + """SELECT mes, origen, destino, cliente, SUM(venta) AS venta, SUM(costo) AS costo, SUM(variable) AS variable, SUM(kg) AS kg
                                          FROM b WHERE canal = N'Transporte y Distribucion' GROUP BY mes, origen, destino, cliente""")
    for f in detalle:
        f["mes"], f["anio"] = id_mes(f["mes"]), str(f["mes"] // 100)
        f["ruta"], f["cliente"] = id_ruta[f["origen"], f["destino"]], id_cliente.get(f["cliente"], "OTR")
    transporte = sumar(detalle, ("mes", "anio", "ruta", "cliente"), ("venta", "costo", "variable", "kg"))

    # ---- Agencias
    detalle = consultar(cn, BASE_SQL + """SELECT mes, b.agencia, g.[Agencia] AS nombre, SUM(venta) AS venta, SUM(costo) AS costo, SUM(variable) AS variable, SUM(kg) AS kg
                                          FROM b JOIN rpt.vw_dim_agencia AS g ON g.[Agencia Key] = b.agencia
                                          WHERE canal = N'Agencias' GROUP BY mes, b.agencia, g.[Agencia]""")
    total = {}
    for f in detalle:
        t = total.setdefault(f["agencia"], [f["nombre"], 0, 0])
        t[1] += f["venta"]
        t[2] += abs(f["costo"])
    orden = sorted((k for k, t in total.items() if k != -1 and t[1] >= VENTA_AGENCIA), key=lambda k: -total[k][1])
    id_agencia = {k: f"A{i:02d}" for i, k in enumerate(orden, 1)}
    chicas = sum(1 for k, t in total.items() if k != -1 and k not in id_agencia and (t[1] or t[2]))
    dim_agencia = [{"id": id_agencia[k], "nombre": total[k][0]} for k in orden] + [{"id": "PEQ", "nombre": f"{chicas} agencias pequeñas"}]
    if -1 in total:
        id_agencia[-1] = "SIN"
        dim_agencia.append({"id": "SIN", "nombre": "Sin agencia asignada"})
    for f in detalle:
        f["mes"], f["anio"], f["agencia"] = id_mes(f["mes"]), str(f["mes"] // 100), id_agencia.get(f["agencia"], "PEQ")
    agencias = sumar(detalle, ("mes", "anio", "agencia"), ("venta", "costo", "variable", "kg"))

    dimensiones = {
        "mes": {"etiqueta": "Mes", "tipo": "tiempo", "valores": [
            {"id": f"{a}-{i:02d}", "nombre": f"{m} {a}", "corto": f"{m[:3]} {a % 100}"} for a in ANIOS for i, m in enumerate(MESES, 1)]},
        "anio": {"etiqueta": "Año", "valores": [{"id": str(a), "nombre": str(a)} for a in ANIOS]},
        "canal": {"etiqueta": "Canal", "valores": [{"id": k, "nombre": n} for k, n in NOMBRES_CANAL.items()]},
        "etapa": {"etiqueta": "Etapa", "valores": [{"id": k, "nombre": n} for k, n in ETAPAS.items()]},
        "paso": {"etiqueta": "Tipo de costo", "valores": [{"id": k, "nombre": n} for k, n in PASOS.items()]},
        "ruta": {"etiqueta": "Ruta", "valores": dim_ruta},
        "cliente": {"etiqueta": "Cliente", "valores": dim_cliente},
        "agencia": {"etiqueta": "Agencia", "valores": dim_agencia},
    }
    tablas = {
        "resultado": {"columnas": ["mes", "anio", "canal", "venta", "costo", "variable", "fijo", "hundido", "kg"], "filas": resultado},
        "puente": {"columnas": ["mes", "anio", "canal", "paso", "importe"], "filas": puente},
        "etapas": {"columnas": ["mes", "anio", "canal", "etapa", "costo", "fijo", "variable"], "filas": etapas},
        "transporte": {"columnas": ["mes", "anio", "ruta", "cliente", "venta", "costo", "variable", "kg"], "filas": transporte},
        "agencias": {"columnas": ["mes", "anio", "agencia", "venta", "costo", "variable", "kg"], "filas": agencias},
    }

    millones = {"tipo": "moneda", "escala": "M", "decimales": 1}
    millones2 = {"tipo": "moneda", "escala": "M", "decimales": 2}
    pct, por_kg, num = {"tipo": "porcentaje", "decimales": 1}, {"tipo": "moneda", "decimales": 3}, {"tipo": "numero", "decimales": 0}

    def suma(etiqueta, tabla, columna, formato):
        return {"etiqueta": etiqueta, "tipo": "suma", "tabla": tabla, "columna": columna, "formato": formato}

    def cociente(etiqueta, a, b, formato=pct):
        return {"etiqueta": etiqueta, "tipo": "cociente", "numerador": a, "denominador": b, "formato": formato}

    def resta(etiqueta, a, b, formato):
        return {"etiqueta": etiqueta, "tipo": "diferencia", "a": a, "b": b, "formato": formato}

    def familia(prefijo, tabla, formato):
        """Las mismas medidas sobre cada tabla: total, transporte (t_) y agencias (g_)."""
        p = prefijo
        return {
            f"{p}venta": suma("Venta", tabla, "venta", formato),
            f"{p}costo": suma("Costo", tabla, "costo", formato),
            f"{p}variable": suma("Costo variable", tabla, "variable", formato),
            f"{p}kg": suma("Kilos facturados", tabla, "kg", num),
            f"{p}utilidad": resta("Utilidad", f"{p}venta", f"{p}costo", formato),
            f"{p}margen": cociente("Margen", f"{p}utilidad", f"{p}venta"),
            f"{p}contribucion": resta("Margen de contribución", f"{p}venta", f"{p}variable", formato),
            f"{p}contribucion_pct": cociente("Contribución, % de la venta", f"{p}contribucion", f"{p}venta"),
            f"{p}tarifa_kg": cociente("Venta por kg", f"{p}venta", f"{p}kg", por_kg),
            f"{p}costo_kg": cociente("Costo por kg", f"{p}costo", f"{p}kg", por_kg),
        }

    medidas = {
        **familia("", "resultado", millones), **familia("t_", "transporte", millones2), **familia("g_", "agencias", millones2),
        "fijo": suma("Costo fijo", "resultado", "fijo", millones),
        "hundido": suma("Costo hundido", "resultado", "hundido", millones),
        "equilibrio": cociente("Punto de equilibrio", "fijo", "contribucion_pct", millones),
        "falta_equilibrio": resta("Venta que falta para el equilibrio", "equilibrio", "venta", millones),
        "paso_importe": suma("Efecto en la utilidad", "puente", "importe", millones),
        "etapa_costo": suma("Costo", "etapas", "costo", millones),
        "etapa_fijo": suma("Costo fijo", "etapas", "fijo", millones),
        "etapa_variable": suma("Costo variable", "etapas", "variable", millones),
    }
    return {
        "contrato": "tablero-modelo/1",
        "meta": {"slug": SLUG, "titulo": "Costeo ABC de una empresa de carga", "empresa_ficticia": "Andes Cargo S.A.C.",
                 "sector": "Transporte de carga", "corte": f"{ANIOS[-1]}-12-31", "moneda": {"codigo": "PEN", "simbolo": "S/"},
                 "origen": {"script": "distribucion_de_costos/scripts/exportar_web.py",
                            "fuente": f"Vistas rpt.* de SQL Server (base {BASE}), agregadas por mes", "fecha": fecha}},
        "dimensiones": dimensiones, "tablas": tablas, "medidas": medidas,
        "control": {"descripcion": "Cifras que el tablero debe reproducir, calculadas sobre el reparto por documento (dw), sin pasar por las vistas mensuales.",
                    "tolerancia": 0.00001, "cifras": controles(cn, id_ruta, id_cliente, id_agencia)},
    }


def controles(cn, id_ruta, id_cliente, id_agencia):
    """Cifras por otra vía: el reparto por documento de dw (40 millones de filas), con sus signos originales."""
    cliente = next(k for k, v in id_cliente.items() if v == "C2777")
    agrupar = {"general": ("d.anio, f.canal_key, f.actividad_key", ""), "ruta": ("f.origen_key, f.destino_key", "AND f.canal_key = 22"),
               "cliente": ("f.cliente_key", f"AND f.canal_key = 22 AND f.cliente_key = {cliente}"), "agencia": ("f.agencia_key", "AND f.canal_key = 1")}

    def sumar_dw(clave):
        campos, filtro = agrupar[clave]
        propia = conectar()
        try:
            return consultar(propia, f"""SELECT {campos}, SUM(f.costo) AS importe, SUM(f.peso) AS peso
                                         FROM dw.fact_costo_distribuido AS f JOIN dw.dim_fecha AS d ON d.fecha_key = f.fecha_key
                                         WHERE d.anio IN ({ANIOS[0]}, {ANIOS[1]}) {filtro} GROUP BY {campos}""")
        finally:
            propia.close()

    with ThreadPoolExecutor(4) as hilos:
        dw = dict(zip(agrupar, hilos.map(sumar_dw, agrupar)))
    canales = {f["canal_key"]: f for f in consultar(cn, "SELECT canal_key, canal_venta, canal_agrupado AS canal FROM dw.dim_canal")}
    if (canales[22]["canal_venta"], canales[1]["canal_venta"]) != ("Transporte y Distribucion", "Agencias"):
        sys.exit("Cambiaron las claves de canal: revisa los filtros de controles().")
    actividades = {f["actividad_key"]: f for f in consultar(cn, "SELECT actividad_key, tipo, comportamiento, etapa FROM dw.dim_actividad")}
    filas = [{**f, **canales[f["canal_key"]], **actividades[f["actividad_key"]]} for f in dw["general"]]

    def total(campo="importe", **f):
        prueba = {k: v if callable(v) else (lambda x, v=v: x == v) for k, v in f.items()}
        return float(sum(x[campo] for x in filas if all(p(x[k]) for k, p in prueba.items())))

    cifras = []

    def agregar(id_, etiqueta, medida, esperado, fuente="dw.fact_costo_distribuido", **filtros):
        cifras.append({"id": id_, "etiqueta": etiqueta, "medida": medida, **({"filtros": filtros} if filtros else {}),
                       "esperado": esperado, "fuente": fuente})

    venta, costo = total(tipo="Ingreso"), -total(tipo=lambda t: t in ("Costo", "Costo Hundido"))
    variable = -total(comportamiento="3-Costo Variable") - (1 - FIJO_MIXTO) * total(comportamiento="2-Costo Mixto")
    fijo = -total(comportamiento="1-Costo Fijo") - FIJO_MIXTO * total(comportamiento="2-Costo Mixto")
    agregar("venta", "Venta 2025 y 2026", "venta", venta)
    agregar("costo", "Costo 2025 y 2026", "costo", costo)
    agregar("utilidad", "Utilidad 2025 y 2026", "utilidad", venta - costo)
    for a in ANIOS:
        agregar(f"utilidad-{a}", f"Utilidad {a}", "utilidad", total(tipo=lambda t: t != "No asignado", anio=a), anio=[str(a)])
    agregar("contribucion", "Margen de contribución", "contribucion", venta - variable)
    agregar("equilibrio", "Punto de equilibrio", "equilibrio", fijo / ((venta - variable) / venta), "dw.fact_costo_distribuido; costo mixto 40 % fijo")
    agregar("hundido", "Costo hundido", "hundido", -total(tipo="Costo Hundido"))
    agregar("kilos", "Kilos facturados", "kg", total("peso", tipo="Ingreso"))
    for base, id_ in (("Transporte y Distribucion", "TYD"), ("Agencias", "AGE"), ("Televentas", "TEL")):
        agregar(f"canal-{id_.lower()}", f"Utilidad de {NOMBRES_CANAL[id_]}", "utilidad", total(canal=base), canal=[id_])
    agregar("troncales", "Costo de Troncales", "etapa_costo", -total(etapa=lambda e: e.startswith("3-")), etapa=["3"])
    transporte = total(canal="Transporte y Distribucion")
    agregar("transporte", "Utilidad de Transporte, por ruta y cliente", "t_utilidad", transporte)
    agregar("cliente-2777", "Utilidad del Cliente 2777 en Transporte", "t_utilidad", float(dw["cliente"][0]["importe"]), cliente=["C2777"])
    perdida = {i: float(f["importe"]) for f in dw["ruta"] if (i := id_ruta[f["origen_key"], f["destino_key"]]).startswith("R")}
    malas = sorted(i for i, u in perdida.items() if u < 0)
    agregar("rutas-perdida", f"Utilidad de las {len(malas)} rutas grandes que pierden", "t_utilidad", sum(perdida[i] for i in malas), ruta=malas)
    agregar("agencias", "Utilidad de Agencias, por agencia", "g_utilidad", total(canal="Agencias"))
    por_agencia = {i: float(f["importe"]) for f in dw["agencia"] if (i := id_agencia.get(f["agencia_key"], "PEQ")).startswith("A")}
    malas = sorted(i for i, u in por_agencia.items() if u < 0)
    agregar("agencias-perdida", f"Utilidad de las {len(malas)} agencias grandes que pierden", "g_utilidad", sum(por_agencia[i] for i in malas), agencia=malas)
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
    if a.comprobar:
        if not a.salida.is_file():
            sys.exit(f"No existe {a.salida}")
        actual = json.loads(a.salida.read_text(encoding="utf-8"))
        a.fecha = actual["meta"]["origen"]["fecha"]
    cn = conectar()
    try:
        modelo = construir(cn, a.fecha)
    finally:
        cn.close()
    if a.comprobar:
        if actual != json.loads(serializar(modelo)):
            sys.exit("✗ modelo.json no coincide con la base: vuelve a exportar.")
        print("✓ modelo.json coincide con la base.")
        return
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(serializar(modelo), encoding="utf-8", newline="\n")
    print(f"{a.salida}: {a.salida.stat().st_size / 1024:.0f} KB")
    for n, t in modelo["tablas"].items():
        print(f"  {n}: {len(t['filas'])} filas")
    for c in modelo["control"]["cifras"]:
        print(f"  {c['etiqueta']}: {c['esperado']:,.2f}")


if __name__ == "__main__":
    main()
