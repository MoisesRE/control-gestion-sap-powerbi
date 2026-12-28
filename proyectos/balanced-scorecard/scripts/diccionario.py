"""Escribe docs/diccionario_datos.md: vistas rpt, tablas del modelo y CSV.

  python scripts/diccionario.py

Los nombres, descripciones y visibilidad salen del modelo (TMDL); los tipos, de SQL Server; las columnas, de los CSV.
Requisitos: la base BSC_QoriValle creada (scripts/ejecutar_todo.py) y pyodbc.
"""
import csv
import re

import ejecutar_todo as base
from documentar import num, tabla

RAIZ = base.RAIZ
TABLAS_M = RAIZ / "powerbi" / "BSC_QoriValle.SemanticModel" / "definition" / "tables"
ORDEN = ["Indicador mensual", "Avance de iniciativa", "Indicador", "Iniciativa", "Iniciativa por indicador", "Unidad", "Estado", "Fecha", "Corte"]
VISTA = {"Indicador mensual": "IndicadorMensual", "Avance de iniciativa": "AvanceIniciativa", "Iniciativa por indicador": "IniciativaIndicador", "Corte": "Fecha"}
GRANO = {"Indicador mensual": "KPI × unidad × mes medido", "Avance de iniciativa": "iniciativa × mes, desde su inicio", "Indicador": "un KPI", "Iniciativa": "una iniciativa",
         "Iniciativa por indicador": "iniciativa × KPI al que apoya", "Unidad": "una unidad de negocio", "Estado": "un estado del semáforo", "Fecha": "un día de 2025 o 2026", "Corte": "un mes de 2025 o 2026"}
TIPO = {"string": "Texto", "int64": "Entero", "double": "Decimal", "dateTime": "Fecha", "boolean": "Sí/No"}

MES, UNI, KPI, INI = "Primer día del mes.", "Código de la unidad de negocio.", "Código del KPI.", "Código de la iniciativa."
CSV = {  # archivo: (contenido, {columna: descripción})
    "unidades": ("Unidades de negocio", {"codigo": "ALI, BEB, HOG o COR.", "nombre": "Nombre de la unidad.", "tipo": "Negocio (vende) o Soporte.", "orden": "Orden de presentación."}),
    "estados": ("Tramos del semáforo", {"codigo": "CRI, RIE, CUM o SOB.", "nombre": "Nombre del estado.", "desde": "Límite inferior, incluido (0.95 = 95 %).", "hasta": "Límite superior, excluido.", "color": "Color hexadecimal.", "orden": "De peor a mejor."}),
    "perspectivas": ("Perspectivas del BSC", {"codigo": "FIN, CLI, PRO o APR.", "nombre": "Nombre de la perspectiva.", "peso": "Peso en el total.", "orden": "Orden en el mapa."}),
    "objetivos": ("Objetivos estratégicos", {"codigo": "Código, como FIN-A.", "perspectiva": "Perspectiva a la que pertenece.", "nombre": "Nombre del objetivo.", "peso": "Peso en la perspectiva.", "orden": "Orden en el mapa."}),
    "responsables": ("Personas a cargo, inventadas", {"codigo": "R01 a R20.", "nombre": "Nombre ficticio.", "cargo": "Cargo.", "gerencia": "Gerencia a la que pertenece.", "unidad": UNI}),
    "indicadores": ("Ficha de los 45 KPI", {"codigo": KPI, "objetivo": "Objetivo al que pertenece.", "nombre": "Nombre del KPI.", "numerador": "Qué mide el numerador.", "denominador": "Qué mide el denominador; vacío si no es una división.",
        "unidad_medida": "%, S/, días, puntos, etc.", "decimales": "Decimales con los que se muestra.", "sentido": "Directo (más es mejor) o Inverso (menos es mejor).", "regla": "SUMA, RATIO, ULTIMO o PROMEDIO.", "frecuencia": "Mensual, Trimestral o Semestral.",
        "peso": "Peso en el objetivo.", "responsable": "Código de la persona a cargo.", "origen_valor": "Calculado en SQL o Medido en otro sistema.", "origen_meta": "Presupuesto o Meta propia.", "impacto_tipo": "EBITDA o Caja; vacío si no hay efecto calculable.",
        "impacto_regla": "SUMA o PROMEDIO de los meses.", "impacto_en_total": "1 si suma al impacto total.", "impacto_contenido_en": "KPI que ya incluye este impacto.", "orden": "Orden en el mapa."}),
    "indicador_unidad": ("Qué KPI aplica a cada unidad", {"indicador": KPI, "unidad": UNI, "se_evalua": "0 si aporta al Grupo, pero no se evalúa en la unidad."}),
    "indicadores_medidos": ("Valores de los 20 KPI que llegan medidos", {"mes": MES, "indicador": KPI, "unidad": UNI, "numerador": "Numerador del mes.", "denominador": "Denominador del mes; vacío si no es una división."}),
    "metas": ("Metas propias, por mes y unidad", {"mes": MES, "indicador": KPI, "unidad": UNI, "meta": "Meta del mes, en la unidad del KPI (los % como fracción)."}),
    "resultados": ("Estado de resultados, real y presupuesto, en S/", {"mes": MES, "unidad": UNI, "escenario": "REAL o PPTO.", "ventas_netas": "Ventas netas.", "costo_ventas": "Costo de ventas, sin depreciación.", "gasto_ventas": "Gasto de ventas.",
        "gasto_distribucion": "Gasto de distribución.", "gasto_administrativo": "Gasto de administración, sin depreciación ni amortización."}),
    "ventas_apertura": ("Cortes de la venta real, en S/. Se solapan: no se suman entre sí", {"mes": MES, "unidad": UNI, "ventas_productos_nuevos": "Productos con menos de 24 meses en el mercado.", "ventas_canales_nuevos": "Comercio electrónico y tiendas de descuento.",
        "ventas_exportacion": "Venta de exportación.", "costo_exportacion": "Costo de ventas de lo exportado.", "ventas_top10": "Venta a los 10 mayores clientes.", "forecast_ventas": "Venta prevista para el mes.", "mercado_nacional": "Mercado nacional estimado, a precio de fabricante."}),
    "ventas_historicas": ("Venta de 2024, para medir el crecimiento de 2025", {"mes": MES, "unidad": UNI, "ventas_netas": "Ventas netas, en S/."}),
    "capital_trabajo": ("Saldos y movimientos de cobrar, inventario y pagar, en S/", {"mes": MES, "unidad": UNI, "cxc_inicial": "Cuentas por cobrar al inicio.", "ventas_credito": "Venta al crédito.", "cobranzas": "Cobros.", "cxc_final": "Cuentas por cobrar al cierre.",
        "cxc_vencida": "Parte vencida del saldo final.", "inventario_inicial": "Inventario al inicio.", "costo_produccion": "Costo de lo producido.", "costo_ventas": "Costo de lo vendido.", "inventario_final": "Inventario al cierre.", "cxp_inicial": "Cuentas por pagar al inicio.",
        "compras": "Compras.", "pagos": "Pagos a proveedores.", "cxp_final": "Cuentas por pagar al cierre."}),
    "operacion": ("Producción, planta y recursos", {"mes": MES, "unidad": UNI, "inventario_inicial_cajas": "Cajas al inicio.", "produccion_cajas": "Cajas producidas.", "ventas_cajas": "Cajas vendidas.", "inventario_final_cajas": "Cajas al cierre.",
        "capacidad_cajas": "Capacidad práctica, en cajas.", "produccion_ton": "Toneladas producidas.", "merma_ton": "Toneladas de merma.", "horas_hombre": "Horas-hombre de planta.", "horas_estandar": "Horas estándar de la producción buena.", "horas_planificadas": "Horas planificadas de línea.",
        "costo_materiales": "Materiales, en S/.", "costo_mano_obra": "Mano de obra, en S/.", "costo_energia": "Energía, en S/.", "costo_indirecto": "Otros costos indirectos, en S/.", "energia_kwh": "Energía consumida, en kWh.", "agua_m3": "Agua consumida, en m³.",
        "residuos_ton": "Toneladas de residuos generadas.", "residuos_reciclados_ton": "Toneladas de residuos recicladas."}),
    "iniciativas": ("Iniciativas estratégicas, inventadas", {"codigo": INI, "nombre": "Nombre de la iniciativa.", "unidad": UNI, "responsable": "Código de la persona a cargo.", "sponsor": "Código de la persona que la patrocina.", "fecha_inicio": "Inicio planificado.",
        "fecha_fin": "Fin planificado.", "presupuesto": "Presupuesto total, en S/."}),
    "iniciativa_indicador": ("Qué KPI apoya cada iniciativa", {"iniciativa": INI, "indicador": KPI, "es_principal": "1 en el KPI principal."}),
    "avance_iniciativas": ("Avance y gasto por mes", {"mes": MES, "iniciativa": INI, "avance_plan": "Avance acumulado planificado, de 0 a 1.", "avance_real": "Avance acumulado real, de 0 a 1.", "ejecutado_mes": "Gasto del mes, en S/.", "ejecutado_acumulado": "Gasto acumulado, en S/."}),
}


def leer_tabla(nombre):
    """Descripción de la tabla y lista de columnas de un archivo TMDL."""
    texto = (TABLAS_M / f"{nombre}.tmdl").read_text(encoding="utf-8")
    descripcion = re.match(r"///\s*(.+)", texto).group(1)
    cols = []
    for m in re.finditer(r"\t/// (.+)\n\tcolumn ('[^']+'|\S+)\n((?:\t\t.*\n)+)", texto):
        p = m.group(3)
        valor = lambda clave: (re.search(rf"\t\t{clave}: (.+)", p) or [None, ""])[1]
        cols.append((m.group(2).strip("'"), valor("sourceColumn"), TIPO[valor("dataType")], "isHidden" not in p, m.group(1)))
    assert len(cols) == len(re.findall(r"^\tcolumn ", texto, re.M)), f"{nombre}: hay columnas sin descripción"
    return descripcion, cols


def tipos(cn, esquema, objeto):
    q = "SELECT c.name, t.name, c.max_length, c.precision, c.scale FROM sys.columns c JOIN sys.types t ON t.user_type_id = c.user_type_id WHERE c.object_id = OBJECT_ID(?) ORDER BY c.column_id"
    out = {}
    for n, t, largo, p, s in cn.cursor().execute(q, f"{esquema}.{objeto}"):
        out[n] = t + (f"({p},{s})" if t == "decimal" else f"({largo // 2})" if t == "nvarchar" else f"({largo})" if t in ("varchar", "char") else "")
    return out


def main():
    cn = base.conectar()
    p = []
    w = p.append
    w("""# Diccionario de datos

Qué contiene cada columna, en tres capas: las vistas `rpt` de SQL Server con su tabla en el modelo de Power BI, las medidas y los CSV de origen. Lo escribe `scripts/diccionario.py` desde el modelo, la base y los CSV.

- **Convenciones.** Los porcentajes se guardan como fracción (0.52 = 52 %) y los importes, en soles. Todo mes se guarda como su primer día.
- **Visible.** «No» marca claves y columnas técnicas, que solo se usan a través de medidas.
- **Más detalle.** Relaciones en [modelo_datos.md](modelo_datos.md), medidas en [medidas.md](medidas.md), y fórmula, peso y meta de cada KPI en [supuestos.md](supuestos.md).

## 1. Vistas `rpt` y tablas del modelo

Cada tabla del modelo importa una vista. Las columnas marcadas «Power Query» se calculan al importar.
""")
    for t in ORDEN:
        vista = VISTA.get(t, t)
        desc, cols = leer_tabla(t)
        sql = tipos(cn, "rpt", vista)
        n = 24 if t == "Corte" else cn.cursor().execute(f"SELECT COUNT(*) FROM rpt.{vista}").fetchone()[0]
        usadas = {c[1] for c in cols}
        w(f"\n### {t} · `rpt.{vista}`\n\n{desc}\n\nGrano: {GRANO[t]}. Filas: {num(n)}.\n\n")
        w(tabla(["Columna en el modelo", "Columna en la vista", "Tipo SQL", "Tipo en el modelo", "Visible", "Descripción"],
                [[c[0], f"`{c[1]}`" if c[1] in sql else "Power Query", sql.get(c[1], "–"), c[2], "Sí" if c[3] else "No", c[4]] for c in cols]))
        faltan = [c for c in sql if c not in usadas]
        if faltan:
            w(f"\nLa vista tiene además {', '.join(f'`{c}`' for c in faltan)}, que esta tabla no importa.\n")
    m = (TABLAS_M / "_Medidas.tmdl").read_text(encoding="utf-8")
    total = len(re.findall(r"^\tmeasure ", m, re.M))
    w(f"""
### _Medidas

Tabla sin datos que reúne las {total} medidas, ordenadas en carpetas. El catálogo completo está en [medidas.md](medidas.md).

## 2. CSV de `data/`

Son {len(CSV)} archivos en UTF-8, separados por coma y con punto decimal. `scripts/generar_datos.py` los crea con semilla fija. SQL los carga primero como texto en `stg` y los convierte al pasarlos a la tabla final, que es la que indica el tipo.
""")
    for nombre, (contenido, desc) in CSV.items():
        with open(RAIZ / "data" / f"{nombre}.csv", encoding="utf-8-sig", newline="") as f:
            filas = list(csv.reader(f))
        assert filas[0] == list(desc), f"{nombre}: las columnas del CSV no coinciden con el diccionario"
        esquema, destino = base.TABLAS[nombre].split(".")
        sql = tipos(cn, esquema, destino)
        w(f"\n### `{nombre}.csv`\n\n{contenido}. Filas: {num(len(filas) - 1)}. Tabla final: `{esquema}.{destino}`.\n\n")
        w(tabla(["Columna", "Tipo", "Descripción"], [[f"`{c}`", sql[c], d] for c, d in desc.items()]))
    (RAIZ / "docs" / "diccionario_datos.md").write_text("".join(p), encoding="utf-8", newline="\n")
    print(f"docs/diccionario_datos.md: {len(ORDEN)} tablas del modelo y {len(CSV)} CSV")


if __name__ == "__main__":
    main()
