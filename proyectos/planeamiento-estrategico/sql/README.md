# Capa SQL – `PlaneamientoEstrategico`

Base de datos en SQL Server que convierte los 5 CSV anonimizados de `data/anonimizado/` en un **esquema estrella** limpio, validado y listo para Power BI (modo Import desde las vistas `rpt.*`).

- Motor: SQL Server 2022 o superior, por `GENERATE_SERIES` (probado en SQL Server 2025 Express, collation `Modern_Spanish_CI_AS`).
- Autenticación Windows, instancia por defecto (`localhost`).
- Reconstrucción completa en unos 30 s.

## Cómo ejecutarlo

```powershell
.\scripts\cargar_bd.ps1
```

Parámetros opcionales: `-Servidor "localhost\SQLEXPRESS"`, `-RutaDatos <carpeta de CSV>`, `-SinContraste` (omite el contraste con pandas).

El script ejecuta, en este orden y deteniéndose ante el primer error:

| # | Script | Qué hace |
|---|---|---|
| 00 | `00_crear_bd.sql` | Borra y recrea la base (modelo de recuperación SIMPLE). |
| 01 | `01_esquemas.sql` | Esquemas `stg`, `dim`, `fact`, `rpt`, `audit`, `util` y funciones de negocio. |
| 02 | `02_staging.sql` | `BULK INSERT` de los 5 CSV a tablas `stg.*` (todo `NVARCHAR`). Recibe `$(RutaDatos)`. |
| 03 | `03_limpieza.sql` | Vistas `stg.v_*` con todas las reglas de limpieza (R1 a R12). |
| 04 | `04_dimensiones.sql` | `dim.Fecha`, `dim.UnidadNegocio`, `dim.Iniciativa`, `dim.Tarea`, `dim.Indicador`. |
| 05 | `05_hechos.sql` | `fact.AvanceIniciativa`, `fact.TareaSeguimiento`, `fact.IndicadorMensual`. |
| 06 | `06_vistas_rpt.sql` | Vistas `rpt.*` que consume Power BI (contrato más abajo). |
| 07 | `07_validaciones.sql` | 60 pruebas (42 de control + 18 informativas) en `audit.ResultadoValidacion`; falla si alguna no pasa. |
| – | `scripts/validar_contra_csv.py` | Recalcula con pandas las métricas clave desde los CSV y las compara con `rpt.*` (24 comparaciones). |

Los scripts 01 a 07 se pueden volver a ejecutar sueltos (usan `CREATE OR ALTER` y `DROP ... IF EXISTS`). El 07 necesita los conteos de los CSV: `sqlcmd ... -v FilasIniciativas=42 FilasAvance=1533 FilasGantt=10265 FilasIndicadores=99 FilasMetas=60`.

**Si `BULK INSERT` falla por permisos** («Cannot bulk load… Access is denied»): la lectura la hace la cuenta de servicio de SQL Server (`NT Service\MSSQLSERVER`), no tu usuario. Dale permiso de lectura a la carpeta de datos (`icacls "<ruta>\data\anonimizado" /grant "NT Service\MSSQLSERVER:(OI)(CI)R"`) o copia los CSV a una carpeta que esa cuenta pueda leer y pásala con `-RutaDatos`. En esta máquina funcionó directamente desde el Escritorio.

## Arquitectura por capas

```
CSV ──BULK INSERT──▶ stg.* (crudo, NVARCHAR) ──▶ stg.v_* (limpieza R1–R12)
                                                    │
                                     ┌──────────────┴──────────────┐
                                     ▼                             ▼
                               dim.* (claves INT)  ◀── FK ──  fact.* (grano explícito, PK compuesta)
                                     └──────────────┬──────────────┘
                                                    ▼
                                       rpt.* (vistas para Power BI)
                                       audit.* (resultados de validación)
```

## Diagrama del esquema estrella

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
        nvarchar nombre_mes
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
        nvarchar perspectiva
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
        decimal pct_avance
        decimal pct_plan
        int duracion_habil
        nvarchar estado_cumplimiento
        int dias_fuera_plazo
        bit es_ultimo_corte
    }
    fact_IndicadorMensual {
        int indicador_key PK,FK
        int fecha_mes_key PK,FK
        decimal valor
        decimal meta_mes
        decimal pct_cumplimiento
    }
```

## Decisiones de diseño

| Decisión | Motivo |
|---|---|
| `stg` todo `NVARCHAR` y la limpieza en vistas `stg.v_*` | La carga nunca se rompe por un dato malo y cada regla queda en un solo lugar, legible y auditable. |
| `dim.UnidadNegocio` como dimensión propia; gerencia, área, pilar y personas como atributos de `dim.Iniciativa` | La unidad la comparten iniciativas e indicadores. El resto se desnormaliza, como pide un esquema estrella (sin copo de nieve). |
| `dim.Fecha` 2024–2028 (no 2024–2027) | Hay iniciativas y tareas con fin proyectado en 2028. |
| `dim.Tarea` con el plan **vigente** (última revisión) | Unas 60 tareas se replanificaron; el plan de cada semana se conserva en el hecho. |
| `fact.TareaSeguimiento` como **serie semanal completa** con arrastre de la última foto | El Gantt de origen es parcial: en cada corte solo aparece ~40 % de las tareas de una iniciativa. Sin completar la serie, la curva S plan frente a real saltaría según qué tareas se revisaron esa semana. `EsRevisionSemana` distingue las filas originales (9 805) de las arrastradas. |
| `% plan` calculado para **cada viernes** con el plan vigente en esa foto | Mejora sobre el reporte original (que solo lo calculaba al último corte): permite dibujar la curva S. |
| `AvancePonderado` y `PlanPonderado` ya multiplicados por la duración | Las medidas DAX quedan como simples `SUM / SUM`. |
| KPI sin valor se conservan (24 meses por KPI) | Serie mensual completa para gráficos; `Valor` y `PctCumplimiento` quedan en NULL. |
| Funciones en `util` sin depender de `DATEFIRST` ni del idioma | El resultado es el mismo en cualquier servidor o configuración regional. |

## Reglas de limpieza (resumen)

| Regla | Problema en origen | Tratamiento | Filas afectadas |
|---|---|---|---|
| R1 | Espacios sobrantes | `TRIM` a todos los textos | – |
| R2 | Unidad de negocio `CORPORATIVO` / `Corporativo` | Tipo oración | 5 294 filas del Gantt |
| R3 | Estados con mayúsculas distintas (`En Proceso` / `En proceso`, `En Espera` / `En espera`) | Tipo oración, catálogo cerrado | todas |
| R4 | Fechas de iniciativas como texto `d/mm/yyyy` | `TRY_CONVERT(DATE, …, 103)` | 42 × 2 |
| R5 | `inicio_real` / `fin_real` con fechas de 1899–1900 | NULL | 73 + 6 |
| R6 | `estado_por_avance` con seriales de Excel (`45883`, `0`) | Se descarta y se recalcula desde `pct_avance` | 141 |
| R7 | Fechas de revisión que no caen en viernes | Viernes de corte de la semana | 7 232 Gantt + 112 avance |
| R8 | Fila del Gantt sin fecha de revisión | Se descarta | 1 |
| R9 | Iniciativa `PC.01.SV.01.03` en el Gantt sin registro en el maestro | Se excluye de los hechos y se reporta | 20 filas (4 tareas) |
| R10 | Duplicados tarea × fecha de revisión / semana | Se conserva la revisión más reciente de la semana; si empatan, mayor % de avance, luego más días fuera de plazo y luego fin real más reciente | 439 (420 misma fecha + 19 misma semana) |
| R11 | Ruido de coma flotante (`0.41666666666666674`) | `DECIMAL(…, 6)` | – |
| R12 | El texto de una tarea se repite entre actividades | Tarea = iniciativa + actividad + tarea | – |

Además, 3 tareas tienen fin proyectado anterior al inicio: se marcan (`FechasInvertidas = 1`), no se corrigen, y su duración hábil es 0 (no pesan en el avance ponderado).

## Contrato de las vistas `rpt.*`

Todas las fechas son `date`; los porcentajes son fracciones (0,52 = 52 %). Las claves `…Key` solo sirven para relacionar tablas: ocúltalas en el modelo.

### Relaciones recomendadas en Power BI

| Desde (1) | Hacia (*) | Columna | Nota |
|---|---|---|---|
| `Iniciativa` | `Tarea` | `IniciativaKey` | |
| `Tarea` | `TareaSeguimiento` | `TareaKey` | Cadena Iniciativa → Tarea → Seguimiento: así el Gantt (columnas de `Tarea`) también se filtra por iniciativa. |
| `Iniciativa` | `AvanceIniciativa` | `IniciativaKey` | |
| `Iniciativa` | `Indicador` | `IniciativaKey` | |
| `Indicador` | `IndicadorMensual` | `IndicadorKey` | |
| `Indicador` | `IndicadorAnual` | `IndicadorKey` | |
| `FechaCorte` | `TareaSeguimiento` | `FechaCorte` | Segmentador de corte semanal. |
| `FechaCorte` | `AvanceIniciativa` | `FechaCorte` | |
| `Fecha` | `IndicadorMensual` | `Fecha` | Marcar `Fecha` como tabla de fechas. |

`TareaSeguimiento[IniciativaKey]` viene desnormalizado por comodidad; **no** lo relaciones con `Iniciativa` si ya usas la cadena Iniciativa → Tarea (crearía dos caminos de filtro). Los hechos de seguimiento son **fotos semanales**: no se suman entre cortes; las medidas deben evaluarse en un solo viernes (el seleccionado o, por defecto, `EsUltimoCorte = 1`).

### `rpt.Fecha` – calendario diario (1 827 filas, 2024-01-01 a 2028-12-31)

| Columna | Tipo | Significado |
|---|---|---|
| Fecha | date | Día (clave). |
| Anio | smallint | Año. |
| Trimestre | tinyint | 1–4. |
| NombreTrimestre | char(2) | T1–T4. |
| Mes | tinyint | 1–12 (ordenar `NombreMes` por esta columna). |
| NombreMes | nvarchar(10) | Enero … Diciembre (se usa «Setiembre», como en Perú). |
| MesAbreviado | nchar(3) | Ene … Dic. |
| AnioMes | char(7) | `2025-01`. |
| AnioMesOrden | int | 202501, para ordenar `AnioMes`. |
| InicioMes | date | Primer día del mes. |
| SemanaIso | tinyint | Semana ISO 8601. |
| DiaSemana | tinyint | 1 = lunes … 7 = domingo. |
| NombreDia | nvarchar(10) | Lunes … Domingo. |
| EsHabil | bit | Lunes a viernes (sin feriados). |
| ViernesCorte | date | Viernes de la semana de esa fecha. |

### `rpt.FechaCorte` – viernes de corte (61 filas, 2025-06-13 a 2026-08-07)

Incluye todos los viernes de la serie de `rpt.TareaSeguimiento` (también los 9 sin revisión de dic-2025 a feb-2026), para que ningún hecho quede sin corte.

| Columna | Tipo | Significado |
|---|---|---|
| FechaCorte | date | Viernes de corte (clave). |
| EtiquetaCorte | nvarchar(14) | `Vie 07/08/2026`, para el segmentador. |
| Anio | smallint | Año del corte. |
| SemanaIso | tinyint | Semana ISO. |
| TieneAvance | bit | Hay reporte de estado de iniciativas ese viernes. |
| TieneGantt | bit | Hubo revisiones de tareas esa semana (51 de 61). |
| EsUltimoCorte | bit | 1 solo en el último viernes (valor por defecto del segmentador). |

### `rpt.Iniciativa` – 1 fila por iniciativa (42)

| Columna | Tipo | Significado |
|---|---|---|
| IniciativaKey | int | Clave sustituta. |
| Codigo | nvarchar(20) | Código de negocio, p. ej. `PP.04.RT.01.05` (perspectiva.n.unidad.n.n). |
| Iniciativa | nvarchar(150) | Nombre de la iniciativa. |
| CodigoUnidad | char(2) | CP, RT, IN, SV. |
| UnidadNegocio | nvarchar(50) | Corporativo, Retail, Industrial, Servicios. |
| OrdenUnidad | tinyint | 1–4, para ordenar `UnidadNegocio`. |
| Gerencia | nvarchar(100) | Gerencia responsable. |
| Area | nvarchar(100) | Área. |
| PerspectivaCodigo | nvarchar(5) | PF, PC, PP, PA, PS (Balanced Scorecard). |
| Perspectiva | nvarchar(100) | `PP - Procesos internos`, etc. |
| PilarCodigo | nvarchar(5) | Sigla del pilar estratégico. |
| PilarEstrategico | nvarchar(100) | `EOP - Excelencia operacional`, etc. |
| ObjetivoEstrategico | nvarchar(150) | Objetivo estratégico. |
| Squad | nvarchar(50) | Equipo o frente. |
| Prioridad | tinyint | 1 a 3. |
| Responsable | nvarchar(60) | Líder de la iniciativa (ficticio). |
| Sponsor | nvarchar(60) | Sponsor ejecutivo (ficticio). |
| InicioProyectado / FinProyectado | date | Fechas plan del maestro. |
| DuracionHabil | int | Días lunes a viernes entre inicio y fin plan. |
| FechaRegistro | date | Fecha de alta de la iniciativa. |
| EstadoActual | nvarchar(20) | `estado_interno` de la última revisión: En proceso / En espera / Cancelado / Ejecutado. |
| FechaUltimaRevision | date | Fecha real de esa última revisión. |
| PctAvanceGeneralActual | decimal(9,6) | % de avance declarado en la última revisión. |
| CantidadTareas | int | Tareas en el Gantt (0 = sin Gantt). |
| TieneGantt | bit | La iniciativa tiene tareas (34 de 42). |

### `rpt.Tarea` – 1 fila por tarea del Gantt (1 196)

| Columna | Tipo | Significado |
|---|---|---|
| TareaKey | int | Clave sustituta. |
| IniciativaKey | int | Iniciativa a la que pertenece. |
| NumeroActividad | int | Número de la actividad (fase). |
| Actividad | nvarchar(150) | Texto original `NN. Nombre` (ordenar por `NumeroActividad`). |
| NombreActividad | nvarchar(150) | Nombre sin numeración. |
| NumeroTarea | nvarchar(10) | `2.2` (14 filas de origen no traen subíndice: `21`). |
| Tarea | nvarchar(200) | Texto original `N.M. Texto`. |
| NombreTarea | nvarchar(200) | Texto sin numeración. |
| OrdenTarea | int | Actividad × 1000 + subíndice: orden del Gantt. |
| Responsable | nvarchar(60) | Responsable vigente. |
| InicioProyectado / FinProyectado | date | Plan vigente (última revisión). |
| DuracionHabil | int | NETWORKDAYS del plan vigente; 0 si las fechas están invertidas. |
| FechasInvertidas | bit | Fin < inicio en el origen (3 tareas). |
| PctAvanceActual | decimal(9,6) | % de avance en la foto más reciente. |
| EstadoCumplimientoActual | nvarchar(15) | Estado de cumplimiento en la foto más reciente. |
| InicioReal / FinReal | date | Fechas reales (NULL si no hay o eran basura). |
| DiasFueraPlazoActual | int | Días fuera de plazo en la foto más reciente. |

### `rpt.TareaSeguimiento` – tarea × viernes de corte (39 371 filas)

Serie semanal completa de cada tarea, desde su primera revisión hasta el último corte (2026-08-07); en las semanas sin revisión se arrastra la última foto conocida.

| Columna | Tipo | Significado |
|---|---|---|
| TareaKey | int | Tarea. |
| IniciativaKey | int | Iniciativa (desnormalizada; ver nota de relaciones). |
| FechaCorte | date | Viernes de corte. |
| FechaRevision | date | Fecha real de la foto usada (puede ser de una semana anterior). |
| EsRevisionSemana | bit | 1 = la tarea se revisó esa semana; 0 = valor arrastrado. |
| PctAvance | decimal(9,6) | % de avance real de la tarea (NULL en 15 fotos de origen). |
| PctPlan | decimal(9,6) | % planificado al viernes de corte (0 antes del inicio, 1 después del fin, proporción de días hábiles en medio). |
| DuracionHabil | int | Peso de la tarea: NETWORKDAYS del plan vigente en esa foto. |
| AvancePonderado | decimal(18,6) | `PctAvance × DuracionHabil` (NULL → 0). |
| PlanPonderado | decimal(18,6) | `PctPlan × DuracionHabil`. |
| EstadoAvance | nvarchar(15) | Recalculado desde `PctAvance`: No iniciado / En proceso / Ejecutado. |
| EstadoCumplimiento | nvarchar(15) | Del origen: Ejecutado / En proceso / No iniciado / Atrasado / Desfasado. |
| InicioReal / FinReal | date | Fechas reales limpias. |
| DiasFueraPlazo | int | Días fuera de plazo reportados. |
| EsAtrasada | bit | `EstadoCumplimiento <> 'Ejecutado'` y `DiasFueraPlazo > 0`: base del promedio de días de atraso. |
| EsUltimoCorte | bit | 1 = foto más reciente de cada tarea. |

Medidas sugeridas:

```DAX
% Real Ponderado = DIVIDE ( SUM ( TareaSeguimiento[AvancePonderado] ), SUM ( TareaSeguimiento[DuracionHabil] ) )
% Plan Ponderado = DIVIDE ( SUM ( TareaSeguimiento[PlanPonderado] ),   SUM ( TareaSeguimiento[DuracionHabil] ) )
SPI              = DIVIDE ( [% Real Ponderado], [% Plan Ponderado] )
Dias Atraso Prom = CALCULATE ( AVERAGE ( TareaSeguimiento[DiasFueraPlazo] ), TareaSeguimiento[EsAtrasada] = TRUE () )
```

El reporte original promedia el SPI por unidad de negocio → gerencia → iniciativa (promedio de promedios); con `AVERAGEX` sobre `VALUES(Iniciativa[Codigo])` se replica ese comportamiento si se quiere.

### `rpt.AvanceIniciativa` – reporte semanal de estado (1 533 filas)

| Columna | Tipo | Significado |
|---|---|---|
| IniciativaKey | int | Iniciativa. |
| FechaCorte | date | Viernes de corte. |
| FechaRevision | date | Fecha real del reporte. |
| EstadoInterno | nvarchar(20) | En proceso / En espera / Cancelado / Ejecutado. |
| PctAvanceGeneral | decimal(9,6) | % de avance declarado (NULL en 224 reportes). |
| PctAvancePlan | decimal(9,6) | % plan declarado (casi siempre NULL en el origen). |
| SpiReportado | decimal(9,4) | SPI informado en el origen (solo en las últimas semanas). |
| PctRealPonderadoReportado / PctPlanPonderadoReportado | decimal(9,6) | Ponderados informados en el origen (solo en las últimas semanas); para el cálculo usar `TareaSeguimiento`. |
| EsUltimaRevision | bit | 1 = último reporte de la iniciativa (define `EstadoActual`). |

### `rpt.Indicador` – catálogo de KPI (99)

| Columna | Tipo | Significado |
|---|---|---|
| IndicadorKey | int | Clave sustituta. |
| IniciativaKey | int | Iniciativa a la que pertenece el KPI. |
| IdIndicador | nvarchar(25) | Código, p. ej. `PC.01.SV.01.01-1`. |
| NumeroIndicador | int | Correlativo dentro de la iniciativa. |
| Indicador | nvarchar(150) | Descripción del KPI. |
| Formula | nvarchar(200) | Fórmula de cálculo. |
| EstadoIndicador | nvarchar(20) | Conforme / Incompleto / Finalizado. |
| Frecuencia | nvarchar(20) | Mensual, Trimestral, Semestral, Anual, Semanal o «Sin definir». |
| Area | nvarchar(60) | Área medida. |
| UnidadMedida | nvarchar(15) | `%`, `Numero`, `S/.` o «Sin definir» (define el formato). |
| MetaAnual | decimal(19,6) | `kpi_meta` del origen. |
| Proporcionalidad | nvarchar(10) | Directo (más es mejor) / Inverso (menos es mejor) / NULL. |
| Totalizador | nvarchar(10) | Suma / Promedio / Maximo / NULL: cómo se agrega el año. |
| PerspectivaIndicador | nvarchar(60) | Perspectiva BSC del KPI. |
| ObjetivoIndicador | nvarchar(100) | Objetivo del KPI. |
| PilarEstrategico | nvarchar(100) | Pilar estratégico. |
| TieneMetaMensual | bit | 1 = tiene metas mes a mes (5 KPI). |

### `rpt.IndicadorMensual` – KPI × mes (2 376 = 99 × 24, ene-2025 a dic-2026)

| Columna | Tipo | Significado |
|---|---|---|
| IndicadorKey | int | KPI. |
| Fecha | date | Primer día del mes. |
| Valor | decimal(19,6) | Valor real del mes (NULL si no se reportó; 306 con dato). |
| MetaMes | decimal(19,6) | Meta mensual si existe; si no, `MetaAnual`. |
| OrigenMeta | nvarchar(10) | Mensual / Anual / NULL. |
| PctCumplimiento | decimal(19,6) | Directo: `Valor / MetaMes`; Inverso: `MetaMes / Valor` (1 si `Valor = 0`); NULL si falta valor, meta o proporcionalidad, o si la meta de un KPI directo es 0. |

### `rpt.IndicadorAnual` – KPI × año (198 = 99 × 2)

| Columna | Tipo | Significado |
|---|---|---|
| IndicadorKey | int | KPI. |
| Anio | smallint | 2025 o 2026. |
| MesesConValor | int | Meses con valor reportado. |
| ValorAnual | decimal(19,6) | SUM / AVG / MAX de los meses con valor según `Totalizador` (NULL si no hay totalizador o valores). |
| MetaAnual | decimal(19,6) | Metas mensuales del año agregadas con el mismo totalizador; si no hay, `kpi_meta`. |
| PctCumplimientoAnual | decimal(19,6) | Misma regla directo / inverso que el mensual. |

## Validaciones

`07_validaciones.sql` guarda cada prueba en `audit.ResultadoValidacion` (OK / FALLA / INFO) y la vista `audit.v_FilasDescartadasGantt` lista cada fila descartada con su motivo. Resultados y conteos en [`docs/validacion_sql.md`](../docs/validacion_sql.md).
