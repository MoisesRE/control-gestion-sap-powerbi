"""Exporta el P&L por centros de coste al modelo del tablero web (contrato tablero-modelo/1).

Igual que `generar_cifras_web.py`, este script es una puerta: antes de escribir
nada ejecuta las vistas `qa.v_control_*` (descubiertas en el catálogo) y se
niega a generar el JSON si alguna devuelve filas. El modelo publicado no puede
salir de una base descuadrada.

    python scripts/exportar_web.py
    python scripts/exportar_web.py --comprobar   # no escribe; valida contra el disco
    python scripts/exportar_web.py --salida RUTA

Escribe `sitio/docs/datos/pl-centros-de-coste/modelo.json` con dos tablas:

* `pl` (mes x línea x área): el P&L agregado a las ocho líneas del informe
  (ingresos y los siete conceptos de coste/gasto, con los diversos separados),
  con columnas `real` y `ppto` firmadas (ingreso positivo, coste negativo). Es
  la tabla que sostiene el estado de resultados y la cascada.
* `centros` (año x centro): ingreso, coste y resultado, reales y presupuestados,
  por centro de coste. Es el detalle del análisis por centro.

La salida es determinista (orden de filas y de claves fijo) salvo la marca
`meta.origen.fecha`, que se fija con `--fecha` (por defecto, hoy).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from finanzas_etl.carga_sqlserver import ConfigSqlServer, conectar  # noqa: E402
from finanzas_etl.logging_setup import configurar, logger  # noqa: E402
from generar_cifras_web import controles_del_esquema  # noqa: E402

PROYECTO = Path(__file__).resolve().parents[1]  # raíz del proyecto


def carpeta_docs() -> Path:
    """`docs/` del sitio: en el portafolio (`<raíz>/sitio/docs`) o en un clon del repositorio."""
    for p in PROYECTO.parents:
        for docs in (p / "sitio" / "docs", p / "docs"):
            if (docs / "assets" / "proyectos.json").is_file():
                return docs
    return PROYECTO / "docs"


SALIDA_POR_DEFECTO = carpeta_docs() / "datos" / "pl-centros-de-coste" / "modelo.json"

SLUG = "pl-centros-de-coste"
EMPRESA_FICTICIA = "Grupo Servicios Andinos S.A.C."
SECTOR = "Servicios"

#: Las ocho líneas del P&L que el modelo publica. El orden es el del estado de
#: resultados: ingresos, costos, gastos, depreciación, los diversos (parte del
#: rubro excepcional) y los financieros con el tipo de cambio. Los diversos van
#: separados -- y no juntos en "I/E. Excepcionales" -- para que el coste del
#: modelo sea `ingresos + ingresos_diversos - resultado` sin reglas especiales.
LINEAS = [
    ("ingresos", "Ingresos"),
    ("costos-ventas", "Costos ventas"),
    ("gastos", "Gastos administrativos"),
    ("depreciacion", "Depreciación"),
    ("ingresos-diversos", "Ingresos diversos"),
    ("egresos-diversos", "Egresos diversos"),
    ("financieros", "I/E financieros"),
    ("tipo-cambio", "Tipo de cambio"),
]

#: La línea de ingreso del perímetro oficial (grupo Ingresos, sin los diversos).
LINEA_INGRESOS = "ingresos"

#: Área por defecto para los centros sin unidad de negocio asignada.
SIN_UNIDAD = "Sin unidad"

log = logger("exportar_web")

# Expresión SQL del mapeo cuenta -> línea (misma regla que Cuenta[Orden Linea Oficial]
# del modelo semántico: los grupos con línea propia primero, y el resto repartido
# entre coste y gasto por la clase de la cuenta).
SQL_LINEA = """CASE
    WHEN h.grupo = N'Ingresos'                 THEN 'ingresos'
    WHEN h.grupo = N'Ingresos Diversos'        THEN 'ingresos-diversos'
    WHEN h.grupo = N'Egresos Diversos'         THEN 'egresos-diversos'
    WHEN h.grupo = N'Depreciacion'             THEN 'depreciacion'
    WHEN h.grupo = N'Gasto Financiero'         THEN 'financieros'
    WHEN h.grupo = N'Diferencia de Cambio'     THEN 'tipo-cambio'
    WHEN h.clase_costo_gasto = N'COSTO'        THEN 'costos-ventas'
    ELSE 'gastos'
END"""

SQL_AREA = "ISNULL(h.unidad_negocio, N'Sin unidad')"


def _float(valor: Any) -> float | None:
    """Decimal -> float para que `json` lo serialice (los importes ya son de dos decimales)."""
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return float(valor)
    return valor


def _filas(cur, consulta: str) -> list[list[Any]]:
    cur.execute(consulta)
    columnas = [c[0] for c in cur.description]
    return [[_float(v) for v in fila] for fila in cur.fetchall()], columnas


def recoger(cur) -> dict[str, Any]:
    """Lee las dimensiones, las dos tablas de hechos y las cifras de control."""
    # --- Dimensiones -------------------------------------------------------
    filas_area, _ = _filas(
        cur,
        "SELECT ISNULL(unidad_negocio, N'Sin unidad') AS area, COUNT_BIG(*) "
        "FROM core.dim_centro GROUP BY ISNULL(unidad_negocio, N'Sin unidad') "
        "ORDER BY COUNT_BIG(*) DESC, area",
    )
    areas = [a for a, _ in filas_area]

    filas_centro, _ = _filas(
        cur,
        "SELECT ceco_codigo, ceco_nombre, ISNULL(unidad_negocio, N'Sin unidad') "
        "FROM core.dim_centro ORDER BY ceco_codigo",
    )
    centros = [(c, n, a) for c, n, a in filas_centro]

    meses = [
        ("1", "enero", "ene"), ("2", "febrero", "feb"), ("3", "marzo", "mar"),
        ("4", "abril", "abr"), ("5", "mayo", "may"), ("6", "junio", "jun"),
        ("7", "julio", "jul"), ("8", "agosto", "ago"), ("9", "septiembre", "set"),
        ("10", "octubre", "oct"), ("11", "noviembre", "nov"), ("12", "diciembre", "dic"),
    ]

    dimensiones = {
        "ejercicio": {
            "etiqueta": "Ejercicio",
            "valores": [{"id": "2025", "nombre": "2025"}, {"id": "2026", "nombre": "2026"}],
        },
        "mes": {
            "etiqueta": "Mes",
            "tipo": "tiempo",
            "valores": [{"id": i, "nombre": n, "corto": c} for i, n, c in meses],
        },
        "linea": {
            "etiqueta": "Línea del P&L",
            "valores": [{"id": i, "nombre": n} for i, n in LINEAS],
        },
        "area": {
            "etiqueta": "Área",
            "valores": [{"id": a, "nombre": a} for a in areas],
        },
        "centro": {
            "etiqueta": "Centro de coste",
            "valores": [{"id": c, "nombre": n} for c, n, _ in centros],
        },
    }

    # --- Hechos ------------------------------------------------------------
    filas_pl, _ = _filas(
        cur,
        f"""
        SELECT h.ejercicio,
               h.periodo,
               {SQL_LINEA} AS linea,
               {SQL_AREA} AS area,
               SUM(CASE WHEN h.tipo_escenario = N'Real'        THEN h.importe ELSE 0 END) AS real,
               SUM(CASE WHEN h.tipo_escenario = N'Presupuesto' THEN h.importe ELSE 0 END) AS ppto
          FROM pl.v_hechos_escenario h
         GROUP BY h.ejercicio, h.periodo, {SQL_LINEA}, {SQL_AREA}
         ORDER BY h.ejercicio, h.periodo, linea, area
        """,
    )

    filas_centros, _ = _filas(
        cur,
        """
        SELECT h.ejercicio,
               h.ceco_codigo AS centro,
               ISNULL(h.unidad_negocio, N'Sin unidad') AS area,
               SUM(CASE WHEN h.tipo_escenario = N'Real'        AND h.grupo = N'Ingresos' THEN h.importe ELSE 0 END) AS ingreso_real,
               SUM(CASE WHEN h.tipo_escenario = N'Presupuesto' AND h.grupo = N'Ingresos' THEN h.importe ELSE 0 END) AS ingreso_ppto,
               SUM(CASE WHEN h.tipo_escenario = N'Real'        AND h.es_ingreso = 0 THEN -h.importe ELSE 0 END) AS coste_real,
               SUM(CASE WHEN h.tipo_escenario = N'Presupuesto' AND h.es_ingreso = 0 THEN -h.importe ELSE 0 END) AS coste_ppto,
               SUM(CASE WHEN h.tipo_escenario = N'Real'        THEN h.importe ELSE 0 END) AS resultado_real,
               SUM(CASE WHEN h.tipo_escenario = N'Presupuesto' THEN h.importe ELSE 0 END) AS resultado_ppto
          FROM pl.v_hechos_escenario h
         GROUP BY h.ejercicio, h.ceco_codigo, ISNULL(h.unidad_negocio, N'Sin unidad')
         ORDER BY h.ejercicio, centro
        """,
    )

    # --- Cifras de control --------------------------------------------------
    filas_control, _ = _filas(
        cur,
        """
        SELECT escenario_clave, tipo_escenario, ejercicio,
               sum(ingresos)                                    AS ingresos,
               sum(costes)                                      AS costes,
               sum(resultado)                                   AS resultado,
               sum(resultado) / nullif(sum(ingresos), 0)        AS margen
          FROM pl.v_pl_resumen
         GROUP BY escenario_clave, tipo_escenario, ejercicio, orden_escenario
         ORDER BY orden_escenario
        """,
    )

    oficial_ingresos_r2026, _ = _filas(
        cur,
        "SELECT sum(ingresos_oficiales) FROM qa.control_reconciliacion "
        "WHERE escenario_clave = 'R2026'",
    )
    detalle_resultado_r2026, _ = _filas(
        cur,
        "SELECT sum(importe) FROM core.fact_resultado WHERE escenario_clave = 'R2026'",
    )

    return {
        "dimensiones": dimensiones,
        "areas": areas,
        "centros": centros,
        "filas_pl": filas_pl,
        "filas_centros": filas_centros,
        "control_resumen": filas_control,
        "oficial_ingresos_r2026": oficial_ingresos_r2026[0][0],
        "detalle_resultado_r2026": detalle_resultado_r2026[0][0],
    }


def construir(datos: dict[str, Any], fecha_origen: str) -> dict[str, Any]:
    """Arma el documento tablero-modelo/1 a partir de lo leído de la base."""
    moneda = {"tipo": "moneda", "escala": "M", "decimales": 1}
    moneda2 = {"tipo": "moneda", "escala": "M", "decimales": 2}
    pct = {"tipo": "porcentaje", "decimales": 1}

    medidas = {
        "ingresos_real": {"etiqueta": "Ingresos reales", "tipo": "suma", "tabla": "pl", "columna": "real", "filtro": {"linea": ["ingresos"]}, "formato": moneda},
        "ingresos_ppto": {"etiqueta": "Ingresos presupuestados", "tipo": "suma", "tabla": "pl", "columna": "ppto", "filtro": {"linea": ["ingresos"]}, "formato": moneda},
        "ingresos_amplio_real": {"etiqueta": "Ingresos reales (con diversos)", "tipo": "suma", "tabla": "pl", "columna": "real", "filtro": {"linea": ["ingresos", "ingresos-diversos"]}, "formato": moneda},
        "ingresos_amplio_ppto": {"etiqueta": "Ingresos presupuestados (con diversos)", "tipo": "suma", "tabla": "pl", "columna": "ppto", "filtro": {"linea": ["ingresos", "ingresos-diversos"]}, "formato": moneda},
        "resultado_real": {"etiqueta": "Resultado real", "tipo": "suma", "tabla": "pl", "columna": "real", "formato": moneda},
        "resultado_ppto": {"etiqueta": "Resultado presupuestado", "tipo": "suma", "tabla": "pl", "columna": "ppto", "formato": moneda},
        "costes_real": {"etiqueta": "Costes reales", "tipo": "diferencia", "a": "ingresos_amplio_real", "b": "resultado_real", "formato": moneda},
        "costes_ppto": {"etiqueta": "Costes presupuestados", "tipo": "diferencia", "a": "ingresos_amplio_ppto", "b": "resultado_ppto", "formato": moneda},
        "margen_real": {"etiqueta": "Margen real", "tipo": "cociente", "numerador": "resultado_real", "denominador": "ingresos_real", "formato": pct},
        "margen_ppto": {"etiqueta": "Margen presupuestado", "tipo": "cociente", "numerador": "resultado_ppto", "denominador": "ingresos_ppto", "formato": pct},
        "ejecucion": {"etiqueta": "Ejecución del resultado", "tipo": "cociente", "numerador": "resultado_real", "denominador": "resultado_ppto", "formato": pct},
        "ejecucion_ingresos": {"etiqueta": "Ejecución de ingresos", "tipo": "cociente", "numerador": "ingresos_real", "denominador": "ingresos_ppto", "formato": pct},
        "desviacion": {"etiqueta": "Desviación del resultado", "tipo": "diferencia", "a": "resultado_real", "b": "resultado_ppto", "formato": moneda2},
        "ingreso_centro_real": {"etiqueta": "Ingreso real", "tipo": "suma", "tabla": "centros", "columna": "ingreso_real", "formato": moneda},
        "ingreso_centro_ppto": {"etiqueta": "Ingreso presupuestado", "tipo": "suma", "tabla": "centros", "columna": "ingreso_ppto", "formato": moneda},
        "coste_centro_real": {"etiqueta": "Coste real", "tipo": "suma", "tabla": "centros", "columna": "coste_real", "formato": moneda},
        "coste_centro_ppto": {"etiqueta": "Coste presupuestado", "tipo": "suma", "tabla": "centros", "columna": "coste_ppto", "formato": moneda},
        "resultado_centro_real": {"etiqueta": "Resultado real", "tipo": "suma", "tabla": "centros", "columna": "resultado_real", "formato": moneda},
        "resultado_centro_ppto": {"etiqueta": "Resultado presupuestado", "tipo": "suma", "tabla": "centros", "columna": "resultado_ppto", "formato": moneda},
        "desviacion_centro": {"etiqueta": "Desviación", "tipo": "diferencia", "a": "resultado_centro_real", "b": "resultado_centro_ppto", "formato": moneda2},
        "ejecucion_ingresos_centro": {"etiqueta": "Ejecución de ingresos", "tipo": "cociente", "numerador": "ingreso_centro_real", "denominador": "ingreso_centro_ppto", "formato": pct},
    }

    # --- Bloque control: 16 cifras de pl.v_pl_resumen + 2 de qa.v_control_* --
    control = {"tolerancia": 0.01, "cifras": []}

    # Los nombres de medida por tipo de escenario: real vs presupuesto.
    sufijo = {"Real": "real", "Presupuesto": "ppto"}
    for clave, tipo, ejercicio, ingresos, costes, resultado, margen in datos["control_resumen"]:
        s = sufijo[tipo]
        ej = str(int(ejercicio))
        base = {
            "ingresos": {"medida": f"ingresos_{s}", "esperado": ingresos, "etiqueta": f"Ingresos {tipo.lower()} {ej}"},
            "costes": {"medida": f"costes_{s}", "esperado": costes, "etiqueta": f"Costes {tipo.lower()} {ej}"},
            "resultado": {"medida": f"resultado_{s}", "esperado": resultado, "etiqueta": f"Resultado {tipo.lower()} {ej}"},
            "margen": {"medida": f"margen_{s}", "esperado": round(float(margen), 6), "etiqueta": f"Margen {tipo.lower()} {ej}", "tolerancia": 0.0001},
        }
        for concepto, c in base.items():
            cifra = {
                "id": f"{concepto}-{clave.lower()}",
                "etiqueta": c["etiqueta"],
                "medida": c["medida"],
                "filtros": {"ejercicio": [ej]},
                "esperado": c["esperado"],
                "fuente": "pl.v_pl_resumen (agregado por escenario)",
            }
            if c.get("tolerancia") is not None:
                cifra["tolerancia"] = c["tolerancia"]
            control["cifras"].append(cifra)

    # Dos cifras de qa.v_control_*: la reconciliación contra el P&L oficial y el
    # cuadre entre las dos tablas de hechos, ambas en cero (base sana).
    control["cifras"].append({
        "id": "reconciliacion-ingresos-real-2026",
        "etiqueta": "Ingresos del modelo reconciliados contra el P&L oficial (real 2026)",
        "medida": "ingresos_real",
        "filtros": {"ejercicio": ["2026"]},
        "esperado": round(float(datos["oficial_ingresos_r2026"]), 2),
        "fuente": "qa.v_control_reconciliacion_ingresos (0 filas: cuadra) · qa.control_reconciliacion",
    })
    control["cifras"].append({
        "id": "cuadre-hechos-resultado-real-2026",
        "etiqueta": "Resultado del detalle de apuntes, cuadre de hechos (real 2026)",
        "medida": "resultado_real",
        "filtros": {"ejercicio": ["2026"]},
        "esperado": round(float(datos["detalle_resultado_r2026"]), 2),
        "fuente": "qa.v_control_cuadre_hechos (0 filas: cuadra) · core.fact_resultado",
    })

    return {
        "contrato": "tablero-modelo/1",
        "meta": {
            "slug": SLUG,
            "titulo": "P&L por centros de coste y ejecución presupuestaria",
            "empresa_ficticia": EMPRESA_FICTICIA,
            "sector": SECTOR,
            "corte": "2026-12-31",
            "moneda": {"codigo": "PEN", "simbolo": "S/"},
            "origen": {
                "script": "PL-sap-costes/scripts/exportar_web.py",
                "fuente": "Vistas pl.* y core.* de SQL Server (finanzas_pl), datos simulados",
                "fecha": fecha_origen,
            },
            "notas": "Los costes van con signo negativo: el resultado es la suma de las ocho líneas del P&L. Datos simulados.",
        },
        "dimensiones": datos["dimensiones"],
        "tablas": {
            "pl": {
                "descripcion": "P&L mensual por línea y área (S/), real y presupuesto firmados.",
                "columnas": ["ejercicio", "mes", "linea", "area", "real", "ppto"],
                "filas": datos["filas_pl"],
            },
            "centros": {
                "descripcion": "Ingreso, coste y resultado por centro de coste y ejercicio (S/).",
                "columnas": ["ejercicio", "centro", "area", "ingreso_real", "ingreso_ppto", "coste_real", "coste_ppto", "resultado_real", "resultado_ppto"],
                "filas": datos["filas_centros"],
            },
        },
        "medidas": medidas,
        "control": control,
    }


def serializar(obj: dict[str, Any]) -> str:
    """JSON legible: estructura indentada y cada fila de datos en una sola línea."""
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


def main(argv: list[str] | None = None) -> int:
    configurar()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    parser.add_argument("--fecha", default=date.today().isoformat(), help="fecha que se anota en meta.origen")
    parser.add_argument("--comprobar", action="store_true", help="no escribe: falla si el JSON en disco no coincide con la base")
    args = parser.parse_args(argv)

    with conectar(ConfigSqlServer.desde_entorno()) as conn:
        cur = conn.cursor()
        fallan = controles_del_esquema(cur)
        if fallan:
            log.error("el modelo descuadra y no se exporta: %s", "; ".join(fallan))
            return 1
        datos = recoger(cur)

    modelo = construir(datos, args.fecha)
    texto = serializar(modelo)

    if args.comprobar:
        if not args.salida.is_file():
            log.error("no existe %s: ejecutar sin --comprobar para generarlo", args.salida)
            return 1
        en_disco = json.loads(args.salida.read_text(encoding="utf-8"))
        fecha_guardada = en_disco.get("meta", {}).get("origen", {}).get("fecha", "")
        if serializar(construir(datos, fecha_guardada)) != args.salida.read_text(encoding="utf-8"):
            log.error("%s no coincide con la base: regenerar antes de publicar", args.salida.name)
            return 1
        log.info("%s coincide con la base", args.salida.name)
        return 0

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(texto, encoding="utf-8", newline="\n")
    tam = args.salida.stat().st_size
    filas = sum(len(t["filas"]) for t in modelo["tablas"].values())
    log.info(
        "escrito %s: %d filas, %.0f KB, %d cifras de control",
        args.salida,
        filas,
        tam / 1024,
        len(modelo["control"]["cifras"]),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
