"""Valida que el reporte PBIR sea coherente con el modelo TMDL.

Comprueba:
  1. Cada par Entity/Property usado en visual.json, page.json y report.json existe
     en el modelo (columna o medida de esa tabla).
  2. pages.json lista exactamente las carpetas de páginas y activePageName es válido.
  3. Cada visual.json tiene un nombre igual al de su carpeta y no hay nombres repetidos.
  4. Los botones/navegadores que apuntan a páginas usan páginas existentes.

Uso:  python scripts/validar_pbir.py
"""
import glob, json, os, re, sys

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "powerbi")
REP = os.path.join(BASE, "Reporte_Resultados_Comercial.Report", "definition")
MOD = os.path.join(BASE, "Reporte_Resultados_Comercial.SemanticModel", "definition", "tables")


def nombre(s):
    s = s.strip()
    return s[1:-1].replace("''", "'") if s.startswith("'") else s


def leer_modelo():
    campos = {}
    for f in glob.glob(os.path.join(MOD, "*.tmdl")):
        tabla, objs = None, set()
        for linea in open(f, encoding="utf-8"):
            m = re.match(r"^table\s+(.+?)\s*$", linea)
            if m:
                tabla = nombre(m.group(1))
            m = re.match(r"^\t(column|measure)\s+('(?:[^']|'')+'|[^\s=]+)", linea)
            if m:
                objs.add(nombre(m.group(2)))
        campos[tabla] = objs
    return campos


def recorrer(nodo, fuentes, encontrados, archivo):
    if isinstance(nodo, dict):
        if "From" in nodo and isinstance(nodo["From"], list):
            for f in nodo["From"]:
                if "Name" in f and "Entity" in f:
                    fuentes[f["Name"]] = f["Entity"]
        if "Property" in nodo and "Expression" in nodo:
            ref = nodo["Expression"].get("SourceRef", {})
            ent = ref.get("Entity") or fuentes.get(ref.get("Source"))
            if ent:
                encontrados.append((ent, nodo["Property"], archivo))
        for v in nodo.values():
            recorrer(v, fuentes, encontrados, archivo)
    elif isinstance(nodo, list):
        for v in nodo:
            recorrer(v, fuentes, encontrados, archivo)


def main():
    errores = []
    modelo = leer_modelo()
    usados = []
    archivos = glob.glob(os.path.join(REP, "**", "*.json"), recursive=True)
    for f in archivos:
        recorrer(json.load(open(f, encoding="utf-8")), {}, usados, f)
    for ent, prop, f in usados:
        if ent not in modelo:
            errores.append(f"Tabla inexistente '{ent}' en {os.path.relpath(f, REP)}")
        elif prop not in modelo[ent]:
            errores.append(f"Campo inexistente '{ent}'[{prop}] en {os.path.relpath(f, REP)}")

    pdir = os.path.join(REP, "pages")
    meta = json.load(open(os.path.join(pdir, "pages.json"), encoding="utf-8"))
    carpetas = {d for d in os.listdir(pdir) if os.path.isdir(os.path.join(pdir, d))}
    orden = meta.get("pageOrder", [])
    if set(orden) != carpetas or len(orden) != len(set(orden)):
        errores.append(f"pages.json no coincide con las carpetas: {sorted(orden)} vs {sorted(carpetas)}")
    if meta.get("activePageName") not in carpetas:
        errores.append("activePageName no es una página existente")
    for d in carpetas:
        pj = json.load(open(os.path.join(pdir, d, "page.json"), encoding="utf-8"))
        if pj.get("name") != d:
            errores.append(f"page.json de {d} tiene name={pj.get('name')}")
        vistos = set()
        for vf in glob.glob(os.path.join(pdir, d, "visuals", "*", "visual.json")):
            v = json.load(open(vf, encoding="utf-8"))
            carpeta = os.path.basename(os.path.dirname(vf))
            if v.get("name") != carpeta:
                errores.append(f"{d}/{carpeta}: name={v.get('name')}")
            if v.get("name") in vistos:
                errores.append(f"{d}: visual repetido {v.get('name')}")
            vistos.add(v.get("name"))
            for m in re.finditer(r'"navigationSection".*?"Value":\s*"\'([^\']+)', json.dumps(v)):
                if m.group(1) not in carpetas:
                    errores.append(f"{d}/{carpeta}: navega a página inexistente {m.group(1)}")

    print(f"Campos revisados: {len(usados)} | páginas: {len(carpetas)} | tablas del modelo: {len(modelo)}")
    if errores:
        print("ERRORES:")
        for e in sorted(set(errores)):
            print("  -", e)
        sys.exit(1)
    print("OK: el reporte es coherente con el modelo.")


if __name__ == "__main__":
    main()
