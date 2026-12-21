/* =============================================================================
   06_vistas_rpt.sql
   Objetivo : Vistas que consume Power BI (modo Import). Son el CONTRATO entre
              la base y el modelo semántico: nombres en PascalCase, sin tildes,
              sin columnas técnicas, fechas como DATE para relacionarlas con
              rpt.Fecha. El detalle de columnas está en sql/README.md.
   Vistas   : rpt.Fecha, rpt.FechaCorte, rpt.Iniciativa, rpt.Tarea, rpt.Indicador,
              rpt.AvanceIniciativa, rpt.TareaSeguimiento, rpt.IndicadorMensual,
              rpt.IndicadorAnual
   ============================================================================= */
USE PlaneamientoEstrategico;
GO

/* ---------- rpt.Fecha : calendario (marcar como tabla de fechas en Power BI) ---------- */
CREATE OR ALTER VIEW rpt.Fecha
AS
SELECT
    Fecha           = f.fecha,
    Anio            = f.anio,
    Trimestre       = f.trimestre,
    NombreTrimestre = f.nombre_trimestre,
    Mes             = f.mes,
    NombreMes       = f.nombre_mes,
    MesAbreviado    = f.mes_abreviado,
    AnioMes         = f.anio_mes,
    AnioMesOrden    = f.anio_mes_orden,
    InicioMes       = f.inicio_mes,
    SemanaIso       = f.semana_iso,
    DiaSemana       = f.dia_semana,
    NombreDia       = f.nombre_dia,
    EsHabil         = CAST(f.es_habil AS BIT),
    ViernesCorte    = f.viernes_corte
FROM dim.Fecha AS f;
GO

/* ---------- rpt.FechaCorte : viernes de corte con datos (segmentador de corte) ---------- */
CREATE OR ALTER VIEW rpt.FechaCorte
AS
WITH cortes AS (
    SELECT fecha_corte_key, tiene_avance = 1, tiene_gantt = 0 FROM fact.AvanceIniciativa
    UNION ALL
    -- Todos los viernes de la serie (incluye semanas solo con arrastre) para que ningún hecho quede sin corte;
    -- TieneGantt marca solo las semanas con revisión real.
    SELECT DISTINCT fecha_corte_key, 0, CAST(es_revision_semana AS INT) FROM fact.TareaSeguimiento
),
agrupado AS (
    SELECT fecha_corte_key,
           tiene_avance = MAX(tiene_avance),
           tiene_gantt  = MAX(tiene_gantt)
    FROM cortes
    GROUP BY fecha_corte_key
)
SELECT
    FechaCorte    = f.fecha,
    EtiquetaCorte = CONCAT(N'Vie ', CONVERT(CHAR(10), f.fecha, 103)),
    Anio          = f.anio,
    SemanaIso     = f.semana_iso,
    TieneAvance   = CAST(a.tiene_avance AS BIT),
    TieneGantt    = CAST(a.tiene_gantt  AS BIT),
    EsUltimoCorte = CAST(IIF(f.fecha = MAX(f.fecha) OVER (), 1, 0) AS BIT)
FROM agrupado AS a
JOIN dim.Fecha AS f ON f.fecha_key = a.fecha_corte_key;
GO

/* ---------- rpt.Iniciativa : dimensión de iniciativas + foto del estado actual ---------- */
CREATE OR ALTER VIEW rpt.Iniciativa
AS
SELECT
    IniciativaKey          = i.iniciativa_key,
    Codigo                 = i.codigo,
    Iniciativa             = i.nombre_iniciativa,
    CodigoUnidad           = u.codigo_unidad,
    UnidadNegocio          = u.unidad_negocio,
    OrdenUnidad            = u.orden,
    Gerencia               = i.gerencia,
    Area                   = i.area,
    PerspectivaCodigo      = i.perspectiva_codigo,
    Perspectiva            = i.perspectiva,
    PilarCodigo            = i.pilar_codigo,
    PilarEstrategico       = i.pilar_estrategico,
    ObjetivoEstrategico    = i.objetivo_estrategico,
    Squad                  = i.squad,
    Prioridad              = i.prioridad,
    Responsable            = i.responsable,
    Sponsor                = i.sponsor,
    InicioProyectado       = i.inicio_proyectado,
    FinProyectado          = i.fin_proyectado,
    DuracionHabil          = i.duracion_habil,
    FechaRegistro          = i.fecha_registro,
    -- Estado actual = estado_interno de la última revisión (regla del reporte original)
    EstadoActual           = ISNULL(ua.estado_interno, N'Sin reporte'),
    FechaUltimaRevision    = ua.fecha_revision,
    PctAvanceGeneralActual = ua.pct_avance_general,
    CantidadTareas         = ISNULL(t.cantidad_tareas, 0),
    TieneGantt             = CAST(IIF(t.cantidad_tareas > 0, 1, 0) AS BIT)
FROM dim.Iniciativa    AS i
JOIN dim.UnidadNegocio AS u ON u.unidad_negocio_key = i.unidad_negocio_key
LEFT JOIN fact.AvanceIniciativa AS ua
       ON ua.iniciativa_key = i.iniciativa_key AND ua.es_ultima_revision = 1
LEFT JOIN (SELECT iniciativa_key, cantidad_tareas = COUNT(*) FROM dim.Tarea GROUP BY iniciativa_key) AS t
       ON t.iniciativa_key = i.iniciativa_key;
GO

/* ---------- rpt.Tarea : dimensión de tareas (filas del Gantt) + foto actual ---------- */
CREATE OR ALTER VIEW rpt.Tarea
AS
SELECT
    TareaKey                 = t.tarea_key,
    IniciativaKey            = t.iniciativa_key,
    NumeroActividad          = t.numero_actividad,
    Actividad                = t.actividad,
    NombreActividad          = t.nombre_actividad,
    NumeroTarea              = t.numero_tarea,
    Tarea                    = t.tarea,
    NombreTarea              = t.nombre_tarea,
    OrdenTarea               = t.orden_tarea,
    Responsable              = t.responsable,
    InicioProyectado         = t.inicio_proyectado,
    FinProyectado            = t.fin_proyectado,
    DuracionHabil            = t.duracion_habil,
    FechasInvertidas         = CAST(t.fechas_invertidas AS BIT),
    PctAvanceActual          = s.pct_avance,
    EstadoCumplimientoActual = s.estado_cumplimiento,
    InicioReal               = s.inicio_real,
    FinReal                  = s.fin_real,
    DiasFueraPlazoActual     = s.dias_fuera_plazo
FROM dim.Tarea AS t
LEFT JOIN fact.TareaSeguimiento AS s
       ON s.tarea_key = t.tarea_key AND s.es_ultimo_corte = 1;
GO

/* ---------- rpt.Indicador : catálogo de KPI ---------- */
CREATE OR ALTER VIEW rpt.Indicador
AS
SELECT
    IndicadorKey         = d.indicador_key,
    IniciativaKey        = d.iniciativa_key,
    IdIndicador          = d.id_indicador,
    NumeroIndicador      = d.numero,
    Indicador            = d.descripcion,
    Formula              = d.formula,
    EstadoIndicador      = d.estado_indicador,
    Frecuencia           = d.frecuencia,
    Area                 = d.area,
    UnidadMedida         = d.unidad_medida,
    MetaAnual            = d.meta_anual,
    Proporcionalidad     = d.proporcionalidad,
    Totalizador          = d.totalizador,
    PerspectivaIndicador = d.perspectiva_indicador,
    ObjetivoIndicador    = d.objetivo_indicador,
    PilarEstrategico     = d.pilar_estrategico,
    TieneMetaMensual     = CAST(d.tiene_meta_mensual AS BIT)
FROM dim.Indicador AS d;
GO

/* ---------- rpt.AvanceIniciativa : reporte semanal de estado ---------- */
CREATE OR ALTER VIEW rpt.AvanceIniciativa
AS
SELECT
    IniciativaKey             = a.iniciativa_key,
    FechaCorte                = f.fecha,
    FechaRevision             = a.fecha_revision,
    EstadoInterno             = a.estado_interno,
    PctAvanceGeneral          = a.pct_avance_general,
    PctAvancePlan             = a.pct_avance_plan,
    SpiReportado              = a.spi_reportado,
    PctRealPonderadoReportado = a.pct_real_ponderado_reportado,
    PctPlanPonderadoReportado = a.pct_plan_ponderado_reportado,
    EsUltimaRevision          = CAST(a.es_ultima_revision AS BIT)
FROM fact.AvanceIniciativa AS a
JOIN dim.Fecha AS f ON f.fecha_key = a.fecha_corte_key;
GO

/* ---------- rpt.TareaSeguimiento : tarea x viernes de corte (curva S y Gantt) ----------
   AvancePonderado y PlanPonderado ya vienen multiplicados por la duración hábil
   para que las medidas DAX sean simples sumas:
     % real ponderado = SUM(AvancePonderado) / SUM(DuracionHabil)
     % plan ponderado = SUM(PlanPonderado)   / SUM(DuracionHabil)
     SPI              = % real ponderado / % plan ponderado                       */
CREATE OR ALTER VIEW rpt.TareaSeguimiento
AS
SELECT
    TareaKey           = s.tarea_key,
    IniciativaKey      = t.iniciativa_key,
    FechaCorte         = f.fecha,
    FechaRevision      = s.fecha_revision,
    EsRevisionSemana   = CAST(s.es_revision_semana AS BIT),
    PctAvance          = s.pct_avance,
    PctPlan            = s.pct_plan,
    DuracionHabil      = s.duracion_habil,
    AvancePonderado    = CAST(ISNULL(s.pct_avance, 0) * s.duracion_habil AS DECIMAL(18,6)),
    PlanPonderado      = CAST(s.pct_plan * s.duracion_habil AS DECIMAL(18,6)),
    EstadoAvance       = s.estado_avance,
    EstadoCumplimiento = s.estado_cumplimiento,
    InicioReal         = s.inicio_real,
    FinReal            = s.fin_real,
    DiasFueraPlazo     = s.dias_fuera_plazo,
    -- Base del indicador "días de atraso promedio": tarea no ejecutada con días > 0
    EsAtrasada         = CAST(IIF(s.estado_cumplimiento <> N'Ejecutado' AND s.dias_fuera_plazo > 0, 1, 0) AS BIT),
    EsUltimoCorte      = CAST(s.es_ultimo_corte AS BIT)
FROM fact.TareaSeguimiento AS s
JOIN dim.Tarea AS t ON t.tarea_key = s.tarea_key
JOIN dim.Fecha AS f ON f.fecha_key = s.fecha_corte_key;
GO

/* ---------- rpt.IndicadorMensual : KPI x mes ---------- */
CREATE OR ALTER VIEW rpt.IndicadorMensual
AS
SELECT
    IndicadorKey    = m.indicador_key,
    Fecha           = f.fecha,          -- primer día del mes
    Valor           = m.valor,
    MetaMes         = m.meta_mes,
    OrigenMeta      = m.origen_meta,
    PctCumplimiento = m.pct_cumplimiento
FROM fact.IndicadorMensual AS m
JOIN dim.Fecha AS f ON f.fecha_key = m.fecha_mes_key;
GO

/* ---------- rpt.IndicadorAnual : totales 2025 y 2026 según el totalizador ----------
   ValorAnual = SUM / AVG / MAX de los meses con valor, según totalizador
                (NULL si el KPI no tiene totalizador definido).
   MetaAnual  = si el KPI tiene metas mensuales ese año, se agregan con el mismo
                totalizador; si no, kpi_meta.
   PctCumplimientoAnual: misma regla directo / inverso que el mensual.          */
CREATE OR ALTER VIEW rpt.IndicadorAnual
AS
WITH anual AS (
    SELECT
        d.indicador_key,
        anio            = f.anio,
        d.totalizador,
        d.proporcionalidad,
        d.meta_anual,
        meses_con_valor = COUNT(m.valor),
        suma_valor      = SUM(m.valor),
        prom_valor      = AVG(m.valor),
        max_valor       = MAX(m.valor),
        meses_meta_mes  = SUM(IIF(m.origen_meta = N'Mensual', 1, 0)),
        suma_meta       = SUM(IIF(m.origen_meta = N'Mensual', m.meta_mes, NULL)),
        prom_meta       = AVG(IIF(m.origen_meta = N'Mensual', m.meta_mes, NULL)),
        max_meta        = MAX(IIF(m.origen_meta = N'Mensual', m.meta_mes, NULL))
    FROM fact.IndicadorMensual AS m
    JOIN dim.Indicador AS d ON d.indicador_key = m.indicador_key
    JOIN dim.Fecha     AS f ON f.fecha_key     = m.fecha_mes_key
    GROUP BY d.indicador_key, f.anio, d.totalizador, d.proporcionalidad, d.meta_anual
),
calc AS (
    SELECT
        a.*,
        valor_anual = CASE a.totalizador WHEN N'Suma'     THEN a.suma_valor
                                         WHEN N'Promedio' THEN a.prom_valor
                                         WHEN N'Maximo'   THEN a.max_valor END,
        meta_calc   = CASE WHEN a.meses_meta_mes = 0 THEN a.meta_anual
                           ELSE CASE a.totalizador WHEN N'Suma'     THEN a.suma_meta
                                                   WHEN N'Promedio' THEN a.prom_meta
                                                   WHEN N'Maximo'   THEN a.max_meta
                                                   ELSE a.meta_anual END END
    FROM anual AS a
)
SELECT
    IndicadorKey         = c.indicador_key,
    Anio                 = c.anio,
    MesesConValor        = c.meses_con_valor,
    ValorAnual           = CAST(c.valor_anual AS DECIMAL(19,6)),
    MetaAnual            = CAST(c.meta_calc   AS DECIMAL(19,6)),
    PctCumplimientoAnual = CAST(
        CASE WHEN c.valor_anual IS NULL OR c.meta_calc IS NULL OR c.proporcionalidad IS NULL THEN NULL
             WHEN c.proporcionalidad = N'Directo' THEN c.valor_anual / NULLIF(c.meta_calc, 0)
             WHEN c.proporcionalidad = N'Inverso' THEN IIF(c.valor_anual = 0, 1, c.meta_calc / c.valor_anual)
        END AS DECIMAL(19,6))
FROM calc AS c;
GO

PRINT N'Vistas rpt creadas.';
