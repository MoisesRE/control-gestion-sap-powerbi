# -*- coding: utf-8 -*-
"""Experiencia del informe (S9.5 y S9.6): navegación, títulos, tarjetas con variación, formatos, Resumen,
Metodología ABC y tooltips. Lo llama estructura_informe.py; no se ejecuta solo. Idempotente."""
import json
import os
import shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAG = os.path.join(RAIZ, "powerbi", "CostosABC.Report", "definition", "pages")
ESQUEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"
RESUMEN, METO, PLANT = "000000000000000000e1", "000000000000000000e2", "_Plantilla"
CANAL, KILO, TRANSP, RUTAS, AGEN, PROC = ("bff930010fe74841b8a8", "b0550f6fd63444fdbd11", "3d5a200b4b5f4ae8880e",
                                          "3d5a200b4b5f4ae8880f", "112da42dc2a44abfabb7", "69187b86e00444b793d9")
T_CANAL, T_ACT, T_RUTA = "000000000000000000e3", "000000000000000000e4", "000000000000000000e5"
AZUL, GRIS, AMBAR, VERDE, ROJO, CLARO = "#1F3A5F", "#5B7083", "#F2A900", "#2E8B57", "#C0392B", "#E8EDF3"

# Páginas visibles, en orden: id -> (nombre, ancho relativo del botón)
NAV = {RESUMEN: ("Resumen", 122), CANAL: ("Canal Venta", 136), KILO: ("Costo por Kilo", 144),
       TRANSP: ("Transporte y Distribución", 206), RUTAS: ("Rutas", 108), AGEN: ("Agencias", 126),
       PROC: ("Procesos", 126), METO: ("Metodología ABC", 160)}

# Visual -> (título, medida del subtítulo, página de tooltip)
PER, MIXTO, REPARTIDO = "Texto Periodo", "Texto Periodo y Mixto Aparte", "Texto Periodo y Mixto Repartido"
VISUALES = {
    RESUMEN: {"e1a00000000000000006": ("Venta y costo total por mes", PER, None),
              "e1a00000000000000007": ("Top 5 canales por utilidad", PER, T_CANAL),
              "e1a00000000000000009": ("Costo total por etapa", PER, T_ACT)},
    CANAL: {"6a1808e2d88982008dcc": ("Resultado por canal y mes, sin costo hundido", PER, T_CANAL),
            "e0f694d4bc92ab22410b": ("Utilidad por canal y mes", PER, T_CANAL),
            "7ea29208aea2237dc05a": ("Venta y margen por canal y mes", PER, T_CANAL)},
    KILO: {"12c69e86dac840a83770": ("Costo por kg por etapa y proceso", PER, T_ACT),
           "d3bb952296a5d83a130e": ("Tarifa cobrada frente a la de equilibrio y la de margen 20 %", PER, None),
           "044ecc209fa8b497a834": ("Costo por kg por etapa y canal", PER, T_ACT)},
    TRANSP: {"9c2bcc0635049e72da34": ("Rentabilidad por cliente", PER, T_RUTA),
             "e74712d72b50a82ad429": ("Venta, costo y margen por mes", PER, None),
             "1feb21206517492736ca": ("Costo por canal, comportamiento y etapa", MIXTO, None),
             "4cc6171c91f8d9adc8fe": ("Distribución del costo por etapa", PER, T_ACT)},
    RUTAS: {"000000000000000000b1": ("Rentabilidad por cliente y ruta", PER, T_RUTA),
            "000000000000000000b2": ("Costo por kg por ruta: origen en filas, destino en columnas", PER, T_RUTA)},
    AGEN: {"21eb034476dc004a05ea": ("Rentabilidad por agencia", PER, None),
           "847552900ce43433ae37": ("Venta, costo y margen por mes", PER, None),
           "59a92ac801ddb6420ccb": ("Costo por canal, comportamiento y etapa", MIXTO, None),
           "183ed43ee338d3925940": ("Distribución del costo por etapa", PER, T_ACT),
           "000000000000000000c1": ("Margen % por agencia (desde −100 %)", PER, None)},
    PROC: {"000000000000000000d1": ("Costo total por etapa", PER, T_ACT),
           "000000000000000000d2": ("Costo fijo y variable por etapa", REPARTIDO, T_ACT),
           "000000000000000000d5": ("Pareto del costo por proceso", PER, T_ACT),
           "000000000000000000d6": ("Costo por etapa, proceso y comportamiento", MIXTO, T_ACT),
           "000000000000000000d7": ("Árbol de descomposición del costo total", PER, None)},
    METO: {"e2b00000000000000021": ("Reglas de reparto por etapa", PER, None)},
}
# Tarjeta -> (subtítulo, color del subtítulo)
KPI = {"Venta": ("Texto Var Venta AA", "Color Var Venta AA"), "Costo Total": ("Texto Var Costo AA", "Color Var Costo AA"),
       "Margen %": ("Texto Var Margen AA", "Color Var Margen AA"),
       "Costo por kg": ("Texto Var Costo por kg AA", "Color Var Costo por kg AA"),
       "% Costo Fijo": ("Texto Supuesto Mixto", None), "Punto de Equilibrio (S/)": ("'Venta que cubre el costo fijo'", None)}
LECTURAS = {"e1a0000000000000000a": ("Resultado", "Lectura Resultado"), "e1a0000000000000000b": ("Canales", "Lectura Canales"),
            "e1a0000000000000000c": ("Costos", "Lectura Costos")}

# Diseño que añade estructura_informe.DISENO
DISENO = {
    RESUMEN: ("Resumen ejecutivo", {
        "e1a00000000000000006": (16, 164, 632, 284), "e1a00000000000000007": (656, 164, 608, 284),
        "e1a00000000000000009": (16, 456, 632, 256), "e1a0000000000000000a": (656, 456, 608, 80),
        "e1a0000000000000000b": (656, 544, 608, 80), "e1a0000000000000000c": (656, 632, 608, 80)}),
    METO: ("Metodología de costeo ABC", {}),      # posiciones en metodologia()
}


def leer(p):
    return json.load(open(p, encoding="utf-8"))


def guardar(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def ruta(pid, n):
    return os.path.join(PAG, pid, "visuals", n, "visual.json")


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def medida(n):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": n}}


def columna(t, c):
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def color(c):
    """Color fijo (#hex) o medida que devuelve el color."""
    return {"solid": {"color": lit(f"'{c}'") if c.startswith("#") else {"expr": medida(c)}}}


def pm(n):
    return {"field": medida(n), "queryRef": f"_Medidas.{n}", "nativeQueryRef": n}


def pc(t, c):
    return {"field": columna(t, c), "queryRef": f"{t}.{c}", "nativeQueryRef": c, "active": True}


def fijar(cont, grupo, sel=None, **kw):
    """Fija propiedades en la entrada del grupo con ese selector (o sin selector)."""
    lista = cont.setdefault(grupo, [])
    e = next((x for x in lista if x.get("selector") == sel), None)
    if e is None:
        e = {"properties": {}, **({"selector": sel} if sel else {})}
        lista.insert(0, e) if sel is None else lista.append(e)
    e["properties"].update({k: lit(v) if isinstance(v, str) else v for k, v in kw.items()})


def contenedor(nombre, tipo, pos, n, objetos=None, vco=None, consulta=None):
    x, y, w, h = pos
    v = {"visualType": tipo}
    if consulta:
        v["query"] = {"queryState": {r: {"projections": p} for r, p in consulta.items()}}
    v.update(objects=objetos or {}, visualContainerObjects=vco or {}, drillFilterOtherVisuals=True)
    return {"$schema": ESQUEMA, "name": nombre, "visual": v,
            "position": {"x": x, "y": y, "z": n * 1000, "height": h, "width": w, "tabOrder": n * 1000}}


def titulos(v, titulo, sub=None, color_sub=GRIS, tam="11D", tam_sub="8D", alin="'left'"):
    """Título literal o medida; subtítulo por medida o, si empieza por comilla, literal."""
    c = v["visual"].setdefault("visualContainerObjects", {})
    texto = {"expr": medida(titulo)} if titulo.startswith("Título ") else lit(f"'{titulo}'")
    fijar(c, "title", show="true", text=texto, fontSize=tam, bold="true", alignment=alin, fontColor=color(AZUL))
    if sub:
        fijar(c, "subTitle", show="true", text=lit(sub) if sub.startswith("'") else {"expr": medida(sub)},
              fontSize=tam_sub, alignment=alin, fontColor=color(color_sub))
    fijar(c, "spacing", customizeSpacing="true", spaceBelowTitle="0D", spaceBelowSubTitle="0D", spaceBelowTitleArea="0D",
          spaceAbovePlotArea="0D")


def tarjeta(v, titulo, sub, color_sub=GRIS, valor="16D"):
    """Tarjeta compacta: nombre, línea de apoyo y valor."""
    titulos(v, titulo, sub, color_sub, "9D", "8D", "'center'")
    o = v["visual"].setdefault("objects", {})
    fijar(o, "categoryLabels", show="false")
    fijar(o, "labels", fontSize=valor)
    if titulo in ("Venta", "Costo Total", "Punto de Equilibrio (S/)"):
        fijar(o, "labels", labelPrecision="1L")
    fijar(v["visual"]["visualContainerObjects"], "padding", top="2D", bottom="2D", left="4D", right="4D")


def parrafos(*lineas):
    """Línea = (texto, tamaño pt, negrita, color[, alineación])."""
    return {"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": t, "textStyle": {"fontSize": f"{s}pt", "color": c, **({"fontWeight": "bold"} if b else {})}}],
         "horizontalTextAlignment": (r or ["left"])[0]} for t, s, b, c, *r in lineas]}}]}


def caja(fondo, relleno="8D", borde=None):
    return {"background": [{"properties": {"show": lit("true" if fondo else "false"),
                                           **({"color": color(fondo), "transparency": lit("0D")} if fondo else {})}}],
            "border": [{"properties": {"show": lit("true" if borde else "false"),
                                       **({"color": color(borde), "radius": lit("4D")} if borde else {})}}],
            "padding": [{"properties": {k: lit(relleno) for k in ("top", "bottom", "left", "right")}}]}


# --- Antes de colocar -------------------------------------------------------------------------------------------
def preparar():
    """Quita los botones (se regeneran) y da a Resumen y Metodología la cabecera común de Canal Venta."""
    for pid in list(NAV) + [PLANT]:
        carpeta = os.path.join(PAG, pid, "visuals")
        for n in os.listdir(carpeta):
            if leer(ruta(pid, n))["visual"]["visualType"] == "actionButton":
                shutil.rmtree(os.path.join(carpeta, n))
    conservar = {RESUMEN: {"e1a00000000000000006", "e1a00000000000000007"}, METO: set()}
    for pid, ids in ((RESUMEN, range(1, 8)), (METO, range(1, 4))):
        carpeta = os.path.join(PAG, pid, "visuals")
        for n in os.listdir(carpeta):
            if n not in conservar[pid]:
                shutil.rmtree(os.path.join(carpeta, n))
        for i in ids:
            n = f"e1{i:018d}"
            shutil.copytree(os.path.join(PAG, CANAL, "visuals", n), os.path.join(carpeta, n))
    # Contenido nuevo del Resumen
    d = contenedor("e1a00000000000000009", "clusteredBarChart", (0, 0, 1, 1), 1, {
        "categoryAxis": [{"properties": {"showAxisTitle": lit("false"), "fontSize": lit("9D"),
                                         "preferredCategoryWidth": lit("20D")}}],
        "valueAxis": [{"properties": {"show": lit("false"), "showAxisTitle": lit("false")}}],
        "labels": [{"properties": {"show": lit("true"), "fontSize": lit("8D")}}]},
        consulta={"Category": [pc("Actividad", "Etapa Resumen")], "Y": [pm("Costo Total")]})
    d["visual"]["query"]["sortDefinition"] = {"sort": [{"field": medida("Costo Total"), "direction": "Descending"}]}
    guardar(ruta(RESUMEN, d["name"]), d)
    for n, (_, m) in LECTURAS.items():
        guardar(ruta(RESUMEN, n), contenedor(n, "card", (0, 0, 1, 1), 1, consulta={"Values": [pm(m)]}))


# --- Después de colocar -----------------------------------------------------------------------------------------
def navegacion():
    total = sum(a for _, a in NAV.values())
    for actual in list(NAV) + [PLANT]:
        x = 16.0
        for i, (destino, (texto, a)) in enumerate(NAV.items()):
            ancho = (1248 - 4 * (len(NAV) - 1)) * a / total
            aqui = destino == actual
            sel = {"id": "default"}
            obj = {
                "text": [{"properties": {"show": lit("true")}},
                         {"properties": {"text": lit(f"'{texto}'"), "fontSize": lit("10D"), "bold": lit("true" if aqui else "false"),
                                         "fontColor": color("#FFFFFF" if aqui else AZUL), "horizontalAlignment": lit("'center'"),
                                         "leftMargin": lit("0L"), "rightMargin": lit("0L"), "topMargin": lit("0L"),
                                         "bottomMargin": lit("0L")}, "selector": sel}],
                "icon": [{"properties": {"show": lit("false")}}],
                "fill": [{"properties": {"show": lit("true")}},
                         {"properties": {"fillColor": color(AZUL if aqui else CLARO), "transparency": lit("0D")}, "selector": sel}],
                "outline": [{"properties": {"show": lit("false")}}],
                "shape": [{"properties": {"tileShape": lit("'rectangleRounded'"), "roundEdge": lit("6L")}},
                          {"properties": {"tileShape": lit("'rectangleRounded'")}, "selector": sel}]}
            vco = caja(None, "0D")
            if not aqui:
                obj["fill"].append({"properties": {"fillColor": color("#C9D4E0")}, "selector": {"id": "hover"}})
                vco["visualLink"] = [{"properties": {"show": lit("true"), "type": lit("'PageNavigation'"),
                                                     "navigationSection": lit(f"'{destino}'"), "tooltip": lit(f"'Ir a {texto}'")}}]
            b = contenedor(f"ab{i + 1:018d}", "actionButton", (round(x, 1), 56, round(ancho, 1), 32), 70 + i, obj, vco)
            b["howCreated"] = "InsertVisualButton"
            guardar(ruta(actual, b["name"]), b)
            x += ancho + 4


def etiquetas():
    for pid in list(NAV) + [PLANT]:
        for n in os.listdir(os.path.join(PAG, pid, "visuals")):
            v = leer(ruta(pid, n))
            vis = v["visual"]
            if n in VISUALES.get(pid, {}):
                titulo, sub, tooltip = VISUALES[pid][n]
                titulos(v, titulo, sub)
                c = vis["visualContainerObjects"]
                if tooltip:
                    fijar(c, "visualTooltip", show="true", type="'Canvas'", section=f"'{tooltip}'")
                else:
                    c.pop("visualTooltip", None)
            elif n in LECTURAS and pid == RESUMEN:
                titulos(v, LECTURAS[n][0])
                fijar(vis["objects"], "categoryLabels", show="false")
                fijar(vis["objects"], "labels", fontSize="10D")
                fijar(vis["objects"], "wordWrap", show="true")
            elif vis["visualType"] == "card":
                campo = vis["query"]["queryState"]["Values"]["projections"][0]["nativeQueryRef"]
                sub, col = KPI[campo]
                tarjeta(v, campo, sub, col or GRIS)
            else:
                continue
            guardar(ruta(pid, n), v)


def filtro_propio(v, f):
    """Añade un filtro de este script (nombre f000…); restaurar_filtros.py los conserva."""
    fs = v.setdefault("filterConfig", {}).setdefault("filters", [])
    fs[:] = [x for x in fs if x["name"] != f["name"]] + [f]


def excluir(nombre, tabla, campo, *valores):
    ref = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": campo}}
    return {"name": nombre, "field": columna(tabla, campo), "type": "Categorical", "howCreated": "User",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": tabla, "Type": 0}], "Where": [{"Condition": {"Not": {
                "Expression": {"In": {"Expressions": [ref], "Values": [[{"Literal": {"Value": f"'{x}'"}}] for x in valores]}}}}}]},
            "objects": {"general": [{"properties": {"isInvertedSelectionMode": lit("true")}}]}}


def editar(pid, n, f):
    v = leer(ruta(pid, n))
    f(v, v["visual"], v["visual"].setdefault("objects", {}))
    guardar(ruta(pid, n), v)


def graficos():
    todo = {"data": [{"dataViewWildcard": {"matchingOption": 0}}]}
    solo_valores = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}

    def linea_resumen(v, vis, o):                # con los dos años, «Nombre Mes» sumaba 2025 y 2026
        vis["query"]["queryState"]["Category"]["projections"] = [pc("Fecha", "Año-Mes")]
        vis["query"]["sortDefinition"] = {"sort": [{"field": columna("Fecha", "Año-Mes"), "direction": "Ascending"}]}
        o["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": {"metadata": f"_Medidas.{m}"}}
                          for m, c in (("Venta", AZUL), ("Costo Total", AMBAR))]
    editar(RESUMEN, "e1a00000000000000006", linea_resumen)

    def top5(v, vis, o):                         # H09
        canal = {"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": "Canal Venta"}}
        util = {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "Utilidad"}}
        desde = {"Name": "c", "Entity": "Canal", "Type": 0}
        v["filterConfig"] = {"filters": [
            {"name": "f0000000000000000001", "field": columna("Canal", "Canal Venta"), "type": "TopN", "howCreated": "User",
             "filter": {"Version": 2, "From": [
                 {"Name": "subquery", "Type": 2, "Expression": {"Subquery": {"Query": {
                     "Version": 2, "From": [desde, {"Name": "m", "Entity": "_Medidas", "Type": 0}],
                     "Select": [{**canal, "Name": "field"}], "OrderBy": [{"Direction": 2, "Expression": util}], "Top": 5}}}},
                 desde], "Where": [{"Condition": {"In": {"Expressions": [canal],
                                                        "Table": {"SourceRef": {"Source": "subquery"}}}}}]}},
            excluir("f0000000000000000002", "Canal", "Canal Agrupado", "Costo Hundido", "No asignado")]}
        fijar(o, "labels", labelDisplayUnits="1000D")
        fijar(o, "valueAxis", labelDisplayUnits="1000D")
    editar(RESUMEN, "e1a00000000000000007", top5)

    def tarifas(v, vis, o):                      # H11: la tarifa de equilibrio es el costo por kg
        qs = vis["query"]["queryState"]
        qs["Y"]["projections"] = [pm("Venta por kg")]
        qs["Y2"]["projections"] = [pm("Tarifa Punto Equilibrio"), pm("Tarifa Margen 20 %")]
        fijar(o, "valueAxis", show="true", secShow="false")      # una sola escala: si no, no se pueden comparar
        o["labels"] = [{"properties": {"show": lit("false")}}]
        o["dataPoint"] = [{"properties": {"fill": color("#A9B8C8")}}] + [
            {"properties": {"fill": color(c)}, "selector": {"metadata": f"_Medidas.{m}"}} for m, c in (("Venta por kg", "#A9B8C8"), ("Tarifa Punto Equilibrio", ROJO), ("Tarifa Margen 20 %", VERDE))]
        o["lineStyles"] = [{"properties": {"strokeWidth": lit("2D")}},
                           {"properties": {"lineStyle": lit("'dashed'")}, "selector": {"metadata": "_Medidas.Tarifa Margen 20 %"}}]
        fijar(o, "legend", show="true", showTitle="false", position="'Top'", fontSize="8D")
    editar(KILO, "d3bb952296a5d83a130e", tarifas)

    def pareto(v, vis, o):                       # H12: las barras y el acumulado usan la misma medida
        qs = vis["query"]["queryState"]
        qs["Y"]["projections"] = [pm("Costo Total")]
        qs.pop("Tooltips", None)
        o["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": {"metadata": f"_Medidas.{m}"}}
                          for m, c in (("Costo Total", AZUL), ("% Acumulado Pareto", AMBAR))]
        o["labels"] = [{"properties": {"show": lit("false")}}]
        fijar(o, "valueAxis", show="true", secShow="true", secStart="0D", fontSize="8D")
    editar(PROC, "000000000000000000d5", pareto)

    def calor(v, vis, o):                        # H10: cortes en los percentiles 10, 50 y 90 de las rutas
        parada = lambda c, x: {"color": {"Literal": {"Value": f"'{c}'"}}, "value": {"Literal": {"Value": x}}}
        o["values"] = [e for e in o.get("values", []) if "selector" not in e] + [{
            "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": medida("Costo por kg"), "FillRule": {
                "linearGradient3": {"min": parada("#8CC7A5", "0.9D"), "mid": parada("#F5F7FA", "1.6D"),
                                    "max": parada("#E39A91", "3.5D"),
                                    "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}}}}}}}}}},
            "selector": {**solo_valores, "metadata": "_Medidas.Costo por kg"}}]
    editar(RUTAS, "000000000000000000b2", calor)

    def margen(v, vis, o):
        sel = {**todo, "metadata": "_Medidas.Margen %"}
        o["values"] = [e for e in o.get("values", []) if e.get("selector") != sel]
        fijar(o, "values", sel, fontColor=color("Color Margen"))
    editar(CANAL, "6a1808e2d88982008dcc", margen)
    editar(RUTAS, "000000000000000000b1", margen)

    def ranking(v, vis, o):
        o["dataPoint"] = [{"properties": {"fill": color("Color Margen")}, "selector": solo_valores}]
        fijar(o, "valueAxis", show="false", start="-1D", end="1.5D")   # agencias con venta mínima aplastaban la escala
    editar(AGEN, "000000000000000000c1", ranking)

    def barras(v, vis, o):
        o["columnFormatting"] = [{"properties": {"dataBars": {
            "positiveColor": color("#B9C7D6"), "negativeColor": color("#E39A91"), "axisColor": color(GRIS),
            "reverseDirection": lit("false"), "hideText": lit("false")}}, "selector": {"metadata": "_Medidas.Costo Total"}}]
    editar(PROC, "000000000000000000d6", barras)

    def cascada(v, vis, o):                      # en costos, un aumento no es «verde»
        o["sentimentColors"] = [{"properties": {"increaseFill": color(GRIS), "decreaseFill": color(VERDE), "totalFill": color(AZUL)}}]
    editar(PROC, "000000000000000000d1", cascada)

    def sin_ventas(v, vis, o):                   # la etapa Ventas no tiene costo
        filtro_propio(v, excluir("f0000000000000000004", "Actividad", "Etapa Resumen", "Ventas"))
    for pid, n in [(RESUMEN, "e1a00000000000000009")] + [(PROC, f"000000000000000000d{i}") for i in (1, 2, 5, 6, 7)]:
        editar(pid, n, sin_ventas)

    def clientes(v, vis, o):                     # Canal no filtra a Cliente en el modelo: solo una medida acorta la lista
        fuente = {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "Costo Total"}}
        filtro_propio(v, {"name": "f0000000000000000005", "field": medida("Costo Total"), "type": "Advanced", "howCreated": "User",
            "filter": {"Version": 2, "From": [{"Name": "m", "Entity": "_Medidas", "Type": 0}], "Where": [{"Condition": {"Not": {
                "Expression": {"Comparison": {"ComparisonKind": 0, "Left": fuente, "Right": {"Literal": {"Value": "null"}}}}}}}]}})
    editar(KILO, "474a2eafe1d0b6841701", clientes)


def metodologia():
    pasos = [("1. Centros de costo", "Costo contable del mes por centro de costo"),
             ("2. Pools de costo", "Costos que se reparten con una misma regla"),
             ("3. Drivers", "Peso, venta, % de personal, guía o agencia"),
             ("4. Actividades", "40 reglas: ingresos y 10 etapas de costo"),
             ("5. Documento y cliente", "Cada documento recibe su parte del costo"),
             ("6. Rentabilidad", "Por cliente, canal, ruta, agencia y proceso")]
    n = 40
    for i, (t, d) in enumerate(pasos):
        x = 16 + i * 212
        fin = i == len(pasos) - 1
        v = contenedor(f"e2b{i + 1:017d}", "textbox", (x, 92, 188, 92), n + i,
                       parrafos((t, 12, True, "#FFFFFF", "center"), (d, 10, False, "#FFFFFF", "center")),
                       caja(VERDE if fin else AZUL, "6D"))
        guardar(ruta(METO, v["name"]), v)
        if not fin:
            v = contenedor(f"e2b{i + 11:017d}", "textbox", (x + 188, 118, 24, 40), n + 10 + i,
                           parrafos(("►", 14, True, AMBAR, "center")), caja(None, "0D"))
            guardar(ruta(METO, v["name"]), v)
    t = contenedor("e2b00000000000000021", "tableEx", (16, 192, 800, 520), 60, {
        "grid": [{"properties": {"rowPadding": lit("7D"), "textSize": lit("10D")}}],
        "columnHeaders": [{"properties": {"fontSize": lit("10D"), "bold": lit("true")}}],
        "values": [{"properties": {"fontSize": lit("10D")}}], "total": [{"properties": {"totals": lit("true"), "fontSize": lit("10D")}}],
        "columnWidth": [{"properties": {"value": lit(f"{w}D")}, "selector": {"metadata": m}} for m, w in (
            ("Actividad.Etapa", 160), ("_Medidas.Reglas por Etapa", 70), ("_Medidas.Driver por Etapa", 400), ("_Medidas.Costo Total", 120))]},
        consulta={"Values": [{k: x for k, x in pc("Actividad", "Etapa").items() if k != "active"}, {**pm("Reglas por Etapa"), "displayName": "Reglas"},
                             {**pm("Driver por Etapa"), "displayName": "Driver (n.º de reglas)"}, pm("Costo Total")]})
    filtro_propio(t, excluir("f0000000000000000003", "Actividad", "Etapa", "No asignado"))
    guardar(ruta(METO, t["name"]), t)
    textos = [  # cifras de docs/conciliacion.md
        [("Conciliación del reparto", 12, True, AZUL), ("98.0 % OK", 26, True, VERDE),
         ("1 194 de 1 218 pares mes × código dentro de ±5 % de la referencia. Sin los casos conocidos: 99.7 %. Errores: 0.", 11, False, AZUL)],
        [("Supuesto del costo mixto: 40 % fijo / 60 % variable", 12, True, AZUL),
         ("Es un supuesto de gestión: el origen no separa ambas partes. Se usa en Costo Fijo, Costo Variable y Punto de Equilibrio.", 11, False, AZUL),
         ("Las matrices por comportamiento muestran el mixto aparte; por eso no suman igual que esas medidas.", 11, False, AZUL)],
        [("Cómo se reparte cada pool", 12, True, AZUL),
         ("Costo asignado = pool del mes × driver del documento ÷ driver total", 11, True, AZUL),
         ("Los costos por guía y de agencia se asignan directo. Venta y costo se unen por documento.", 11, False, AZUL)]]
    for i, p in enumerate(textos):
        v = contenedor(f"e2b{i + 31:017d}", "textbox", (824, 192 + 176 * i, 440, 168), 61 + i, parrafos(*p),
                       caja("#FFFFFF", "10D", "#C9D4E0"))
        guardar(ruta(METO, v["name"]), v)


def tooltips():
    def pagina(pid, tarjetas, titulo):
        pref = pid[-2:]
        for k, (m, pos) in enumerate(tarjetas):
            v = contenedor(f"{pref}a{k + 1:017d}", "card", pos, k + 1, consulta={"Values": [pm(m)]})
            o = v["visual"]["objects"]
            fijar(o, "categoryLabels", show="true", fontSize="9D")
            fijar(o, "labels", fontSize="16D")
            if m in ("Venta", "Costo Total"):
                fijar(o, "labels", labelPrecision="1L")
            if m == "Texto % Costo Fijo":
                v["visual"]["query"]["queryState"]["Values"]["projections"][0]["displayName"] = "% Costo Fijo"
            if k == 0 and titulo:
                titulos(v, titulo, alin="'center'")
            else:
                fijar(v["visual"]["visualContainerObjects"], "title", show="false")
            fijar(v["visual"]["visualContainerObjects"], "padding", top="2D", bottom="2D", left="4D", right="4D")
            guardar(ruta(pid, v["name"]), v)
    linea = leer(ruta(T_CANAL, "e3a00000000000000001"))
    for pid in (T_CANAL, T_ACT, T_RUTA):
        shutil.rmtree(os.path.join(PAG, pid, "visuals"))
    pagina(T_ACT, [("Costo Total", (8, 8, 304, 88)), ("Costo por kg Actividad", (8, 102, 304, 62)),
                   ("Texto % Costo Fijo", (8, 170, 304, 62))], "Título Tooltip Actividad")
    pagina(T_RUTA, [("Venta", (8, 8, 304, 88)), ("Costo Total", (8, 102, 148, 62)), ("Margen %", (164, 102, 148, 62)),
                    ("Peso Venta (kg)", (8, 170, 148, 62)), ("Costo por kg", (164, 170, 148, 62))], "Título Tooltip Ruta")
    linea["position"].update(x=8, y=8, width=304, height=156)
    titulos(linea, "Título Tooltip Canal", "'Venta por mes'", alin="'center'")
    guardar(ruta(T_CANAL, linea["name"]), linea)
    for k, (m, x) in enumerate((("Utilidad", 8), ("Margen %", 164))):
        v = contenedor(f"e3a{k + 2:017d}", "card", (x, 170, 148, 62), k + 2, consulta={"Values": [pm(m)]})
        fijar(v["visual"]["objects"], "categoryLabels", show="true", fontSize="9D")
        fijar(v["visual"]["objects"], "labels", fontSize="16D", labelPrecision="1L")
        fijar(v["visual"]["visualContainerObjects"], "title", show="false")
        fijar(v["visual"]["visualContainerObjects"], "padding", top="2D", bottom="2D", left="4D", right="4D")
        guardar(ruta(T_CANAL, v["name"]), v)


def nombres():
    for pid, (texto, _) in NAV.items():
        p = os.path.join(PAG, pid, "page.json")
        d = leer(p)
        d["displayName"] = texto
        guardar(p, d)


def aplicar():
    metodologia()
    graficos()
    etiquetas()
    tooltips()
    navegacion()
    nombres()
