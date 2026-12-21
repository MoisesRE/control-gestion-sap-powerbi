# Modelo de datos

## Arquitectura ETL

```mermaid
flowchart LR
    subgraph Origen[Origen - Power BI real]
        R[Reporte real .pbix]
    end
    subgraph Extraccion[Extracción y anonimización]
        E[01_extraer_pbix.ps1] --> P[02_perfilar.py]
        P --> A[03_anonimizar.py]
        A --> L[04_generar_leads.py]
    end
    subgraph BD[SQL Server: RutaAndina_DW]
        STG[(stg)] --> DW[(dw)]
        DW --> RPT[(rpt)]
        AUD[(audit)]
    end
    subgraph BI[Power BI]
        PB[Reporte_Resultados_Comercial.pbip]
    end
    R --> E
    A --> CSV[data/anonimizado/*.csv]
    L --> CSV
    CSV --> STG
    RPT --> PB
```

## Modelo estrella

```mermaid
erDiagram
    dim_fecha ||--o{ fact_venta_contable : "fecha_contabilizacion_key"
    dim_fecha ||--o{ fact_venta_produccion : "fecha_emision_key"
    dim_fecha ||--o{ fact_presupuesto_venta : "fecha_key"
    dim_cliente ||--o{ fact_venta_contable : "cliente_key"
    dim_cliente ||--o{ fact_venta_produccion : "cliente_key"
    dim_cliente ||--o{ fact_presupuesto_venta : "cliente_key"
    dim_canal_venta ||--o{ fact_venta_contable : "canal_key"
    dim_canal_venta ||--o{ fact_venta_produccion : "canal_key"
    dim_canal_venta ||--o{ fact_presupuesto_venta : "canal_key"
    dim_agencia ||--o{ fact_venta_contable : "agencia_key"
    dim_agencia ||--o{ fact_venta_produccion : "agencia_key"
    dim_ejecutivo ||--o{ fact_venta_contable : "ejecutivo_key"
    dim_ejecutivo ||--o{ fact_venta_produccion : "ejecutivo_key"
    dim_ejecutivo ||--o{ fact_pipeline_comercial : "ejecutivo_key"
    dim_cuenta_contable ||--o{ fact_venta_contable : "cuenta_key"

    dim_fecha {
        int fecha_key PK
        date fecha
        bit es_laborable
    }
    fact_venta_contable {
        bigint venta_contable_id PK
        int fecha_contabilizacion_key FK
        decimal venta_contable
        decimal peso_kg
    }
```
