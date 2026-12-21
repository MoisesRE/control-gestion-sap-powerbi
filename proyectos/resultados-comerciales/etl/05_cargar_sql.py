#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FASE 5 - Carga de CSVs anonimizados a las tablas staging (stg) de SQL Server.

Usa SQLAlchemy + pandas.to_sql (manejo de tipos correcto). TRUNCATE + append.
Requisito: SQL Server `RutaAndina_DW` ya creado (scripts 00-02) y paquete
`sqlalchemy` instalado.
"""
import os
import sys

import pandas as pd
from sqlalchemy import create_engine, text

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ANON = os.path.join(BASE, "portafolio_bi", "data", "anonimizado")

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


def main():
    engine = create_engine(ENGINE_STR)
    total = 0
    for csv_name, table, date_cols in TABLAS:
        path = os.path.join(ANON, csv_name)
        if not os.path.exists(path):
            print(f"OMITIDO {csv_name} (no existe)")
            continue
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


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", type(e).__name__, e, file=sys.stderr)
        sys.exit(1)
