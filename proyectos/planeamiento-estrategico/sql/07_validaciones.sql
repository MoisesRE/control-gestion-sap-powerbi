/* =============================================================================
   07_validaciones.sql
   Objetivo : Pruebas de calidad del pipeline. Cada prueba guarda una fila en
              audit.ResultadoValidacion (esperado, obtenido, OK / FALLA / INFO).
              Si alguna prueba falla, el script termina con error y
              scripts/cargar_bd.ps1 se detiene.
   Variables: conteos de filas de cada CSV, que calcula scripts/cargar_bd.ps1:
              $(FilasIniciativas) $(FilasAvance) $(FilasGantt)
              $(FilasIndicadores) $(FilasMetas)
   ============================================================================= */
USE PlaneamientoEstrategico;
GO
SET NOCOUNT ON;
GO

DROP TABLE IF EXISTS audit.ResultadoValidacion;
CREATE TABLE audit.ResultadoValidacion (
    id          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ResultadoValidacion PRIMARY KEY,
    ejecutado   DATETIME2(0)  NOT NULL CONSTRAINT DF_ResultadoValidacion_ejecutado DEFAULT SYSDATETIME(),
    categoria   NVARCHAR(30)  NOT NULL,
    prueba      NVARCHAR(200) NOT NULL,
    esperado    DECIMAL(19,4) NULL,
    obtenido    DECIMAL(19,4) NULL,
    es_info     BIT           NOT NULL CONSTRAINT DF_ResultadoValidacion_info DEFAULT 0,
    resultado   AS CAST(CASE WHEN es_info = 1 THEN 'INFO'
                             WHEN esperado = obtenido THEN 'OK'
                             ELSE 'FALLA' END AS VARCHAR(5))
);
GO

/* Detalle de filas descartadas del Gantt, con su motivo (para auditoría) */
CREATE OR ALTER VIEW audit.v_FilasDescartadasGantt
AS
SELECT codigo, actividad, tarea, fecha_revision, fecha_corte, pct_avance, motivo_descarte
FROM stg.v_gantt
WHERE motivo_descarte IS NOT NULL;
GO

/* ---------------------------------------------------------------- 1. Carga */
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'1 Carga', N'stg.iniciativas = filas de iniciativas.csv',               $(FilasIniciativas), (SELECT COUNT(*) FROM stg.iniciativas)),
 (N'1 Carga', N'stg.avance_iniciativas = filas de avance_iniciativas.csv', $(FilasAvance),      (SELECT COUNT(*) FROM stg.avance_iniciativas)),
 (N'1 Carga', N'stg.gantt_seguimiento = filas de gantt_seguimiento.csv',   $(FilasGantt),       (SELECT COUNT(*) FROM stg.gantt_seguimiento)),
 (N'1 Carga', N'stg.indicadores = filas de indicadores.csv',               $(FilasIndicadores), (SELECT COUNT(*) FROM stg.indicadores)),
 (N'1 Carga', N'stg.metas_mensuales = filas de metas_mensuales.csv',       $(FilasMetas),       (SELECT COUNT(*) FROM stg.metas_mensuales));

/* ---------------------------------------------------------- 2. Dimensiones */
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'2 Dimensiones', N'dim.Iniciativa = códigos distintos del maestro',
    (SELECT COUNT(DISTINCT codigo) FROM stg.v_iniciativa), (SELECT COUNT(*) FROM dim.Iniciativa)),
 (N'2 Dimensiones', N'dim.UnidadNegocio = 4 unidades (CP, RT, IN, SV)',
    4, (SELECT COUNT(*) FROM dim.UnidadNegocio)),
 (N'2 Dimensiones', N'dim.Tarea = tareas distintas del Gantt válido',
    (SELECT COUNT(*) FROM (SELECT DISTINCT codigo, actividad, tarea FROM stg.v_gantt WHERE motivo_descarte IS NULL) AS x),
    (SELECT COUNT(*) FROM dim.Tarea)),
 (N'2 Dimensiones', N'dim.Indicador = KPI del catálogo',
    (SELECT COUNT(DISTINCT id_indicador) FROM stg.v_indicador), (SELECT COUNT(*) FROM dim.Indicador)),
 (N'2 Dimensiones', N'dim.Fecha = días 2024-01-01 a 2028-12-31',
    DATEDIFF(DAY, '20240101', '20281231') + 1, (SELECT COUNT(*) FROM dim.Fecha)),
 (N'2 Dimensiones', N'Iniciativas sin fechas plan válidas',
    0, (SELECT COUNT(*) FROM stg.v_iniciativa WHERE inicio_proyectado IS NULL OR fin_proyectado IS NULL));

/* --------------------------------------------- 3. Hechos y reconciliación */
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'3 Hechos', N'fact.AvanceIniciativa = filas del CSV menos duplicados de semana',
    (SELECT COUNT(*) FROM stg.v_avance WHERE rn_semana = 1), (SELECT COUNT(*) FROM fact.AvanceIniciativa)),
 (N'3 Hechos', N'fact.TareaSeguimiento (filas revisadas) = Gantt válido',
    (SELECT COUNT(*) FROM stg.v_gantt WHERE motivo_descarte IS NULL),
    (SELECT COUNT(*) FROM fact.TareaSeguimiento WHERE es_revision_semana = 1)),
 (N'3 Hechos', N'Gantt: filas CSV = válidas + descartadas (R8 + R9 + R10)',
    (SELECT COUNT(*) FROM stg.gantt_seguimiento),
    (SELECT COUNT(*) FROM stg.v_gantt)),
 (N'3 Hechos', N'fact.IndicadorMensual = KPI x 24 meses',
    (SELECT COUNT(*) FROM dim.Indicador) * 24, (SELECT COUNT(*) FROM fact.IndicadorMensual)),
 (N'3 Hechos', N'Valores mensuales de KPI no nulos = celdas con dato en el CSV',
    (SELECT COUNT(*) FROM stg.v_indicador_mes WHERE valor IS NOT NULL),
    (SELECT COUNT(valor) FROM fact.IndicadorMensual)),
 (N'3 Hechos', N'Metas mensuales aplicadas = filas de metas_mensuales.csv',
    (SELECT COUNT(*) FROM stg.metas_mensuales),
    (SELECT COUNT(*) FROM fact.IndicadorMensual WHERE origen_meta = N'Mensual')),
 (N'3 Hechos', N'Cada tarea tiene exactamente 1 fila de último corte',
    (SELECT COUNT(*) FROM dim.Tarea), (SELECT COUNT(*) FROM fact.TareaSeguimiento WHERE es_ultimo_corte = 1)),
 (N'3 Hechos', N'Cada iniciativa con reporte tiene 1 sola última revisión',
    (SELECT COUNT(DISTINCT iniciativa_key) FROM fact.AvanceIniciativa),
    (SELECT COUNT(*) FROM fact.AvanceIniciativa WHERE es_ultima_revision = 1));

-- Descartes (informativos: se reportan, no fallan)
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'3 Hechos', CONCAT(N'Descartadas Gantt: ', motivo_descarte), NULL, COUNT(*), 1
FROM stg.v_gantt WHERE motivo_descarte IS NOT NULL GROUP BY motivo_descarte;

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'3 Hechos', CONCAT(N'Iniciativa excluida (R9): ', codigo, N' - tareas distintas'), NULL,
       COUNT(DISTINCT CONCAT(actividad, N'|', tarea)), 1
FROM stg.v_gantt WHERE motivo_descarte LIKE N'R9%' GROUP BY codigo;

/* --------------------------------------- 4. Integridad referencial y grano */
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'4 Integridad', N'Claves foráneas deshabilitadas o no confiables',
    0, (SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled = 1 OR is_not_trusted = 1)),
 (N'4 Integridad', N'Códigos de Gantt / avance / KPI sin iniciativa en dim (excepto R9)',
    0, (SELECT COUNT(*) FROM (
            SELECT codigo FROM stg.v_avance
            UNION SELECT codigo_proyecto FROM stg.v_indicador
            UNION SELECT codigo FROM stg.v_gantt WHERE motivo_descarte IS NULL OR motivo_descarte NOT LIKE N'R9%'
        ) AS c WHERE c.codigo NOT IN (SELECT codigo FROM dim.Iniciativa))),
 (N'4 Integridad', N'Metas mensuales sin KPI en dim.Indicador',
    0, (SELECT COUNT(*) FROM stg.v_meta_mensual WHERE id_indicador NOT IN (SELECT id_indicador FROM dim.Indicador))),
 (N'4 Integridad', N'Filas de rpt.TareaSeguimiento / rpt.AvanceIniciativa sin viernes en rpt.FechaCorte',
    0, (SELECT COUNT(*) FROM (SELECT FechaCorte FROM rpt.TareaSeguimiento UNION ALL SELECT FechaCorte FROM rpt.AvanceIniciativa) AS h
        WHERE h.FechaCorte NOT IN (SELECT FechaCorte FROM rpt.FechaCorte))),
 (N'4 Grano', N'rpt.TareaSeguimiento duplicados TareaKey x FechaCorte',
    0, (SELECT COUNT(*) FROM (SELECT TareaKey, FechaCorte FROM rpt.TareaSeguimiento
                               GROUP BY TareaKey, FechaCorte HAVING COUNT(*) > 1) AS d)),
 (N'4 Grano', N'rpt.AvanceIniciativa duplicados IniciativaKey x FechaCorte',
    0, (SELECT COUNT(*) FROM (SELECT IniciativaKey, FechaCorte FROM rpt.AvanceIniciativa
                               GROUP BY IniciativaKey, FechaCorte HAVING COUNT(*) > 1) AS d)),
 (N'4 Grano', N'rpt.IndicadorMensual duplicados IndicadorKey x Fecha',
    0, (SELECT COUNT(*) FROM (SELECT IndicadorKey, Fecha FROM rpt.IndicadorMensual
                               GROUP BY IndicadorKey, Fecha HAVING COUNT(*) > 1) AS d)),
 (N'4 Grano', N'Filas de rpt = filas de su tabla base (sin multiplicar por joins)',
    (SELECT COUNT(*) FROM fact.TareaSeguimiento) + (SELECT COUNT(*) FROM dim.Tarea) + (SELECT COUNT(*) FROM dim.Iniciativa),
    (SELECT COUNT(*) FROM rpt.TareaSeguimiento) + (SELECT COUNT(*) FROM rpt.Tarea) + (SELECT COUNT(*) FROM rpt.Iniciativa));

/* -------------------------------------------------- 5. Reglas de limpieza */
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'5 Limpieza', N'R2 Unidades de negocio distintas tras normalizar (Gantt incluido)',
    4, (SELECT COUNT(DISTINCT unidad_negocio) FROM (SELECT unidad_negocio FROM stg.v_gantt
                                                    UNION ALL SELECT unidad_negocio FROM stg.v_iniciativa
                                                    UNION ALL SELECT unidad_negocio FROM stg.v_indicador) AS u)),
 (N'5 Limpieza', N'R2 Unidad del Gantt distinta a la del maestro',
    0, (SELECT COUNT(*) FROM stg.v_gantt g JOIN stg.v_iniciativa i ON i.codigo = g.codigo
        WHERE g.unidad_negocio <> i.unidad_negocio)),
 (N'5 Limpieza', N'R3 Estados internos fuera del catálogo',
    0, (SELECT COUNT(*) FROM fact.AvanceIniciativa
        WHERE estado_interno COLLATE Modern_Spanish_CS_AS NOT IN (N'En proceso', N'En espera', N'Cancelado', N'Ejecutado'))),
 (N'5 Limpieza', N'R3 Estados de cumplimiento fuera del catálogo',
    0, (SELECT COUNT(*) FROM fact.TareaSeguimiento
        WHERE estado_cumplimiento COLLATE Modern_Spanish_CS_AS NOT IN (N'Ejecutado', N'En proceso', N'No iniciado', N'Atrasado', N'Desfasado'))),
 (N'5 Limpieza', N'R4 Fechas de iniciativas no convertibles',
    0, (SELECT COUNT(*) FROM stg.iniciativas
        WHERE TRY_CONVERT(DATE, inicio_proyectado, 103) IS NULL OR TRY_CONVERT(DATE, fin_proyectado, 103) IS NULL)),
 (N'5 Limpieza', N'R5 Fechas reales anteriores a 2000 en hechos',
    0, (SELECT COUNT(*) FROM fact.TareaSeguimiento WHERE inicio_real < '20000101' OR fin_real < '20000101')),
 (N'5 Limpieza', N'R6 Estado por avance con valores no válidos (seriales de Excel)',
    0, (SELECT COUNT(*) FROM fact.TareaSeguimiento
        WHERE estado_avance NOT IN (N'No iniciado', N'En proceso', N'Ejecutado'))),
 (N'5 Limpieza', N'R7 Fechas de corte que no son viernes',
    0, (SELECT COUNT(*) FROM (SELECT fecha_corte_key FROM fact.TareaSeguimiento
                               UNION SELECT fecha_corte_key FROM fact.AvanceIniciativa) AS c
        JOIN dim.Fecha AS f ON f.fecha_key = c.fecha_corte_key WHERE f.es_viernes = 0)),
 (N'5 Limpieza', N'R11 Porcentajes fuera de [0, 1] en tareas',
    0, (SELECT COUNT(*) FROM fact.TareaSeguimiento WHERE pct_avance NOT BETWEEN 0 AND 1 OR pct_plan NOT BETWEEN 0 AND 1));

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info) VALUES
 (N'5 Limpieza', N'R5 Filas del Gantt con inicio_real basura (-> NULL)', NULL, (SELECT SUM(inicio_real_basura) FROM stg.v_gantt), 1),
 (N'5 Limpieza', N'R5 Filas del Gantt con fin_real basura (-> NULL)',    NULL, (SELECT SUM(fin_real_basura)    FROM stg.v_gantt), 1),
 (N'5 Limpieza', N'R6 Filas con estado_por_avance numérico en origen',  NULL,
    (SELECT COUNT(*) FROM stg.v_gantt WHERE TRY_CAST(estado_por_avance_origen AS INT) IS NOT NULL), 1),
 (N'5 Limpieza', N'R7 Revisiones de Gantt que no caían en viernes',      NULL,
    (SELECT COUNT(*) FROM stg.v_gantt WHERE fecha_revision <> fecha_corte), 1),
 (N'5 Limpieza', N'R7 Revisiones de avance que no caían en viernes',     NULL,
    (SELECT COUNT(*) FROM stg.v_avance WHERE fecha_revision <> fecha_corte), 1),
 (N'5 Limpieza', N'Tareas con fechas plan invertidas (duración hábil 0)', NULL,
    (SELECT COUNT(*) FROM dim.Tarea WHERE fechas_invertidas = 1), 1);

/* ------------------------------------------------- 6. Lógica de negocio */
-- Funciones de días hábiles y % plan contra casos conocidos
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido) VALUES
 (N'6 Negocio', N'NETWORKDAYS lun 2025-06-02 a vie 2025-06-13 = 10', 10, util.fn_DiasHabiles('20250602', '20250613')),
 (N'6 Negocio', N'NETWORKDAYS sáb 2025-06-07 a dom 2025-06-08 = 0',  0,  util.fn_DiasHabiles('20250607', '20250608')),
 (N'6 Negocio', N'NETWORKDAYS 2025-01-01 a 2025-12-31 = 261',       261, util.fn_DiasHabiles('20250101', '20251231')),
 (N'6 Negocio', N'Viernes de corte de dom 2025-06-15 = 2025-06-13',  20250613,
    CONVERT(INT, CONVERT(CHAR(8), util.fn_ViernesCorte('20250615'), 112))),
 (N'6 Negocio', N'% plan a mitad de tarea (5 de 10 días hábiles) = 0,5', 0.5, util.fn_PctPlan('20250602', '20250613', '20250606')),
 (N'6 Negocio', N'Estado actual: iniciativas con reporte = 42',
    42, (SELECT COUNT(*) FROM rpt.Iniciativa WHERE EstadoActual <> N'Sin reporte'));

-- Indicadores de negocio (informativos; se contrastan con pandas en docs/validacion_sql.md)
INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'6 Negocio', CONCAT(N'Iniciativas en estado actual "', EstadoActual, N'"'), NULL, COUNT(*), 1
FROM rpt.Iniciativa GROUP BY EstadoActual;

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'6 Negocio', N'Días de atraso promedio (último corte, no ejecutadas con días > 0)', NULL,
       AVG(CAST(DiasFueraPlazo AS DECIMAL(19,4))), 1
FROM rpt.TareaSeguimiento WHERE EsUltimoCorte = 1 AND EsAtrasada = 1;

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'6 Negocio', N'Avance real ponderado del portafolio (último corte)', NULL,
       SUM(AvancePonderado) / NULLIF(SUM(DuracionHabil), 0), 1
FROM rpt.TareaSeguimiento WHERE EsUltimoCorte = 1;

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'6 Negocio', N'SPI ponderado del portafolio (último corte)', NULL,
       SUM(AvancePonderado) / NULLIF(SUM(PlanPonderado), 0), 1
FROM rpt.TareaSeguimiento WHERE EsUltimoCorte = 1;

INSERT INTO audit.ResultadoValidacion (categoria, prueba, esperado, obtenido, es_info)
SELECT N'6 Negocio', N'KPI-mes con % de cumplimiento calculado', NULL, COUNT(PctCumplimiento), 1
FROM rpt.IndicadorMensual;
GO

/* --------------------------------------------------------------- Resultado */
SELECT categoria, prueba, esperado, obtenido, resultado
FROM audit.ResultadoValidacion
ORDER BY id;

DECLARE @fallas INT = (SELECT COUNT(*) FROM audit.ResultadoValidacion WHERE resultado = 'FALLA');
IF @fallas > 0
BEGIN
    DECLARE @msg NVARCHAR(200) = CONCAT(N'Validación con ', @fallas, N' prueba(s) en FALLA. Revisar audit.ResultadoValidacion.');
    THROW 50001, @msg, 1;
END
ELSE
    PRINT N'Todas las validaciones pasaron.';
GO
