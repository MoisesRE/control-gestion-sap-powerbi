"""Contrasta las medidas DAX con las cifras de control y con SQL, y escribe docs/validacion_dax.md.

  python scripts/validar_dax.py                                        modelo que lee SQL Server
  python scripts/validar_dax.py --modelos FunnelVentas FunnelVentas_CSV  también la variante que lee CSV
  python scripts/validar_dax.py --actualizar                           antes vuelve a cargar los datos del modelo

Requisitos: cada modelo abierto en Power BI Desktop, PowerShell 7, SQL Server y pyodbc.
El modelo no importa los importes ya calculados en SQL (declarado, creíble, conversión, puntaje o potencial):
los calcula en DAX. Por eso compararlos aquí es una prueba de las medidas.
"""
import argparse
import csv
import json
import re
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ejecutar_todo import conectar

RAIZ = Path(__file__).resolve().parent.parent
TOL = 1e-9      # relativa; en importes de millones equivale a menos de un céntimo
ETAPAS = "ABCDEFG"

# Cifra de control -> medida, sin filtros
SIMPLES = {
    "forecast_declarado": "Forecast declarado", "forecast_estancado": "Estancado", "forecast_ajuste": "Ajuste por conversión",
    "forecast_creible": "Forecast creíble", "faltante": "Faltante", "creible_sobre_declarado": "Creíble sobre declarado",
    "mayor_venta_valor_anual": "Valor de la venta más grande", "mayor_venta_declarado": "Aporte de la más grande al declarado",
    "mayor_venta_creible": "Aporte de la más grande al creíble", "concentracion_declarado": "Concentración en el declarado",
    "concentracion_creible": "Concentración en el creíble", "estres_declarado": "Declarado sin la más grande",
    "estres_creible": "Creíble sin la más grande", "estres_caida_declarado": "Concentración en el declarado",
    "estres_caida_creible": "Concentración en el creíble", "ventas_total": "Ventas", "ventas_en_proceso": "Ventas En proceso",
    "ventas_stand_by": "Ventas en Stand-by", "ventas_aprobadas": "Ventas aprobadas", "ventas_rechazadas": "Ventas rechazadas",
    "ventas_vigentes": "Ventas vigentes", "ventas_estancadas": "Ventas estancadas", "pct_estancadas": "Estancadas sobre En proceso",
    "ventas_sin_valor": "Ventas sin valor", "pct_sin_valor": "Sin valor sobre En proceso", "ventas_sin_responsable": "Ventas sin responsable",
    "pct_sin_responsable": "Sin responsable sobre En proceso", "sin_responsable_declarado": "Declarado sin responsable",
    "sin_responsable_creible": "Creíble sin responsable", "aprobado_valor_anual": "Ganado", "aprobado_valor_anual_12m": "Ganado en 12 meses",
    "tasa_cierre": "Tasa de cierre", "tasa_cierre_con_pausadas": "Tasa de cierre con pausadas", "pct_stand_by": "Stand-by sobre el total",
    "pares_fuera_de_orden": "Pares de etapas fuera de orden", "ventas_fuera_de_orden": "Ventas con fechas fuera de orden",
    "pct_fuera_de_orden": "Fuera de orden sobre el total", "fechas_despues_del_corte": "Ventas con fecha posterior al corte",
    "aprobadas_sin_avance": "Aprobadas sin avance", "pct_aprobadas_sin_avance": "Sin avance sobre aprobadas",
    "puntaje_total": "Puntaje", "clientes_oportunidad_alta": "Clientes con oportunidad alta", "clientes_oportunidad_media": "Clientes con oportunidad media",
    "clientes_oportunidad_baja": "Clientes con oportunidad baja", "potencial_combinaciones": "Servicios por ofrecer",
    "potencial_cartera": "Potencial de cartera", "potencial_sobre_faltante": "Potencial sobre faltante", "historico_ventas": "Ventas del contraste",
    "historico_declarado": "Declarado del contraste", "historico_creible": "Creíble del contraste", "historico_aprobado": "Aprobado del contraste",
}
POR_ETAPA = {"llegaron": "Llegaron a la etapa", "conversion_etapa": "Conversión a la etapa siguiente", "dias_mediana": "Mediana de días en la etapa",
             "observada_ventas": "Ventas medidas", "observada_casos": "Casos medidos", "observada_convertidos": "Casos convertidos", "observada_tasa": "Conversión observada"}
CARTERA = {"clientes_cartera": "Clientes en cartera", "clientes_activos": "Clientes activos", "servicios_brindados": "Servicios brindados",
           "servicios_aplicables": "Servicios aplicables", "brecha": "Brecha de servicios", "servicios_por_cliente": "Servicios por cliente",
           "cobertura": "Cobertura", "multiservicio": "Multiservicio", "tres_o_mas": "Tres o más servicios"}


# ------------------------------------------------------------------ consultas DAX
def lista(medidas):
    return ", ".join(f'"{m}", [{m}]' for m in dict.fromkeys(medidas))


def consultas():
    total = lambda c, n: f'ROLLUPADDISSUBTOTAL({c}, "{n}")'
    seg, ser, res = "Cliente[Segmento]", "Servicio[Código de servicio]", "Responsable[Código de responsable]"
    return {
        "simples": f'EVALUATE ROW({lista(SIMPLES.values())}, "Venta más grande", [Venta más grande])',
        "etapas": f"EVALUATE SUMMARIZECOLUMNS(Etapa[Código de etapa], {lista([*POR_ETAPA.values(), 'Probabilidad de la etapa'])})",
        "cartera": f"EVALUATE SUMMARIZECOLUMNS({total(seg, 't')}, {lista(CARTERA.values())})",
        "inicio": "EVALUATE ROW(\"n\", CALCULATE([Servicios brindados], FILTER(ALL('Servicio por mes'[Cierre de mes]), "
                  "'Servicio por mes'[Cierre de mes] = MINX(ALL('Servicio por mes'), 'Servicio por mes'[Cierre de mes]))))",
        "cruces": f"EVALUATE SUMMARIZECOLUMNS({total(seg, 'ts')}, {total(ser, 'tv')}, {total(res, 'tr')}, "
                  f"{lista(list(ADITIVAS) + list(RAZONES))}, \"Venta más grande\", [Venta más grande])",
        "funnel": f"EVALUATE SUMMARIZECOLUMNS({total(seg, 'ts')}, {total(ser, 'tv')}, Etapa[Código de etapa], "
                  f"{lista(['Llegaron a la etapa', 'Pasaron de la etapa', 'Mediana de días en la etapa'])})",
        "contraste": f"EVALUATE SUMMARIZECOLUMNS({total(seg, 'ts')}, {total(ser, 'tv')}, "
                     f"{lista(['Ventas del contraste', 'Declarado del contraste', 'Creíble del contraste', 'Aprobado del contraste'])})",
        "meses": f"EVALUATE SUMMARIZECOLUMNS('Servicio por mes'[Cierre de mes], {total(seg, 'ts')}, "
                 f"{lista(['Clientes activos', 'Servicios brindados', 'Servicios aplicables', 'Multiservicio', 'Tres o más servicios'])})",
        "clientes": f"EVALUATE SUMMARIZECOLUMNS(Cliente[Código de cliente], {lista(['Brecha de servicios', 'Cobertura', 'Puntaje', 'Nivel de oportunidad'])})",
        "potencial": f"EVALUATE SUMMARIZECOLUMNS(Cliente[Código de cliente], {ser}, {lista(['Potencial de cartera', 'Situación del servicio'])})",
        "ventas": "EVALUATE SUMMARIZECOLUMNS(Oportunidad[Venta], Oportunidad[Semáforo], " + lista(["Ventas", "Forecast declarado", "Estancado", "Ajuste por conversión", "Forecast creíble"]) + ")",
        "cascada": f"EVALUATE SUMMARIZECOLUMNS('Paso del forecast'[Orden de paso], {lista(['Cascada: base', 'Cascada: declarado', 'Cascada: baja', 'Cascada: alza', 'Cascada: creíble'])})",
        "ejes": "EVALUATE UNION(SELECTCOLUMNS(Escenario, \"k\", \"E\" & Escenario[Orden de escenario], \"a\", [Escenario: declarado], \"b\", [Escenario: creíble]), "
                "SELECTCOLUMNS(Contraste, \"k\", \"C\" & Contraste[Orden de contraste], \"a\", [Contraste: importe], \"b\", BLANK()))",
        "formato": 'EVALUATE UNION(' + ", ".join(f'ROW("t", {f})' for f, _ in FORMATOS) + ")",
        "errores": 'EVALUATE SELECTCOLUMNS(FILTER(INFO.MEASURES(), [State] <> 1), "m", [Name], "e", [ErrorMessage])',
        "textos": 'EVALUATE SELECTCOLUMNS(INFO.MEASURES(), "m", [Name], "x", [Expression])',
    }


ADITIVAS = {"Forecast declarado": "declarado", "Estancado": "estancado", "Ajuste por conversión": "ajuste", "Forecast creíble": "creible", "Ganado": "ganado",
            "Ventas": "n", "Ventas En proceso": "PRO", "Ventas en Stand-by": "STB", "Ventas aprobadas": "APR", "Ventas rechazadas": "REC",
            "Ventas vigentes": "Vigente", "Ventas estancadas": "Estancada", "Ventas sin valor": "sin_valor", "Ventas sin responsable": "sin_responsable"}
RAZONES = ["Creíble sobre declarado", "Concentración en el declarado", "Concentración en el creíble", "Tasa de cierre", "Tasa de cierre con pausadas"]
FORMATOS = [("TextoSoles(10448040)", "S/ 10,45 M"), ("TextoSoles(-1820951.4)", "−S/ 1,82 M"), ("TextoSoles(409600)", "S/ 410 mil"), ("TextoSoles(0)", "S/ 0"),
            ("TextoSoles(999600)", "S/ 1,00 M"), ("TextoSolesCompleto(2246511.63)", "S/ 2.246.512"), ("TextoPorcentaje(0.63306)", "63,3 %"),
            ("TextoPorcentaje(1.2527)", "125,3 %"), ("TextoNumero(1.6522, 2)", "1,65"), ("TextoNumero(5317, 0)", "5.317"), ('TextoCantidad(1, "venta", "ventas")', "1 venta"), ('TextoCantidad(5317, "venta", "ventas")', "5.317 ventas")]


def consultar(modelo, actualizar):
    """Reparte las consultas en tres procesos. Devuelve nombre -> lista de diccionarios."""
    guion = Path(__file__).with_name("consulta_dax.ps1")

    def correr(q, *extra):
        with tempfile.TemporaryDirectory() as t:
            ent, sal = Path(t) / "q.json", Path(t) / "r.json"
            ent.write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["pwsh", "-NoProfile", "-File", str(guion), "-Consultas", str(ent), "-Salida", str(sal), "-Modelo", modelo, *extra],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                sys.exit(f"Error al consultar {modelo}:\n{r.stdout}\n{r.stderr}")
            return json.loads(sal.read_text(encoding="utf-8-sig"))

    if actualizar:
        correr({}, "-Actualizar")
    todas, res = consultas(), {}
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(correr, [dict(list(todas.items())[i::3]) for i in range(3)]):
            res.update(r)
    limpio = lambda c: c.split("[")[-1].rstrip("]")
    return {n: [dict(zip(map(limpio, r["columnas"]), f)) for f in r["filas"]] for n, r in res.items()}, max(r["ms"] for r in res.values())


# ------------------------------------------------------------------ referencia
def leer_sql():
    with conectar() as cn:
        def q(sql):
            c = cn.cursor().execute(sql)
            cols = [d[0] for d in c.description]
            return [dict(zip(cols, f)) for f in c.fetchall()]
        return {
            "ventas": q("SELECT o.*, c.segmento_nombre AS segmento FROM rpt.Oportunidad AS o JOIN rpt.Cliente AS c ON c.cliente = o.cliente"),
            "movimientos": q("SELECT m.*, o.servicio, c.segmento_nombre AS segmento FROM rpt.MovimientoEtapa AS m JOIN rpt.Oportunidad AS o ON o.oportunidad = m.oportunidad "
                             "JOIN rpt.Cliente AS c ON c.cliente = o.cliente"),
            "foto": q("SELECT f.*, o.servicio, c.segmento_nombre AS segmento FROM rpt.FotoMensual AS f JOIN rpt.Oportunidad AS o ON o.oportunidad = f.oportunidad "
                      "JOIN rpt.Cliente AS c ON c.cliente = o.cliente CROSS JOIN rpt.Parametro AS p WHERE f.foto = EOMONTH(p.fecha_corte, -p.plazo_meses) AND f.estado = 'PRO'"),
            "meses": q("SELECT s.*, c.segmento_nombre AS segmento FROM rpt.ServicioClienteMes AS s JOIN rpt.Cliente AS c ON c.cliente = s.cliente"),
            "clientes": q("SELECT * FROM rpt.CarteraCliente"), "potencial": q("SELECT * FROM rpt.PotencialCartera"),
            "cascada": q("SELECT * FROM rpt.ForecastCascada ORDER BY orden"), "etapas": q("SELECT etapa, probabilidad, observada_tasa FROM rpt.FunnelEtapa"),
            "segmentos": {f["segmento"]: f["segmento_nombre"] for f in q("SELECT DISTINCT segmento, segmento_nombre FROM rpt.Cliente")},
        }


def agrupar(filas, dims):
    """Suma cada fila en su grupo y en todos los subtotales. None = todos."""
    g = defaultdict(list)
    for f in filas:
        claves = [()]
        for d in dims:
            claves = [c + (x,) for c in claves for x in (f[d], None)]
        for c in claves:
            g[c].append(f)
    return g


def igual(a, b, nulo_es_cero=False):
    if nulo_es_cero:
        a, b = a or 0, b or 0
    if a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return a == b
    return abs(a - b) <= TOL * max(1, abs(b))


class Control:
    def __init__(self, codigo, que):
        self.codigo, self.que, self.n, self.malos, self.truncados = codigo, que, 0, [], []

    def ver(self, donde, dax, ref, cero=False):
        self.n += 1
        if not igual(dax, ref, cero):
            self.malos.append(f"{donde}: DAX {dax}; referencia {ref}")


# ------------------------------------------------------------------ comparación
def comparar(d, s, cifras, porcentajes):
    res = []

    def nuevo(codigo, que):
        res.append(Control(codigo, que))
        return res[-1]

    # D01: las 123 cifras
    c, obtenido = nuevo("D01", "Las cifras de `docs/cifras_control.csv`"), {}
    fila = d["simples"][0]
    for cod, medida in SIMPLES.items():
        obtenido[cod] = fila[medida]
    obtenido["mayor_venta_numero"] = float(fila["Venta más grande"].split("-")[1])
    obtenido["servicios_brindados_inicio"] = d["inicio"][0]["n"]
    for f in d["etapas"]:
        for pre, medida in POR_ETAPA.items():
            obtenido[f"{pre}_{f['Código de etapa']}"] = f[medida]
    nombre_seg = {v: k for k, v in s["segmentos"].items()}
    for f in d["cartera"]:
        for pre, medida in CARTERA.items():
            obtenido[pre if f["t"] else f"{pre}_{nombre_seg[f['Segmento']]}"] = f[medida]
    for cod, valor in cifras.items():
        x = obtenido.get(cod, "sin medida")
        if cod in porcentajes and not isinstance(x, str) and not igual(x, valor) and 0 <= x - valor < 1e-6:
            c.truncados.append(cod)     # SQL divide enteros con seis decimales y corta el resto
            x = valor
        c.ver(cod, x, valor)

    # D02: filtros de segmento, servicio y responsable, en todas sus combinaciones
    c = nuevo("D02", "Forecast, concentración, estados y tasa de cierre en cada combinación de segmento, servicio y responsable, con subtotales")
    ref = agrupar(s["ventas"], ["segmento", "servicio", "ejecutivo"])
    vistos = set()
    for f in d["cruces"]:
        k = tuple(None if f[t] else f[x] for t, x in (("ts", "Segmento"), ("tv", "Código de servicio"), ("tr", "Código de responsable")))
        vistos.add(k)
        g = ref.get(k, [])
        pro = [v for v in g if v["estado"] == "PRO"]
        r = {x: sum(v[x] or 0 for v in g) for x in ("declarado", "estancado", "ajuste", "creible", "ganado")}
        r |= {e: sum(v["estado"] == e for v in g) for e in ("PRO", "STB", "APR", "REC")} | {e: sum(v["situacion"] == e for v in g) for e in ("Vigente", "Estancada")}
        r |= {"n": len(g), "sin_valor": sum(v["sin_valor"] for v in pro), "sin_responsable": sum(v["sin_responsable"] for v in pro)}
        for medida, x in ADITIVAS.items():
            c.ver(f"{k} {medida}", f[medida], r[x], True)
        top = min((v for v in g if v["creible"] and v["creible"] > 0), key=lambda v: (-round(v["creible"], 6), v["oportunidad"]), default=None)
        div = lambda a, b: a / b if b else None
        razones = [div(r["creible"], r["declarado"]), div(top["declarado"] if top else 0, r["declarado"]), div(top["creible"], r["creible"]) if top else None,
                   div(r["APR"], r["APR"] + r["REC"]), div(r["APR"], r["APR"] + r["REC"] + r["STB"])]
        for medida, x in zip(RAZONES, razones):
            c.ver(f"{k} {medida}", f[medida], x, "declarado" in medida)
        c.ver(f"{k} venta más grande", f["Venta más grande"] or "", top["oportunidad"] if top else "")
    for k in set(ref) - vistos:
        c.ver(f"{k} no salió en DAX", None, "con ventas")

    # D03: funnel por etapa con filtros
    c = nuevo("D03", "Llegadas, pasos y mediana de días por etapa, en cada segmento y servicio")
    ref = agrupar(s["movimientos"], ["segmento", "servicio", "etapa"])
    dax = {(None if f["ts"] else f["Segmento"], None if f["tv"] else f["Código de servicio"], f["Código de etapa"]): f for f in d["funnel"]}
    for k, g in ref.items():
        if k[2] is None:
            continue
        f, dias = dax.get(k, defaultdict(lambda: None)), [v["dias_en_etapa"] for v in g if v["dias_en_etapa"] is not None]
        c.ver(f"{k} llegaron", f["Llegaron a la etapa"], len(g))
        c.ver(f"{k} pasaron", f["Pasaron de la etapa"], sum(v["etapa_siguiente"] is not None for v in g), True)
        c.ver(f"{k} mediana", f["Mediana de días en la etapa"], statistics.median(dias) if dias else None)

    # D04: contraste histórico con filtros
    c = nuevo("D04", "Contraste de hace un año, en cada segmento y servicio")
    ref = agrupar(s["foto"], ["segmento", "servicio"])
    for f in d["contraste"]:
        k = (None if f["ts"] else f["Segmento"], None if f["tv"] else f["Código de servicio"])
        g = ref.get(k, [])
        for medida, x in (("Ventas del contraste", len(g)), ("Declarado del contraste", sum(v["declarado"] or 0 for v in g)), ("Creíble del contraste", sum(v["creible"] or 0 for v in g)),
                          ("Aprobado del contraste", sum(v["valor_anual"] or 0 for v in g if v["aprobada_en_plazo"]))):
            c.ver(f"{k} {medida}", f[medida], x, True)

    # D05: cartera por mes y segmento
    c = nuevo("D05", "Cartera en cada uno de los 24 meses, por segmento")
    ref = agrupar([{**f, "fin_mes": str(f["fin_mes"])[:10]} for f in s["meses"]], ["fin_mes", "segmento"])
    for f in d["meses"]:
        g, por = ref[(f["Cierre de mes"], None if f["ts"] else f["Segmento"])], defaultdict(int)
        for v in g:
            por[v["cliente"]] += v["brindado"]
        for medida, x in (("Clientes activos", sum(n > 0 for n in por.values())), ("Servicios brindados", sum(por.values())), ("Servicios aplicables", len(g)),
                          ("Multiservicio", sum(n > 1 for n in por.values()) / len(por)), ("Tres o más servicios", sum(n > 2 for n in por.values()) / len(por))):
            c.ver(f"{f['Cierre de mes']} {f['Segmento']} {medida}", f[medida], x, True)

    # D06: cada cliente
    c = nuevo("D06", "Brecha, cobertura, puntaje y nivel de oportunidad de cada cliente")
    dax = {f["Código de cliente"]: f for f in d["clientes"]}
    for r in s["clientes"]:
        for medida, x in (("Brecha de servicios", "brecha"), ("Cobertura", "cobertura"), ("Puntaje", "puntaje"), ("Nivel de oportunidad", "oportunidad_nivel")):
            c.ver(f"{r['cliente']} {medida}", dax[r["cliente"]][medida], r[x] if isinstance(r[x], str) else float(r[x]))

    # D07: matriz de cliente por servicio
    c = nuevo("D07", "Matriz de cliente por servicio: potencial y situación de cada celda")
    corte = max(f["fin_mes"] for f in s["meses"])
    aplica = {(f["cliente"], f["servicio"]): f["brindado"] for f in s["meses"] if f["fin_mes"] == corte}
    activos = {k[0] for k, v in aplica.items() if v}
    pot = {(f["cliente"], f["servicio"]): f["potencial"] for f in s["potencial"]}
    dax = {(f["Código de cliente"], f["Código de servicio"]): f for f in d["potencial"]}
    for cl in {k[0] for k in aplica}:
        for sv in {k[1] for k in aplica}:
            k, f = (cl, sv), dax.get((cl, sv), defaultdict(lambda: None))
            c.ver(f"{k} potencial", f["Potencial de cartera"], pot.get(k), True)
            sit = "No aplica" if k not in aplica else "Brindado" if aplica[k] else "Por ofrecer" if k in pot else None
            if sit:
                c.ver(f"{k} situación", f["Situación del servicio"], sit)
            else:   # sin potencial: el cliente no está activo o ya tiene una venta en curso
                c.ver(f"{k} situación", f["Situación del servicio"] in (("En curso",) if cl in activos else ("En curso", "Cliente inactivo")), True)

    # D08: cada venta, como en la tabla de la página Riesgo
    c = nuevo("D08", "Cada una de las ventas: los cuatro pasos del forecast y su semáforo")
    dax = {f["Venta"]: f for f in d["ventas"]}
    for r in s["ventas"]:
        f = dax[r["oportunidad"]]
        for medida, x in (("Forecast declarado", "declarado"), ("Estancado", "estancado"), ("Ajuste por conversión", "ajuste"), ("Forecast creíble", "creible")):
            c.ver(f"{r['oportunidad']} {medida}", f[medida], r[x], True)
        sem = None if r["estado"] != "PRO" else "✕ Estancada" if r["situacion"] == "Estancada" else "◆ Incompleta" if r["sin_valor"] or r["sin_responsable"] else "✓ Al día"
        c.ver(f"{r['oportunidad']} semáforo", f["Semáforo"] or None, sem)

    # D09: medidas de los gráficos
    c = nuevo("D09", "Barras de la cascada, de la prueba sin la venta más grande y del contraste")
    paso = {f["Orden de paso"]: f for f in d["cascada"]}
    dec, est, aju, cre = (float(f["importe"]) for f in s["cascada"])
    for n, m, x in ((1, "Cascada: declarado", dec), (2, "Cascada: base", dec + est), (2, "Cascada: baja", -est), (3, "Cascada: base", dec + est + min(0, aju)),
                    (3, "Cascada: baja", -aju if aju < 0 else None), (3, "Cascada: alza", aju if aju > 0 else None), (4, "Cascada: creíble", cre)):
        c.ver(f"paso {n} {m}", paso[n][m], x)
    eje = {f["k"]: f for f in d["ejes"]}
    for k, a, b in (("E1", "forecast_declarado", "forecast_creible"), ("E2", "estres_declarado", "estres_creible"), ("C1", "historico_declarado", None),
                    ("C2", "historico_creible", None), ("C3", "historico_aprobado", None)):
        c.ver(f"{k} a", eje[k]["a"], cifras[a])
        c.ver(f"{k} b", eje[k]["b"], cifras[b] if b else None)

    # D10 a D12: formato, tasas escritas a mano y errores
    c = nuevo("D10", "Formato español de los importes, porcentajes y decimales")
    for f, (exp, texto) in zip(d["formato"], FORMATOS):
        c.ver(exp, f["t"], texto)
    c = nuevo("D11", "Ninguna medida escribe una probabilidad o una tasa de etapa: se leen de la tabla Etapa")
    tasas = {round(float(x), 4) for r in s["etapas"] for x in (r["probabilidad"], r["observada_tasa"]) if x is not None and 0 < x < 1}
    for f in d["textos"]:
        sin_textos = re.sub(r'"[^"]*"|\[[^\]]*\]|//.*', "", f["x"] or "")
        escritas = [n for n in re.findall(r"(?<![\w.])\d*\.\d+", sin_textos) if round(float(n), 4) in tasas or round(float(n), 3) in {round(t, 3) for t in tasas}]
        c.ver(f["m"], ", ".join(escritas), "")
    c = nuevo("D12", "Medidas con error")
    c.n = len(d["textos"])
    c.malos = [f"{f['m']}: {f['e']}" for f in d["errores"]]
    return res


# ------------------------------------------------------------------ documento
def numero(v, unidad):
    es = lambda t: t.replace(",", "·").replace(".", ",").replace("·", ".")
    if unidad == "S/":
        return ("−" if v < 0 else "") + "S/ " + es(f"{abs(v):,.2f}")
    if unidad == "%":
        return es(f"{v * 100:.1f}") + " %"
    return es(f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}")


def documentar(modelos, resultados, filas):
    bien = all(not c.malos for r in resultados for c in r)
    total = sum(c.n for c in resultados[0])
    miles = lambda n: f"{n:,}".replace(",", ".")
    t = ["# Validación de las medidas DAX", "",
         f"La escribe `scripts/validar_dax.py`. **Resultado: {'sin diferencias' if bien else 'HAY DIFERENCIAS'} en {miles(total)} valores comparados por modelo.**", "",
         "El modelo lee los datos y las tasas de etapa de las vistas `rpt`, pero calcula en DAX el forecast, la concentración, la conversión por etapa, la cobertura y la brecha. "
         "La referencia es SQL: las cifras de control y las vistas con esos mismos cálculos, que el modelo no importa.", "",
         "Modelos comparados: " + " y ".join(f"`{m}`" for m in modelos) + ". Tolerancia relativa: 0,000000001, menos de un céntimo en el importe mayor.", "",
         "| Código | Qué compara | Valores | " + " | ".join(f"Diferencias en `{m}`" for m in modelos) + " |", "| --- | --- | ---: |" + " ---: |" * len(modelos)]
    for i, c in enumerate(resultados[0]):
        t.append(f"| {c.codigo} | {c.que} | {miles(c.n)} | " + " | ".join(str(len(r[i].malos)) for r in resultados) + " |")
    malos = [f"- `{m}` · {c.codigo} · {x}" for m, r in zip(modelos, resultados) for c in r for x in c.malos[:10]]
    if malos:
        t += ["", "## Diferencias (hasta 10 por control)", "", *malos]
    clave = ["forecast_declarado", "forecast_estancado", "forecast_ajuste", "forecast_creible", "faltante", "concentracion_creible", "estres_creible", "pct_estancadas",
             "tasa_cierre", "tasa_cierre_con_pausadas", "servicios_por_cliente", "cobertura", "potencial_cartera", "potencial_sobre_faltante"]
    por = {f["codigo"]: f for f in filas}
    t += ["", "## Cifras principales", "", "| Cifra | Valor en SQL y en DAX |", "| --- | ---: |"] + [f"| {por[k]['nombre']} | {numero(float(por[k]['valor']), por[k]['unidad'])} |" for k in clave]
    trunc = resultados[0][0].truncados
    t += ["", "## Alcance", "",
          *([f"- SQL guarda {len(trunc)} porcentajes cortados en el sexto decimal (" + ", ".join(f"`{x}`" for x in trunc) + "). DAX conserva el resto: la diferencia es menor de una millonésima y no se ve en el informe."] if trunc else []),
          "- La conversión observada es una sola por etapa: no cambia al filtrar por segmento, servicio o responsable, porque es la tasa que usa el forecast.",
          "- `fechas_despues_del_corte` cuenta fechas y la medida cuenta ventas. Coinciden porque cada venta afectada tiene una sola fecha posterior al corte.",
          "- La validación revisa cifras, no el aspecto del informe. Las cuatro páginas se revisaron aparte, abiertas en Power BI Desktop.", ""]
    (RAIZ / "docs" / "validacion_dax.md").write_text("\n".join(t), encoding="utf-8", newline="\n")
    return bien


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelos", nargs="+", default=["FunnelVentas"])
    ap.add_argument("--actualizar", action="store_true")
    a = ap.parse_args()
    with open(RAIZ / "docs" / "cifras_control.csv", encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    cifras, s = {f["codigo"]: float(f["valor"]) for f in filas}, leer_sql()
    resultados = []
    for m in a.modelos:
        d, ms = consultar(m, a.actualizar)
        resultados.append(comparar(d, s, cifras, {f["codigo"] for f in filas if f["unidad"] == "%"}))
        print(f"{m}: consulta más lenta, {ms} ms")
        for c in resultados[-1]:
            print(f"  {'✓' if not c.malos else '✕'} {c.codigo} {c.que}: {c.n} valores, {len(c.malos)} diferencias")
            for x in c.malos[:5]:
                print("      ", x)
    sys.exit(0 if documentar(a.modelos, resultados, filas) else 1)
