# Modelo semántico – catálogo de medidas y relaciones

Proyecto: `powerbi/PlaneamientoEstrategico.pbip` (TMDL en `PlaneamientoEstrategico.SemanticModel/definition`).
Origen: vistas `rpt.*` de la base SQL Server `PlaneamientoEstrategico`, modo Import. Parámetros M: `Servidor` (`localhost`) y `Base de Datos` (`PlaneamientoEstrategico`). Cultura `es-ES`, sin fecha/hora automática, medidas implícitas desactivadas.

## Tablas

| Tabla | Vista | Grano | Filas |
|---|---|---|---:|
| Iniciativa | `rpt.Iniciativa` | iniciativa | 42 |
| Tarea | `rpt.Tarea` | tarea del Gantt (plan vigente) | 1 196 |
| Seguimiento Tareas | `rpt.TareaSeguimiento` | tarea × viernes de corte (foto semanal) | 39 371 |
| Avance Iniciativa | `rpt.AvanceIniciativa` | iniciativa × viernes de corte (reporte de estado) | 1 533 |
| Indicador | `rpt.Indicador` | KPI | 99 |
| Indicador Mensual | `rpt.IndicadorMensual` | KPI × mes | 2 376 |
| Indicador Anual | `rpt.IndicadorAnual` | KPI × año | 198 |
| Fecha | `rpt.Fecha` | día 2024-2028 (marcada como tabla de fechas) | 1 827 |
| Fecha Corte | `rpt.FechaCorte` | viernes de corte | 61 |
| _Medidas | — | tabla vacía que solo contiene medidas | — |

Claves (`…Key`), columnas que solo sirven a medidas (ponderados, duración, días fuera de plazo, valores de KPI) y columnas de orden están ocultas. Los nombres de mes, día, trimestre, etiqueta de corte y unidad de negocio se ordenan por su columna numérica (`sortByColumn`).

## Relaciones

Todas uno a muchos, dirección única (de la dimensión al hecho), activas.

| Desde (1) | Hacia (*) | Columna | Para qué |
|---|---|---|---|
| Iniciativa | Tarea | IniciativaKey | Filtrar el Gantt por iniciativa |
| Tarea | Seguimiento Tareas | TareaKey | Cadena Iniciativa → Tarea → Seguimiento |
| Iniciativa | Avance Iniciativa | IniciativaKey | Estado semanal de cada iniciativa |
| Iniciativa | Indicador | IniciativaKey | KPI de cada iniciativa |
| Indicador | Indicador Mensual | IndicadorKey | Serie mensual del KPI |
| Indicador | Indicador Anual | IndicadorKey | Cierre anual del KPI |
| Fecha Corte | Seguimiento Tareas | Fecha Corte | Segmentador de corte semanal |
| Fecha Corte | Avance Iniciativa | Fecha Corte | Segmentador de corte semanal |
| Fecha | Indicador Mensual | Fecha | Filtro de periodo de los KPI |

No hay roles de fecha múltiples: cada hecho tiene una sola fecha de análisis, así que no hacen falta relaciones inactivas ni `USERELATIONSHIP`. `Seguimiento Tareas[IniciativaKey]` no se importa para no crear un segundo camino de filtro.

## Reglas comunes

- **Un solo viernes de corte.** Los hechos de seguimiento son fotos semanales y no se suman entre cortes. Las medidas de estado, avance, SPI y tareas se evalúan en `[Fecha de Corte Seleccionada]`: el viernes elegido en `Fecha Corte` o, sin selección, el último (07/08/2026). Con `Fecha Corte` en el eje de un gráfico, cada punto usa su propio viernes (curva S y tendencia).
- **Dos agregaciones de avance.** *Global* = Σ avance × duración / Σ duración (pondera por días hábiles; es la cifra de control). *Ponderado* = promedio de promedios unidad de negocio → gerencia → iniciativa, como el reporte de gestión original (cada iniciativa pesa igual dentro de su gerencia). En una fila de iniciativa ambas coinciden.
- **KPI uno a uno.** Las medidas de valor y meta solo devuelven dato con un KPI en contexto: sumar KPI de distinta unidad no tiene sentido.

## Medidas

### Portafolio

| Medida | Qué responde | DAX resumido | Formato |
|---|---|---|---|
| Total Iniciativas | ¿Cuántas iniciativas hay en el filtro? | `COUNTROWS(Iniciativa) + 0` | `#,##0` |
| Estado a la Fecha de Corte | ¿En qué estado estaba esta iniciativa en el corte? | Estado del último reporte de `Avance Iniciativa` con corte ≤ viernes seleccionado; solo con una iniciativa | texto |
| Iniciativas En Proceso / En Espera / Ejecutadas / Canceladas | ¿Cuántas iniciativas hay en cada estado en el corte? | `COUNTROWS(FILTER(VALUES(Iniciativa[IniciativaKey]), [Estado a la Fecha de Corte] = "…"))` | `#,##0` |
| Iniciativas Activas | ¿Cuántas siguen abiertas? | En proceso + En espera | `#,##0` |

### Avance y SPI

| Medida | Qué responde | DAX resumido | Formato |
|---|---|---|---|
| % Avance Real Global | Avance real ponderado por duración en el corte (curva S, cifra de control) | `DIVIDE(SUM(Avance Ponderado), SUM(Duración Hábil))` en el corte | `0.0%` |
| % Avance Plan Global | Avance que se debía tener en el corte | `DIVIDE(SUM(Plan Ponderado), SUM(Duración Hábil))` en el corte | `0.0%` |
| SPI Global | Desempeño del cronograma ponderado por duración | `DIVIDE([% Avance Real Global], [% Avance Plan Global])` | `0.00` |
| % Avance Real Ponderado | Avance real como lo reporta la gestión (promedio de promedios) | `AVERAGEX(Unidad, AVERAGEX(Gerencia, AVERAGEX(Iniciativa, [% Avance Real Global])))` | `0.0%` |
| % Avance Plan Ponderado | Avance plan con la misma agregación | ídem con `[% Avance Plan Global]` | `0.0%` |
| SPI | SPI de las tarjetas y del semáforo | ídem con `[SPI Global]` por iniciativa | `0.00` |
| Brecha Avance | ¿Cuántos puntos por encima o debajo del plan? | `[% Avance Real Ponderado] − [% Avance Plan Ponderado]` | `+0.0%` |
| SPI Semana Anterior | SPI del viernes previo | `[SPI]` evaluado en el corte anterior | `0.00` |
| Variación SPI Semanal | ¿Mejoró o empeoró el SPI esta semana? | `[SPI] − [SPI Semana Anterior]` | `+0.00` |
| Estado SPI | Semáforo: En plazo (≥ 1), En riesgo (0,90–1), Atrasado (< 0,90) | `SWITCH(TRUE(), …)` | texto |
| Color SPI | Color hexadecimal para formato condicional | `#1B7F5A` / `#D99A00` / `#C0392B` / gris | texto |
| Por iniciativa: % Avance Real Iniciativa, % Avance Plan Iniciativa, SPI Iniciativa, Brecha Avance Iniciativa | Valores de cada fila en una tabla de iniciativas (en blanco en los totales) | `IF(HASONEVALUE(Iniciativa[IniciativaKey]), [… Global])` | `0.0%` / `0.00` |

### Tareas (todas en el corte seleccionado)

| Medida | Qué responde | DAX resumido | Formato |
|---|---|---|---|
| Total Tareas | Tareas con foto en el corte | `COUNTROWS('Seguimiento Tareas')` en el corte | `#,##0` |
| Tareas Ejecutadas / En Proceso / No Iniciadas / Estado Atrasado / Desfasadas | Tareas por estado de cumplimiento del origen | `CALCULATE([Total Tareas], Estado Cumplimiento = "…")` | `#,##0` |
| % Tareas Ejecutadas | Proporción de tareas terminadas | `DIVIDE([Tareas Ejecutadas], [Total Tareas])` | `0.0%` |
| Tareas Atrasadas | Tareas no ejecutadas con días fuera de plazo > 0 | `CALCULATE([Total Tareas], Es Atrasada = TRUE)` | `#,##0` |
| Días de Atraso Promedio | ¿Cuántos días de atraso llevan, en promedio, las tareas atrasadas? | `AVERAGE(Días Fuera Plazo)` con `Es Atrasada = TRUE` | `#,##0.0` |

### Indicadores

| Medida | Qué responde | DAX resumido | Formato |
|---|---|---|---|
| Total Indicadores | KPI en el filtro | `COUNTROWS(Indicador) + 0` | `#,##0` |
| Valor | Valor real del KPI (un mes o más agregados por totalizador) | un mes: el valor; más de uno: Suma / Promedio / Máximo según `Totalizador` | `#,##0.00` |
| Meta del Mes | Meta del KPI en el periodo | ídem con la meta; si no hay metas mensuales, la meta anual | `#,##0.00` |
| % Cumplimiento | Cumplimiento frente a la meta | Directo: Valor ÷ Meta; Inverso: Meta ÷ Valor (1 si Valor = 0) | `0.0%` |
| Valor Formateado / Meta Formateada | Texto con el formato de la unidad (`%`, `S/.`, número) | `FORMAT` según `Unidad Medida` | texto |
| Real 2025 / Real 2026 | Cierre anual del KPI según su totalizador | `Indicador Anual[Valor Anual]` del año | `#,##0.00` |
| % Cumplimiento 2025 / 2026 | Cumplimiento anual | `Indicador Anual[% Cumplimiento Anual]` del año | `0.0%` |
| Estado Cumplimiento KPI | Semáforo: Cumple (≥ 100 %), En riesgo (90–100 %), No cumple (< 90 %) | `SWITCH(TRUE(), …)` sobre `[% Cumplimiento]` | texto |
| Color Cumplimiento KPI | Color hexadecimal del semáforo | mismos colores que el SPI | texto |

### Formato y UX

| Medida | Qué responde | Ejemplo |
|---|---|---|
| Fecha de Corte Seleccionada | Viernes en el que se evalúa el reporte (reemplaza a `NOW()`) | 07/08/2026 |
| Título Avance | Título de la vista principal | «Avance al 07/08/2026 · 42 iniciativas» |
| Título Tareas | Título de la vista por actividad | «Tareas al 07/08/2026 · 1.196 tareas · 217 atrasadas» |
| Título Indicadores | Título de la vista de indicadores con el periodo filtrado | «Indicadores · ene-2025 a dic-2026 · 99 KPI» |
| Texto Corte | Pie o cabecera con el corte en uso | «Corte: Vie 07/08/2026» |

Los textos usan la cultura `es-ES` del modelo (separador de miles con punto, meses abreviados en español).
