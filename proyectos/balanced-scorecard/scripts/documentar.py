"""Escribe docs/supuestos.md (desde el catálogo y las metas) y docs/validacion_sql.md (desde la base).

Las tablas salen de la misma fuente que carga la base, así la documentación no se desactualiza.
"""
import csv
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import catalogo as cat

DATA = Path(__file__).resolve().parent.parent / "data"
NOMBRE_U = {u[0]: u[1] for u in cat.UNIDADES}
KPI = {k["codigo"]: k for k in cat.INDICADORES}
REGLA = {"SUMA": "Suma", "RATIO": "Ratio", "ULTIMO": "Último valor", "PROMEDIO": "Promedio"}


def num(x, d=0):
    """Formato numérico peruano, como el reporte: 1,234.5"""
    return f"{x:,.{d}f}".replace("-", "−")


def valor(x, k):
    if x is None:
        return "–"
    if k["unidad_medida"] == "%":
        return num(x * 100, k["decimales"]) + " %"
    if k["unidad_medida"] == "S/":
        return "S/ " + num(x / 1e6, 1) + " M"
    return num(x, k["decimales"])


def pct(x, d=1):
    return "–" if x is None else num(x * 100, d) + " %"


def tabla(cab, filas, derecha=()):
    sep = ["---:" if i in derecha else "---" for i in range(len(cab))]
    return "\n".join("| " + " | ".join(str(c) for c in f) + " |" for f in [cab, sep, *filas]) + "\n"


# --------------------------------------------------------------------------- supuestos
def metas_anuales():
    """Meta del año por KPI y unidad, con la misma regla de acumulación del KPI."""
    leer = lambda n: csv.DictReader(open(DATA / f"{n}.csv", encoding="utf-8-sig"))
    vals = defaultdict(list)
    for f in leer("metas"):
        vals[f["indicador"], f["unidad"], f["mes"][:4]].append(float(f["meta"]))
    out = {}
    for (k, u, a), v in vals.items():
        out[k, u, a] = sum(v) if KPI[k]["regla"] == "SUMA" else v[-1]
    pp, ant = defaultdict(lambda: [0.0] * 3), defaultdict(float)
    for f in leer("ventas_historicas"):
        ant[f["unidad"], "2025"] += float(f["ventas_netas"])
    for f in leer("resultados"):
        a = f["mes"][:4]
        if f["escenario"] == "REAL":
            ant[f["unidad"], str(int(a) + 1)] += float(f["ventas_netas"])
        else:
            t = pp[f["unidad"], a]
            t[0] += float(f["ventas_netas"])
            t[1] += float(f["costo_ventas"])
            t[2] += sum(float(f[c]) for c in ("gasto_ventas", "gasto_distribucion", "gasto_administrativo"))
    for (u, a), (v, c, g) in pp.items():
        if v:
            out.update({("FIN-01", u, a): v, ("FIN-02", u, a): v / ant[u, a] - 1, ("FIN-04", u, a): (v - c) / v,
                        ("FIN-05", u, a): (v - c - g) / v, ("FIN-06", u, a): g / v})
    return out


def supuestos(destino):
    p = []
    w = p.append
    w("""# Supuestos del Balanced Scorecard · Grupo Qori Valle

Caso ficticio: empresa, personas, iniciativas y valores son inventados. Este documento fija cómo se define, acumula, pondera y valora cada KPI. Las tablas las escribe `scripts/documentar.py` desde el mismo catálogo que carga la base; para cambiar un peso o una meta se edita `scripts/catalogo.py` o `scripts/generar_datos.py` y se vuelve a ejecutar el proceso.

## 1. Reglas de cálculo

1. **Definición oficial:** acumulado del año al mes de corte. Es la única cifra de cumplimiento del reporte.
2. **Cumplimiento del KPI:** real / meta si es directo (↑) y meta / real si es inverso (↓), con mínimo 0 % y máximo 120 %. Se redondea a 6 decimales antes de asignar el estado.
3. **Consolidación:** KPI → objetivo → perspectiva → total, siempre ponderada. Si falta un dato, su peso se reparte en proporción entre los demás del mismo grupo.
4. **Semáforo:** Crítico < 80 % · En riesgo de 80 % a menos de 95 % · Cumplido de 95 % a menos de 105 % · Sobresaliente ≥ 105 %. Vale para KPI, objetivos, perspectivas y total.
5. **KPI en meta:** los que están en Cumplido o Sobresaliente, es decir, que cumplen 95 % o más de su meta. El 95 % es el umbral del estado Cumplido; la meta de cada KPI sigue siendo el 100 %.

### Acumulación

Cada KPI guarda numerador y denominador, para el real y para la meta. Primero se suma entre unidades y luego se aplica la regla:

""")
    w(tabla(["Regla", "Cálculo al corte", "Ejemplo"], [
        ["Suma", "Suma de los meses del año", "Ventas netas"],
        ["Ratio", "Suma de numeradores / suma de denominadores. No se promedian porcentajes", "Margen EBITDA %"],
        ["Último valor", "Ratio del último mes medido del año", "Clima laboral"],
        ["Promedio", "Promedio simple de los valores mensuales", "Días de cierre contable"]]))
    w("""
**Meta acumulada.** En los ratios, la meta mensual se multiplica por el denominador real y se suma, de modo que la meta del Grupo refleja la mezcla real de unidades. En los KPI con meta de presupuesto se usan el numerador y el denominador presupuestados.

### Meta 0

Dividir entre 0 no es posible, así que hay una regla explícita:

""")
    w(tabla(["Sentido", "Real", "Cumplimiento"], [["Inverso", "0 o menos", "100 %"], ["Inverso", "mayor que 0", "0 %"],
                                               ["Directo", "mayor que 0", "120 %"], ["Directo", "0", "100 %"], ["Directo", "menor que 0", "0 %"]]))
    w("""
Hoy se usa en un caso: **Frecuencia de accidentes en Corporativo**, con meta 0. En 2025 hubo un accidente (0 %) y en 2026 ninguno (100 %). Si la meta es mayor que 0 y un KPI inverso llega a 0, el cumplimiento es 120 %.

### Frecuencia y datos faltantes

- NPS y Puestos clave con sucesor se miden cada trimestre; Clima laboral, en junio y diciembre. Antes de la primera medición del año no tienen dato y su peso se reparte. Desde junio están los 45 KPI.
- 2024 solo existe como venta mensual, para medir el crecimiento de 2025. La comparación del cumplimiento contra el año anterior empieza en 2026.

## 2. Pesos

""")
    objs = defaultdict(list)
    for o in cat.OBJETIVOS:
        objs[o[1]].append(o)
    filas = []
    for per in cat.PERSPECTIVAS:
        for o in objs[per[0]]:
            filas.append([f"{per[1]} ({num(per[2] * 100)} %)", o[0], o[2], f"{num(o[3] * 100)} %", f"{num(o[3] * per[2] * 100, 2)} %"])
    w(tabla(["Perspectiva", "Código", "Objetivo", "Peso en la perspectiva", "Peso en el total"], filas, (3, 4)))
    w("""
## 3. Ficha de los 45 KPI

«Peso» es el peso dentro del objetivo; entre paréntesis, el peso en el total. ALI = Alimentos, BEB = Bebidas, HOG = Cuidado del Hogar, COR = Corporativo.
""")
    resp = {r[0]: r for r in cat.RESPONSABLES}
    for per in cat.PERSPECTIVAS:
        w(f"\n### {per[1]}\n\n")
        filas = []
        for o in objs[per[0]]:
            for k in cat.INDICADORES:
                if k["objetivo"] != o[0]:
                    continue
                # El catálogo escribe los miles con punto en dos fórmulas; el documento usa coma, como el reporte
                miles = lambda t: re.sub(r"(?<=\d)\.(?=\d{3})", ",", t)
                junta = lambda t: f"({t})" if (" − " in t or " + " in t) and "(" not in t else t
                f = (junta(k["numerador"]) if k["denominador"] not in ("", "1") else k["numerador"]) + (f" **÷** {junta(k['denominador'])}" if k["denominador"] not in ("", "1") else "")
                us = " · ".join(u + ("*" if u == "COR" and k["codigo"] in ("FIN-05", "FIN-06") else "") for u in k["unidades"])
                f = miles(f)
                filas.append([k["codigo"], f"{k['nombre']} {'↑' if k['sentido'] == 'Directo' else '↓'}", o[0], f, k["unidad_medida"], k["sentido"], REGLA[k["regla"]],
                              k["frecuencia"], us, f"{num(k['peso'] * 100)} % ({num(k['peso'] * o[3] * per[2] * 100, 2)} %)", resp[k["responsable"]][3], k["origen_valor"]])
        w(tabla(["Código", "KPI", "Objetivo", "Fórmula", "Unidad", "Sentido", "Acumulación", "Frecuencia", "Unidades", "Peso", "Gerencia", "Origen"], filas, (9,)))
    w("""
\\* Corporativo no vende, así que sus márgenes no se evalúan por separado. Su gasto sí entra en el EBITDA y en el gasto del Grupo.

**Origen.** «Calculado» sale en SQL de los hechos base (resultados, capital de trabajo, operación y apertura de ventas). «Medido» llega ya medido de otro sistema, como encuestas o gestión humana.

## 4. Metas

Las metas de Ventas netas, Crecimiento, Margen bruto %, Margen EBITDA % y Gasto operativo sobre ventas **son el presupuesto**, para que meta y presupuesto no se contradigan. Las demás se fijan por unidad y año. Las de suma se muestran como total anual: ventas nuevas, canales nuevos y exportación se reparten con la estacionalidad de la venta y el resto, en partes iguales. En Países activos se muestra la meta de diciembre, porque sube durante el año.

""")
    m = metas_anuales()
    filas = []
    for k in cat.INDICADORES:
        fila = [k["codigo"], k["nombre"], "Presupuesto" if k["origen_meta"] == "Presupuesto" else "Meta propia"]
        for u in cat.TODAS:
            a, b = m.get((k["codigo"], u, "2025")), m.get((k["codigo"], u, "2026"))
            fila.append("–" if a is None else f"{valor(a, k)} → {valor(b, k)}")
        filas.append(fila)
    w(tabla(["Código", "KPI", "Origen", *[f"{NOMBRE_U[u]} (2025 → 2026)" for u in cat.TODAS]], filas, (3, 4, 5, 6)))
    w("""
## 5. Impacto en S/

Solo 13 de los 45 KPI tienen un efecto económico que se puede calcular con los datos. Los demás no muestran impacto. El signo positivo es favorable. Siempre se presenta como **estimación frente a la meta**.

""")
    filas = []
    for c, (tipo, regla, total, dentro, formula) in cat.IMPACTO.items():
        filas.append([c, KPI[c]["nombre"], tipo, formula, "Suma del año" if regla == "SUMA" else "Promedio de los meses",
                      "**Sí**" if total else "No", f"{dentro} {KPI[dentro]['nombre']}" if dentro else "–"])
    w(tabla(["Código", "KPI", "Efecto en", "Fórmula mensual por unidad", "Acumulación", "¿Suma al total?", "Ya incluido en"], filas))
    w("""
### Cómo se evita el doble conteo

1. **Solo tres KPI suman al impacto en EBITDA:** Ventas netas, Margen bruto % y Gasto operativo. Son un puente exacto: volumen + margen + gasto = EBITDA real − EBITDA presupuestado, en cada mes y unidad (validación V21).
2. **Margen EBITDA % y Crecimiento no llevan impacto propio.** El primero es el resultado del puente; el segundo mide la misma venta contra otra base.
3. **Siete KPI explican parte de otro** y se muestran solo como detalle: por ejemplo, la merma ya está en el costo unitario, y este en el margen bruto. Tampoco se suman entre sí: un producto nuevo puede venderse en un canal nuevo.
4. **EBITDA y caja van separados.** Días de cobro, inventario y pago mueven capital de trabajo, no resultado. Su total es el capital inmovilizado de más o de menos en promedio, y no se suma al EBITDA.

La tabla `dim.Indicador` tiene una restricción que impide que un KPI sume al total y a la vez figure incluido en otro.

**Lectura con cuidado.** El impacto de Gasto operativo compara soles contra soles presupuestados, mientras que su KPI es un ratio sobre ventas. Si la venta se aleja mucho del presupuesto, los signos pueden no coincidir. El impacto de Costo unitario valora lo producido, no lo vendido, por eso no reproduce al céntimo el efecto en margen.

## 6. Supuestos de los hechos base

- **EBITDA** = ventas netas − costo de ventas − gastos de ventas, distribución y administración, todo sin depreciación ni amortización.
- **Inventario** = producto terminado, a costo promedio ponderado. Los insumos se compran y consumen en el mes.
- **Encadenamiento:** saldo inicial + entradas − salidas = saldo final en cobrar, inventario y pagar. Producción y ventas mueven el inventario, y el inventario determina el costo de ventas.
- **Días** calculados con mes de 30 días, sobre la venta o el costo de ventas del mes. Toda la venta es al crédito y los saldos van sin IGV.
- **Capacidad práctica:** 624 horas al mes (26 días × 24 horas) al 85 % del ritmo ideal. Bebidas gana 8 % de capacidad desde setiembre de 2026, con la nueva línea.
- **Concentración en los 10 mayores:** suma de los 10 mayores de cada unidad; no se eliminan clientes repetidos entre unidades.
- **Desviación frente al presupuesto:** suma de desviaciones absolutas por mes y unidad del gasto operativo, para que un exceso no compense un ahorro.
- **Colaboradores:** 2,410 (Alimentos 900, Bebidas 820, Cuidado del Hogar 480 y Corporativo 210), con 200 horas al mes.
- **Magnitudes:** ventas de unos S/ 1,000 millones al año y EBITDA cercano a 10 %. Son órdenes de magnitud verosímiles para una empresa mediana-grande de consumo masivo en Perú, no una referencia de mercado.

## 7. Límites conocidos

- La fórmula real / meta es poco sensible en KPI cercanos a 100 %: un OTIF de 90 % contra una meta de 95 % da 94.7 %. Por eso conviene mostrar también la brecha en puntos.
- Con pocas mediciones, un solo KPI pesa mucho. En Corporativo, la perspectiva Cliente depende solo de Países activos.
- En Corporativo no hay perspectiva Financiera evaluable; su 35 % se reparte entre las otras tres.
- Los cumplimientos de las unidades no se promedian para obtener el del Grupo: el Grupo se recalcula desde los numeradores y denominadores.
""")
    destino.write_text("".join(p), encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------- validación
def validacion(cn, id_carga, destino):
    q = lambda s, *a: cn.cursor().execute(s, *a).fetchall()
    p = []
    w = p.append
    val = q("SELECT codigo, grupo, descripcion, esperado, obtenido, resultado FROM audit.Validacion WHERE id_carga = ? ORDER BY codigo", id_carga)
    ok = sum(v.resultado == "OK" for v in val)
    version = q("SELECT CONVERT(NVARCHAR(50), SERVERPROPERTY('ProductVersion')) + N' · ' + CONVERT(NVARCHAR(50), SERVERPROPERTY('Edition'))")[0][0]
    w(f"""# Validación de la base `BSC_QoriValle`

Generado por `scripts/ejecutar_todo.py` el {datetime.now():%d/%m/%Y %H:%M}. SQL Server {version}.

**Resultado: {ok} de {len(val)} validaciones correctas.** {'Ninguna falla.' if ok == len(val) else 'Las fallas aparecen marcadas en la tabla.'} El detalle queda en `audit.Validacion`, y la bitácora en `audit.Carga`.

""")
    w(tabla(["Código", "Grupo", "Qué comprueba", "Esperado", "Obtenido", "Resultado"],
            [[v.codigo, v.grupo, v.descripcion, v.esperado, v.obtenido, "OK" if v.resultado == "OK" else "**FALLA**"] for v in val]))
    w("""
V26, V27 y V28 las calcula Python porque comparan la base con algo externo: los CSV, un recálculo de la consolidación hecho con pandas desde las vistas `rpt`, y la segunda carga. V29 solo aparece con `--prueba`, que reconstruye todo dos veces desde cero.

## Cifras de control a diciembre (acumulado del año)

""")
    r = q("""SELECT YEAR(mes) AS a, SUM(ventas_netas) AS v, SUM(margen_bruto) AS mb, SUM(gasto_operativo) AS g, SUM(ebitda) AS e
             FROM fact.Resultado WHERE escenario = 'REAL' GROUP BY YEAR(mes) ORDER BY a""")
    b = q("""SELECT YEAR(mes) AS a, SUM(ventas_netas) AS v, SUM(margen_bruto) AS mb, SUM(gasto_operativo) AS g, SUM(ebitda) AS e
             FROM fact.Resultado WHERE escenario = 'PPTO' GROUP BY YEAR(mes) ORDER BY a""")
    mm = lambda x: num(float(x) / 1e6, 1)
    filas = [[n, mm(r[0][i]), mm(b[0][i]), mm(r[1][i]), mm(b[1][i]), pct(float(r[1][i] / r[0][i]) - 1)]
             for i, n in ((1, "Ventas netas"), (2, "Margen bruto"), (3, "Gasto operativo"), (4, "EBITDA"))]
    w(tabla(["S/ millones", "2025 real", "2025 ppto.", "2026 real", "2026 ppto.", "Var. real 2026/2025"], filas, (1, 2, 3, 4, 5)))
    c = {(str(x.corte)[:4], x.alcance, x.nivel, x.codigo.strip()): x for x in
         q("SELECT * FROM audit.vw_ReferenciaCumplimiento WHERE MONTH(corte) = 12")}
    cu = lambda a, al, n, k: (lambda x: None if x is None else x.cumplimiento)(c.get((a, al, n, k)))
    w("\n## Cumplimiento de referencia a diciembre\n\nEstas son las cifras que deben reproducir las medidas DAX. El contraste está en [validacion_dax.md](validacion_dax.md).\n\n")
    cab = ["", *[f"{al} {a}" for al in ("Grupo", *NOMBRE_U.values()) for a in ("2025", "2026")]]
    filas = []
    for n, k, nom in [("TOTAL", "TOTAL", "**Total**")] + [("PERSPECTIVA", x[0], x[1]) for x in cat.PERSPECTIVAS]:
        filas.append([nom, *[pct(cu(a, al, n, k)) for al in ("GRUPO", *NOMBRE_U) for a in ("2025", "2026")]])
    w(tabla(cab, filas, range(1, 11)))
    w("\n### KPI del Grupo por estado\n\n")
    cuenta = lambda a, e: sum(1 for x in c.values() if str(x.corte)[:4] == a and x.alcance == "GRUPO" and x.nivel == "KPI" and x.estado == e)
    w(tabla(["Año", *[e[1] for e in cat.ESTADOS], "En meta"], [[a, *[cuenta(a, e[1]) for e in cat.ESTADOS], cuenta(a, "Cumplido") + cuenta(a, "Sobresaliente")] for a in ("2025", "2026")], range(1, 6)))
    w("\n### Los 45 KPI del Grupo\n\n")
    filas = []
    for cod, k in KPI.items():
        x, y = c["2025", "GRUPO", "KPI", cod], c["2026", "GRUPO", "KPI", cod]
        filas.append([cod, k["nombre"], valor(x.valor_real, k), pct(x.cumplimiento), valor(y.valor_real, k), valor(y.valor_meta, k), pct(y.cumplimiento), y.estado,
                      "–" if y.impacto_soles is None else num(float(y.impacto_soles) / 1e6, 2) + ("" if cat.IMPACTO[cod][2] else " (incluido)")])
    w(tabla(["Código", "KPI", "Real 2025", "Cumpl. 2025", "Real 2026", "Meta 2026", "Cumpl. 2026", "Estado 2026", "Impacto 2026, S/ M"], filas, (2, 3, 4, 5, 6, 8)))
    tot = lambda t, a: sum(float(c[a, "GRUPO", "KPI", k].impacto_soles) for k, v in cat.IMPACTO.items() if v[2] and v[0] == t) / 1e6
    w(f"\nImpacto total en EBITDA frente al presupuesto: S/ {num(tot('EBITDA', '2025'), 1)} M en 2025 y S/ {num(tot('EBITDA', '2026'), 1)} M en 2026. "
      f"Capital de trabajo promedio frente a la meta: S/ {num(tot('Caja', '2025'), 1)} M y S/ {num(tot('Caja', '2026'), 1)} M. Negativo es desfavorable.\n")
    w("\n### Cumplimiento total del Grupo, acumulado a cada mes\n\n")
    t = q("SELECT YEAR(corte), MONTH(corte), cumplimiento FROM fact.Cumplimiento WHERE nivel = 'TOTAL' AND alcance = 'GRUPO' ORDER BY corte")
    w(tabla(["Año", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Set", "Oct", "Nov", "Dic"], [[a, *[num(x[2] * 100, 1) for x in t if x[0] == a]] for a in (2025, 2026)], range(1, 13)))
    w("\n## Filas y huella de cada tabla\n\nLa huella es el SHA-256 del contenido completo; aquí se muestran 16 caracteres.\n\n")
    w(tabla(["Tabla", "Filas", "Huella"], [[x.tabla, num(x.filas), f"`{x.huella[:16]}`"] for x in q("SELECT tabla, filas, huella FROM audit.Huella WHERE id_carga = ? ORDER BY tabla", id_carga)], (1,)))
    w("""
## Cómo consultar la referencia

```sql
SELECT nivel, codigo, nombre, valor_real, valor_meta, cumplimiento, estado, peso_efectivo, impacto_soles
FROM   audit.vw_ReferenciaCumplimiento
WHERE  corte = '20261201' AND alcance = 'GRUPO'      -- o ALI, BEB, HOG, COR; cualquier primer día de mes
ORDER BY orden_nivel, codigo;
```

Para repetir todo: `python scripts/ejecutar_todo.py --prueba`.
""")
    destino.write_text("".join(p), encoding="utf-8", newline="\n")
