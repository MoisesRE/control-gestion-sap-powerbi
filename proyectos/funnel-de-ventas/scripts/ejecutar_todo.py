"""Ejecuta el proceso completo: CSV -> FunnelVentas_Portafolio -> controles -> documentos.

  python scripts/ejecutar_todo.py              genera los datos, reconstruye las tablas, carga y valida
  python scripts/ejecutar_todo.py --recrear    además elimina la base y la crea desde cero
  python scripts/ejecutar_todo.py --prueba     lo hace dos veces desde cero y compara todo

Si la base ya existe, las tres formas borran sus datos: antes piden escribir el nombre de la base.
La carga se corre dos veces seguidas para probar que no duplica filas.
Requisitos: SQL Server 2022 o posterior, sqlcmd, un controlador ODBC 17 o 18, numpy y pyodbc.
"""
import argparse
import hashlib
import math
import subprocess
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pyodbc

import documentar
import recalcular

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
SERVIDOR, BASE = "localhost", "FunnelVentas_Portafolio"
SCRIPTS = ["00_crear_bd", "01_esquemas", "02_staging", "03_dimensiones", "04_hechos", "05_carga", "06_calculos", "07_vistas_rpt",
           "08_cifras_control", "09_validaciones"]
TABLAS = {  # CSV -> tabla final
    "parametros": "dim.Parametro", "etapas": "dim.Etapa", "estados": "dim.Estado", "segmentos": "dim.Segmento", "servicios": "dim.Servicio",
    "servicio_segmento": "dim.ServicioSegmento", "prioridades": "dim.Prioridad", "motivos_perdida": "dim.MotivoPerdida",
    "metas_cartera": "dim.MetaCartera", "ejecutivos": "dim.Ejecutivo", "clientes": "dim.Cliente", "oportunidades": "fact.Oportunidad",
    "movimientos_etapa": "fact.MovimientoEtapa", "cambios_estado": "fact.CambioEstado", "contratos": "fact.Contrato",
}


def conectar(base=BASE):
    driver = next(d for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server") if d in pyodbc.drivers())
    return pyodbc.connect(f"DRIVER={{{driver}}};SERVER={SERVIDOR};DATABASE={base};Trusted_Connection=yes;"
                          "Encrypt=yes;TrustServerCertificate=yes", autocommit=True)


def existe_base():
    with conectar("master") as cn:
        return cn.cursor().execute("SELECT DB_ID(?)", BASE).fetchone()[0] is not None


def ejecutar_sql(nombre):
    print("  sql/" + nombre + ".sql")
    r = subprocess.run(["sqlcmd", "-S", SERVIDOR, "-E", "-C", "-b", "-I", "-f", "65001", "-i", str(RAIZ / "sql" / f"{nombre}.sql")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"Error en {nombre}.sql:\n{r.stdout}\n{r.stderr}")


def generar(carpeta):
    subprocess.run([sys.executable, "-B", str(RAIZ / "scripts" / "generar_datos.py"), "--salida", str(carpeta)], check=True, stdout=subprocess.DEVNULL)
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(carpeta).glob("*.csv"))}


def cargar_staging(cn):
    cur = cn.cursor()
    cur.fast_executemany = True
    for nombre in TABLAS:
        filas = recalcular.leer(DATA, nombre)
        cols = list(filas[0])
        cur.execute(f"TRUNCATE TABLE stg.{nombre}")
        cur.executemany(f"INSERT stg.{nombre} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [[f[c] or None for c in cols] for f in filas])


def ejecutar_carga(cn):
    cur = cn.cursor()
    cur.execute("SET NOCOUNT ON; DECLARE @id INT; EXEC audit.usp_EjecutarCarga @id_carga = @id OUTPUT; SELECT @id;")
    while cur.description is None:
        if not cur.nextset():
            raise RuntimeError("La carga no devolvió identificador")
    return cur.fetchone()[0]


def registrar(cn, id_carga, codigo, descripcion, esperado, obtenido, cumple):
    cn.cursor().execute("EXEC audit.usp_RegistrarValidacion ?, ?, ?, ?, ?, ?", id_carga, codigo, descripcion, esperado, obtenido, bool(cumple))


def normal(v):
    """Texto comparable: 0.50, 0.5 y Decimal('0.5000') son el mismo valor."""
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return str(int(v))
    try:
        return format(Decimal(str(v)).normalize(), "f")
    except InvalidOperation:
        return str(v).strip()


def comparar_csv(cn):
    """Compara todas las celdas de los CSV con la base. Devuelve (filas comparadas, filas distintas)."""
    total = distintas = 0
    for nombre, tabla in TABLAS.items():
        filas = recalcular.leer(DATA, nombre)
        cols = list(filas[0])
        # Una venta sin ejecutivo entra a la base como «Sin asignar»: es la única conversión de la carga
        a = sorted(tuple(normal(f[c] or ("EJ-00" if (nombre, c) == ("oportunidades", "ejecutivo") else "")) for c in cols) for f in filas)
        b = sorted(tuple(normal(v) for v in f) for f in cn.cursor().execute(f"SELECT {', '.join(cols)} FROM {tabla}").fetchall())
        total += len(a)
        distintas += abs(len(a) - len(b)) + sum(x != y for x, y in zip(a, b))
    return total, distintas


def comparar_cifras(cn):
    """Las cifras de audit.vw_CifraControl contra scripts/recalcular.py. Devuelve (cantidad, lista de diferencias)."""
    sql = {c: v for c, v in cn.cursor().execute("SELECT codigo, valor FROM audit.vw_CifraControl").fetchall()}
    py = recalcular.Funnel(DATA).cifras()
    difs = [k for k in sorted(sql.keys() | py.keys())
            if k not in sql or k not in py or not math.isclose(sql[k], py[k], rel_tol=1e-9, abs_tol=1e-6)]
    return len(sql), difs


def huellas(cn, id_carga):
    return {t: (n, h) for t, n, h in cn.cursor().execute("SELECT tabla, filas, huella FROM audit.Huella WHERE id_carga = ?", id_carga)}


def distintos(a, b):
    return sum(a.get(k) != b.get(k) for k in a.keys() | b.keys())


def proceso(recrear):
    print("1. Datos simulados, dos corridas")
    csvs = generar(DATA)
    with tempfile.TemporaryDirectory() as t:
        otra = generar(t)
    print("2. Base de datos")
    for s in (["99_eliminar_bd"] if recrear else []) + SCRIPTS:
        ejecutar_sql(s)
    print("3. Carga, dos veces seguidas")
    cn = conectar()
    cargar_staging(cn)
    id1 = ejecutar_carga(cn)
    cargar_staging(cn)
    id2 = ejecutar_carga(cn)
    print("4. Controles que comparan la base con algo externo")
    d = distintos(csvs, otra)
    registrar(cn, id2, "C01", "Dos corridas con la misma semilla dan archivos idénticos (SHA-256)", "0 archivos distintos", f"{d} distintos de {len(csvs)}", d == 0)
    n, difs = comparar_cifras(cn)
    registrar(cn, id2, "V01", "Cifras de control calculadas por dos caminos: SQL y Python desde los CSV", "0 diferencias",
              f"{len(difs)} diferencias en {n} cifras" + (f": {', '.join(difs[:6])}" if difs else ""), not difs)
    total, mal = comparar_csv(cn)
    registrar(cn, id2, "V02", "Los CSV y la base coinciden celda por celda", "0 filas distintas", f"{mal} distintas de {total} filas en {len(TABLAS)} archivos", mal == 0)
    h1, h2 = huellas(cn, id1), huellas(cn, id2)
    d = distintos(h1, h2)
    registrar(cn, id2, "V03", "Cargar por segunda vez no cambia ninguna tabla", "0 tablas distintas", f"{d} distintas de {len(h2)}", d == 0)
    return cn, id2, h2, csvs


def confirma_borrado(recrear):
    """Pide escribir el nombre de la base antes de borrarla o vaciarla. Sin respuesta, no confirma."""
    print(f"ATENCIÓN: la base {BASE} de {SERVIDOR} ya existe. " + ("Se borrará y se volverá a crear." if recrear else "Se borrarán sus datos y se volverán a cargar."))
    try:
        return input(f"Para seguir, escribe el nombre de la base ({BASE}): ").strip().lower() == BASE.lower()
    except EOFError:
        return False


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recrear", action="store_true", help=f"elimina y reconstruye {BASE}")
    ap.add_argument("--prueba", action="store_true", help="reconstruye desde cero dos veces y compara")
    a = ap.parse_args()
    if existe_base() and not confirma_borrado(a.recrear or a.prueba):
        print("\nCancelado: no se tocó la base.")
        sys.exit(2)
    if a.prueba:
        print("=== Primera ejecución desde cero ===")
        cn, _, h_a, c_a = proceso(True)
        cn.close()
        print("=== Segunda ejecución desde cero ===")
    cn, id_carga, h, c = proceso(a.recrear or a.prueba)
    if a.prueba:
        d = distintos(h_a, h) + distintos(c_a, c)
        registrar(cn, id_carga, "V10", "Dos ejecuciones completas desde cero dan las mismas tablas y los mismos CSV", "0 distintos", f"{d} distintos de {len(h)} tablas y {len(c)} CSV", d == 0)
    print("5. Documentos")
    documentar.todo(cn, id_carga, RAIZ)
    filas = cn.cursor().execute("SELECT codigo, resultado, descripcion, esperado, obtenido FROM audit.Validacion WHERE id_carga = ? ORDER BY codigo", id_carga).fetchall()
    print()
    for f in filas:
        print(f"  {f.resultado:5s} {f.codigo}  {f.descripcion}\n             {f.obtenido}")
    fallas = [f for f in filas if f.resultado != "OK"]
    propios = [f for f in filas if f.codigo.startswith("C")]
    print(f"\nControles de docs/supuestos.md §9: {sum(f.resultado == 'OK' for f in propios)} de {len(propios)}. En total, {len(filas) - len(fallas)} de {len(filas)} correctos.")
    sys.exit(1 if fallas or len(propios) != 10 else 0)


if __name__ == "__main__":
    main()
