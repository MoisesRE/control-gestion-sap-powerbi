"""Pruebas del Excel simulado que alimenta el pipeline Excel -> SQL Server -> Power BI.

Fijan los cuadres de los que depende el informe -- los apuntes suman el real y
el P&L oficial cuadra con el resultado -- y que el libro versionado es
exactamente el que produce el generador con su semilla. Todos los importes se
comparan en centimos enteros, de modo que "cuadra" significa al centimo.

Corren sin base de datos. La generacion en memoria tarda unos segundos y se
hace una vez por modulo; la escritura del libro, que es lo lento, solo la hace
la prueba del binario.
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / "scripts" / "generar_excel.py"

ESCENARIOS = ["P2025", "R2025", "P2026", "R2026"]
REALES = ["R2025", "R2026"]
HOJAS = ["Centros", "Cuentas", "Escenarios", "Calendario", "Resultado", "Apuntes", "PL_Oficial"]
CELDA = ["escenario_clave", "fecha_clave", "ceco_codigo", "cuenta_codigo"]


def _cargar_generador():
    spec = importlib.util.spec_from_file_location("generar_excel", SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


gen = _cargar_generador()


def _centimos(serie: pd.Series) -> pd.Series:
    return np.rint(serie * 100).astype(np.int64)


@pytest.fixture(scope="module")
def hojas() -> dict[str, pd.DataFrame]:
    return gen.construir_hojas()


@pytest.fixture(scope="module")
def resultado(hojas) -> pd.DataFrame:
    return hojas["Resultado"].assign(centimos=lambda d: _centimos(d["importe"]))


# --------------------------------------------------------------------------- #
# Estructura
# --------------------------------------------------------------------------- #


def test_el_libro_tiene_las_siete_hojas(hojas):
    assert list(hojas) == HOJAS


def test_doce_meses_por_escenario(hojas, resultado):
    meses = resultado.groupby("escenario_clave")["periodo"].nunique()
    assert meses.to_dict() == dict.fromkeys(ESCENARIOS, 12)

    pl_meses = hojas["PL_Oficial"].groupby("escenario_clave")["periodo"].nunique()
    assert pl_meses.to_dict() == dict.fromkeys(ESCENARIOS, 12)

    escenarios = hojas["Escenarios"].set_index("escenario_clave")
    assert escenarios.index.tolist() == ESCENARIOS
    assert (escenarios["periodos_cubiertos"] == 12).all()


def test_la_clave_de_periodo_es_coherente(resultado):
    assert (resultado["fecha_clave"] == resultado["ejercicio"] * 100 + resultado["periodo"]).all()
    ejercicio = resultado["escenario_clave"].str[1:].astype(int)
    assert (resultado["ejercicio"] == ejercicio).all()


def test_resultado_tiene_una_fila_por_celda_y_sin_ceros(resultado):
    assert not resultado.duplicated(CELDA).any()
    assert (resultado["centimos"] != 0).all()


def test_los_hechos_solo_usan_codigos_del_catalogo(hojas, resultado):
    centros = set(hojas["Centros"]["ceco_codigo"])
    cuentas = set(hojas["Cuentas"]["cuenta_codigo"])
    fechas = set(hojas["Calendario"]["fecha_clave"])
    for hecho in (resultado, hojas["Apuntes"]):
        assert set(hecho["ceco_codigo"]) <= centros
        assert set(hecho["cuenta_codigo"]) <= cuentas
        assert set(hecho["fecha_clave"]) <= fechas


# --------------------------------------------------------------------------- #
# Cuadres
# --------------------------------------------------------------------------- #


def test_los_apuntes_suman_exactamente_el_resultado_real(hojas, resultado):
    apuntes = hojas["Apuntes"].assign(centimos=lambda d: _centimos(d["importe"]))
    assert sorted(apuntes["escenario_clave"].unique()) == REALES

    detalle = apuntes.groupby(CELDA)["centimos"].sum()
    real = resultado[resultado["escenario_clave"].isin(REALES)].set_index(CELDA)["centimos"]
    comparado = pd.concat({"detalle": detalle, "real": real}, axis=1).fillna(0)
    descuadres = comparado[comparado["detalle"] != comparado["real"]]
    assert descuadres.empty, f"{len(descuadres)} celdas no cuadran:\n{descuadres.head()}"


def test_volumen_de_apuntes_moderado(hojas):
    """Decision D3: unos 50.000 apuntes por ejercicio real."""
    por_anio = hojas["Apuntes"].groupby("escenario_clave").size()
    assert por_anio.between(45_000, 55_000).all(), por_anio.to_dict()
    assert hojas["Apuntes"]["apunte_id"].is_unique


def test_las_anulaciones_no_tocan_ingresos(hojas):
    grupo = hojas["Cuentas"].set_index("cuenta_codigo")["grupo"]
    apuntes = hojas["Apuntes"]
    anulados = apuntes.loc[apuntes["marca_reverso"], "cuenta_codigo"].map(grupo)
    assert not anulados.isin(["Ingresos", "Ingresos Diversos"]).any()
    assert len(anulados) > 0


def test_pl_oficial_cuadra_con_el_resultado(hojas, resultado):
    pl = hojas["PL_Oficial"].assign(centimos=lambda d: _centimos(d["importe"]))
    claves = ["escenario_clave", "fecha_clave"]

    # Las siete lineas en todos los meses, y su suma es el resultado neto.
    assert (pl.groupby(claves).size() == 7).all()
    neto_pl = pl.groupby(claves)["centimos"].sum()
    neto = resultado.groupby(claves)["centimos"].sum()
    pd.testing.assert_series_equal(neto_pl, neto, check_names=False)

    # Y linea a linea, con la regla de Cuenta[Orden Linea Oficial] del modelo.
    cuentas = hojas["Cuentas"]
    orden = {c.cuenta_codigo: gen.orden_linea_oficial(c.grupo, c.clase_costo_gasto)
             for c in cuentas.itertuples(index=False)}
    por_linea = (resultado.assign(orden_linea=resultado["cuenta_codigo"].map(orden))
                 .groupby(claves + ["orden_linea"])["centimos"].sum())
    pl_linea = pl.set_index(claves + ["orden_linea"])["centimos"]
    comparado = pd.concat({"pl": pl_linea, "res": por_linea}, axis=1).fillna(0)
    assert (comparado["pl"] == comparado["res"]).all()


def test_ingresos_oficiales_igualan_el_grupo_ingresos(hojas, resultado):
    """La pagina de reconciliacion compara la linea Ingresos con el grupo Ingresos."""
    grupo = hojas["Cuentas"].set_index("cuenta_codigo")["grupo"]
    ingresos = (resultado[resultado["cuenta_codigo"].map(grupo) == "Ingresos"]
                .groupby(["escenario_clave", "fecha_clave"])["centimos"].sum())
    pl = hojas["PL_Oficial"]
    oficiales = (pl[pl["linea"] == "Ingresos"].assign(c=lambda d: _centimos(d["importe"]))
                 .set_index(["escenario_clave", "fecha_clave"])["c"])
    pd.testing.assert_series_equal(oficiales.sort_index(), ingresos.sort_index(), check_names=False)


# --------------------------------------------------------------------------- #
# Verosimilitud
# --------------------------------------------------------------------------- #


def test_la_simulacion_es_verosimil(hojas, resultado):
    grupo = hojas["Cuentas"].set_index("cuenta_codigo")["grupo"]
    datos = resultado.assign(ingreso=resultado["cuenta_codigo"].map(grupo) == "Ingresos")
    ingresos = datos[datos["ingreso"]].groupby("escenario_clave")["centimos"].sum()
    neto = datos.groupby("escenario_clave")["centimos"].sum()
    margen = neto / ingresos

    # Margen positivo y de un digito o dos bajos en todos los escenarios.
    assert margen.between(0.0, 0.15).all(), margen.to_dict()
    # El real vende menos de lo presupuestado, pero no un disparate.
    for anio in (2025, 2026):
        ejecucion = ingresos[f"R{anio}"] / ingresos[f"P{anio}"]
        assert 0.90 < ejecucion < 1.0
    # El 2026 crece sobre el 2025.
    assert ingresos["R2026"] > ingresos["R2025"]
    # Estacionalidad: enero factura mas que mayo en todos los escenarios.
    mensual = datos[datos["ingreso"]].pivot_table(
        index="escenario_clave", columns="periodo", values="centimos", aggfunc="sum"
    )
    assert (mensual[1] > mensual[5]).all()


# --------------------------------------------------------------------------- #
# Reproducibilidad
# --------------------------------------------------------------------------- #


def test_la_generacion_es_reproducible(hojas):
    otra = gen.construir_hojas()
    for nombre in HOJAS:
        pd.testing.assert_frame_equal(hojas[nombre], otra[nombre], obj=nombre)


def test_otra_semilla_da_otros_importes(hojas):
    otra = gen.construir_hojas(semilla=gen.SEMILLA + 1)
    assert not otra["Resultado"]["importe"].equals(hojas["Resultado"]["importe"])


def test_el_excel_versionado_es_el_que_genera_el_script(hojas, tmp_path):
    """Mismo binario byte a byte: el libro versionado no se ha quedado viejo."""
    if not gen.SALIDA.exists():
        pytest.skip("No hay Excel versionado; ejecuta scripts/generar_excel.py")
    nuevo = gen.escribir_excel(hojas, tmp_path / "fuente_simulada.xlsx")
    assert hashlib.sha256(nuevo.read_bytes()).hexdigest() == \
        hashlib.sha256(gen.SALIDA.read_bytes()).hexdigest()

    libro = load_workbook(gen.SALIDA, read_only=True)
    try:
        assert libro.sheetnames == HOJAS
        for nombre in HOJAS:
            # max_row incluye la cabecera.
            assert libro[nombre].max_row == len(hojas[nombre]) + 1, nombre
    finally:
        libro.close()


def test_el_generador_no_lee_datos_reales():
    """Solo el catalogo de dimensiones: ni el Excel real ni los hechos procesados."""
    fuente = SCRIPT.read_text(encoding="utf-8")
    for prohibido in ("Resultado_Financiero", "data/raw", '"raw"', "fact_resultado",
                      "fact_escenario", "control_reconciliacion"):
        assert prohibido not in fuente, prohibido
