#!/usr/bin/env python3
"""Exporta el caso a modelo.json (contrato tablero-modelo/1) para el tablero web.

Solo lee las vistas rpt.* de FunnelVentas_Portafolio; no modifica la base. Las cifras de control no
se calculan aquí: se toman de docs/cifras_control.csv, que sale de SQL y se contrasta con Python.

Tres decisiones del modelo web:
- El forecast va venta por venta. Así la venta más grande (un máximo) y el forecast creíble sin ella
  se recalculan con cualquier filtro, como en Power BI.
- Las tasas y la mediana de días de cada etapa van ya medidas en SQL: el tablero no calcula medianas.
- Los indicadores por cliente (activo, dos o más servicios) van en su propia tabla, con una fila por
  cliente y mes aunque no tenga servicios. Así un cliente inactivo cuenta como cero y no como vacío.

Uso:  python scripts/exportar_web.py [--salida RUTA] [--meses 24] [--comprobar]
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pyodbc

from ejecutar_todo import BASE, SERVIDOR, conectar

SLUG = "funnel-de-ventas"
PROYECTO = Path(__file__).resolve().parents[1]
CIFRAS = PROYECTO / "docs" / "cifras_control.csv"
LIMITE_KB = 800
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre"]
CORTOS_ETAPA = {"A": "Explor.", "B": "Levant.", "C": "Propuesta", "D": "Revisión", "E": "Negoc.", "F": "Cierre", "G": "Inicio"}
CORTOS_SERVICIO = {"S01": "Estudios", "S02": "Formación", "S03": "Eventos", "S04": "Contenido", "S05": "Almacén", "S06": "Regulatorio",
                   "S07": "Farmacov.", "S08": "Estabilidad", "S09": "Equipos", "S10": "Analítica"}


def carpeta_docs() -> Path:
    """`docs/` del sitio: en el portafolio (`<raíz>/sitio/docs`) o en un clon del repositorio."""
    for p in PROYECTO.parents:
        for docs in (p / "sitio" / "docs", p / "docs"):
            if (docs / "assets" / "proyectos.json").is_file():
                return docs
    return PROYECTO / "docs"


SALIDA_POR_DEFECTO = carpeta_docs() / "datos" / SLUG / "modelo.json"


def consultar(cn, sql, *parametros):
    cur = cn.cursor().execute(sql, *parametros)
    columnas = [d[0] for d in cur.description]
    return [dict(zip(columnas, (v.strip() if isinstance(v, str) else v for v in fila))) for fila in cur.fetchall()]


def r(valor, decimales=8):
    """Redondeo corto para el archivo. Sin valor registrado, el importe es 0 (docs/supuestos.md §4)."""
    n = round(float(valor or 0), decimales)
    return int(n) if n == int(n) else n


def id_mes(d):
    return f"{d.year}-{d.month:02d}"


def valores(filas, clave, nombre, cortos=None):
    return [{"id": f[clave], "nombre": f[nombre], **({"corto": cortos[f[clave]]} if cortos else {})} for f in filas]


# ------------------------------------------------------------ modelo
def construir(cn, fecha, n_meses):
    parametro = consultar(cn, "SELECT empresa, fecha_corte, plazo_meses, umbral_dias FROM rpt.Parametro")[0]
    clientes = consultar(cn, "SELECT cliente, cliente_nombre, segmento, segmento_nombre, segmento_orden, prioridad, prioridad_orden FROM rpt.Cliente ORDER BY cliente")
    servicios = consultar(cn, "SELECT servicio, servicio_nombre FROM rpt.Servicio ORDER BY orden")
    etapas = consultar(cn, "SELECT etapa, etapa_nombre, probabilidad, observada_tasa, dias_mediana FROM rpt.FunnelEtapa ORDER BY orden")
    ventas = consultar(cn, """SELECT oportunidad, cliente, servicio, ejecutivo, estado, etapa, situacion, motivo_perdida, declarado, estancado, ajuste, creible
                              FROM rpt.Oportunidad ORDER BY oportunidad""")
    ficha = {c["cliente"]: (c["segmento"], c["prioridad"]) for c in clientes}
    venta = {v["oportunidad"]: v for v in ventas}

    # ---- Forecast: una fila por venta En proceso, y sus dos pasos aparte para la cascada
    forecast, pasos = [], []
    for v in ventas:
        if v["estado"] != "PRO":
            continue
        comunes = [v["oportunidad"], v["cliente"], *ficha[v["cliente"]], v["servicio"], v["ejecutivo"], v["etapa"]]
        forecast.append([*comunes, "EST" if v["situacion"] == "Estancada" else "VIG", r(v["declarado"]), r(v["creible"])])
        pasos += [[paso, *comunes, r(v[columna])] for paso, columna in (("EST", "estancado"), ("AJU", "ajuste")) if v[columna]]

    # ---- Contraste de hace un año: la foto de 12 meses antes del corte, agrupada
    contraste = defaultdict(float)
    for f in consultar(cn, """SELECT f.oportunidad, f.declarado, f.creible, IIF(f.aprobada_en_plazo = 1, f.valor_anual, 0) AS aprobado
                              FROM rpt.FotoMensual AS f CROSS JOIN rpt.Parametro AS p
                              WHERE f.foto = EOMONTH(p.fecha_corte, -p.plazo_meses) AND f.estado = 'PRO' ORDER BY f.oportunidad"""):
        v = venta[f["oportunidad"]]
        for cifra, columna in (("DEC", "declarado"), ("CRE", "creible"), ("APR", "aprobado")):
            contraste[cifra, ficha[v["cliente"]][0], v["servicio"], v["ejecutivo"]] += f[columna] or 0

    # ---- Funnel: una fila por venta y etapa a la que llegó, con el estado actual de la venta
    funnel = [[m["oportunidad"], m["etapa"], ficha[v["cliente"]][0], v["servicio"], v["ejecutivo"], v["estado"], v["motivo_perdida"]]
              for m in consultar(cn, "SELECT oportunidad, etapa FROM rpt.MovimientoEtapa ORDER BY oportunidad, etapa")
              for v in (venta[m["oportunidad"]],)]

    # ---- Cartera: cada servicio aplicable de cada cliente al cierre de cada mes
    meses = [f["fin_mes"] for f in consultar(cn, "SELECT DISTINCT fin_mes FROM rpt.ServicioClienteMes ORDER BY fin_mes")][-n_meses:]
    cartera, por_cliente = [], {(m, c): 0 for m in meses for c in ficha}
    for s in consultar(cn, "SELECT fin_mes, cliente, servicio, brindado FROM rpt.ServicioClienteMes WHERE fin_mes >= ? ORDER BY fin_mes, cliente, servicio", meses[0]):
        cartera.append([id_mes(s["fin_mes"]), s["cliente"], *ficha[s["cliente"]], s["servicio"], s["brindado"]])
        por_cliente[s["fin_mes"], s["cliente"]] += s["brindado"]
    cliente_mes = [[id_mes(m), c, *ficha[c], n, int(n >= 1), int(n >= 2)] for (m, c), n in por_cliente.items()]
    potencial = [[p["cliente"], *ficha[p["cliente"]], p["servicio"], r(p["potencial"])]
                 for p in consultar(cn, "SELECT cliente, servicio, potencial FROM rpt.PotencialCartera ORDER BY cliente, servicio")]
    metas = consultar(cn, "SELECT codigo, nombre, meta FROM rpt.MetaCartera WHERE codigo <> 'tres_o_mas' ORDER BY orden")

    por_orden = lambda clave, nombre, orden: valores([dict(t) for t in dict.fromkeys(
        tuple({clave: c[clave], nombre: c[nombre]}.items()) for c in sorted(clientes, key=lambda x: x[orden]))], clave, nombre)
    dimensiones = {
        "mes": {"etiqueta": "Cierre de mes", "tipo": "tiempo", "valores": [
            {"id": id_mes(m), "nombre": f"{MESES[m.month - 1]} {m.year}", "corto": f"{MESES[m.month - 1][:3]} {m.year % 100:02d}"} for m in meses]},
        "segmento": {"etiqueta": "Segmento", "valores": por_orden("segmento", "segmento_nombre", "segmento_orden")},
        "prioridad": {"etiqueta": "Prioridad del cliente", "valores": por_orden("prioridad", "prioridad", "prioridad_orden")},
        "cliente": {"etiqueta": "Cliente", "valores": valores(clientes, "cliente", "cliente_nombre")},
        "servicio": {"etiqueta": "Servicio", "valores": valores(servicios, "servicio", "servicio_nombre", CORTOS_SERVICIO)},
        "responsable": {"etiqueta": "Responsable", "valores": valores(
            consultar(cn, "SELECT ejecutivo, ejecutivo_nombre FROM rpt.Ejecutivo ORDER BY asignado DESC, ejecutivo"), "ejecutivo", "ejecutivo_nombre")},
        "etapa": {"etiqueta": "Etapa", "valores": valores(etapas, "etapa", "etapa_nombre", CORTOS_ETAPA)},
        "estado": {"etiqueta": "Estado", "valores": valores(consultar(cn, "SELECT estado, estado_nombre FROM rpt.Estado ORDER BY orden"), "estado", "estado_nombre")},
        "situacion": {"etiqueta": "Situación", "valores": [{"id": "VIG", "nombre": "Vigente"}, {"id": "EST", "nombre": "Estancada"}]},
        "motivo": {"etiqueta": "Motivo de rechazo", "valores": valores(
            consultar(cn, "SELECT motivo_perdida, motivo_nombre FROM rpt.MotivoPerdida ORDER BY orden"), "motivo_perdida", "motivo_nombre")},
        "venta": {"etiqueta": "Venta", "valores": [
            {"id": v["oportunidad"], "nombre": f"{v['oportunidad']} · {CORTOS_SERVICIO[v['servicio']]}", "corto": v["oportunidad"]} for v in ventas]},
        "paso": {"etiqueta": "Paso del forecast", "valores": [
            {"id": "EST", "nombre": "Estancado", "corto": "Estancado"}, {"id": "AJU", "nombre": "Ajuste por conversión", "corto": "Ajuste"}]},
        "contraste": {"etiqueta": "Cifra contrastada", "valores": [
            {"id": "DEC", "nombre": "Forecast declarado", "corto": "Declarado"}, {"id": "CRE", "nombre": "Forecast creíble", "corto": "Creíble"},
            {"id": "APR", "nombre": "Aprobado en 12 meses", "corto": "Aprobado"}]},
        "indicador": {"etiqueta": "Indicador de cartera", "valores": valores(metas, "codigo", "nombre")},
    }
    comunes = ["venta", "cliente", "segmento", "prioridad", "servicio", "responsable", "etapa"]
    tablas = {
        "forecast": {"columnas": [*comunes, "situacion", "declarado", "creible"], "filas": forecast},
        "pasos": {"columnas": ["paso", *comunes, "importe"], "filas": pasos},
        "contraste": {"columnas": ["contraste", "segmento", "servicio", "responsable", "importe"],
                      "filas": [[*clave, r(importe)] for clave, importe in contraste.items()]},
        "funnel": {"columnas": ["venta", "etapa", "segmento", "servicio", "responsable", "estado", "motivo"], "filas": funnel},
        "etapas": {"columnas": ["etapa", "declarada", "observada", "dias"], "filas": [
            [e["etapa"], r(e["probabilidad"]), r(e["observada_tasa"], 12), r(e["dias_mediana"])] for e in etapas if e["observada_tasa"] is not None]},
        "cartera": {"columnas": ["mes", "cliente", "segmento", "prioridad", "servicio", "brindado"], "filas": cartera},
        "cliente_mes": {"columnas": ["mes", "cliente", "segmento", "prioridad", "servicios", "activo", "multiservicio"], "filas": cliente_mes},
        "potencial": {"columnas": ["cliente", "segmento", "prioridad", "servicio", "importe"], "filas": potencial},
        "metas": {"columnas": ["indicador", "meta"], "filas": [[m["codigo"], r(m["meta"])] for m in metas]},
    }
    return {
        "contrato": "tablero-modelo/1",
        "meta": {"slug": SLUG, "titulo": "Funnel de ventas: cuánto del forecast es creíble", "empresa_ficticia": parametro["empresa"],
                 "sector": "Servicios para el sector salud", "corte": parametro["fecha_corte"].isoformat(), "moneda": {"codigo": "PEN", "simbolo": "S/"},
                 "origen": {"script": "gestion_comercial/scripts/exportar_web.py", "fuente": f"Vistas rpt.* de SQL Server (base {BASE})", "fecha": fecha}},
        "dimensiones": dimensiones,
        "tablas": tablas,
        "medidas": medidas(),
        "control": {"descripcion": "Cifras de docs/cifras_control.csv, calculadas en SQL y contrastadas con Python.",
                    "tolerancia": 0.00001, "cifras": controles(id_mes(parametro["fecha_corte"]))},
    }


def medidas():
    pct, num = {"tipo": "porcentaje", "decimales": 1}, {"tipo": "numero", "decimales": 0}
    millones, dos = {"tipo": "moneda", "escala": "M", "decimales": 2}, {"tipo": "numero", "decimales": 2}

    def base(tipo, etiqueta, tabla, formato, columna=None, **extra):
        return {"etiqueta": etiqueta, "tipo": tipo, "tabla": tabla, **({"columna": columna} if columna else {}), **extra, "formato": formato}

    def suma(etiqueta, tabla, columna, formato=millones, **extra):
        return base("suma", etiqueta, tabla, formato, columna, **extra)

    def ventas(etiqueta, *estados):
        """Ventas distintas: sin filtro de etapa son todas, y con él, las que llegaron a esa etapa."""
        return base("conteo_distinto", etiqueta, "funnel", num, "venta", **({"filtro": {"estado": list(estados)}} if estados else {}))

    def cociente(etiqueta, a, b, formato=pct):
        return {"etiqueta": etiqueta, "tipo": "cociente", "numerador": a, "denominador": b, "formato": formato}

    def diferencia(etiqueta, a, b, formato=millones):
        return {"etiqueta": etiqueta, "tipo": "diferencia", "a": a, "b": b, "formato": formato}

    al_cierre = {"semiaditiva": "mes"}
    return {
        "declarado": suma("Forecast declarado", "forecast", "declarado"),
        "creible": suma("Forecast creíble", "forecast", "creible"),
        "faltante": diferencia("Faltante: declarado − creíble", "declarado", "creible"),
        "creible_sobre_declarado": cociente("Creíble sobre declarado", "creible", "declarado"),
        "paso_importe": suma("Efecto en el forecast", "pasos", "importe"),
        "estancado": suma("Estancado", "pasos", "importe", filtro={"paso": ["EST"]}),
        "ajuste": suma("Ajuste por conversión", "pasos", "importe", filtro={"paso": ["AJU"]}),
        "mayor_creible": base("maximo", "Aporte de la venta más grande", "forecast", millones, "creible"),
        "concentracion": cociente("Concentración en una sola venta", "mayor_creible", "creible"),
        "creible_sin_mayor": diferencia("Creíble sin la venta más grande", "creible", "mayor_creible"),
        "ventas_en_proceso": base("conteo", "Ventas En proceso", "forecast", num),
        "ventas_estancadas": base("conteo", "Ventas estancadas", "forecast", num, filtro={"situacion": ["EST"]}),
        "contraste_importe": suma("Valor anual", "contraste", "importe"),

        "ventas_etapa": base("conteo", "Ventas que llegaron", "funnel", num),
        "ventas": ventas("Ventas"),
        "aprobadas": ventas("Aprobadas", "APR"),
        "rechazadas": ventas("Rechazadas", "REC"),
        "pausadas": ventas("Ventas en pausa (Stand-by)", "STB"),
        "decididas": ventas("Aprobadas y rechazadas", "APR", "REC"),
        "decididas_pausadas": ventas("Aprobadas, rechazadas y pausadas", "APR", "REC", "STB"),
        "tasa_cierre": cociente("Tasa de cierre", "aprobadas", "decididas"),
        "tasa_cierre_pausadas": cociente("Tasa de cierre con pausadas", "aprobadas", "decididas_pausadas"),
        "pausadas_total": cociente("Pausadas sobre el total", "pausadas", "ventas"),
        "prob_declarada": base("promedio", "Probabilidad declarada", "etapas", pct, "declarada"),
        "conv_observada": base("promedio", "Conversión observada", "etapas", pct, "observada"),
        "dias_etapa": base("promedio", "Mediana de días", "etapas", {"tipo": "numero", "decimales": 1}, "dias"),

        "servicios_brindados": suma("Servicios contratados", "cartera", "brindado", num, **al_cierre),
        "servicios_aplicables": base("conteo", "Servicios aplicables", "cartera", num, **al_cierre),
        "cobertura": cociente("Cobertura", "servicios_brindados", "servicios_aplicables"),
        "clientes_cartera": base("conteo", "Clientes en cartera", "cliente_mes", num, **al_cierre),
        "clientes_activos": suma("Clientes activos", "cliente_mes", "activo", num, **al_cierre),
        "clientes_multiservicio": suma("Clientes con dos o más servicios", "cliente_mes", "multiservicio", num, **al_cierre),
        "servicios_de_clientes": suma("Servicios de los clientes", "cliente_mes", "servicios", num, **al_cierre),
        "servicios_por_cliente": cociente("Servicios por cliente activo", "servicios_de_clientes", "clientes_activos", dos),
        "multiservicio": cociente("Clientes con dos o más servicios", "clientes_multiservicio", "clientes_cartera"),
        "meta_servicios": suma("Meta de servicios por cliente", "metas", "meta", dos, filtro={"indicador": ["servicios_por_cliente"]}),
        "meta_cobertura": suma("Meta de cobertura", "metas", "meta", pct, filtro={"indicador": ["cobertura"]}),
        "meta_multiservicio": suma("Meta de clientes con dos o más", "metas", "meta", pct, filtro={"indicador": ["multiservicio"]}),
        "potencial": suma("Potencial de la cartera", "potencial", "importe"),
        "por_ofrecer": base("conteo", "Servicios por ofrecer", "potencial", num),
        "potencial_sobre_faltante": cociente("Potencial sobre faltante", "potencial", "faltante"),
    }


# ------------------------------------------------------------ cifras de control
# Etiquetas del CSV que fuera de su grupo no se entienden
ETIQUETAS = {"mayor_venta_creible": "Aporte de OP-305 al creíble", "estres_creible": "Creíble sin OP-305, la venta más grande",
             "ventas_en_proceso": "Ventas En proceso", "ventas_estancadas": "Ventas estancadas", "ventas_stand_by": "Ventas en pausa (Stand-by)"}


def controles(mes):
    """(código en cifras_control.csv, medida, filtros). El valor sale siempre del CSV."""
    en_mes = {"mes": [mes]}
    lista = [
        ("forecast_declarado", "declarado", {}), ("forecast_estancado", "estancado", {}), ("forecast_ajuste", "ajuste", {}),
        ("forecast_creible", "creible", {}), ("creible_sobre_declarado", "creible_sobre_declarado", {}), ("faltante", "faltante", {}),
        ("mayor_venta_creible", "creible", {"venta": ["OP-305"]}), ("concentracion_creible", "concentracion", {}), ("estres_creible", "creible_sin_mayor", {}),
        ("ventas_en_proceso", "ventas_en_proceso", {}), ("ventas_estancadas", "ventas_estancadas", {}),
        ("historico_declarado", "contraste_importe", {"contraste": ["DEC"]}), ("historico_creible", "contraste_importe", {"contraste": ["CRE"]}),
        ("historico_aprobado", "contraste_importe", {"contraste": ["APR"]}),
        *((f"llegaron_{e}", "ventas_etapa", {"etapa": [e]}) for e in CORTOS_ETAPA),
        ("tasa_cierre", "tasa_cierre", {}), ("tasa_cierre_con_pausadas", "tasa_cierre_pausadas", {}), ("ventas_stand_by", "pausadas", {}),
        ("clientes_activos", "clientes_activos", en_mes), ("servicios_brindados", "servicios_brindados", en_mes),
        ("servicios_por_cliente", "servicios_por_cliente", en_mes), ("cobertura", "cobertura", en_mes),
        ("cobertura_LAB", "cobertura", {**en_mes, "segmento": ["LAB"]}), ("cobertura_DIS", "cobertura", {**en_mes, "segmento": ["DIS"]}),
        ("multiservicio", "multiservicio", en_mes), ("potencial_combinaciones", "por_ofrecer", {}),
        ("potencial_cartera", "potencial", {}), ("potencial_sobre_faltante", "potencial_sobre_faltante", {}),
    ]
    with CIFRAS.open(encoding="utf-8-sig", newline="") as f:
        cifras = {c["codigo"]: c for c in csv.DictReader(f)}
    faltan = [codigo for codigo, _, _ in lista if codigo not in cifras]
    if faltan:
        sys.exit(f"{CIFRAS.name} no trae: {', '.join(faltan)}")
    if int(float(cifras["mayor_venta_numero"]["valor"])) != 305:
        sys.exit("La venta más grande ya no es OP-305: revisa controles() y los textos de la página.")
    return [{"id": codigo.lower().replace("_", "-"), "etiqueta": ETIQUETAS.get(codigo, cifras[codigo]["nombre"]), "medida": medida, "filtros": filtros,
             **({"formato": {"tipo": "moneda", "decimales": 0}} if cifras[codigo]["unidad"] == "S/" else {}),
             "esperado": float(cifras[codigo]["valor"]), "fuente": f"docs/cifras_control.csv: {codigo}"} for codigo, medida, filtros in lista]


# ------------------------------------------------------------ salida
def serializar(modelo):
    """JSON legible: estructura indentada y cada fila de datos en una sola línea."""
    filas = {n: t["filas"] for n, t in modelo["tablas"].items()}
    copia = {**modelo, "tablas": {n: {**t, "filas": f"@@{n}@@"} for n, t in modelo["tablas"].items()}}
    texto = json.dumps(copia, ensure_ascii=False, indent=1)
    for nombre, lista in filas.items():
        cuerpo = ",\n".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in lista)
        texto = texto.replace(f'"@@{nombre}@@"', "[\n" + cuerpo + "\n   ]")
    return texto + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    ap.add_argument("--meses", type=int, default=24, choices=range(12, 25), metavar="12-24", help="meses de cartera que se exportan")
    ap.add_argument("--fecha", default=date.today().isoformat(), help="fecha anotada en meta.origen.fecha")
    ap.add_argument("--comprobar", action="store_true", help="no escribe: sale con 1 si el archivo no coincide con la base")
    a = ap.parse_args()
    try:
        cn = conectar()
    except pyodbc.Error as e:
        sys.exit(f"No se pudo conectar a {SERVIDOR}/{BASE}: {e.args[-1]}\nCrea la base antes con scripts/ejecutar_todo.py.")
    try:
        modelo = construir(cn, a.fecha, a.meses)
    finally:
        cn.close()
    texto = serializar(modelo)
    if a.comprobar:
        if not a.salida.is_file():
            sys.exit(f"No existe {a.salida}")
        existente = json.loads(a.salida.read_text(encoding="utf-8"))
        existente["meta"]["origen"]["fecha"] = a.fecha
        if existente != json.loads(texto):
            sys.exit(f"✗ {a.salida} no coincide con la base")
        print(f"✓ {a.salida.name} coincide con la base ({len(modelo['control']['cifras'])} cifras de control)")
        return
    kb = len(texto.encode("utf-8")) / 1024
    if kb > LIMITE_KB:
        sys.exit(f"El modelo pesaría {kb:,.0f} KB y el límite es {LIMITE_KB}. Exporta menos meses con --meses.")
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(texto, encoding="utf-8", newline="\n")
    print(f"Escrito {a.salida}: {kb:,.0f} KB")
    for nombre, tabla in modelo["tablas"].items():
        print(f"  {nombre:<14} {len(tabla['filas']):>6} filas")
    for c in modelo["control"]["cifras"]:
        print(f"  {c['etiqueta']:<56} {c['esperado']:>16,.6f}")


if __name__ == "__main__":
    main()
