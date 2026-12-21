"""Genera los datos de prueba del tablero de ejemplo (contrato tablero-modelo/1).

Escribe docs/datos/_ejemplo/modelo.json: una empresa inventada (Compañía Ejemplo
S.A.C.), con un P&L mensual por unidad, la venta por cliente y el avance semanal
de un portafolio de iniciativas. No sale de ningún proyecto real.

Las cifras del bloque `control` se calculan aquí con Python, sin pasar por el
motor del tablero: así `herramientas/verificar_tablero.js` comprueba de verdad
que el motor (JavaScript) llega a las mismas cifras.

    python herramientas/datos_ejemplo.py

Semilla fija: el archivo sale igual en cada ejecución (salvo meta.origen.fecha).
"""

from __future__ import annotations

import argparse
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "datos" / "_ejemplo" / "modelo.json"

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"]

UNIDADES = [
    ("NOR", "Norte", 1_900_000, 0.965),
    ("CEN", "Centro", 2_600_000, 1.018),
    ("SUR", "Sur", 1_500_000, 0.905),
    ("ORI", "Oriente", 900_000, 0.948),
]

LINEAS = [
    ("ING", "Ingresos", "Ingresos"),
    ("CMV", "Costo de ventas", "Costo ventas"),
    ("PER", "Personal", "Personal"),
    ("LOG", "Logística y fletes", "Logística"),
    ("COM", "Comercial y marketing", "Comercial"),
    ("GAD", "Gastos administrativos", "Administración"),
    ("OTR", "Otros resultados", "Otros"),
]

INICIATIVAS = [
    ("I01", "Nuevo almacén regional", "SUR"),
    ("I02", "Ruteo dinámico de flota", "NOR"),
    ("I03", "Portal de autoservicio", "CEN"),
    ("I04", "Reducción de mermas", "CEN"),
    ("I05", "Facturación electrónica", "ORI"),
    ("I06", "CRM comercial", "NOR"),
    ("I07", "Tablero de costos", "SUR"),
    ("I08", "Renegociación de fletes", "ORI"),
]


def redondear(x: float, d: int = 2) -> float:
    return round(x + 0.0, d)


def generar(fecha_origen: str) -> dict:
    rnd = random.Random(2026)

    meses = [f"2026-{m:02d}" for m in range(1, 12)]
    semanas = [date(2026, 7, 6) + timedelta(weeks=i) for i in range(20)]

    # --- Dimensiones -------------------------------------------------------
    dimensiones = {
        "mes": {
            "etiqueta": "Mes",
            "tipo": "tiempo",
            "valores": [
                {"id": m, "nombre": f"{MESES_CORTOS[int(m[5:]) - 1]} {m[:4]}", "corto": MESES_CORTOS[int(m[5:]) - 1]}
                for m in meses
            ],
        },
        "unidad": {
            "etiqueta": "Unidad de negocio",
            "valores": [{"id": u, "nombre": n} for u, n, _, _ in UNIDADES],
        },
        "linea": {
            "etiqueta": "Línea del P&L",
            "valores": [{"id": i, "nombre": n, "corto": c} for i, n, c in LINEAS],
        },
        "cliente": {"etiqueta": "Cliente", "valores": []},
        "semana": {
            "etiqueta": "Semana de corte",
            "tipo": "tiempo",
            "valores": [
                {"id": s.isoformat(), "nombre": f"{s.day} {MESES_CORTOS[s.month - 1]} {s.year}", "corto": f"{s.day} {MESES_CORTOS[s.month - 1]}"}
                for s in semanas
            ],
        },
        "iniciativa": {
            "etiqueta": "Iniciativa",
            "valores": [{"id": i, "nombre": n} for i, n, _ in INICIATIVAS],
        },
    }

    # --- Clientes: seis por unidad, con pesos de cola larga ----------------
    clientes = []
    n = 1
    for u, _, _, _ in UNIDADES:
        for k in range(6):
            clientes.append((f"C{n:02d}", f"Cliente {n:02d}", u, 1.0 / (k + 1) ** 1.15 * rnd.uniform(0.8, 1.2)))
            n += 1
    dimensiones["cliente"]["valores"] = [{"id": c, "nombre": nom} for c, nom, _, _ in clientes]

    # --- Venta por cliente y P&L --------------------------------------------
    filas_cli = []
    filas_pl = []
    for im, m in enumerate(meses):
        estacional = 1 + 0.07 * math.sin((im - 2) / 11 * 2 * math.pi) + 0.012 * im
        for u, _, base, factor in UNIDADES:
            ppto_venta = base * estacional
            real_venta_obj = ppto_venta * factor * rnd.uniform(0.975, 1.025)
            cli_u = [c for c in clientes if c[2] == u]
            peso_total = sum(c[3] for c in cli_u)
            venta_u = 0.0
            for c, _, _, w in cli_u:
                v = redondear(real_venta_obj * w / peso_total * rnd.uniform(0.93, 1.07))
                venta_u += v
                filas_cli.append([m, u, c, v])
            real_venta = redondear(venta_u)
            anterior_venta = redondear(real_venta / rnd.uniform(1.03, 1.08))

            # Costes con signo negativo (convención del P&L firmado)
            fijo_per = base * 0.095
            fijo_gad = base * 0.055
            ppto = {
                "ING": ppto_venta,
                "CMV": -0.585 * ppto_venta,
                "PER": -fijo_per,
                "LOG": -0.062 * ppto_venta,
                "COM": -0.031 * ppto_venta,
                "GAD": -fijo_gad,
                "OTR": -0.004 * ppto_venta,
            }
            real = {
                "ING": real_venta,
                "CMV": -0.592 * real_venta * rnd.uniform(0.99, 1.01),
                "PER": -fijo_per * rnd.uniform(1.025, 1.06),
                "LOG": -0.066 * real_venta * rnd.uniform(0.98, 1.03),
                "COM": -0.027 * real_venta * rnd.uniform(0.95, 1.05),
                "GAD": -fijo_gad * rnd.uniform(0.97, 1.02),
                "OTR": -0.004 * real_venta + rnd.uniform(-6000, 9000),
            }
            anterior = {k: real[k] * anterior_venta / real_venta * rnd.uniform(0.98, 1.02) for k in real}
            anterior["ING"] = anterior_venta
            for linea, _, _ in LINEAS:
                filas_pl.append([m, u, linea, redondear(real[linea]), redondear(ppto[linea]), redondear(anterior[linea])])

    # --- Avance semanal del portafolio (fotos acumuladas) ------------------
    filas_av = []
    params = {}
    for i, (ini, _, u) in enumerate(INICIATIVAS):
        params[ini] = {
            "u": u,
            "peso": rnd.randint(120, 420),          # días hábiles de la iniciativa
            "centro": rnd.uniform(4, 15),            # semana del 50 % planificado
            "pendiente": rnd.uniform(0.25, 0.45),
            "eficiencia": [0.62, 0.95, 1.02, 0.78, 0.88, 0.71, 0.99, 0.83][i],
            "tareas": rnd.randint(18, 60),
        }
    for s_i, s in enumerate(semanas):
        for ini, _, _ in INICIATIVAS:
            p = params[ini]
            plan = 1 / (1 + math.exp(-p["pendiente"] * (s_i - p["centro"])))
            plan = min(1.0, max(0.0, (plan - 0.02) / 0.96))
            real = min(1.0, plan * p["eficiencia"] * (1 - 0.04 * math.exp(-s_i / 4)))
            brecha = max(0.0, plan - real)
            atrasadas = round(p["tareas"] * brecha * 1.6)
            dias = round(brecha * 95) if atrasadas else 0
            filas_av.append([
                s.isoformat(), p["u"], ini, p["peso"],
                redondear(real * p["peso"], 4), redondear(plan * p["peso"], 4), atrasadas, dias,
            ])

    # --- Cifras de control (calculadas aquí, sin el motor) -----------------
    ing = [f for f in filas_pl if f[2] == "ING"]
    venta_real = sum(f[3] for f in ing)
    resultado_real = sum(f[3] for f in filas_pl)
    resultado_ppto = sum(f[4] for f in filas_pl)
    venta_cliente = sum(f[3] for f in filas_cli)
    venta_norte = sum(f[3] for f in ing if f[1] == "NOR")
    ultima = semanas[-1].isoformat()
    foto = [f for f in filas_av if f[0] == ultima]
    avance_real = sum(f[4] for f in foto) / sum(f[3] for f in foto)
    avance_plan = sum(f[5] for f in foto) / sum(f[3] for f in foto)
    atrasadas = sum(f[6] for f in foto)

    fuente = "Cálculo independiente en herramientas/datos_ejemplo.py (Python, sin el motor)"
    control = {
        "descripcion": "Cifras que el tablero debe reproducir. En un caso real salen de las vistas SQL y del README del proyecto.",
        "tolerancia": 0.01,
        "cifras": [
            {"id": "venta-real", "etiqueta": "Venta real, ene–nov 2026", "medida": "venta_real", "esperado": redondear(venta_real), "fuente": fuente},
            {"id": "venta-cliente", "etiqueta": "Venta por cliente (debe igualar a la del P&L)", "medida": "venta_cliente", "esperado": redondear(venta_real), "fuente": "Cuadre entre tablas: suma de ventas_cliente = ingresos del P&L"},
            {"id": "resultado-real", "etiqueta": "Resultado real, ene–nov 2026", "medida": "resultado_real", "esperado": redondear(resultado_real), "fuente": fuente},
            {"id": "desvio-resultado", "etiqueta": "Desvío del resultado frente al presupuesto", "medida": "impacto", "esperado": redondear(resultado_real - resultado_ppto), "fuente": fuente},
            {"id": "margen-real", "etiqueta": "Margen real", "medida": "margen_real", "esperado": round(resultado_real / venta_real, 6), "tolerancia": 0.00005, "fuente": fuente},
            {"id": "venta-norte", "etiqueta": "Venta real de la unidad Norte", "medida": "venta_real", "filtros": {"unidad": ["NOR"]}, "esperado": redondear(venta_norte), "fuente": fuente},
            {"id": "avance-real", "etiqueta": "Avance real ponderado al último corte", "medida": "avance_real", "esperado": round(avance_real, 6), "tolerancia": 0.00005, "fuente": fuente},
            {"id": "spi", "etiqueta": "SPI al último corte", "medida": "spi", "esperado": round(avance_real / avance_plan, 6), "tolerancia": 0.00005, "fuente": fuente},
            {"id": "tareas-atrasadas", "etiqueta": "Tareas atrasadas al último corte", "medida": "tareas_atrasadas", "esperado": atrasadas, "tolerancia": 0, "fuente": fuente},
        ],
    }

    soles_m = {"tipo": "moneda", "escala": "M", "decimales": 1}
    medidas = {
        "venta_real": {"etiqueta": "Venta real", "tipo": "suma", "tabla": "pl", "columna": "real", "filtro": {"linea": ["ING"]}, "formato": soles_m},
        "venta_ppto": {"etiqueta": "Venta presupuestada", "tipo": "suma", "tabla": "pl", "columna": "ppto", "filtro": {"linea": ["ING"]}, "formato": soles_m},
        "venta_anterior": {"etiqueta": "Venta del año anterior", "tipo": "suma", "tabla": "pl", "columna": "anterior", "filtro": {"linea": ["ING"]}, "formato": soles_m},
        "resultado_real": {"etiqueta": "Resultado real", "tipo": "suma", "tabla": "pl", "columna": "real", "formato": soles_m},
        "resultado_ppto": {"etiqueta": "Resultado presupuestado", "tipo": "suma", "tabla": "pl", "columna": "ppto", "formato": soles_m},
        "impacto": {"etiqueta": "Impacto en el resultado", "tipo": "diferencia", "a": "resultado_real", "b": "resultado_ppto", "formato": {"tipo": "moneda", "escala": "M", "decimales": 2}},
        "margen_real": {"etiqueta": "Margen real", "tipo": "cociente", "numerador": "resultado_real", "denominador": "venta_real", "formato": {"tipo": "porcentaje", "decimales": 1}},
        "margen_ppto": {"etiqueta": "Margen presupuestado", "tipo": "cociente", "numerador": "resultado_ppto", "denominador": "venta_ppto", "formato": {"tipo": "porcentaje", "decimales": 1}},
        "cumplimiento_venta": {"etiqueta": "Cumplimiento de venta", "tipo": "cociente", "numerador": "venta_real", "denominador": "venta_ppto", "formato": {"tipo": "porcentaje", "decimales": 1}},
        "venta_cliente": {"etiqueta": "Venta", "tipo": "suma", "tabla": "ventas_cliente", "columna": "venta", "formato": soles_m},
        "clientes_activos": {"etiqueta": "Clientes con venta", "tipo": "conteo_distinto", "tabla": "ventas_cliente", "columna": "cliente", "formato": {"tipo": "numero"}},
        "peso_total": {"etiqueta": "Días hábiles en seguimiento", "tipo": "suma", "tabla": "avance", "columna": "peso", "semiaditiva": "semana", "formato": {"tipo": "numero"}},
        "pond_real": {"etiqueta": "Avance real × días", "tipo": "suma", "tabla": "avance", "columna": "real_pond", "semiaditiva": "semana", "formato": {"tipo": "numero"}},
        "pond_plan": {"etiqueta": "Avance plan × días", "tipo": "suma", "tabla": "avance", "columna": "plan_pond", "semiaditiva": "semana", "formato": {"tipo": "numero"}},
        "avance_real": {"etiqueta": "Avance real", "tipo": "cociente", "numerador": "pond_real", "denominador": "peso_total", "formato": {"tipo": "porcentaje", "decimales": 1}},
        "avance_plan": {"etiqueta": "Avance planificado", "tipo": "cociente", "numerador": "pond_plan", "denominador": "peso_total", "formato": {"tipo": "porcentaje", "decimales": 1}},
        "brecha_avance": {"etiqueta": "Brecha", "tipo": "diferencia", "a": "avance_real", "b": "avance_plan", "formato": {"tipo": "puntos", "decimales": 1}},
        "spi": {"etiqueta": "SPI", "tipo": "cociente", "numerador": "avance_real", "denominador": "avance_plan", "formato": {"tipo": "indice", "decimales": 2}},
        "tareas_atrasadas": {"etiqueta": "Tareas atrasadas", "tipo": "suma", "tabla": "avance", "columna": "atrasadas", "semiaditiva": "semana", "formato": {"tipo": "numero"}},
        "dias_atraso": {"etiqueta": "Días de atraso", "tipo": "maximo", "tabla": "avance", "columna": "dias_atraso", "semiaditiva": "semana", "formato": {"tipo": "numero", "sufijo": "\u00a0d"}},
    }

    return {
        "contrato": "tablero-modelo/1",
        "meta": {
            "slug": "_ejemplo",
            "titulo": "Tablero de ejemplo con datos de prueba",
            "empresa_ficticia": "Compañía Ejemplo S.A.C.",
            "sector": "Distribución",
            "corte": "2026-11-30",
            "moneda": {"codigo": "PEN", "simbolo": "S/"},
            "origen": {
                "script": "sitio/herramientas/datos_ejemplo.py",
                "fuente": "Datos simulados con semilla fija; no provienen de ningún proyecto",
                "fecha": fecha_origen,
            },
            "notas": "Los costes van con signo negativo: el resultado es la suma de todas las líneas del P&L.",
        },
        "dimensiones": dimensiones,
        "tablas": {
            "pl": {"descripcion": "P&L mensual por unidad y línea (S/).", "columnas": ["mes", "unidad", "linea", "real", "ppto", "anterior"], "filas": filas_pl},
            "ventas_cliente": {"descripcion": "Venta real mensual por cliente (S/).", "columnas": ["mes", "unidad", "cliente", "venta"], "filas": filas_cli},
            "avance": {"descripcion": "Foto semanal del avance acumulado por iniciativa.", "columnas": ["semana", "unidad", "iniciativa", "peso", "real_pond", "plan_pond", "atrasadas", "dias_atraso"], "filas": filas_av},
        },
        "medidas": medidas,
        "control": control,
    }


def serializar(obj: dict) -> str:
    """JSON legible: la estructura indentada y cada fila de datos en una sola línea."""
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--fecha", default=date.today().isoformat(), help="fecha que se anota en meta.origen")
    args = ap.parse_args()
    modelo = generar(args.fecha)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(serializar(modelo), encoding="utf-8", newline="\n")
    tam = args.salida.stat().st_size
    filas = sum(len(t["filas"]) for t in modelo["tablas"].values())
    print(f"Escrito {args.salida.relative_to(RAIZ)}: {filas} filas, {tam / 1024:.0f} KB, {len(modelo['control']['cifras'])} cifras de control")


if __name__ == "__main__":
    main()
