"""Pruebas de la carga del Excel simulado en SQL Server.

Dos bloques:

* Sin base de datos: el troceo del DDL, la conversion de tipos y la coherencia
  entre lo que la carga inserta, lo que el DDL declara y lo que leen las
  particiones del modelo. Corren siempre.
* Con SQL Server: cargan el Excel en una base desechable
  (`finanzas_pl_pruebas`, borrada al terminar) y comprueban cuadres,
  idempotencia, atomicidad y que las consultas de Power BI funcionan tal cual.
  Se saltan si no hay pyodbc, driver o instancia accesible.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from finanzas_etl import carga_sqlserver as cs

RAIZ = Path(__file__).resolve().parents[1]
TABLAS_TMDL = RAIZ / "powerbi" / "ResultadoFinanciero.SemanticModel" / "definition" / "tables"
BASE_PRUEBAS = "finanzas_pl_pruebas"


def _consultas_particiones() -> dict[str, str]:
    consultas = {}
    for tmdl in sorted(TABLAS_TMDL.glob("*.tmdl")):
        encontradas = re.findall(r'\[Query="(.*?)"\]', tmdl.read_text(encoding="utf-8"))
        if encontradas:
            (consultas[tmdl.stem],) = encontradas
    return consultas


def _columnas_de(consulta: str) -> list[str]:
    """Nombres de las columnas de un `select a, b.c, x as y from ...` simple."""
    lista = re.match(r"select\s+(.*?)\s+from\s", consulta, re.IGNORECASE | re.DOTALL).group(1)
    return [re.split(r"\s+as\s+|\.", c.strip(), flags=re.IGNORECASE)[-1] for c in lista.split(",")]


def _ddl() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in cs.scripts_ddl())


# --- Sin base de datos ------------------------------------------------------


def test_lotes_se_parten_por_go_y_sustituyen_variables():
    texto = "CREATE DATABASE [$(BaseDatos)];\nGO\n\n  go ;\nSELECT 'GOTO';\nGO\n"
    assert cs.lotes(texto, {"BaseDatos": "x"}) == ["CREATE DATABASE [x];", "SELECT 'GOTO';"]


def test_una_variable_sin_valor_es_un_error():
    with pytest.raises(KeyError, match="BaseDatos"):
        cs.lotes("CREATE DATABASE [$(BaseDatos)]")


@pytest.mark.parametrize("nombre", ["finanzas]; DROP DATABASE master; --", "a b", "1base", ""])
def test_el_nombre_de_la_base_tiene_que_ser_un_identificador(nombre):
    with pytest.raises(ValueError):
        cs.ConfigSqlServer(base_datos=nombre)


@pytest.mark.parametrize(("respuesta", "opciones", "carga"), [
    ("no", ["--recrear"], False),
    ("", ["--recrear"], False),
    (EOFError, ["--recrear"], False),
    ("finanzas_pl_pruebas", ["--recrear"], True),
    (AssertionError, ["--recrear", "--sin-preguntar"], True),
    (AssertionError, [], True),
])
def test_recrear_pide_el_nombre_de_la_base(monkeypatch, respuesta, opciones, carga):
    llamadas = []

    def contestar(_):
        if isinstance(respuesta, str):
            return respuesta
        raise respuesta

    monkeypatch.setattr("builtins.input", contestar)
    monkeypatch.setattr(cs, "ejecutar", lambda *a, **k: llamadas.append(k["recrear"]))
    monkeypatch.setattr(cs, "_resumen", lambda _: [])
    assert cs.main(["--base", BASE_PRUEBAS, *opciones]) == (0 if carga else 2)
    assert llamadas == ([bool(opciones)] if carga else [])


def test_a_decimal_recupera_el_centimo_y_rechaza_mas_decimales():
    assert cs.a_decimal(0.1 + 0.2) == Decimal("0.30")
    assert cs.a_decimal(-4868750.2) == Decimal("-4868750.20")
    with pytest.raises(ValueError):
        cs.a_decimal(1.005)


def test_filas_convierte_a_tipos_que_pyodbc_enlaza():
    df = pd.DataFrame({
        "texto": pd.Series(["a", None], dtype="str"),
        "entero": pd.Series([1, 2], dtype="int64"),
        "logico": [True, False],
        "importe": [1.1, -2.25],
        "fecha": pd.to_datetime(["2025-01-31", None]),
    })
    assert cs.filas(df, ["texto", "entero", "logico", "importe", "fecha"]) == [
        ("a", 1, True, Decimal("1.10"), date(2025, 1, 31)),
        (None, 2, False, Decimal("-2.25"), None),
    ]
    assert type(cs.filas(df, ["entero"])[0][0]) is int


def test_el_ddl_empieza_por_la_base_y_va_numerado():
    nombres = [p.name for p in cs.scripts_ddl()]
    assert nombres[0] == cs.DDL_BASE_DATOS
    assert nombres == sorted(nombres)


def test_cada_columna_que_se_carga_esta_declarada_en_su_tabla():
    ddl = _ddl()
    for carga in cs.CARGAS:
        cuerpo = re.search(rf"CREATE TABLE {re.escape(carga.tabla)} \((.*?)\n\);", ddl, re.DOTALL)
        assert cuerpo, f"{carga.tabla} no se crea en el DDL"
        declaradas = re.findall(r"^\s{4}(\w+)\s+(?!KEY)\w", cuerpo.group(1), re.MULTILINE)
        declaradas = [c for c in declaradas if c != "CONSTRAINT"]
        assert list(carga.columnas) == declaradas, carga.tabla


def test_las_particiones_del_modelo_leen_objetos_del_ddl():
    consultas = _consultas_particiones()
    assert len(consultas) == 7  # 8 tablas; "Linea PL Oficial" es calculada
    creados = set(re.findall(r"CREATE (?:TABLE|OR ALTER VIEW) (\w+\.\w+)", _ddl()))
    for tabla, consulta in consultas.items():
        leidos = set(re.findall(r"\b(?:from|join)\s+(\w+\.\w+)", consulta, re.IGNORECASE))
        assert leidos and leidos <= creados, f"{tabla} lee {leidos - creados}"


# --- Con SQL Server ---------------------------------------------------------


@pytest.fixture(scope="module")
def config() -> cs.ConfigSqlServer:
    pyodbc = pytest.importorskip("pyodbc")
    config = cs.ConfigSqlServer.desde_entorno(base_datos=BASE_PRUEBAS)
    if config.driver not in pyodbc.drivers():
        pytest.skip(f"Falta el driver ODBC «{config.driver}»")
    try:
        with cs.conectar(config, "master", autocommit=True):
            pass
    except pyodbc.Error as e:
        pytest.skip(f"No hay SQL Server en {config.servidor}: {e.args[-1][:120]}")
    return config


@pytest.fixture(scope="module")
def hojas(config) -> dict[str, pd.DataFrame]:
    return cs.leer_excel()


@pytest.fixture(scope="module")
def cargada(config, hojas):
    """Base de pruebas recien creada y cargada; se borra al acabar el modulo."""
    cs.ejecutar(config, recrear=True, hojas=hojas)
    yield config
    cs.borrar_base(config)


@pytest.fixture
def conexion(cargada):
    with cs.conectar(cargada) as conexion:
        yield conexion


def test_la_carga_cuadra_con_el_excel(conexion, hojas):
    assert cs.descuadres(conexion, hojas) == []


def test_filas_por_tabla_iguales_a_las_del_excel(conexion, hojas):
    assert cs.filas_base(conexion) == {c.tabla: len(hojas[c.hoja]) for c in cs.CARGAS}


def test_totales_por_escenario_iguales_a_los_del_excel(conexion, hojas):
    base = cs.totales_base(conexion)
    assert base == cs.totales_excel(hojas)
    assert set(base["core.fact_escenario"]) == {"P2025", "R2025", "P2026", "R2026"}
    assert set(base["core.fact_resultado"]) == {"R2025", "R2026"}


def test_una_segunda_carga_deja_la_base_identica(cargada, hojas):
    with cs.conectar(cargada) as conexion:
        antes = cs.huella(conexion)
    cs.ejecutar(cargada, hojas=hojas)
    with cs.conectar(cargada) as conexion:
        assert cs.huella(conexion) == antes


def test_un_descuadre_hace_fallar_el_control(conexion, hojas):
    conexion.execute(
        "UPDATE TOP (1) core.fact_escenario SET importe = importe + 0.01 WHERE escenario_clave = 'P2025'"
    )
    try:
        with pytest.raises(cs.ErrorDeControl) as error:
            cs.controlar(conexion, hojas)
        assert any("core.fact_escenario P2025" in d for d in error.value.descuadres)
    finally:
        conexion.rollback()
    assert cs.descuadres(conexion, hojas) == []


def test_una_carga_que_falla_no_deja_la_base_a_medias(conexion, hojas):
    antes = cs.huella(conexion)
    malas = dict(hojas)
    apuntes = hojas["Apuntes"].copy()
    apuntes.loc[apuntes.index[-1], "ceco_codigo"] = "CC-0"  # no existe: viola la clave foranea
    malas["Apuntes"] = apuntes
    with pytest.raises(Exception, match="FOREIGN KEY|fact_resultado_centro_fk"):
        cs.cargar(conexion, malas)
    assert cs.huella(conexion) == antes


@pytest.mark.parametrize("tabla", list(_consultas_particiones()))
def test_la_consulta_de_cada_particion_funciona_en_sql_server(conexion, tabla):
    """La sesion 3 solo tendra que cambiar el conector, no las consultas."""
    consulta = _consultas_particiones()[tabla]
    cursor = conexion.execute(f"SELECT TOP 1 * FROM ({consulta}) q")
    assert [d[0] for d in cursor.description] == _columnas_de(consulta)
    assert cursor.fetchone() is not None


def test_el_margen_de_las_vistas_es_el_del_excel(conexion, hojas):
    resultado = hojas["Resultado"].merge(hojas["Cuentas"][["cuenta_codigo", "grupo"]], on="cuenta_codigo")
    ingresos = resultado[resultado["grupo"] == "Ingresos"].groupby("escenario_clave")["importe"].sum()
    margen_excel = (100 * resultado.groupby("escenario_clave")["importe"].sum() / ingresos).round(4)
    filas = conexion.execute(
        "SELECT escenario_clave, 100 * SUM(resultado) / SUM(ingresos) FROM pl.v_pl_resumen GROUP BY escenario_clave"
    ).fetchall()
    assert {e: round(float(m), 4) for e, m in filas} == pytest.approx(margen_excel.to_dict(), abs=1e-4)


@pytest.mark.parametrize("vista", [
    "pl.v_hechos_escenario", "pl.v_pl_mensual", "pl.v_pl_resumen",
    "pl.v_ejecucion_presupuestaria", "pl.v_variacion_interanual",
    "pl.v_resultado_por_centro", "qa.v_resumen_carga",
])
def test_las_vistas_de_presentacion_devuelven_filas(conexion, vista):
    assert conexion.execute(f"SELECT COUNT_BIG(*) FROM {vista}").fetchval() > 0
