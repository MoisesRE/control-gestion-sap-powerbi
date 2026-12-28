#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FASE 5 - Carga de CSVs anonimizados a las tablas staging (stg) de SQL Server.

Usa SQLAlchemy + pandas.to_sql (manejo de tipos correcto). TRUNCATE + append.
Requisito: SQL Server `RutaAndina_DW` ya creado (scripts 00-02) y paquete
`sqlalchemy` instalado.

    python etl/05_cargar_sql.py --comprobar   # solo verifica que estén los CSV; no se conecta
"""
import os
import sys

import pandas as pd
from sqlalchemy import create_engine, text

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # raíz del proyecto
ANON = os.path.join(BASE, "data", "anonimizado")

ENGINE_STR = ("mssql+pyodbc://@localhost/RutaAndina_DW"
              "?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes&encrypt=no")

# (csv, tabla, columnas_fecha)
TABLAS = [
    ("contable.csv", "stg.contable", ["fecha_contabilizacion", "fecha_documento"]),
    ("produccion.csv", "stg.produccion", ["fecha_emision", "fecha_contabilizacion"]),
    ("presupuesto_venta.csv", "stg.presupuesto_venta", ["fecha_presupuesto"]),
    ("agencias.csv", "stg.agencias", []),
    ("canales.csv", "stg.canales", []),
    ("clientes.csv", "stg.clientes", []),
    ("ejecutivos.csv", "stg.ejecutivos", []),
    ("cuentas.csv", "stg.cuentas", []),
    ("usuarios.csv", "stg.usuarios", []),
    ("leads.csv", "stg.leads", []),
]


def faltantes():
    return [c for c, _, _ in TABLAS if not os.path.isfile(os.path.join(ANON, c))]


def main():
    # Sin todos los CSV no se vacía ninguna tabla: una carga parcial dejaría la base a medias.
    faltan = faltantes()
    if faltan:
        print(f"ERROR: faltan en {ANON}: {', '.join(faltan)}", file=sys.stderr)
        return 1
    if "--comprobar" in sys.argv[1:]:
        print(f"Datos completos: {len(TABLAS)} CSV en {ANON}")
        return 0
    engine = create_engine(ENGINE_STR)
    total = 0
    for csv_name, table, date_cols in TABLAS:
        path = os.path.join(ANON, csv_name)
        print(f"Cargando {table} <- {csv_name} ...", flush=True)
        df = pd.read_csv(path, low_memory=False)
        for c in date_cols:
            if c in df.columns:
                df[c] = pd.to_datetime(df[c], errors="coerce")
        schema, tname = table.split(".")
        with engine.begin() as conn:
            conn.execute(text(f"TRUNCATE TABLE {table}"))
        df.to_sql(tname, engine, schema=schema, if_exists="append", index=False, chunksize=50000)
        total += len(df)
        print(f"  OK {table} ({len(df):,} filas)")
    engine.dispose()
    print(f"\nCarga completa: {total:,} filas en staging.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print("ERROR:", type(e).__name__, e, file=sys.stderr)
        sys.exit(1)
