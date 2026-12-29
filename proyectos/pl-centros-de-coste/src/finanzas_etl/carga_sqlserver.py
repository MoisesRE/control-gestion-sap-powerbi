"""Carga del Excel simulado en SQL Server.

    python -m finanzas_etl.carga_sqlserver               # aplica el DDL y carga
    python -m finanzas_etl.carga_sqlserver --recrear     # borra la base antes (pide confirmacion)
    python -m finanzas_etl.carga_sqlserver --base otra   # otra base de datos

Tres pasos, siempre los tres:

1. **DDL.** Aplica `sql_server/*.sql` en orden. Los scripts son idempotentes
   (crean solo lo que falta y redefinen las vistas), de modo que aplicarlos en
   cada carga no cuesta nada y garantiza que las vistas estan al dia.
2. **Carga.** Vacia las siete tablas y las rellena desde el Excel dentro de
   una unica transaccion, con `fast_executemany`. Si algo falla a mitad, la
   base se queda como estaba: nunca medio cargada.
3. **Controles.** Filas por tabla y totales por escenario identicos a los del
   Excel, al centimo, y las vistas `qa.v_control_*` vacias. Si algo no cuadra,
   la carga termina con error aunque los datos ya esten confirmados: un
   descuadre es un fallo, no un aviso.

La conexion usa autenticacion de Windows. Servidor y base se toman de los
argumentos o de `FINANZAS_SQLSERVER_SERVIDOR` y `FINANZAS_SQLSERVER_BASE`.
"""

from __future__ import annotations

import argparse
import logging
import math
import os
import re
import sys
import time
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:  # pyodbc solo hace falta para conectar
    import pyodbc

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
EXCEL = RAIZ / "datos" / "fuente_simulada.xlsx"
DDL = RAIZ / "sql_server"
#: Script que crea la base; se ejecuta contra master. El resto, contra la base.
DDL_BASE_DATOS = "01_base_datos.sql"

SERVIDOR = "localhost"
BASE_DATOS = "finanzas_pl"
DRIVER = "ODBC Driver 18 for SQL Server"

_IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")
_SEPARADOR_LOTES = re.compile(r"^\s*GO\s*;?\s*$", re.IGNORECASE | re.MULTILINE)
_VARIABLE_SQLCMD = re.compile(r"\$\((\w+)\)")


class ErrorDeControl(RuntimeError):
    """La base cargada no cuadra con el Excel."""

    def __init__(self, descuadres: Sequence[str]) -> None:
        self.descuadres = list(descuadres)
        detalle = "\n  - ".join(self.descuadres)
        super().__init__(f"{len(self.descuadres)} descuadres tras la carga:\n  - {detalle}")


# --- Configuracion ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ConfigSqlServer:
    servidor: str = SERVIDOR
    base_datos: str = BASE_DATOS
    driver: str = DRIVER

    def __post_init__(self) -> None:
        # El nombre de la base acaba dentro del DDL (CREATE DATABASE [...]):
        # solo se admite un identificador simple, nunca texto arbitrario.
        if not _IDENTIFICADOR.match(self.base_datos):
            raise ValueError(f"Nombre de base de datos no valido: {self.base_datos!r}")

    @classmethod
    def desde_entorno(cls, servidor: str | None = None, base_datos: str | None = None) -> ConfigSqlServer:
        return cls(
            servidor=servidor or os.environ.get("FINANZAS_SQLSERVER_SERVIDOR", SERVIDOR),
            base_datos=base_datos or os.environ.get("FINANZAS_SQLSERVER_BASE", BASE_DATOS),
        )

    def cadena(self, base_datos: str | None = None) -> str:
        # TrustServerCertificate: el Driver 18 cifra por defecto y la
        # instancia local usa un certificado autofirmado.
        return (
            f"DRIVER={{{self.driver}}};SERVER={self.servidor};"
            f"DATABASE={base_datos or self.base_datos};"
            "Trusted_Connection=yes;TrustServerCertificate=yes"
        )


@contextmanager
def conectar(
    config: ConfigSqlServer, base_datos: str | None = None, *, autocommit: bool = False
) -> Iterator[pyodbc.Connection]:
    """Conexion que se cierra al salir del bloque.

    El `with` propio de pyodbc confirma la transaccion pero deja la conexion
    abierta; aqui se cierra, y lo que no se haya confirmado se descarta.
    """
    import pyodbc

    conexion = pyodbc.connect(config.cadena(base_datos), autocommit=autocommit, timeout=10)
    try:
        yield conexion
    finally:
        conexion.close()


# --- Que se carga y donde ---------------------------------------------------


@dataclass(frozen=True, slots=True)
class Carga:
    hoja: str
    tabla: str
    columnas: tuple[str, ...]

    @property
    def tiene_importe(self) -> bool:
        return "importe" in self.columnas

    def insert(self) -> str:
        cols = ", ".join(self.columnas)
        marcas = ", ".join("?" * len(self.columnas))
        return f"INSERT INTO {self.tabla} ({cols}) VALUES ({marcas})"


#: En orden de dependencia: dimensiones antes que hechos. Se vacian al reves.
#: Las columnas son las de la tabla, y cada hoja del Excel las tiene todas.
CARGAS: tuple[Carga, ...] = (
    Carga("Escenarios", "core.dim_escenario", (
        "escenario_clave", "escenario", "tipo_escenario", "ejercicio",
        "periodos_cubiertos", "orden_escenario",
    )),
    Carga("Calendario", "core.dim_tiempo", (
        "fecha_clave", "ejercicio", "periodo", "mes_nombre", "mes_abrev",
        "trimestre", "etiqueta_trimestre", "etiqueta_mes", "mes_inicio", "mes_fin",
    )),
    Carga("Centros", "core.dim_centro", (
        "ceco_codigo", "ceco_nombre", "ambito", "estructura", "unidad_negocio",
    )),
    Carga("Cuentas", "core.dim_cuenta", (
        "cuenta_codigo", "cuenta_nombre", "grupo", "clase_costo_gasto",
        "clase_pcge", "es_ingreso", "linea_pl", "orden_pl",
    )),
    Carga("Resultado", "core.fact_escenario", (
        "escenario_clave", "fecha_clave", "ejercicio", "periodo",
        "ceco_codigo", "cuenta_codigo", "importe",
    )),
    Carga("Apuntes", "core.fact_resultado", (
        "apunte_id", "documento_id", "escenario_clave", "fecha_clave",
        "ejercicio", "periodo", "ceco_codigo", "cuenta_codigo", "importe",
        "fecha_contable", "fecha_documento", "origen_tipo", "origen_detalle",
        "transaccion_sap", "tipo_contrapartida", "marca_reverso",
        "ceco_origen_codigo", "cuenta_origen_codigo",
    )),
    Carga("PL_Oficial", "qa.pl_oficial", (
        "escenario_clave", "ejercicio", "periodo", "fecha_clave",
        "orden_linea", "linea", "importe",
    )),
)

#: Vistas que devuelven cero filas cuando la base esta sana (04_vistas.sql).
VISTAS_CONTROL: tuple[str, ...] = (
    "qa.v_control_reconciliacion_ingresos",
    "qa.v_control_perimetro_ingresos",
    "qa.v_control_cuadre_hechos",
    "qa.v_control_ejercicio_coherente",
    "qa.v_control_cobertura_periodos",
    "qa.v_control_orden_pl",
)


# --- Lectura del Excel y conversion a filas ---------------------------------


def leer_excel(ruta: Path = EXCEL) -> dict[str, pd.DataFrame]:
    """Lee las siete hojas que se cargan. Unos 20 segundos: es openpyxl."""
    if not ruta.exists():
        raise FileNotFoundError(f"No existe {ruta}. Generarlo con: python scripts/generar_excel.py")
    hojas = pd.read_excel(ruta, sheet_name=[c.hoja for c in CARGAS], engine="openpyxl")
    for carga in CARGAS:
        faltan = set(carga.columnas) - set(hojas[carga.hoja].columns)
        if faltan:
            raise ValueError(f"A la hoja {carga.hoja} le faltan columnas: {sorted(faltan)}")
    return hojas


def a_decimal(valor: float) -> Decimal:
    """Importe del Excel (float) a decimal exacto de dos cifras.

    El Excel guarda cada importe redondeado al centimo, pero como double: 0,1
    no es representable. Pasar por el texto con dos decimales recupera el
    valor que se escribio. Si el double esta lejos de un centimo, el importe
    traia mas decimales de los que admite la columna y redondearlo en silencio
    cambiaria los totales: se rechaza.
    """
    centimos = valor * 100
    if abs(centimos - round(centimos)) > 1e-6:
        raise ValueError(f"Importe con mas de dos decimales: {valor!r}")
    return Decimal(f"{valor:.2f}")


def _columna(serie: pd.Series) -> list[Any]:
    """Una columna de pandas como lista de valores que pyodbc sabe enlazar."""
    nulos = serie.isna().tolist()
    if pd.api.types.is_datetime64_any_dtype(serie):
        valores = [None if n else v.date() for v, n in zip(serie, nulos, strict=False)]
    elif pd.api.types.is_bool_dtype(serie):
        valores = [bool(v) for v in serie]
    elif pd.api.types.is_integer_dtype(serie):
        valores = serie.astype("int64").tolist()
    elif pd.api.types.is_float_dtype(serie):
        valores = [None if (n or math.isnan(v)) else a_decimal(v) for v, n in zip(serie.tolist(), nulos, strict=False)]
    else:
        valores = [None if n else str(v) for v, n in zip(serie.tolist(), nulos, strict=False)]
    return valores


def filas(df: pd.DataFrame, columnas: Sequence[str]) -> list[tuple[Any, ...]]:
    return list(zip(*(_columna(df[c]) for c in columnas), strict=False))


# --- DDL --------------------------------------------------------------------


def lotes(texto: str, variables: dict[str, str] | None = None) -> list[str]:
    """Parte un script en lotes por `GO` y sustituye las variables `$(X)`.

    Es el mismo formato que entiende sqlcmd, de modo que los scripts se pueden
    ejecutar a mano con `sqlcmd -v X=...` y desde aqui sin tocarlos.
    """
    variables = variables or {}

    def sustituir(m: re.Match[str]) -> str:
        if m.group(1) not in variables:
            raise KeyError(f"Variable de sqlcmd sin valor: $({m.group(1)})")
        return variables[m.group(1)]

    texto = _VARIABLE_SQLCMD.sub(sustituir, texto)
    return [lote.strip() for lote in _SEPARADOR_LOTES.split(texto) if lote.strip()]


def _ejecutar_script(conexion: pyodbc.Connection, ruta: Path, variables: dict[str, str]) -> None:
    cursor = conexion.cursor()
    for lote in lotes(ruta.read_text(encoding="utf-8"), variables):
        cursor.execute(lote)
        while cursor.nextset():  # consumir todos los resultados del lote
            pass


def scripts_ddl(carpeta: Path = DDL) -> list[Path]:
    scripts = sorted(carpeta.glob("[0-9][0-9]_*.sql"))
    if not scripts or scripts[0].name != DDL_BASE_DATOS:
        raise FileNotFoundError(f"Falta {DDL_BASE_DATOS} en {carpeta}")
    return scripts


def aplicar_ddl(config: ConfigSqlServer, carpeta: Path = DDL) -> None:
    variables = {"BaseDatos": config.base_datos}
    primero, *resto = scripts_ddl(carpeta)
    with conectar(config, "master", autocommit=True) as conexion:
        _ejecutar_script(conexion, primero, variables)
    with conectar(config, autocommit=True) as conexion:
        for script in resto:
            log.debug("DDL %s", script.name)
            _ejecutar_script(conexion, script, variables)


def borrar_base(config: ConfigSqlServer) -> None:
    """Borra la base si existe, echando antes a cualquier sesion abierta."""
    nombre = config.base_datos
    with conectar(config, "master", autocommit=True) as conexion:
        conexion.execute(
            f"IF DB_ID(N'{nombre}') IS NOT NULL BEGIN "
            f"ALTER DATABASE [{nombre}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
            f"DROP DATABASE [{nombre}]; END"
        )


# --- Carga ------------------------------------------------------------------


def cargar(conexion: pyodbc.Connection, hojas: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Vacia y rellena las tablas en una transaccion. Devuelve filas por tabla.

    Vaciar y rellenar, y no MERGE: el Excel es la fuente completa, de modo que
    reemplazarlo todo es lo que hace la carga idempotente sin tener que
    razonar sobre filas borradas en el origen. DELETE y no TRUNCATE porque
    TRUNCATE no admite tablas referenciadas por claves foraneas; con unas
    160.000 filas la diferencia es de segundos.
    """
    if conexion.autocommit:
        raise ValueError("La carga necesita una conexion sin autocommit: es una transaccion")
    cursor = conexion.cursor()
    cursor.fast_executemany = True
    cargadas: dict[str, int] = {}
    try:
        for carga in reversed(CARGAS):
            cursor.execute(f"DELETE FROM {carga.tabla}")
        for carga in CARGAS:
            datos = filas(hojas[carga.hoja], carga.columnas)
            inicio = time.perf_counter()
            if datos:
                cursor.executemany(carga.insert(), datos)
            cargadas[carga.tabla] = len(datos)
            log.info("%-20s %8d filas  %5.1f s", carga.tabla, len(datos), time.perf_counter() - inicio)
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    return cargadas


# --- Controles --------------------------------------------------------------


def totales_excel(hojas: dict[str, pd.DataFrame]) -> dict[str, dict[str, Decimal]]:
    """Suma exacta de importes por escenario, tabla a tabla, desde el Excel."""
    totales: dict[str, dict[str, Decimal]] = {}
    for carga in CARGAS:
        if not carga.tiene_importe:
            continue
        df = hojas[carga.hoja]
        por_escenario: dict[str, Decimal] = {}
        for escenario, importe in zip(df["escenario_clave"], df["importe"], strict=False):
            por_escenario[escenario] = por_escenario.get(escenario, Decimal("0.00")) + a_decimal(importe)
        totales[carga.tabla] = por_escenario
    return totales


def totales_base(conexion: pyodbc.Connection) -> dict[str, dict[str, Decimal]]:
    totales: dict[str, dict[str, Decimal]] = {}
    for carga in CARGAS:
        if not carga.tiene_importe:
            continue
        cursor = conexion.execute(
            f"SELECT escenario_clave, SUM(importe) FROM {carga.tabla} GROUP BY escenario_clave"
        )
        totales[carga.tabla] = {escenario: total for escenario, total in cursor.fetchall()}
    return totales


def filas_base(conexion: pyodbc.Connection) -> dict[str, int]:
    return {
        c.tabla: conexion.execute(f"SELECT COUNT_BIG(*) FROM {c.tabla}").fetchval() for c in CARGAS
    }


def descuadres(conexion: pyodbc.Connection, hojas: dict[str, pd.DataFrame]) -> list[str]:
    """Todo lo que no cuadra entre la base y el Excel. Vacio si la carga es buena."""
    problemas: list[str] = []

    en_base = filas_base(conexion)
    for carga in CARGAS:
        esperadas = len(hojas[carga.hoja])
        if en_base[carga.tabla] != esperadas:
            problemas.append(
                f"{carga.tabla}: {en_base[carga.tabla]} filas en la base, {esperadas} en la hoja {carga.hoja}"
            )

    excel, base = totales_excel(hojas), totales_base(conexion)
    for tabla, esperado in excel.items():
        for escenario in sorted(esperado.keys() | base[tabla].keys()):
            e = esperado.get(escenario)
            b = base[tabla].get(escenario)
            if e != b:
                problemas.append(f"{tabla} {escenario}: total {b} en la base, {e} en el Excel")

    for vista in VISTAS_CONTROL:
        n = conexion.execute(f"SELECT COUNT_BIG(*) FROM {vista}").fetchval()
        if n:
            problemas.append(f"{vista}: {n} filas (debe estar vacia)")

    return problemas


def controlar(conexion: pyodbc.Connection, hojas: dict[str, pd.DataFrame]) -> None:
    problemas = descuadres(conexion, hojas)
    if problemas:
        raise ErrorDeControl(problemas)


def huella(conexion: pyodbc.Connection) -> dict[str, tuple[int, Decimal | None, int | None]]:
    """Filas, suma de importes y checksum del contenido de cada tabla.

    Sirve para comprobar que dos cargas seguidas dejan la base identica, no
    solo con los mismos totales.
    """
    resultado = {}
    for carga in CARGAS:
        suma = "SUM(importe)" if carga.tiene_importe else "CAST(NULL AS decimal(38, 2))"
        resultado[carga.tabla] = tuple(
            conexion.execute(
                f"SELECT COUNT_BIG(*), {suma}, CHECKSUM_AGG(BINARY_CHECKSUM(*)) FROM {carga.tabla}"
            ).fetchone()
        )
    return resultado


# --- Orquestacion -----------------------------------------------------------


def ejecutar(
    config: ConfigSqlServer,
    excel: Path = EXCEL,
    *,
    recrear: bool = False,
    hojas: dict[str, pd.DataFrame] | None = None,
) -> dict[str, int]:
    """DDL, carga y controles. Lanza ErrorDeControl si algo no cuadra."""
    if hojas is None:
        inicio = time.perf_counter()
        hojas = leer_excel(excel)
        log.info("Excel leido en %.1f s: %s", time.perf_counter() - inicio, excel.name)
    if recrear:
        log.info("Borrando la base %s", config.base_datos)
        borrar_base(config)
    aplicar_ddl(config)
    log.info("DDL aplicado en %s/%s", config.servidor, config.base_datos)
    with conectar(config) as conexion:
        cargadas = cargar(conexion, hojas)
        controlar(conexion, hojas)
    return cargadas


def _resumen(config: ConfigSqlServer) -> Iterable[str]:
    with conectar(config) as conexion:
        for tabla, filas_, total in conexion.execute(
            "SELECT tabla, filas, importe_total FROM qa.v_resumen_carga"
        ).fetchall():
            yield f"  {tabla:<20} {filas_:>8}  {'' if total is None else f'{total:>18,.2f}'}"
        yield "  Resultado por escenario (core.fact_escenario):"
        for escenario, total in conexion.execute(
            "SELECT escenario_clave, SUM(importe) FROM core.fact_escenario "
            "GROUP BY escenario_clave ORDER BY escenario_clave"
        ).fetchall():
            yield f"    {escenario}  {total:>18,.2f}"


def _confirma_borrado(config: ConfigSqlServer) -> bool:
    """Pide escribir el nombre de la base antes de borrarla. Sin consola, no confirma."""
    print(f"ATENCION: --recrear borra la base {config.base_datos} de {config.servidor} si ya existe.")
    try:
        respuesta = input(f"Para seguir, escribe el nombre de la base ({config.base_datos}): ")
    except EOFError:
        return False
    return respuesta.strip().lower() == config.base_datos.lower()


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m finanzas_etl.carga_sqlserver",
        description="Carga datos/fuente_simulada.xlsx en SQL Server y comprueba que cuadra.",
    )
    p.add_argument("--excel", type=Path, default=EXCEL, help="libro de origen (por defecto %(default)s)")
    p.add_argument("--servidor", help=f"instancia de SQL Server (por defecto {SERVIDOR})")
    p.add_argument("--base", help=f"base de datos (por defecto {BASE_DATOS})")
    p.add_argument("--recrear", action="store_true", help="borra la base antes de crearla y cargarla")
    p.add_argument("--sin-preguntar", action="store_true", help="con --recrear, no pide confirmacion")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    config = ConfigSqlServer.desde_entorno(args.servidor, args.base)
    if args.recrear and not args.sin_preguntar and not _confirma_borrado(config):
        print("Cancelado: no se toco la base.")
        return 2
    inicio = time.perf_counter()
    try:
        ejecutar(config, args.excel, recrear=args.recrear)
    except ErrorDeControl as e:
        log.error("%s", e)
        return 1
    log.info("Carga correcta y controles en cero (%.1f s)", time.perf_counter() - inicio)
    for linea in _resumen(config):
        print(linea)
    return 0


if __name__ == "__main__":
    sys.exit(main())
