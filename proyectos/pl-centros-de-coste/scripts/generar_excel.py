"""Genera el Excel simulado que alimenta el pipeline Excel -> SQL Server -> Power BI.

Todos los importes son simulados, 2025 y 2026. Lo unico que no se simula es el
catalogo de dimensiones (`datos/catalogo/*.csv`: centros, cuentas con su linea
del P&L, escenarios y calendario), pequeno y versionado junto al generador.

El libro tiene siete hojas:

- ``Centros``, ``Cuentas``, ``Escenarios`` y ``Calendario``: las dimensiones.
- ``Resultado``: escenario x mes x centro x cuenta, el hecho comparativo.
- ``Apuntes``: el detalle contable del real (R2025 y R2026); suma al centimo
  lo mismo que ``Resultado`` en esos escenarios.
- ``PL_Oficial``: el P&L mensual por linea oficial que publicaria Control de
  Gestion; cuadra al centimo con ``Resultado``.

Reglas de la simulacion:

- Cada centro tiene un perfil de cuentas: los de unidad de negocio facturan, los
  de servicios solo gastan.
- Estacionalidad mensual en ingresos y costes variables; los costes fijos y la
  depreciacion son casi planos.
- El presupuesto es suave; el real se desvia de el con un sesgo por linea y un
  ruido por centro y mes.
- El presupuesto 2026 parte del real 2025 con crecimiento.
- Todo se calcula en centimos enteros, de modo que los cuadres son exactos.

El resultado es determinista: misma semilla, mismo libro, byte a byte (las
fechas internas del zip y de las propiedades del libro se fijan).

Uso, desde ``proyectos/pl-sap-costes``::

    python scripts/generar_excel.py [--salida RUTA]
"""

from __future__ import annotations

import argparse
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO = RAIZ / "datos" / "catalogo"
SALIDA = RAIZ / "datos" / "fuente_simulada.xlsx"

SEMILLA = 20250101

#: Fecha fija para el zip y las propiedades del libro: sin ella cada ejecucion
#: produciria un binario distinto y git veria un cambio en cada regeneracion.
FECHA_FIJA = (2026, 1, 1, 0, 0, 0)
FECHA_FIJA_ISO = "2026-01-01T00:00:00Z"

ESCENARIOS_REALES = ("R2025", "R2026")

#: Ingresos anuales del presupuesto 2025, en soles.
INGRESOS_P2025 = 76_000_000

#: Peso de cada grupo de cuentas sobre los ingresos del presupuesto 2025
#: (positivo suma, negativo resta). Con estos pesos el margen presupuestado
#: ronda el 9 %.
PESO_GRUPO = {
    "Ingresos": 1.000,
    "Ingresos Diversos": 0.006,
    "Mano de Obra": -0.280,
    "Servicio de terceros": -0.110,
    "Energía operativa": -0.120,
    "Mantenimiento de equipos": -0.045,
    "Mantenimiento Diversos": -0.015,
    "Tasas de operación": -0.025,
    "Otros Gastos Personal": -0.035,
    "Alquileres": -0.030,
    "Seguridad": -0.012,
    "Seguros": -0.018,
    "Suministros": -0.012,
    "Servicios Diversos": -0.020,
    "Servicios de Comunicación": -0.008,
    "Servicios Basicos": -0.008,
    "Gastos de Viaje": -0.006,
    "Publicidad": -0.010,
    "Comisiones": -0.035,
    "Asesorias": -0.010,
    "Atención al cliente": -0.018,
    "Servicio de limpieza": -0.004,
    "Tributos": -0.012,
    "Depreciacion": -0.060,
    "Diferencia de Cambio": -0.002,
    "Gasto Financiero": -0.020,
    "Egresos Diversos": -0.003,
}

#: Grupos cuyo importe sigue el ritmo de la actividad. El resto es fijo.
GRUPOS_VARIABLES = {
    "Ingresos", "Energía operativa", "Tasas de operación", "Comisiones", "Atención al cliente",
    "Mantenimiento de equipos", "Servicio de limpieza", "Servicio de terceros",
}

#: Orden en que se simulan los grupos. Lo fija esta lista y no el nombre: un
#: grupo renombrado conserva su lugar y el libro, sus importes.
ORDEN_SIMULACION = (
    "Alquileres", "Asesorias", "Energía operativa", "Comisiones", "Depreciacion",
    "Diferencia de Cambio", "Egresos Diversos", "Gasto Financiero", "Gastos de Viaje",
    "Ingresos", "Ingresos Diversos", "Mano de Obra", "Mantenimiento Diversos",
    "Mantenimiento de equipos", "Otros Gastos Personal", "Tasas de operación", "Publicidad",
    "Seguridad", "Seguros", "Atención al cliente", "Servicio de limpieza",
    "Servicio de terceros", "Servicios Basicos", "Servicios Diversos",
    "Servicios de Comunicación", "Suministros", "Tributos",
)

#: Indice mensual de actividad: verano (enero y febrero), vacaciones de julio y
#: diciembre por encima de la media; mayo y junio, los meses flojos.
ESTACIONALIDAD = np.array(
    [1.09, 1.04, 0.95, 0.97, 0.93, 0.92, 1.07, 1.02, 0.95, 0.98, 0.99, 1.09]
)
ESTACIONALIDAD = ESTACIONALIDAD / ESTACIONALIDAD.mean()

#: Crecimiento del presupuesto 2026 sobre el real 2025: mas ventas y un plan de
#: eficiencia en los costes fijos, para recuperar el margen perdido en 2025.
CRECIMIENTO_2026 = {"ingreso": 0.090, "variable": 0.030, "fijo": -0.030, "depreciacion": 0.020}

#: Sesgo del real frente al presupuesto por ejercicio: el 2025 vende menos de lo
#: previsto y gasta algo mas; el 2026 se acerca al presupuesto.
SESGO_REAL = {
    2025: {"ingreso": -0.055, "variable": -0.020, "fijo": 0.030},
    2026: {"ingreso": -0.025, "variable": -0.015, "fijo": 0.010},
}

#: Volumen objetivo de apuntes por ejercicio real (decision D3).
APUNTES_POR_ANIO = 50_000

#: Lineas del P&L oficial, con la misma regla que la columna calculada
#: Cuenta[Orden Linea Oficial] del modelo de Power BI.
LINEAS_OFICIALES = {
    1: "Ingresos",
    2: "Costos Ventas",
    3: "Gastos Administración/Ventas",
    4: "Depreciacion",
    5: "I/E. Excepcionales",
    6: "I/E. Financieros",
    7: "Tipo de Cambio",
}

#: Origen contable de los apuntes segun el grupo de la cuenta:
#: (origen_tipo, origen_detalle, transaccion_sap, tipo_contrapartida).
ORIGEN_POR_GRUPO = {
    "Ingresos": ("V.01", "Facturacion de ventas", "VF01", "Cliente"),
    "Ingresos Diversos": ("V.02", "Otros ingresos", "FB70", "Cliente"),
    "Mano de Obra": ("N.01", "Planilla", "PC00", "Cuenta de mayor"),
    "Otros Gastos Personal": ("N.01", "Planilla", "PC00", "Cuenta de mayor"),
    "Depreciacion": ("A.01", "Amortizacion de activos", "AFAB", "Activo fijo"),
    "Gasto Financiero": ("T.01", "Tesoreria", "FF67", "Banco"),
    "Diferencia de Cambio": ("T.02", "Valoracion de moneda extranjera", "FAGL_FCV", "Cuenta de mayor"),
}
ORIGEN_PROVEEDOR = ("F.01", "Factura de proveedor", "MIRO", "Proveedor")
ORIGEN_MANUAL = ("M.01", "Asiento manual", "FB50", "Cuenta de mayor")
ORIGEN_REPARTO = ("R.01", "Reparto de costes", "KB11N", "Centro de coste")


# --------------------------------------------------------------------------- #
# Catalogo
# --------------------------------------------------------------------------- #


#: Tipos de las columnas que no son texto; el resto se lee como cadena.
_TIPOS_CATALOGO = {
    "cuenta": {"es_ingreso": "bool", "orden_pl": "int16"},
    "escenario": {"ejercicio": "int64",
                  "periodos_cubiertos": "int64", "orden_escenario": "int64"},
    "tiempo": {"fecha_clave": "int32", "ejercicio": "int64", "periodo": "int64",
               "trimestre": "int8"},
}


def leer_catalogo(carpeta: Path = CATALOGO) -> dict[str, pd.DataFrame]:
    """Lee las cuatro dimensiones del catalogo versionado."""
    catalogo = {}
    for nombre in ("centro", "cuenta", "escenario", "tiempo"):
        ruta = carpeta / f"{nombre}.csv"
        columnas = pd.read_csv(ruta, nrows=0).columns
        tipos = _TIPOS_CATALOGO.get(nombre, {})
        catalogo[nombre] = pd.read_csv(
            ruta, encoding="utf-8", keep_default_na=False,
            dtype={c: tipos.get(c, "string") for c in columnas},
        )
    return catalogo


def orden_linea_oficial(grupo: str, clase: object) -> int:
    """Linea oficial de una cuenta: la regla de Cuenta[Orden Linea Oficial]."""
    if grupo == "Ingresos":
        return 1
    if grupo in ("Ingresos Diversos", "Egresos Diversos"):
        return 5
    if grupo == "Depreciacion":
        return 4
    if grupo == "Gasto Financiero":
        return 6
    if grupo == "Diferencia de Cambio":
        return 7
    if clase == "COSTO":
        return 2
    return 3


def _naturaleza(grupo: str) -> str:
    if grupo in ("Ingresos", "Ingresos Diversos"):
        return "ingreso"
    if grupo == "Depreciacion":
        return "depreciacion"
    return "variable" if grupo in GRUPOS_VARIABLES else "fijo"


# --------------------------------------------------------------------------- #
# Simulacion
# --------------------------------------------------------------------------- #


def _perfil_centros(centros: pd.DataFrame, cuentas: pd.DataFrame,
                    rng: np.random.Generator) -> pd.DataFrame:
    """Que cuentas usa cada centro y con que peso dentro de su grupo.

    Los centros de unidad de negocio y de la red de sucursales facturan y cargan
    casi todos los grupos; los de servicios no facturan y cargan sobre todo
    gastos de estructura.
    """
    grupos = cuentas.groupby("grupo", observed=True)["cuenta_codigo"].apply(list).to_dict()
    sin_peso = set(grupos) - set(PESO_GRUPO)
    if sin_peso:
        raise ValueError(f"Grupos del catalogo sin peso en PESO_GRUPO: {sorted(sin_peso)}")
    sin_orden = set(grupos) - set(ORDEN_SIMULACION)
    if sin_orden:
        raise ValueError(f"Grupos del catalogo fuera de ORDEN_SIMULACION: {sorted(sin_orden)}")
    grupos = {grupo: grupos[grupo] for grupo in ORDEN_SIMULACION if grupo in grupos}
    filas = []
    for centro in centros.itertuples(index=False):
        factura = centro.ambito != "Servicios"
        tamano = rng.lognormal(mean=0.0, sigma=0.7)
        for grupo, codigos in grupos.items():
            if grupo == "Ingresos":
                prob = 1.0 if factura else 0.0
            elif grupo in GRUPOS_VARIABLES:
                prob = 0.65 if factura else 0.10
            elif grupo in ("Depreciacion", "Gasto Financiero", "Diferencia de Cambio"):
                prob = 0.35 if factura else 0.60
            else:
                prob = 0.30
            if rng.random() >= prob:
                continue
            n = min(len(codigos), 1 + rng.poisson(0.3))
            elegidas = rng.choice(codigos, size=n, replace=False)
            pesos = rng.dirichlet(np.ones(n)) * tamano
            for codigo, peso in zip(elegidas, pesos, strict=False):
                filas.append((centro.ceco_codigo, codigo, grupo, peso))
    perfil = pd.DataFrame(filas, columns=["ceco_codigo", "cuenta_codigo", "grupo", "peso"])
    # Cada grupo se reparte entre sus pares centro-cuenta en proporcion al peso.
    perfil["peso"] = perfil["peso"] / perfil.groupby("grupo")["peso"].transform("sum")
    perfil["naturaleza"] = perfil["grupo"].map(_naturaleza)
    return perfil


def _patron_mensual(naturaleza: str) -> np.ndarray:
    if naturaleza in ("ingreso", "variable"):
        return ESTACIONALIDAD
    if naturaleza == "fijo":
        return 0.85 + 0.15 * ESTACIONALIDAD
    return np.ones(12)


def _a_centimos(valores: np.ndarray) -> np.ndarray:
    return np.rint(valores * 100).astype(np.int64)


def simular_resultado(catalogo: dict[str, pd.DataFrame],
                      rng: np.random.Generator) -> pd.DataFrame:
    """Hecho comparativo en centimos: escenario x mes x centro x cuenta."""
    perfil = _perfil_centros(catalogo["centro"], catalogo["cuenta"], rng)
    signo = np.sign(perfil["grupo"].map(PESO_GRUPO).to_numpy())
    anual_p2025 = np.abs(perfil["grupo"].map(PESO_GRUPO).to_numpy()) * INGRESOS_P2025 * perfil["peso"].to_numpy()
    patrones = np.vstack([_patron_mensual(n) for n in perfil["naturaleza"]]) / 12.0
    naturaleza = perfil["naturaleza"].to_numpy()
    n_pares = len(perfil)

    def presupuesto(anual: np.ndarray) -> np.ndarray:
        ruido = rng.normal(0.0, 0.01, size=(n_pares, 12))
        return anual[:, None] * patrones * (1 + ruido)

    def real(ppto: np.ndarray, ejercicio: int) -> np.ndarray:
        sesgo = np.array([SESGO_REAL[ejercicio].get(n, SESGO_REAL[ejercicio]["fijo"])
                          if n != "depreciacion" else 0.0 for n in naturaleza])
        desvio_par = rng.normal(0.0, 0.06, size=n_pares)
        ruido_mes = rng.normal(0.0, 0.05, size=(n_pares, 12))
        valores = ppto * (1 + sesgo + desvio_par)[:, None] * (1 + ruido_mes)
        # Algun mes sin apuntes en un par centro-cuenta, como en un real de verdad.
        valores[rng.random(size=(n_pares, 12)) < 0.02] = 0.0
        return valores

    p2025 = presupuesto(anual_p2025)
    r2025 = real(p2025, 2025)
    crecimiento = np.array([CRECIMIENTO_2026[n] for n in naturaleza])
    p2026 = presupuesto(r2025.sum(axis=1) * (1 + crecimiento))
    r2026 = real(p2026, 2026)

    # La diferencia de cambio cambia de signo segun el mes.
    es_cambio = (perfil["grupo"] == "Diferencia de Cambio").to_numpy()
    signos = np.repeat(signo[:, None], 12, axis=1).astype(float)
    signos[es_cambio] = rng.choice([-1.0, 1.0], size=(es_cambio.sum(), 12), p=[0.6, 0.4])

    tiempo = catalogo["tiempo"]
    bloques = []
    for clave, ejercicio, matriz in (("P2025", 2025, p2025), ("R2025", 2025, r2025),
                                     ("P2026", 2026, p2026), ("R2026", 2026, r2026)):
        centimos = _a_centimos(matriz * signos)
        fechas = tiempo.loc[tiempo["ejercicio"] == ejercicio].sort_values("periodo")["fecha_clave"].to_numpy()
        bloque = pd.DataFrame({
            "escenario_clave": clave,
            "fecha_clave": np.tile(fechas, n_pares),
            "ejercicio": ejercicio,
            "periodo": np.tile(np.arange(1, 13), n_pares),
            "ceco_codigo": np.repeat(perfil["ceco_codigo"].to_numpy(), 12),
            "cuenta_codigo": np.repeat(perfil["cuenta_codigo"].to_numpy(), 12),
            "importe_centimos": centimos.ravel(),
        })
        bloques.append(bloque[bloque["importe_centimos"] != 0])
    resultado = pd.concat(bloques, ignore_index=True)
    return resultado.sort_values(
        ["escenario_clave", "fecha_clave", "ceco_codigo", "cuenta_codigo"],
        key=lambda s: s.map({"P2025": 0, "R2025": 1, "P2026": 2, "R2026": 3}) if s.name == "escenario_clave" else s,
    ).reset_index(drop=True)


def _repartir(total: int, partes: int, rng: np.random.Generator) -> np.ndarray:
    """Divide un importe en centimos en `partes` del mismo signo que suman exacto."""
    if partes == 1:
        return np.array([total], dtype=np.int64)
    pesos = rng.dirichlet(np.full(partes, 1.5))
    trozos = np.floor(pesos * abs(total)).astype(np.int64)
    trozos[-1] += abs(total) - trozos.sum()
    return np.sign(total) * trozos


def simular_apuntes(resultado: pd.DataFrame, cuentas: pd.DataFrame,
                    rng: np.random.Generator) -> pd.DataFrame:
    """Detalle contable del real: cada celda de Resultado se parte en apuntes.

    El numero de apuntes por celda crece con el importe, calibrado para unos
    `APUNTES_POR_ANIO` por ejercicio. Una parte de las celdas de coste lleva
    ademas un par cargo-anulacion (marca_reverso), que se compensa y no altera
    la suma. Las celdas de ingresos no tienen anulaciones.
    """
    grupo_de = cuentas.set_index("cuenta_codigo")["grupo"].astype(str).to_dict()
    filas = []
    for clave in ESCENARIOS_REALES:
        celdas = resultado[resultado["escenario_clave"] == clave]
        magnitud = np.sqrt(np.abs(celdas["importe_centimos"].to_numpy(dtype=float)))
        reversos = 0.10 * len(celdas) * 2  # apuntes que aportaran los pares de anulacion
        objetivo = APUNTES_POR_ANIO - len(celdas) - reversos
        extra = rng.poisson(magnitud / magnitud.sum() * max(objetivo, 0))
        for celda, n_extra in zip(celdas.itertuples(index=False), extra, strict=False):
            grupo = grupo_de[celda.cuenta_codigo]
            importes = list(_repartir(int(celda.importe_centimos), 1 + int(n_extra), rng))
            marcas = [False] * len(importes)
            if grupo != "Ingresos" and grupo != "Ingresos Diversos" and rng.random() < 0.10:
                anulado = int(abs(importes[0]) * rng.uniform(0.2, 1.0)) or 1
                importes += [-anulado, anulado]
                marcas += [True, True]
            for importe, marca in zip(importes, marcas, strict=False):
                filas.append((clave, celda.fecha_clave, celda.ejercicio, celda.periodo,
                              celda.ceco_codigo, celda.cuenta_codigo, grupo, importe, marca))
    apuntes = pd.DataFrame(filas, columns=[
        "escenario_clave", "fecha_clave", "ejercicio", "periodo", "ceco_codigo",
        "cuenta_codigo", "grupo", "importe_centimos", "marca_reverso",
    ])

    n = len(apuntes)
    fin_mes = pd.to_datetime(apuntes["fecha_clave"].astype(str), format="%Y%m") + pd.offsets.MonthEnd(0)
    dias_antes = rng.integers(0, 28, size=n)
    apuntes["fecha_contable"] = (fin_mes - pd.to_timedelta(dias_antes, unit="D")).dt.date
    apuntes["fecha_documento"] = (pd.to_datetime(apuntes["fecha_contable"])
                                  - pd.to_timedelta(rng.integers(0, 15, size=n), unit="D")).dt.date

    origen = []
    azar = rng.random(size=n)
    for grupo, a in zip(apuntes["grupo"], azar, strict=False):
        if grupo in ORIGEN_POR_GRUPO:
            origen.append(ORIGEN_POR_GRUPO[grupo])
        elif a < 0.70:
            origen.append(ORIGEN_PROVEEDOR)
        elif a < 0.88:
            origen.append(ORIGEN_REPARTO)
        else:
            origen.append(ORIGEN_MANUAL)
    origen = pd.DataFrame(origen, columns=["origen_tipo", "origen_detalle", "transaccion_sap", "tipo_contrapartida"])
    apuntes = pd.concat([apuntes, origen], axis=1)

    # En los repartos el coste llega desde otro centro y otra cuenta de origen.
    centros = np.array(sorted(resultado["ceco_codigo"].unique()))
    es_reparto = (apuntes["origen_tipo"] == "R.01").to_numpy()
    origen_centro = apuntes["ceco_codigo"].to_numpy(dtype=object).copy()
    origen_centro[es_reparto] = rng.choice(centros, size=es_reparto.sum())
    apuntes["ceco_origen_codigo"] = [c.replace("CC-", "CO-") for c in origen_centro]
    apuntes["cuenta_origen_codigo"] = np.where(
        es_reparto, "61" + apuntes["cuenta_codigo"].str[2:], apuntes["cuenta_codigo"]
    )

    apuntes = apuntes.sort_values(["escenario_clave", "fecha_clave", "fecha_contable", "ceco_codigo",
                                   "cuenta_codigo"], kind="stable").reset_index(drop=True)
    apuntes.insert(0, "apunte_id", np.arange(1, len(apuntes) + 1))
    # Un documento agrupa los apuntes del mismo dia, centro y origen.
    claves_doc = apuntes[["fecha_contable", "ceco_codigo", "origen_tipo"]].astype(str).agg("|".join, axis=1)
    apuntes.insert(1, "documento_id", (5_000_000_000 + pd.factorize(claves_doc)[0]).astype(str))
    return apuntes.drop(columns="grupo")


def pl_oficial(resultado: pd.DataFrame, cuentas: pd.DataFrame) -> pd.DataFrame:
    """P&L mensual por linea oficial, la maqueta que publica Control de Gestion."""
    orden = {c.cuenta_codigo: orden_linea_oficial(str(c.grupo), c.clase_costo_gasto)
             for c in cuentas.itertuples(index=False)}
    datos = resultado.assign(orden_linea=resultado["cuenta_codigo"].map(orden))
    pl = (datos.groupby(["escenario_clave", "ejercicio", "periodo", "fecha_clave", "orden_linea"])
          ["importe_centimos"].sum().reset_index())
    # Todas las lineas en todos los meses, aunque alguna salga en cero.
    rejilla = (pl[["escenario_clave", "ejercicio", "periodo", "fecha_clave"]].drop_duplicates()
               .merge(pd.DataFrame({"orden_linea": list(LINEAS_OFICIALES)}), how="cross"))
    pl = rejilla.merge(pl, how="left").fillna({"importe_centimos": 0})
    pl["importe_centimos"] = pl["importe_centimos"].astype(np.int64)
    pl.insert(5, "linea", pl["orden_linea"].map(LINEAS_OFICIALES))
    orden_esc = {"P2025": 0, "R2025": 1, "P2026": 2, "R2026": 3}
    return pl.sort_values(["escenario_clave", "periodo", "orden_linea"],
                          key=lambda s: s.map(orden_esc) if s.name == "escenario_clave" else s
                          ).reset_index(drop=True)


def construir_hojas(catalogo: dict[str, pd.DataFrame] | None = None,
                    semilla: int = SEMILLA) -> dict[str, pd.DataFrame]:
    """Todas las hojas del libro, con los importes ya en soles."""
    catalogo = catalogo or leer_catalogo()
    rng = np.random.default_rng(semilla)

    centros = catalogo["centro"].astype(object).sort_values("ceco_codigo").reset_index(drop=True)
    cuentas = catalogo["cuenta"].copy()
    cuentas = cuentas.astype({c: object for c in cuentas.columns if c not in ("es_ingreso", "orden_pl")})
    cuentas = cuentas.sort_values("cuenta_codigo").reset_index(drop=True)

    escenarios = catalogo["escenario"].copy()
    # Decision D2: los cuatro escenarios con doce meses.
    escenarios["periodos_cubiertos"] = 12
    escenarios = escenarios.sort_values("orden_escenario").reset_index(drop=True)

    calendario = catalogo["tiempo"].copy().sort_values("fecha_clave").reset_index(drop=True)
    for col in ("mes_inicio", "mes_fin"):
        calendario[col] = pd.to_datetime(calendario[col]).dt.date

    resultado = simular_resultado({**catalogo, "centro": centros}, rng)
    apuntes = simular_apuntes(resultado, cuentas, rng)
    pl = pl_oficial(resultado, cuentas)

    def a_soles(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.insert(df.columns.get_loc("importe_centimos"), "importe", df["importe_centimos"] / 100)
        return df.drop(columns="importe_centimos")

    return {
        "Centros": centros,
        "Cuentas": cuentas,
        "Escenarios": escenarios,
        "Calendario": calendario,
        "Resultado": a_soles(resultado),
        "Apuntes": a_soles(apuntes),
        "PL_Oficial": a_soles(pl),
    }


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #


def _fijar_binario(ruta: Path) -> None:
    """Reescribe el zip con fechas fijas para que el binario sea reproducible."""
    with zipfile.ZipFile(ruta) as origen:
        entradas = [(info, origen.read(info.filename)) for info in origen.infolist()]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as destino:
        for info, datos in entradas:
            if info.filename == "docProps/core.xml":
                texto = datos.decode("utf-8")
                texto = re.sub(r"(<dcterms:(?:created|modified)[^>]*>)[^<]*(<)",
                               rf"\g<1>{FECHA_FIJA_ISO}\g<2>", texto)
                datos = texto.encode("utf-8")
            nueva = zipfile.ZipInfo(info.filename, date_time=FECHA_FIJA)
            nueva.compress_type = zipfile.ZIP_DEFLATED
            nueva.external_attr = 0o600 << 16
            destino.writestr(nueva, datos)
    ruta.write_bytes(buffer.getvalue())


def escribir_excel(hojas: dict[str, pd.DataFrame], ruta: Path = SALIDA) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(ruta, engine="openpyxl") as writer:
        writer.book.properties.creator = "generar_excel.py"
        for nombre, df in hojas.items():
            df.to_excel(writer, sheet_name=nombre, index=False)
            writer.sheets[nombre].freeze_panes = "A2"
    _fijar_binario(ruta)
    return ruta


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=SALIDA)
    parser.add_argument("--semilla", type=int, default=SEMILLA)
    args = parser.parse_args(argv)

    hojas = construir_hojas(semilla=args.semilla)
    ruta = escribir_excel(hojas, args.salida)
    print(f"Escrito {ruta} ({ruta.stat().st_size / 1e6:.1f} MB)")
    for nombre, df in hojas.items():
        print(f"  {nombre:<11} {len(df):>8,} filas")
    res = hojas["Resultado"]
    cuentas = hojas["Cuentas"].set_index("cuenta_codigo")["grupo"]
    res = res.assign(es_ingreso=res["cuenta_codigo"].map(cuentas).eq("Ingresos"))
    resumen = res.groupby("escenario_clave", sort=False).apply(
        lambda d: pd.Series({
            "ingresos": d.loc[d["es_ingreso"], "importe"].sum(),
            "resultado": d["importe"].sum(),
        }), include_groups=False)
    resumen["margen_%"] = 100 * resumen["resultado"] / resumen["ingresos"]
    print(resumen.round(2).to_string())


if __name__ == "__main__":
    main()
