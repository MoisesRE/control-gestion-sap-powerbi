# Validación de la capa SQL

Ejecución: `scripts/cargar_bd.ps1` (2026-12-19, SQL Server 2025 Express). Reconstrucción completa sin errores en unos 30 s; se ejecutó dos veces seguidas para comprobar que es idempotente.

Dos niveles de control:

1. **Dentro de SQL** (`sql/07_validaciones.sql`): 42 pruebas de control, todas OK, y 18 informativas (la 42.ª se añadió en la fase 5). Quedan en `audit.ResultadoValidacion`.
2. **Contraste independiente** (`scripts/validar_contra_csv.py`): pandas recalcula las métricas clave directamente desde los CSV, sin pasar por SQL, y las compara con las vistas `rpt.*`: 24 de 24 coinciden (tolerancia 0,0001).

## Conteos por tabla

| Objeto | Filas | Control |
|---|---:|---|
| `stg.*` (5 tablas) | 42 / 1 533 / 10 265 / 99 / 60 | = filas de cada CSV |
| `dim.Fecha` | 1 827 | 2024-01-01 a 2028-12-31 |
| `dim.UnidadNegocio` | 4 | CP, RT, IN, SV |
| `dim.Iniciativa` | 42 | = maestro |
| `dim.Tarea` | 1 196 | 1 200 tareas del Gantt − 4 de la iniciativa excluida |
| `dim.Indicador` | 99 | = catálogo |
| `fact.AvanceIniciativa` | 1 533 | = CSV (no hubo dos reportes en la misma semana) |
| `fact.TareaSeguimiento` | 39 371 | 9 805 fotos reales + 29 566 semanas arrastradas (serie completa) |
| `fact.IndicadorMensual` | 2 376 | 99 KPI × 24 meses; 306 con valor, 280 con % de cumplimiento |
| `rpt.FechaCorte` | 61 | todos los viernes del 2025-06-13 al 2026-08-07 (corregido en la fase 5; antes 52) |
| `rpt.IndicadorAnual` | 198 | 99 KPI × 2 años |

## Qué se verificó

| Bloque | Resultado |
|---|---|
| Carga: filas de `stg` = filas de cada CSV | OK (5/5) |
| Reconciliación del Gantt: 10 265 = 9 805 válidas + 1 (R8) + 20 (R9) + 439 (R10) | OK |
| Integridad referencial: 10 FK habilitadas y confiables; ningún código de avance, Gantt o KPI sin iniciativa (salvo R9); ninguna meta sin KPI | OK |
| Unicidad del grano: 0 duplicados en tarea × corte, iniciativa × corte y KPI × mes; las vistas `rpt` no multiplican filas | OK |
| Reglas de limpieza: 4 unidades de negocio tras normalizar; estados dentro de catálogo; 0 fechas < 2000; 0 estados numéricos; todos los cortes son viernes; % entre 0 y 1 | OK |
| Funciones: NETWORKDAYS (10, 0 y 261 días en casos conocidos), viernes de corte, % plan a mitad de tarea = 0,5 | OK |
| 1 sola última revisión por iniciativa y 1 sola foto de último corte por tarea | OK |

## Métricas de negocio: SQL frente a pandas (desde los CSV)

| Métrica | CSV (pandas) | SQL (`rpt`) |
|---|---:|---:|
| Iniciativas por estado actual: En proceso / En espera / Cancelado / Ejecutado | 31 / 8 / 2 / 1 | 31 / 8 / 2 / 1 |
| Tareas atrasadas al último corte (no ejecutadas, días > 0) | 217 | 217 |
| Días de atraso promedio | 69,03 | 69,03 |
| % real ponderado del portafolio (último corte) | 51,77 % | 51,77 % |
| SPI ponderado del portafolio | 0,6244 | 0,6244 |
| Máx. diferencia de % real / % plan ponderado por iniciativa (34 iniciativas con Gantt) | – | 0,0000 / 0,0000 |
| KPI-mes con % de cumplimiento | 280 | 280 |
| Máx. diferencia de % de cumplimiento mensual (2 376 filas) | – | 0,0000 |
| `PS.01.CP.04.01-3` jun-2026 (directo) | 2,5187 | 2,5187 |
| `PS.01.CP.04.01-2` jun-2026 (inverso) | 0,8318 | 0,8318 |
| `PC.01.SV.01.01-7` jul-2026 (con meta mensual) | 0,8751 | 0,8751 |
| KPI-año con valor anual según totalizador | 55 | 55 |

## Reglas de limpieza aplicadas y filas descartadas

| Regla | Tratamiento | Filas |
|---|---|---:|
| R2 Unidad de negocio en mayúsculas (`CORPORATIVO`) | Tipo oración | 5 294 (Gantt) |
| R3 Estados con mayúsculas distintas | Tipo oración + catálogo cerrado | – |
| R4 Fechas de iniciativas como texto `d/mm/yyyy` | `DATE` (estilo 103) | 84 valores |
| R5 `inicio_real` / `fin_real` de 1899–1900 | NULL | 73 / 6 |
| R6 `estado_por_avance` con seriales de Excel | Recalculado desde `pct_avance` | 141 |
| R7 Revisiones fuera de viernes | Viernes de corte de la semana | 7 232 Gantt / 112 avance |
| **R8** Fila del Gantt sin fecha de revisión | **Descartada** | **1** |
| **R9** Iniciativa `PC.01.SV.01.03` sin registro en el maestro | **Excluida y reportada** | **20** (4 tareas) |
| **R10** Duplicados tarea × semana | **Se queda 1 fila**: revisión más reciente; empate → mayor % avance → más días fuera de plazo → fin real más reciente | **439** (420 misma fecha + 19 misma semana) |
| Fechas plan invertidas (fin < inicio) | Se marcan, duración hábil 0 | 3 tareas |

Total descartado del Gantt: 460 filas de 10 265 (4,5 %); detalle en la vista `audit.v_FilasDescartadasGantt`. No se descartó ninguna fila de iniciativas, avance, indicadores ni metas.

## Observaciones

- En este extracto `estado_interno` ya trae una sola variante por estado (`En Espera`, `En Proceso`); la regla R3 se aplica igual y deja el catálogo en tipo oración (`En espera`, `En proceso`), alineado con `estado_cumplimiento` del Gantt.
- Los ponderados que trae `avance_iniciativas.csv` (`pct_real_ponderado`, `spi`) solo existen en 11 cortes (abr–jul 2026) y fueron calculados por el reporte original con otra base de tareas; se conservan como «reportados», pero las medidas del modelo deben salir de `rpt.TareaSeguimiento`.
- 48 de 99 KPI no tienen totalizador: su `ValorAnual` queda en NULL (no se inventa una regla de agregación).

## Validación del modelo semántico

Fecha: 2026-12-19. Power BI Desktop 2.159 (oct-2026), PBIP `powerbi/PlaneamientoEstrategico.pbip` abierto, refrescado completo desde SQL Server y consultado con DAX por el MCP de modelado.

### Corrección previa en la capa SQL

La primera consulta en un corte intermedio dio resultados imposibles (5 967 tareas en un viernes con 663). Causa: `rpt.FechaCorte` solo listaba los viernes con revisión real (52), pero `rpt.TareaSeguimiento` arrastra la serie también en 9 viernes sin revisión (26/12/2025 al 20/02/2026), y esas 5 967 filas quedaban sin viernes en la dimensión (Power BI las asigna a la fila en blanco). Se corrigió `sql/06_vistas_rpt.sql` para incluir todos los viernes de la serie (`TieneGantt` sigue marcando solo las 51 semanas con revisión real; `TieneAvance`, las 46 con reporte de estado) y se añadió la prueba «Filas de rpt.TareaSeguimiento / rpt.AvanceIniciativa sin viernes en rpt.FechaCorte» a `07_validaciones.sql` (42 pruebas OK). Las cifras del último corte no cambian.

### Conteos tras el refresco

Las 9 tablas cargan las mismas filas que las vistas: Iniciativa 42, Tarea 1 196, Seguimiento Tareas 39 371, Avance Iniciativa 1 533, Indicador 99, Indicador Mensual 2 376, Indicador Anual 198, Fecha 1 827, Fecha Corte 61. 48 medidas, 0 con error (`INFO.MEASURES()`), 0 tablas `LocalDateTable`.

### Cifras de control (último corte, 07/08/2026)

| Métrica | Control (SQL / pandas) | Modelo (DAX) | Medida |
|---|---:|---:|---|
| Iniciativas En proceso / En espera / Cancelado / Ejecutado | 31 / 8 / 2 / 1 | 31 / 8 / 2 / 1 | `Iniciativas En Proceso` … `Iniciativas Ejecutadas` |
| Tareas atrasadas | 217 | 217 | `Tareas Atrasadas` |
| Días de atraso promedio | 69,03 | 69,03 | `Días de Atraso Promedio` |
| % real ponderado del portafolio | 51,77 % | 51,77 % | `% Avance Real Global` |
| SPI ponderado del portafolio | 0,6244 | 0,6244 | `SPI Global` |
| `PS.01.CP.04.01-3` jun-2026 (directo) | 2,5187 | 2,5187 | `% Cumplimiento` |
| `PS.01.CP.04.01-2` jun-2026 (inverso) | 0,8318 | 0,8318 | `% Cumplimiento` |
| `PC.01.SV.01.01-7` jul-2026 (meta mensual) | 0,8751 | 0,8751 | `% Cumplimiento` |
| KPI-mes con % de cumplimiento | 280 | 280 | `% Cumplimiento` |
| Máx. diferencia `% Cumplimiento` frente a `rpt.IndicadorMensual` (2 376 KPI-mes) | – | 0,0000005 (redondeo) | |
| KPI-año con valor anual | 55 | 55 | `Real 2025` + `Real 2026` |

### Comprobaciones adicionales

- **Corte intermedio 06/03/2026** contra SQL: 26 en proceso / 11 en espera / 2 canceladas (3 iniciativas aún sin reporte), 684 tareas, 119 atrasadas, 87,27 días de atraso, % real global 59,29 %, SPI global 0,6536: todo idéntico.
- **Agregación del reporte de gestión** (promedio de promedios unidad → gerencia → iniciativa) recalculada en SQL: % real 53,80 % y SPI 0,6758, iguales a `% Avance Real Ponderado` y `SPI`. Difieren de las cifras globales (51,77 % y 0,6244) por diseño: la versión global pondera por días hábiles de tarea y la de gestión da el mismo peso a cada iniciativa. Semáforo del SPI al último corte: «Atrasado».
- **Tendencia**: `SPI Semana Anterior` 0,6843 y `Variación SPI Semanal` −0,0085 en el último corte.
- **Textos dinámicos**: «Avance al 07/08/2026 · 42 iniciativas», «Tareas al 07/08/2026 · 1.196 tareas · 217 atrasadas», «Indicadores · ene-2025 a dic-2026 · 99 KPI», «Corte: Vie 07/08/2026».
- **Reapertura**: tras escribir el TMDL normalizado, el PBIP se volvió a abrir, refrescar y consultar con los mismos resultados.

## Curva S: escalón de los dos últimos cortes (fase 7)

**Síntoma.** En la curva S del portafolio, el avance real baja de 63,6 % a 51,8 % y el plan de 96,3 % a 82,9 % entre el 24/07 y el 07/08/2026.

**Causa (comprobada en `fact.TareaSeguimiento`).** No son cortes parciales ni un error de cálculo: cambia la población de tareas. La serie de cada tarea empieza en su primera revisión en el Gantt de origen, y en los dos últimos cortes entran al seguimiento tareas que antes no se habían registrado:

| Corte | Tareas en la serie | Tareas que entran | Duración de las que entran | Real ponderado | Plan ponderado |
|---|---:|---:|---:|---:|---:|
| 24/07/2026 | 864 | 5 | 93 días | 63,6 % | 96,3 % |
| 31/07/2026 | 1 167 | 303 | 14 936 días | 51,5 % | 82,1 % |
| 07/08/2026 | 1 196 | 29 | 673 días | 51,8 % | 82,9 % |

- Las 332 tareas incorporadas pertenecen a iniciativas que ya estaban en seguimiento (ninguna iniciativa nueva) y suman el 31 % de la duración hábil del último corte.
- 188 de ellas tenían inicio planificado antes del 31/07/2026: es un registro tardío de alcance (la planificación detallada se cargó tarde), no trabajo que se haya deshecho.
- Al último corte, las tareas que ya estaban tienen real 64,0 %, plan 96,5 % y SPI 0,66; las incorporadas, real 24,5 %, plan 52,4 % y SPI 0,47. El SPI del portafolio solo pasa de 0,66 a 0,62 porque mide la relación real ÷ plan, que no depende tanto del tamaño de la base.

**Decisión.** Se mantienen los datos tal como están. No se reconstruye el avance real de semanas anteriores para las tareas incorporadas, porque habría que inventarlo. Tampoco se recorta el eje ni se excluyen los dos cortes, porque el último corte es la cifra de control del reporte y en él sí está todo el alcance. En su lugar:

- El visual de la curva S lleva un subtítulo que explica el escalón y remite al SPI como lectura comparable entre cortes.
- La información sobre herramientas de la curva muestra «Tareas en seguimiento» (`Total Tareas`), así se ve que la base pasa de 864 a 1 196 tareas.
- No hubo cambios en SQL ni en el modelo semántico.

**Cifras de control tras el cambio** (refresco en Desktop, consulta DAX al último corte): `% Avance Real Global` 51,77 %, `% Avance Plan Global` 82,91 %, `SPI Global` 0,6244, `% Avance Real Ponderado` 53,80 %, `SPI` 0,6758, `Total Tareas` 1 196. Coinciden con la tabla anterior, así que no hay que actualizarlas.
