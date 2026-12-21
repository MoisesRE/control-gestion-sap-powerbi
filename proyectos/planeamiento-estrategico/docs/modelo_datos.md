# Modelo de datos

El proyecto tiene dos modelos en estrella que se corresponden uno a uno:

1. **SQL Server** (`PlaneamientoEstrategico`): dimensiones `dim.*` y hechos `fact.*` con claves sustitutas e integridad referencial. Las vistas `rpt.*` los exponen a Power BI con nombres de columna estables.
2. **Modelo semántico de Power BI** (Import): una tabla por vista `rpt.*`, con nombres en lenguaje de negocio y relaciones uno a muchos de dirección única.

Detalle de las columnas: [`diccionario_datos.md`](diccionario_datos.md). Reglas de limpieza y contrato de las vistas: [`../sql/README.md`](../sql/README.md).

## 1. Esquema estrella en SQL Server

```mermaid
erDiagram
    dim_UnidadNegocio ||--o{ dim_Iniciativa : agrupa
    dim_UnidadNegocio ||--o{ dim_Indicador : agrupa
    dim_Iniciativa ||--o{ dim_Tarea : contiene
    dim_Iniciativa ||--o{ dim_Indicador : mide
    dim_Iniciativa ||--o{ fact_AvanceIniciativa : reporta
    dim_Tarea ||--o{ fact_TareaSeguimiento : sigue
    dim_Indicador ||--o{ fact_IndicadorMensual : registra
    dim_Fecha ||--o{ fact_AvanceIniciativa : "fecha_corte_key"
    dim_Fecha ||--o{ fact_TareaSeguimiento : "fecha_corte_key"
    dim_Fecha ||--o{ fact_IndicadorMensual : "fecha_mes_key"

    dim_Fecha {
        int fecha_key PK "yyyymmdd"
        date fecha UK
        smallint anio
        tinyint mes
        tinyint semana_iso
        bit es_habil
        date viernes_corte
    }
    dim_UnidadNegocio {
        int unidad_negocio_key PK
        char codigo_unidad UK "CP RT IN SV"
        nvarchar unidad_negocio
    }
    dim_Iniciativa {
        int iniciativa_key PK
        nvarchar codigo UK
        int unidad_negocio_key FK
        nvarchar gerencia
        nvarchar pilar_estrategico
        tinyint prioridad
        date inicio_proyectado
        date fin_proyectado
    }
    dim_Tarea {
        int tarea_key PK
        int iniciativa_key FK
        nvarchar actividad
        nvarchar tarea
        int orden_tarea
        date inicio_proyectado
        date fin_proyectado
        int duracion_habil
    }
    dim_Indicador {
        int indicador_key PK
        nvarchar id_indicador UK
        int iniciativa_key FK
        int unidad_negocio_key FK
        nvarchar unidad_medida
        decimal meta_anual
        nvarchar proporcionalidad
        nvarchar totalizador
    }
    fact_AvanceIniciativa {
        int iniciativa_key PK,FK
        int fecha_corte_key PK,FK
        nvarchar estado_interno
        decimal pct_avance_general
        bit es_ultima_revision
    }
    fact_TareaSeguimiento {
        int tarea_key PK,FK
        int fecha_corte_key PK,FK
        bit es_revision_semana
        decimal pct_avance
        decimal pct_plan
        int duracion_habil
        nvarchar estado_cumplimiento
        int dias_fuera_plazo
    }
    fact_IndicadorMensual {
        int indicador_key PK,FK
        int fecha_mes_key PK,FK
        decimal valor
        decimal meta_mes
        decimal pct_cumplimiento
    }
```

### Grano de cada tabla

| Tabla | Tipo | Grano (una fila por…) | Filas | Notas |
|---|---|---|---:|---|
| `dim.Fecha` | Dimensión | día, 2024-01-01 a 2028-12-31 | 1 827 | Días hábiles de lunes a viernes; `viernes_corte` agrupa cada día con su viernes. |
| `dim.UnidadNegocio` | Dimensión | unidad de negocio | 4 | Corporativo, Retail, Industrial y Servicios. |
| `dim.Iniciativa` | Dimensión | iniciativa estratégica | 42 | Gerencia, área, perspectiva, pilar y personas como atributos (sin copo de nieve). |
| `dim.Tarea` | Dimensión | tarea del Gantt (iniciativa + actividad + tarea) | 1 196 | Plan vigente según la última revisión. |
| `dim.Indicador` | Dimensión | KPI | 99 | Unidad de medida, meta anual, proporcionalidad (directo o inverso) y totalizador. |
| `fact.AvanceIniciativa` | Hecho (foto) | iniciativa × viernes de corte | 1 533 | Reporte semanal de estado; se queda la última revisión de cada semana. |
| `fact.TareaSeguimiento` | Hecho (foto) | tarea × viernes de corte | 39 371 | Serie semanal completa: desde la primera revisión de la tarea hasta el último corte, con arrastre de la última foto. `es_revision_semana` marca las 9 805 filas originales. |
| `fact.IndicadorMensual` | Hecho (transacción) | KPI × mes, ene-2025 a dic-2026 | 2 376 | Valor, meta del mes y % de cumplimiento directo o inverso. |

Los hechos de seguimiento son **fotos**: no se suman entre cortes, se leen en un solo viernes.

## 2. Modelo semántico de Power BI

```mermaid
erDiagram
    Iniciativa ||--o{ Tarea : IniciativaKey
    Tarea ||--o{ "Seguimiento Tareas" : TareaKey
    Iniciativa ||--o{ "Avance Iniciativa" : IniciativaKey
    Iniciativa ||--o{ Indicador : IniciativaKey
    Indicador ||--o{ "Indicador Mensual" : IndicadorKey
    Indicador ||--o{ "Indicador Anual" : IndicadorKey
    "Fecha Corte" ||--o{ "Seguimiento Tareas" : "Fecha Corte"
    "Fecha Corte" ||--o{ "Avance Iniciativa" : "Fecha Corte"
    Fecha ||--o{ "Indicador Mensual" : Fecha

    Iniciativa {
        int IniciativaKey PK
        string Codigo
        string UnidadDeNegocio
        string Gerencia
        string PilarEstrategico
        string Responsable
        string EstadoActual
    }
    Tarea {
        int TareaKey PK
        int IniciativaKey FK
        string Actividad
        string Tarea
        date InicioProyectado
        date FinProyectado
        double AvanceActual
    }
    "Seguimiento Tareas" {
        int TareaKey FK
        date FechaCorte FK
        double Avance
        double Plan
        double AvancePonderado
        double PlanPonderado
        string EstadoCumplimiento
        bool EsAtrasada
    }
    "Avance Iniciativa" {
        int IniciativaKey FK
        date FechaCorte FK
        string EstadoInterno
        double AvanceGeneral
    }
    Indicador {
        int IndicadorKey PK
        int IniciativaKey FK
        string IdIndicador
        string UnidadMedida
        double MetaAnual
        string Proporcionalidad
        string Totalizador
    }
    "Indicador Mensual" {
        int IndicadorKey FK
        date Fecha FK
        double ValorMensual
        double MetaMensual
        double CumplimientoMensual
    }
    "Indicador Anual" {
        int IndicadorKey FK
        int Anio
        double ValorAnual
        double CumplimientoAnual
    }
    "Fecha Corte" {
        date FechaCorte PK
        string EtiquetaCorte
        bool EsUltimoCorte
    }
    Fecha {
        date Fecha PK
        int Anio
        string AnioMes
        string NombreMes
    }
```

En el diagrama los nombres de columna van sin espacios ni símbolos (Mermaid no los admite). En el modelo son `Unidad de Negocio`, `% Avance`, `% Plan`, `% Cumplimiento Mensual`, etc. Las medidas viven en una tabla aparte, `_Medidas` (48 medidas; ver [`medidas.md`](medidas.md)).

### Grano y papel de cada tabla

| Tabla | Vista de origen | Papel | Grano | Filas |
|---|---|---|---|---:|
| Iniciativa | `rpt.Iniciativa` | Dimensión | iniciativa | 42 |
| Tarea | `rpt.Tarea` | Dimensión (y filas del Gantt) | tarea | 1 196 |
| Indicador | `rpt.Indicador` | Dimensión | KPI | 99 |
| Fecha | `rpt.Fecha` | Dimensión de fechas (marcada como tabla de fechas) | día | 1 827 |
| Fecha Corte | `rpt.FechaCorte` | Dimensión de cortes semanales (segmentador) | viernes de corte, 13/06/2025 a 07/08/2026 | 61 |
| Seguimiento Tareas | `rpt.TareaSeguimiento` | Hecho (foto semanal) | tarea × viernes de corte | 39 371 |
| Avance Iniciativa | `rpt.AvanceIniciativa` | Hecho (foto semanal) | iniciativa × viernes de corte | 1 533 |
| Indicador Mensual | `rpt.IndicadorMensual` | Hecho | KPI × mes | 2 376 |
| Indicador Anual | `rpt.IndicadorAnual` | Hecho (agregado) | KPI × año (2025, 2026) | 198 |

### Decisiones de modelado

- **Cadena Iniciativa → Tarea → Seguimiento Tareas.** Así el Gantt (columnas de `Tarea`) y los hechos de tareas responden a los mismos filtros de iniciativa. `Seguimiento Tareas` no se relaciona directamente con `Iniciativa`, para no crear dos caminos de filtro.
- **Dos dimensiones de tiempo.** `Fecha Corte` controla las fotos semanales y `Fecha`, la serie mensual de KPI. Cada hecho tiene una sola fecha de análisis, así que no hacen falta relaciones inactivas ni `USERELATIONSHIP`.
- **Medidas de foto.** Todas las medidas de estado, avance, SPI y tareas se evalúan en `[Fecha de Corte Seleccionada]`: el viernes elegido o, por defecto, el último. Con `Fecha Corte` en el eje (curva S, tendencia del SPI), cada punto usa su propio viernes.
- **Columnas técnicas ocultas.** Las claves, los ponderados, la duración y los valores numéricos de KPI quedan ocultos: solo se consumen a través de medidas.
