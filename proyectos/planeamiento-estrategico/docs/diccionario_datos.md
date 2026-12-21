# Diccionario de datos

Columnas de las tablas del modelo semántico, con la vista `rpt.*` de SQL Server de la que salen, y medidas explicadas en lenguaje de negocio.

- **Convenciones.** Los porcentajes se guardan como fracción (0,52 = 52 %). Todas las fechas son de tipo fecha, sin hora. Las columnas con «Visible = No» son técnicas: claves, pesos o valores que solo se consumen a través de medidas.
- **Origen.** Cada tabla del modelo importa una vista `rpt.*` sin transformaciones en Power Query; solo cambian los nombres de columna. Reglas de limpieza, conteos y notas del contrato SQL: [`../sql/README.md`](../sql/README.md).
- **Grano y relaciones:** [`modelo_datos.md`](modelo_datos.md). **DAX completo y formato de cada medida:** [`medidas.md`](medidas.md) y el TMDL en `powerbi/PlaneamientoEstrategico.SemanticModel/definition/tables/_Medidas.tmdl`.

## Tablas y columnas

### Iniciativa · `rpt.Iniciativa`

Grano: 1 fila por iniciativa (42).

| Columna en el modelo | Columna en `rpt.Iniciativa` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| IniciativaKey | IniciativaKey | int | Entero | No | Clave sustituta. |
| Código | Codigo | nvarchar(20) | Texto | Sí | Código de negocio, p. ej. `PP.04.RT.01.05` (perspectiva.n.unidad.n.n). |
| Iniciativa | Iniciativa | nvarchar(150) | Texto | Sí | Nombre de la iniciativa. |
| Código Unidad | CodigoUnidad | char(2) | Texto | Sí | CP, RT, IN, SV. |
| Unidad de Negocio | UnidadNegocio | nvarchar(50) | Texto | Sí | Corporativo, Retail, Industrial, Servicios. |
| Orden Unidad | OrdenUnidad | tinyint | Entero | No | 1–4, para ordenar `UnidadNegocio`. |
| Gerencia | Gerencia | nvarchar(100) | Texto | Sí | Gerencia responsable. |
| Área | Area | nvarchar(100) | Texto | Sí | Área. |
| Código Perspectiva | PerspectivaCodigo | nvarchar(5) | Texto | Sí | PF, PC, PP, PA, PS (Balanced Scorecard). |
| Perspectiva | Perspectiva | nvarchar(100) | Texto | Sí | `PP - Procesos internos`, etc. |
| Código Pilar | PilarCodigo | nvarchar(5) | Texto | Sí | Sigla del pilar estratégico. |
| Pilar Estratégico | PilarEstrategico | nvarchar(100) | Texto | Sí | `EOP - Excelencia operacional`, etc. |
| Objetivo Estratégico | ObjetivoEstrategico | nvarchar(150) | Texto | Sí | Objetivo estratégico. |
| Squad | Squad | nvarchar(50) | Texto | Sí | Equipo o frente. |
| Prioridad | Prioridad | tinyint | Entero | Sí | 1 a 3. |
| Responsable | Responsable | nvarchar(60) | Texto | Sí | Líder de la iniciativa (ficticio). |
| Sponsor | Sponsor | nvarchar(60) | Texto | Sí | Sponsor ejecutivo (ficticio). |
| Inicio Proyectado | InicioProyectado | date | Fecha | Sí | Fechas plan del maestro. |
| Fin Proyectado | FinProyectado | date | Fecha | Sí | Fechas plan del maestro. |
| Duración Hábil | DuracionHabil | int | Entero | Sí | Días lunes a viernes entre inicio y fin plan. |
| Fecha Registro | FechaRegistro | date | Fecha | Sí | Fecha de alta de la iniciativa. |
| Estado Actual | EstadoActual | nvarchar(20) | Texto | Sí | `estado_interno` de la última revisión: En proceso / En espera / Cancelado / Ejecutado. |
| Fecha Última Revisión | FechaUltimaRevision | date | Fecha | Sí | Fecha real de esa última revisión. |
| % Avance Declarado Actual | PctAvanceGeneralActual | decimal(9,6) | Decimal | Sí | % de avance declarado en la última revisión. |
| Cantidad Tareas | CantidadTareas | int | Entero | Sí | Tareas en el Gantt (0 = sin Gantt). |
| Tiene Gantt | TieneGantt | bit | Sí/No | Sí | La iniciativa tiene tareas (34 de 42). |

### Tarea · `rpt.Tarea`

Grano: 1 fila por tarea del Gantt, con el plan vigente (1 196).

| Columna en el modelo | Columna en `rpt.Tarea` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| TareaKey | TareaKey | int | Entero | No | Clave sustituta. |
| IniciativaKey | IniciativaKey | int | Entero | No | Iniciativa a la que pertenece. |
| Número Actividad | NumeroActividad | int | Entero | Sí | Número de la actividad (fase). |
| Actividad | Actividad | nvarchar(150) | Texto | Sí | Texto original `NN. Nombre` (ordenar por `NumeroActividad`). |
| Nombre Actividad | NombreActividad | nvarchar(150) | Texto | Sí | Nombre sin numeración. |
| Número Tarea | NumeroTarea | nvarchar(10) | Texto | Sí | `2.2` (14 filas de origen no traen subíndice: `21`). |
| Tarea | Tarea | nvarchar(200) | Texto | Sí | Texto original `N.M. Texto`. |
| Nombre Tarea | NombreTarea | nvarchar(200) | Texto | Sí | Texto sin numeración. |
| Orden Tarea | OrdenTarea | int | Entero | Sí | Actividad × 1000 + subíndice: orden del Gantt. |
| Responsable | Responsable | nvarchar(60) | Texto | Sí | Responsable vigente. |
| Inicio Proyectado | InicioProyectado | date | Fecha | Sí | Plan vigente (última revisión). |
| Fin Proyectado | FinProyectado | date | Fecha | Sí | Plan vigente (última revisión). |
| Duración Hábil | DuracionHabil | int | Entero | Sí | NETWORKDAYS del plan vigente; 0 si las fechas están invertidas. |
| Fechas Invertidas | FechasInvertidas | bit | Sí/No | Sí | Fin < inicio en el origen (3 tareas). |
| % Avance Actual | PctAvanceActual | decimal(9,6) | Decimal | Sí | % de avance en la foto más reciente. |
| Estado Cumplimiento Actual | EstadoCumplimientoActual | nvarchar(15) | Texto | Sí | Estado de cumplimiento en la foto más reciente. |
| Inicio Real | InicioReal | date | Fecha | Sí | Fechas reales (NULL si no hay o eran basura). |
| Fin Real | FinReal | date | Fecha | Sí | Fechas reales (NULL si no hay o eran basura). |
| Días Fuera Plazo Actual | DiasFueraPlazoActual | int | Entero | Sí | Días fuera de plazo en la foto más reciente. |

### Seguimiento Tareas · `rpt.TareaSeguimiento`

Grano: tarea × viernes de corte, serie semanal completa (39 371).

| Columna en el modelo | Columna en `rpt.TareaSeguimiento` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| TareaKey | TareaKey | int | Entero | No | Tarea. |
| Fecha Corte | FechaCorte | date | Fecha | No | Viernes de corte. |
| Fecha Revisión | FechaRevision | date | Fecha | Sí | Fecha real de la foto usada (puede ser de una semana anterior). |
| Es Revisión Semana | EsRevisionSemana | bit | Sí/No | Sí | 1 = la tarea se revisó esa semana; 0 = valor arrastrado. |
| % Avance | PctAvance | decimal(9,6) | Decimal | Sí | % de avance real de la tarea (NULL en 15 fotos de origen). |
| % Plan | PctPlan | decimal(9,6) | Decimal | Sí | % planificado al viernes de corte (0 antes del inicio, 1 después del fin, proporción de días hábiles en medio). |
| Duración Hábil | DuracionHabil | int | Entero | No | Peso de la tarea: NETWORKDAYS del plan vigente en esa foto. |
| Avance Ponderado | AvancePonderado | decimal(18,6) | Decimal | No | `PctAvance × DuracionHabil` (NULL → 0). |
| Plan Ponderado | PlanPonderado | decimal(18,6) | Decimal | No | `PctPlan × DuracionHabil`. |
| Estado Avance | EstadoAvance | nvarchar(15) | Texto | Sí | Recalculado desde `PctAvance`: No iniciado / En proceso / Ejecutado. |
| Estado Cumplimiento | EstadoCumplimiento | nvarchar(15) | Texto | Sí | Del origen: Ejecutado / En proceso / No iniciado / Atrasado / Desfasado. |
| Inicio Real | InicioReal | date | Fecha | Sí | Fechas reales limpias. |
| Fin Real | FinReal | date | Fecha | Sí | Fechas reales limpias. |
| Días Fuera Plazo | DiasFueraPlazo | int | Entero | No | Días fuera de plazo reportados. |
| Es Atrasada | EsAtrasada | bit | Sí/No | Sí | `EstadoCumplimiento <> 'Ejecutado'` y `DiasFueraPlazo > 0`: base del promedio de días de atraso. |
| Es Último Corte | EsUltimoCorte | bit | Sí/No | No | 1 = foto más reciente de cada tarea. |

### Avance Iniciativa · `rpt.AvanceIniciativa`

Grano: iniciativa × viernes de corte, reporte semanal de estado (1 533).

| Columna en el modelo | Columna en `rpt.AvanceIniciativa` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| IniciativaKey | IniciativaKey | int | Entero | No | Iniciativa. |
| Fecha Corte | FechaCorte | date | Fecha | No | Viernes de corte. |
| Fecha Revisión | FechaRevision | date | Fecha | Sí | Fecha real del reporte. |
| Estado Interno | EstadoInterno | nvarchar(20) | Texto | Sí | En proceso / En espera / Cancelado / Ejecutado. |
| % Avance General | PctAvanceGeneral | decimal(9,6) | Decimal | Sí | % de avance declarado (NULL en 224 reportes). |
| % Avance Plan | PctAvancePlan | decimal(9,6) | Decimal | No | % plan declarado (casi siempre NULL en el origen). |
| SPI Reportado | SpiReportado | decimal(9,4) | Decimal | No | SPI informado en el origen (solo en las últimas semanas). |
| % Real Ponderado Reportado | PctRealPonderadoReportado | decimal(9,6) | Decimal | No | Ponderados informados en el origen (solo en las últimas semanas); para el cálculo usar `TareaSeguimiento`. |
| % Plan Ponderado Reportado | PctPlanPonderadoReportado | decimal(9,6) | Decimal | No | Ponderados informados en el origen (solo en las últimas semanas); para el cálculo usar `TareaSeguimiento`. |
| Es Última Revisión | EsUltimaRevision | bit | Sí/No | No | 1 = último reporte de la iniciativa (define `EstadoActual`). |

### Indicador · `rpt.Indicador`

Grano: 1 fila por KPI (99).

| Columna en el modelo | Columna en `rpt.Indicador` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| IndicadorKey | IndicadorKey | int | Entero | No | Clave sustituta. |
| IniciativaKey | IniciativaKey | int | Entero | No | Iniciativa a la que pertenece el KPI. |
| Id Indicador | IdIndicador | nvarchar(25) | Texto | Sí | Código, p. ej. `PC.01.SV.01.01-1`. |
| Número Indicador | NumeroIndicador | int | Entero | Sí | Correlativo dentro de la iniciativa. |
| Indicador | Indicador | nvarchar(150) | Texto | Sí | Descripción del KPI. |
| Fórmula | Formula | nvarchar(200) | Texto | Sí | Fórmula de cálculo. |
| Estado Indicador | EstadoIndicador | nvarchar(20) | Texto | Sí | Conforme / Incompleto / Finalizado. |
| Frecuencia | Frecuencia | nvarchar(20) | Texto | Sí | Mensual, Trimestral, Semestral, Anual, Semanal o «Sin definir». |
| Área | Area | nvarchar(60) | Texto | Sí | Área medida. |
| Unidad Medida | UnidadMedida | nvarchar(15) | Texto | Sí | `%`, `Numero`, `S/.` o «Sin definir» (define el formato). |
| Meta Anual | MetaAnual | decimal(19,6) | Decimal | Sí | `kpi_meta` del origen. |
| Proporcionalidad | Proporcionalidad | nvarchar(10) | Texto | Sí | Directo (más es mejor) / Inverso (menos es mejor) / NULL. |
| Totalizador | Totalizador | nvarchar(10) | Texto | Sí | Suma / Promedio / Maximo / NULL: cómo se agrega el año. |
| Perspectiva Indicador | PerspectivaIndicador | nvarchar(60) | Texto | Sí | Perspectiva BSC del KPI. |
| Objetivo Indicador | ObjetivoIndicador | nvarchar(100) | Texto | Sí | Objetivo del KPI. |
| Pilar Estratégico | PilarEstrategico | nvarchar(100) | Texto | Sí | Pilar estratégico. |
| Tiene Meta Mensual | TieneMetaMensual | bit | Sí/No | Sí | 1 = tiene metas mes a mes (5 KPI). |

### Indicador Mensual · `rpt.IndicadorMensual`

Grano: KPI × mes, ene-2025 a dic-2026 (2 376).

| Columna en el modelo | Columna en `rpt.IndicadorMensual` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| IndicadorKey | IndicadorKey | int | Entero | No | KPI. |
| Fecha | Fecha | date | Fecha | No | Primer día del mes. |
| Valor Mensual | Valor | decimal(19,6) | Decimal | No | Valor real del mes (NULL si no se reportó; 306 con dato). |
| Meta Mensual | MetaMes | decimal(19,6) | Decimal | No | Meta mensual si existe; si no, `MetaAnual`. |
| Origen Meta | OrigenMeta | nvarchar(10) | Texto | Sí | Mensual / Anual / NULL. |
| % Cumplimiento Mensual | PctCumplimiento | decimal(19,6) | Decimal | No | Directo: `Valor / MetaMes`; Inverso: `MetaMes / Valor` (1 si `Valor = 0`); NULL si falta valor, meta o proporcionalidad, o si la meta de un KPI directo es 0. |

### Indicador Anual · `rpt.IndicadorAnual`

Grano: KPI × año, 2025 y 2026 (198).

| Columna en el modelo | Columna en `rpt.IndicadorAnual` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| IndicadorKey | IndicadorKey | int | Entero | No | KPI. |
| Año | Anio | smallint | Entero | Sí | 2025 o 2026. |
| Meses con Valor | MesesConValor | int | Entero | Sí | Meses con valor reportado. |
| Valor Anual | ValorAnual | decimal(19,6) | Decimal | No | SUM / AVG / MAX de los meses con valor según `Totalizador` (NULL si no hay totalizador o valores). |
| Meta Anual Agregada | MetaAnual | decimal(19,6) | Decimal | No | Metas mensuales del año agregadas con el mismo totalizador; si no hay, `kpi_meta`. |
| % Cumplimiento Anual | PctCumplimientoAnual | decimal(19,6) | Decimal | No | Misma regla directo / inverso que el mensual. |

### Fecha · `rpt.Fecha`

Grano: día, 2024 a 2028 (1 827).

| Columna en el modelo | Columna en `rpt.Fecha` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| Fecha | Fecha | date | Fecha | Sí | Día (clave). |
| Año | Anio | smallint | Entero | Sí | Año. |
| Trimestre | Trimestre | tinyint | Entero | Sí | 1–4. |
| Nombre Trimestre | NombreTrimestre | char(2) | Texto | Sí | T1–T4. |
| Mes | Mes | tinyint | Entero | Sí | 1–12 (ordenar `NombreMes` por esta columna). |
| Nombre Mes | NombreMes | nvarchar(10) | Texto | Sí | Enero … Diciembre (se usa «Setiembre», como en Perú). |
| Mes Abreviado | MesAbreviado | nchar(3) | Texto | Sí | Ene … Dic. |
| Año Mes | AnioMes | char(7) | Texto | Sí | `2025-01`. |
| Año Mes Orden | AnioMesOrden | int | Entero | No | 202501, para ordenar `AnioMes`. |
| Inicio Mes | InicioMes | date | Fecha | Sí | Primer día del mes. |
| Semana ISO | SemanaIso | tinyint | Entero | Sí | Semana ISO 8601. |
| Día Semana | DiaSemana | tinyint | Entero | Sí | 1 = lunes … 7 = domingo. |
| Nombre Día | NombreDia | nvarchar(10) | Texto | Sí | Lunes … Domingo. |
| Es Hábil | EsHabil | bit | Sí/No | Sí | Lunes a viernes (sin feriados). |
| Viernes Corte | ViernesCorte | date | Fecha | Sí | Viernes de la semana de esa fecha. |

### Fecha Corte · `rpt.FechaCorte`

Grano: viernes de corte, 13/06/2025 a 07/08/2026 (61).

| Columna en el modelo | Columna en `rpt.FechaCorte` | Tipo SQL | Tipo en el modelo | Visible | Descripción |
|---|---|---|---|---|---|
| Fecha Corte | FechaCorte | date | Fecha | Sí | Viernes de corte (clave). |
| Etiqueta Corte | EtiquetaCorte | nvarchar(14) | Texto | Sí | `Vie 07/08/2026`, para el segmentador. |
| Año | Anio | smallint | Entero | Sí | Año del corte. |
| Semana ISO | SemanaIso | tinyint | Entero | Sí | Semana ISO. |
| Tiene Avance | TieneAvance | bit | Sí/No | Sí | Hay reporte de estado de iniciativas ese viernes. |
| Tiene Gantt | TieneGantt | bit | Sí/No | Sí | Hubo revisiones de tareas esa semana (51 de 61). |
| Es Último Corte | EsUltimoCorte | bit | Sí/No | Sí | 1 solo en el último viernes (valor por defecto del segmentador). |
## Medidas en lenguaje de negocio

Las 48 medidas están en la tabla `_Medidas`, agrupadas en cinco carpetas. Salvo las de indicadores, todas se calculan **en un solo viernes de corte**: el que se elige en el segmentador o, si no se elige ninguno, el último (07/08/2026).

### Portafolio

| Medida | Qué responde |
|---|---|
| Total Iniciativas | Cuántas iniciativas hay con los filtros aplicados (unidad, gerencia, pilar, etc.). |
| Estado a la Fecha de Corte | Estado de una iniciativa (En proceso, En espera, Ejecutado o Cancelado) según su último reporte semanal hasta el corte. |
| Iniciativas En Proceso / En Espera / Ejecutadas / Canceladas | Cuántas iniciativas hay en cada estado en el corte. |
| Iniciativas Activas | Iniciativas que siguen abiertas (en proceso + en espera). |

### Avance y SPI

| Medida | Qué responde |
|---|---|
| % Avance Real Global | Cuánto se ha avanzado, con cada tarea ponderada por su duración en días hábiles. Es la cifra de control y la línea «Real» de la curva S. |
| % Avance Plan Global | Cuánto se debía haber avanzado a la fecha de corte según el cronograma vigente, con la misma ponderación. Es la línea «Plan» de la curva S. |
| SPI Global | Real ÷ plan con la ponderación por duración. 1 = según plan; menos de 1 = atraso. |
| % Avance Real Ponderado / % Avance Plan Ponderado / SPI | Las mismas cifras agregadas como las reporta la gestión: promedio por unidad de los promedios por gerencia de cada iniciativa. Son las de las tarjetas y el semáforo. |
| Brecha Avance | Puntos porcentuales de diferencia entre el avance real y el plan (negativo = atraso). |
| SPI Semana Anterior / Variación SPI Semanal | SPI del viernes previo y cuánto mejoró o empeoró en la última semana. |
| Estado SPI / Color SPI | Semáforo del SPI (En plazo ≥ 1,00 · En riesgo 0,90–1,00 · Atrasado < 0,90) y su color para el formato condicional. |
| % Avance Real / Plan Iniciativa, SPI Iniciativa, Brecha Avance Iniciativa | Las cifras de cada fila en la tabla de iniciativas; quedan en blanco en los totales para no mezclar agregaciones. |

### Tareas

| Medida | Qué responde |
|---|---|
| Total Tareas | Tareas en seguimiento en el corte. En la curva S se muestra como «Tareas en seguimiento» y explica los cambios de base. |
| Tareas Ejecutadas / En Proceso / No Iniciadas / Estado Atrasado / Desfasadas | Tareas según el estado de cumplimiento informado en el Gantt. |
| % Tareas Ejecutadas | Proporción de tareas terminadas. |
| Tareas Atrasadas | Tareas no ejecutadas que ya superaron su fecha fin (días fuera de plazo > 0). |
| Días de Atraso Promedio | Profundidad del atraso: días fuera de plazo promedio de las tareas atrasadas. |

### Indicadores

| Medida | Qué responde |
|---|---|
| Total Indicadores | Cuántos KPI hay con los filtros aplicados. |
| Valor / Meta del Mes | Real y meta del KPI en el periodo. Con más de un mes se agregan según el totalizador del KPI (suma, promedio o máximo). Solo devuelven valor con un KPI en contexto, porque sumar KPI de unidades distintas no tiene sentido. |
| % Cumplimiento | Real frente a meta en una escala común: KPI directo (más es mejor) = real ÷ meta; KPI inverso (menos es mejor) = meta ÷ real. |
| Valor Formateado / Meta Formateada | Real y meta como texto, con el formato de su unidad (S/., %, número). |
| Real 2025 / Real 2026, % Cumplimiento 2025 / 2026 | Cierre anual del KPI y su cumplimiento. En blanco si el KPI no tiene totalizador o no tiene valores ese año. |
| Estado Cumplimiento KPI / Color Cumplimiento KPI | Semáforo del KPI (Cumple ≥ 100 % · En riesgo 90–100 % · No cumple < 90 %) y su color. |

### Formato y UX

| Medida | Qué responde |
|---|---|
| Fecha de Corte Seleccionada | Viernes en el que se evalúa el reporte. Reemplaza a «hoy», así el reporte es reproducible. |
| Título Avance / Título Tareas / Título Indicadores | Subtítulos dinámicos de cada página, p. ej. «Avance al 07/08/2026 · 42 iniciativas». |
| Texto Corte | Corte en uso, p. ej. «Corte: Vie 07/08/2026». |
