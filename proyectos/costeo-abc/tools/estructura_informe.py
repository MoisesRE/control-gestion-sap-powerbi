#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Estructura del informe (H02, H03, H05): cabecera única, 1280x720, páginas y tema. Idempotente.

Franjas: cabecera 2-54 · navegación 56-88 · KPI 92-156 · contenido 164-712.
La navegación, los títulos, las variaciones, Resumen, Metodología y tooltips están en ux_informe.py, que se llama desde aquí.
Orden: estructura_informe.py -> ux_informe.py
"""
import hashlib
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ux_informe as ux

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INF = os.path.join(RAIZ, "powerbi", "CostosABC.Report")
PAG = os.path.join(INF, "definition", "pages")
CANAL, KILO, TRANSP, AGEN, PROC = ("bff930010fe74841b8a8", "b0550f6fd63444fdbd11", "3d5a200b4b5f4ae8880e",
                                   "112da42dc2a44abfabb7", "69187b86e00444b793d9")
RUTAS, VACIA, PLANT = "3d5a200b4b5f4ae8880f", "68e96b07eb406deba011", "_Plantilla"
TOOLTIPS = ["000000000000000000e3", "000000000000000000e4", "000000000000000000e5"]
# Título de cabecera y visuales de contenido: id -> (x, y, ancho, alto)
DISENO = {
    CANAL: ("Rentabilidad por canal de venta", {
        "6a1808e2d88982008dcc": (16, 164, 500, 270), "e0f694d4bc92ab22410b": (524, 164, 740, 270),
        "7ea29208aea2237dc05a": (16, 442, 1248, 270)}),
    KILO: ("Costo por kg por actividad", {
        "12c69e86dac840a83770": (16, 164, 470, 548), "d3bb952296a5d83a130e": (494, 164, 770, 316),
        "044ecc209fa8b497a834": (494, 488, 770, 224)}),
    TRANSP: ("Transporte y Distribución", {
        "9c2bcc0635049e72da34": (16, 164, 632, 270), "e74712d72b50a82ad429": (656, 164, 608, 270),
        "1feb21206517492736ca": (16, 442, 860, 270), "4cc6171c91f8d9adc8fe": (884, 442, 380, 270)}),
    RUTAS: ("Transporte: detalle por ruta", {
        "000000000000000000b1": (16, 164, 680, 548), "000000000000000000b2": (704, 164, 560, 548)}),
    AGEN: ("Agencias", {
        "21eb034476dc004a05ea": (16, 164, 656, 270), "847552900ce43433ae37": (680, 164, 584, 270),
        "59a92ac801ddb6420ccb": (16, 442, 600, 270), "183ed43ee338d3925940": (624, 442, 316, 270),
        "000000000000000000c1": (948, 442, 316, 270)}),
    PROC: ("Procesos", {
        "000000000000000000d1": (16, 164, 350, 240), "000000000000000000d2": (374, 164, 330, 240),
        "000000000000000000d5": (712, 164, 552, 240), "000000000000000000d7": (16, 412, 620, 300),
        "000000000000000000d6": (644, 412, 620, 300)}),
    PLANT: ("Título de página", {}),
    **ux.DISENO,
}
TITULOS_ORIGINALES = {"7d8b63b668c200ac6310", "ad535265ea305e2c3109", "6680f42e414000848e06", "086f6140c0093e110a38"}
ORDEN_SLICER = ["Localidad Origen", "Localidad Destino", "Cliente", "Agencia", "Canal Venta", "Actividad", "Código",
                "Año", "Nombre Mes"]
ORDEN_KPI = ["Venta", "Costo Total", "Margen %", "Costo por kg", "% Costo Fijo", "Punto de Equilibrio (S/)"]
# Colores fijos heredados -> paleta del tema
COLORES = {"#4FA61C": "#1F3A5F", "#B51C42": "#F2A900", "#1989F0": "#5B7083", "#E12D20": "#C0392B",
           "#20A044": "#2E8B57", "#DD3442": "#C0392B", "#D43D4A": "#C0392B", "#1334AB": "#1F3A5F",
           "#34379D": "#1F3A5F", "#85E19D": "#2E8B57", "#E88C94": "#C0392B", "#82B8EA": "#1F3A5F",
           "#4472C4": "#1F3A5F", "#ED7D31": "#F2A900"}


def leer(p):
    return json.load(open(p, encoding="utf-8"))


def guardar(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def props(cont, grupo, **kw):
    """Fija propiedades en la entrada sin selector del grupo de formato."""
    lista = cont.setdefault(grupo, [])
    e = next((x for x in lista if "selector" not in x), None)
    if e is None:
        e = {"properties": {}}
        lista.insert(0, e)
    e["properties"].update({k: lit(v) for k, v in kw.items()})


def posicion(v, x, y, w, h, n):
    v["position"] = {"x": x, "y": y, "z": n * 1000, "height": h, "width": w, "tabOrder": n * 1000}


def campo(v):
    f = next(iter(v["visual"]["query"]["queryState"].values()))["projections"][0]["field"]
    return (f.get("Column") or f["Measure"])["Property"]


def disenar(pid):
    titulo, contenido = DISENO[pid]
    carpeta = os.path.join(PAG, pid, "visuals")
    visuales = {n: leer(os.path.join(carpeta, n, "visual.json")) for n in os.listdir(carpeta)}
    for n in [n for n, v in visuales.items() if n in TITULOS_ORIGINALES
              or (v["visual"]["visualType"] == "slicer" and campo(v) in ("Año", "Nombre Mes") and pid != PLANT
                  and not n.endswith("0" * 9 + n[-1]))]:
        shutil.rmtree(os.path.join(carpeta, n))
        del visuales[n]
    slicers = sorted((v for v in visuales.values() if v["visual"]["visualType"] == "slicer"),
                     key=lambda v: ORDEN_SLICER.index(campo(v)))
    tarjetas = sorted((v for v in visuales.values() if v["visual"]["visualType"] == "card" and v["name"] not in contenido),
                      key=lambda v: ORDEN_KPI.index(campo(v)))
    textos = [v for v in visuales.values() if v["visual"]["visualType"] == "textbox" and v["name"] not in contenido]
    assert len(textos) == 1 and set(contenido) | {v["name"] for v in slicers + tarjetas + textos} == set(visuales), pid
    x0 = 1264 - 132 * len(slicers) + 4
    posicion(textos[0], 16, 2, x0 - 24, 52, 1)
    estilo = {"fontWeight": "bold", "fontSize": "16pt"}
    textos[0]["visual"]["objects"]["general"][0]["properties"]["paragraphs"] = [
        {"textRuns": [{"value": f"Andes Cargo S.A.C. | {titulo}", "textStyle": estilo}], "horizontalTextAlignment": "left"}]
    for i, v in enumerate(slicers):
        posicion(v, x0 + 132 * i, 2, 128, 52, 2 + i)
        o = v["visual"].setdefault("objects", {})
        props(o, "items", textSize="8D", padding="1D")
        props(o, "header", textSize="9D")
        props(v["visual"].setdefault("visualContainerObjects", {}), "padding", top="0D", bottom="0D", left="4D", right="4D")
    ancho = (1248 - 8 * (len(tarjetas) - 1)) // max(len(tarjetas), 1)
    for i, v in enumerate(tarjetas):
        posicion(v, 16 + (ancho + 8) * i, 92, ancho, 64, 20 + i)
    for i, (n, c) in enumerate(contenido.items()):
        posicion(visuales[n], *c, i + 40)
    for n, v in visuales.items():
        guardar(os.path.join(carpeta, n, "visual.json"), v)


def pagina(pid, **kw):
    p = os.path.join(PAG, pid, "page.json")
    d = leer(p)
    d.update(kw)
    guardar(p, d)


def mover_rutas():
    """Matriz de ruta y mapa origen-destino pasan a una página de detalle con la misma cabecera."""
    if not os.path.isdir(os.path.join(PAG, RUTAS)):
        d = leer(os.path.join(PAG, TRANSP, "page.json"))
        d.pop("pageBinding", None)
        d.update(name=RUTAS, displayName="Rutas")
        guardar(os.path.join(PAG, RUTAS, "page.json"), d)
        for n in os.listdir(os.path.join(PAG, TRANSP, "visuals")):
            if n not in DISENO[TRANSP][1] and n not in DISENO[RUTAS][1]:
                shutil.copytree(os.path.join(PAG, TRANSP, "visuals", n), os.path.join(PAG, RUTAS, "visuals", n))
    for n in DISENO[RUTAS][1]:
        o = os.path.join(PAG, TRANSP, "visuals", n)
        if os.path.isdir(o):
            shutil.move(o, os.path.join(PAG, RUTAS, "visuals", n))


def corregir_procesos():
    base = os.path.join(PAG, PROC, "visuals")
    for n in ("000000000000000000d2", "000000000000000000d5", "000000000000000000d7"):
        p = os.path.join(base, n, "visual.json")
        v = leer(p)
        qs = v["visual"]["query"]["queryState"]
        if n.endswith("d7"):                      # el rol correcto del árbol es ExplainBy
            if "Explain" in qs:
                qs["ExplainBy"] = qs.pop("Explain")
        else:
            if n.endswith("d2"):                  # columnas apiladas = columnChart
                v["visual"]["visualType"] = "columnChart"
            med = {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": "Costo Total"}}
            if n.endswith("d5"):                  # el Pareto ya usa Costo Total en las columnas
                med = {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": "Costo Total"}}
                v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": med, "direction": "Descending"}],
                                                          "isDefaultSort": False}
                guardar(p, v)
                continue
            # Para ordenar por Costo Total la medida debe estar en la consulta
            qs["Tooltips"] = {"projections": [{"field": med, "queryRef": "_Medidas.Costo Total",
                                               "nativeQueryRef": "Costo Total"}]}
            v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": med, "direction": "Descending"}],
                                                      "isDefaultSort": False}
        guardar(p, v)


def legibilidad():
    """Ajustes que solo se ven al renderizar: tarjetas, anchos de columna, eje y color por serie."""
    solido = lambda c: {"solid": {"color": lit(f"'{c}'")}}
    por_canal = [{"properties": {"fill": solido(c)}, "selector": {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": {"Column": {"Expression": {"SourceRef": {"Entity": "Canal"}},
                                                 "Property": "Canal Agrupado"}},
        "Right": {"Literal": {"Value": f"'{n}'"}}}}}]}}
        for n, c in (("Agencias", "#5B7083"), ("Televentas", "#F2A900"), ("Transporte y Distribucion", "#1F3A5F"))]
    por_medida = lambda *m: [{"properties": {"fill": solido(c)}, "selector": {"metadata": f"_Medidas.{n}"}} for n, c in m]
    for raiz, _, archivos in os.walk(PAG):
        if "visual.json" not in archivos:
            continue
        p = os.path.join(raiz, "visual.json")
        v = leer(p)
        vis, n = v["visual"], v["name"]
        o = vis.setdefault("objects", {})
        if vis["visualType"] == "card":          # el nombre va como etiqueta bajo el valor
            c = vis.setdefault("visualContainerObjects", {})
            props(c, "title", show="false")
            props(c, "padding", top="4D", bottom="4D", left="4D", right="4D")
            props(o, "categoryLabels", show="true", fontSize="9D")
            props(o, "labels", fontSize="18D")
        if vis["visualType"] == "pivotTable" and n != "12c69e86dac840a83770":    # anchos previos al formato S/ partían las cifras
            o.pop("columnWidth", None)
        if n == "044ecc209fa8b497a834":          # el eje invertido compensaba el costo negativo original
            props(o, "valueAxis", invertAxis="false")
            o["dataPoint"] = por_canal
        elif n == "d3bb952296a5d83a130e":
            o["dataPoint"] = [{"properties": {"fillTransparency": lit("60D")}}] + por_medida(("Costo por kg", "#5B7083"), ("Venta por kg", "#1F3A5F"))
        elif n in ("e74712d72b50a82ad429", "847552900ce43433ae37"):
            o["dataPoint"] = por_medida(("Venta", "#1F3A5F"), ("Costo Total", "#5B7083"), ("Margen %", "#C0392B"))
        elif n == "000000000000000000d5":        # en miles, el % se leía «0.1 mil%»
            props(o, "labels", labelDisplayUnits="1D")
        guardar(p, v)


def colores():
    for raiz, _, archivos in os.walk(PAG):
        for a in archivos:
            p = os.path.join(raiz, a)
            s = open(p, encoding="utf-8").read()
            n = re.sub(r"'(#[0-9A-Fa-f]{6})'", lambda m: f"'{COLORES.get(m[1].upper(), m[1])}'", s)
            if n != s:
                open(p, "w", encoding="utf-8").write(n)


def tema():
    t = leer(os.path.join(RAIZ, "powerbi", "tema_corporativo.json"))
    nombre = "CorporativoAndesCargo-" + hashlib.md5(json.dumps(t, sort_keys=True).encode()).hexdigest()[:8] + ".json"
    carpeta = os.path.join(INF, "StaticResources", "RegisteredResources")
    if os.path.isdir(carpeta):
        for a in os.listdir(carpeta):
            if a.startswith("CorporativoAndesCargo-"):
                os.remove(os.path.join(carpeta, a))
    guardar(os.path.join(carpeta, nombre), {**t, "name": nombre})
    p = os.path.join(INF, "definition", "report.json")
    r = leer(p)
    r["themeCollection"]["customTheme"] = {
        "name": nombre, "reportVersionAtImport": r["themeCollection"]["baseTheme"]["reportVersionAtImport"],
        "type": "RegisteredResources"}
    r["resourcePackages"] = [x for x in r["resourcePackages"] if x["name"] != "RegisteredResources"] + [
        {"name": "RegisteredResources", "type": "RegisteredResources",
         "items": [{"name": nombre, "path": nombre, "type": "CustomTheme"}]}]
    guardar(p, r)


def main():
    vacia = os.path.join(PAG, VACIA)
    if os.path.isdir(vacia):
        if os.listdir(vacia) != ["page.json"]:
            raise SystemExit("«Página 1» no está vacía: no se borra")
        shutil.rmtree(vacia)
    mover_rutas()
    corregir_procesos()
    ux.preparar()
    for pid in DISENO:
        disenar(pid)
        pagina(pid, width=1280, height=720)
    pagina(PLANT, visibility="HiddenInViewMode")
    for pid in TOOLTIPS:
        pagina(pid, type="Tooltip", visibility="HiddenInViewMode", displayOption="ActualSize",
               pageBinding={"name": f"tooltip_{pid[-2:]}", "type": "Tooltip", "parameters": []})
    p = os.path.join(PAG, "pages.json")
    d = leer(p)
    orden = [x for x in d["pageOrder"] if x not in (VACIA, RUTAS)]
    orden.insert(orden.index(TRANSP) + 1, RUTAS)
    d.update(pageOrder=orden, activePageName=orden[0])
    guardar(p, d)
    legibilidad()
    ux.aplicar()
    colores()
    tema()
    print(f"Estructura aplicada: {len(orden)} páginas")


if __name__ == "__main__":
    main()
