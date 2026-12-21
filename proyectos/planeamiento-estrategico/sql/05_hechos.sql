/* =============================================================================
   05_hechos.sql
   Objetivo : Crear y poblar las tablas de hechos.
     fact.AvanceIniciativa  iniciativa x viernes de corte (reporte semanal de estado)
     fact.TareaSeguimiento  tarea x viernes de corte, serie COMPLETA (ver nota)
     fact.IndicadorMensual  KPI x mes (valor, meta del mes y % de cumplimiento)
   Idempotente: borra y recrea cada tabla.
   ============================================================================= */
USE PlaneamientoEstrategico;
GO
SET NOCOUNT ON;
GO

DROP TABLE IF EXISTS fact.TareaSeguimiento, fact.AvanceIniciativa, fact.IndicadorMensual;
GO

/* -----------------------------------------------------------------------------
   fact.AvanceIniciativa
   Grano : iniciativa x viernes de corte. Si dos reportes caen en la misma
           semana se queda el más reciente (stg.v_avance.rn_semana = 1).
   Estado actual de una iniciativa = estado_interno de su última revisión
   (es_ultima_revision = 1).
   ----------------------------------------------------------------------------- */
CREATE TABLE fact.AvanceIniciativa (
    iniciativa_key               INT          NOT NULL CONSTRAINT FK_AvanceIniciativa_Iniciativa
                                                       REFERENCES dim.Iniciativa (iniciativa_key),
    fecha_corte_key              INT          NOT NULL CONSTRAINT FK_AvanceIniciativa_Fecha
                                                       REFERENCES dim.Fecha (fecha_key),
    fecha_revision               DATE         NOT NULL,   -- fecha real del reporte (antes de normalizar)
    estado_interno               NVARCHAR(20) NOT NULL,   -- En proceso / En espera / Cancelado / Ejecutado
    pct_avance_general           DECIMAL(9,6) NULL,       -- avance declarado por el responsable
    pct_avance_plan              DECIMAL(9,6) NULL,
    spi_reportado                DECIMAL(9,4) NULL,
    pct_real_ponderado_reportado DECIMAL(9,6) NULL,       -- solo existe en las últimas semanas del origen
    pct_plan_ponderado_reportado DECIMAL(9,6) NULL,
    es_ultima_revision           BIT          NOT NULL,
    CONSTRAINT PK_AvanceIniciativa PRIMARY KEY (iniciativa_key, fecha_corte_key)
);

INSERT INTO fact.AvanceIniciativa
SELECT
    i.iniciativa_key,
    fecha_corte_key = f.fecha_key,
    a.fecha_revision,
    a.estado_interno,
    a.pct_avance_general,
    a.pct_avance_plan,
    a.spi,
    a.pct_real_ponderado,
    a.pct_plan_ponderado,
    es_ultima_revision = IIF(a.fecha_corte = MAX(a.fecha_corte) OVER (PARTITION BY a.codigo), 1, 0)
FROM stg.v_avance   AS a
JOIN dim.Iniciativa AS i ON i.codigo = a.codigo
JOIN dim.Fecha      AS f ON f.fecha  = a.fecha_corte
WHERE a.rn_semana = 1;
GO

/* -----------------------------------------------------------------------------
   fact.TareaSeguimiento
   Grano : tarea x viernes de corte.

   Por qué una serie COMPLETA: el Gantt de origen es un historial parcial; cada
   semana solo se actualiza una parte de las tareas (en promedio ~40 % de las
   tareas de una iniciativa aparecen en cada corte). Si la curva S se calculara
   solo con las filas reportadas esa semana, el avance ponderado saltaría según
   qué tareas se revisaron. Por eso, para cada tarea y cada viernes desde su
   primera revisión hasta el último corte del Gantt, se toma la ÚLTIMA foto
   conocida (arrastre hacia adelante) y se recalcula el % planificado a ese
   viernes. es_revision_semana = 1 marca las filas que sí vinieron en el origen.

   Fórmulas (reproducen el reporte original):
     duracion_habil = NETWORKDAYS(inicio, fin) con el plan vigente en esa foto
     pct_plan       = 0 si corte < inicio; 1 si corte > fin;
                      si no, hábiles(inicio, corte) / duracion_habil
   El avance real ponderado se agrega en Power BI (o en 07_validaciones.sql):
     Σ(pct_avance × duracion_habil) / Σ duracion_habil
   ----------------------------------------------------------------------------- */
CREATE TABLE fact.TareaSeguimiento (
    tarea_key           INT          NOT NULL CONSTRAINT FK_TareaSeguimiento_Tarea
                                              REFERENCES dim.Tarea (tarea_key),
    fecha_corte_key     INT          NOT NULL CONSTRAINT FK_TareaSeguimiento_Fecha
                                              REFERENCES dim.Fecha (fecha_key),
    fecha_revision      DATE         NOT NULL,   -- fecha de la foto usada (puede ser de una semana anterior)
    es_revision_semana  BIT          NOT NULL,   -- 1 = la tarea se revisó en esta semana
    pct_avance          DECIMAL(9,6) NULL,
    pct_plan            DECIMAL(9,6) NOT NULL,   -- % planificado a la fecha de corte
    duracion_habil      INT          NOT NULL,   -- peso de la tarea en el promedio ponderado
    estado_avance       NVARCHAR(15) NULL,       -- recalculado desde pct_avance (regla R6)
    estado_cumplimiento NVARCHAR(15) NOT NULL,   -- Ejecutado / En proceso / No iniciado / Atrasado / Desfasado
    inicio_real         DATE         NULL,
    fin_real            DATE         NULL,
    dias_fuera_plazo    INT          NULL,
    es_ultimo_corte     BIT          NOT NULL,   -- 1 = foto más reciente de la tarea
    CONSTRAINT PK_TareaSeguimiento PRIMARY KEY (tarea_key, fecha_corte_key)
);

-- 1) Fotos válidas (sin descartes) ya enlazadas a dim.Tarea, materializadas para el arrastre
DROP TABLE IF EXISTS #foto;
SELECT
    t.tarea_key,
    g.fecha_corte, g.fecha_revision, g.pct_avance, g.estado_avance, g.estado_cumplimiento,
    g.inicio_real, g.fin_real, g.dias_fuera_plazo,
    g.inicio_proyectado, g.fin_proyectado,
    duracion_habil = util.fn_DiasHabiles(g.inicio_proyectado, g.fin_proyectado)
INTO #foto
FROM stg.v_gantt    AS g
JOIN dim.Iniciativa AS i ON i.codigo = g.codigo
JOIN dim.Tarea      AS t ON t.iniciativa_key = i.iniciativa_key
                        AND t.actividad = g.actividad
                        AND t.tarea     = g.tarea
WHERE g.motivo_descarte IS NULL;

CREATE UNIQUE CLUSTERED INDEX IX_foto ON #foto (tarea_key, fecha_corte);

-- 2) Último viernes de corte del Gantt = fin de la serie para todas las tareas
DECLARE @ultimo_corte DATE = (SELECT MAX(fecha_corte) FROM #foto);

-- 3) Serie semanal por tarea + última foto conocida a cada viernes
WITH serie AS (
    SELECT p.tarea_key, f.fecha_key, f.fecha
    FROM (SELECT tarea_key, primer_corte = MIN(fecha_corte) FROM #foto GROUP BY tarea_key) AS p
    JOIN dim.Fecha AS f
      ON f.es_viernes = 1
     AND f.fecha BETWEEN p.primer_corte AND @ultimo_corte
)
INSERT INTO fact.TareaSeguimiento
SELECT
    s.tarea_key,
    s.fecha_key,
    u.fecha_revision,
    es_revision_semana  = IIF(u.fecha_corte = s.fecha, 1, 0),
    u.pct_avance,
    pct_plan            = util.fn_PctPlan(u.inicio_proyectado, u.fin_proyectado, s.fecha),
    u.duracion_habil,
    u.estado_avance,
    u.estado_cumplimiento,
    u.inicio_real,
    u.fin_real,
    u.dias_fuera_plazo,
    es_ultimo_corte     = IIF(s.fecha = @ultimo_corte, 1, 0)
FROM serie AS s
CROSS APPLY (
    SELECT TOP (1) x.*
    FROM #foto AS x
    WHERE x.tarea_key = s.tarea_key
      AND x.fecha_corte <= s.fecha
    ORDER BY x.fecha_corte DESC
) AS u;

DROP TABLE #foto;
GO

/* -----------------------------------------------------------------------------
   fact.IndicadorMensual
   Grano : KPI x mes (24 meses por KPI: ene-2025 a dic-2026).
   meta_mes        = meta de metas_mensuales si existe; si no, meta_anual (kpi_meta)
   pct_cumplimiento:
       Directo (más es mejor)   -> valor / meta
       Inverso (menos es mejor) -> meta / valor   (si valor = 0 -> 1, cumplimiento pleno)
       NULL si falta valor, meta o proporcionalidad, o si meta = 0 en un KPI directo
   ----------------------------------------------------------------------------- */
CREATE TABLE fact.IndicadorMensual (
    indicador_key    INT           NOT NULL CONSTRAINT FK_IndicadorMensual_Indicador
                                            REFERENCES dim.Indicador (indicador_key),
    fecha_mes_key    INT           NOT NULL CONSTRAINT FK_IndicadorMensual_Fecha
                                            REFERENCES dim.Fecha (fecha_key),   -- día 1 del mes
    valor            DECIMAL(19,6) NULL,
    meta_mes         DECIMAL(19,6) NULL,
    origen_meta      NVARCHAR(10)  NULL,      -- Mensual / Anual
    pct_cumplimiento DECIMAL(19,6) NULL,
    CONSTRAINT PK_IndicadorMensual PRIMARY KEY (indicador_key, fecha_mes_key)
);

INSERT INTO fact.IndicadorMensual
SELECT
    d.indicador_key,
    fecha_mes_key = f.fecha_key,
    m.valor,
    x.meta_mes,
    origen_meta   = CASE WHEN mm.meta IS NOT NULL THEN N'Mensual'
                         WHEN d.meta_anual IS NOT NULL THEN N'Anual' END,
    pct_cumplimiento = CAST(
        CASE WHEN m.valor IS NULL OR x.meta_mes IS NULL OR d.proporcionalidad IS NULL THEN NULL
             WHEN d.proporcionalidad = N'Directo' THEN m.valor / NULLIF(x.meta_mes, 0)
             WHEN d.proporcionalidad = N'Inverso' THEN IIF(m.valor = 0, 1, x.meta_mes / m.valor)
        END AS DECIMAL(19,6))
FROM stg.v_indicador_mes   AS m
JOIN dim.Indicador         AS d  ON d.id_indicador = m.id_indicador
JOIN dim.Fecha             AS f  ON f.fecha = m.fecha_mes
LEFT JOIN stg.v_meta_mensual AS mm ON mm.id_indicador = m.id_indicador
                                  AND mm.fecha_mes   = m.fecha_mes
CROSS APPLY (SELECT meta_mes = COALESCE(mm.meta, d.meta_anual)) AS x;
GO

SELECT tabla = 'fact.AvanceIniciativa', filas = COUNT(*) FROM fact.AvanceIniciativa UNION ALL
SELECT 'fact.TareaSeguimiento',          COUNT(*)         FROM fact.TareaSeguimiento UNION ALL
SELECT 'fact.IndicadorMensual',          COUNT(*)         FROM fact.IndicadorMensual;
GO
