/* =============================================================================
   03_limpieza.sql
   Objetivo : Vistas de limpieza sobre la capa stg. Aquí vive TODA la lógica de
              calidad de datos; dimensiones y hechos solo leen de estas vistas.
              Cada regla está numerada (R1, R2, ...) y se resume en sql/README.md
              y docs/validacion_sql.md.

   Reglas de limpieza
     R1  Textos: TRIM a todos los campos.
     R2  Unidad de negocio con mayúsculas inconsistentes ('CORPORATIVO' frente a
         'Corporativo') -> se normaliza a "Tipo oración".
     R3  Estados con mayúsculas inconsistentes ('En Espera' / 'En espera',
         'En Proceso' / 'En proceso') -> "Tipo oración" (primera letra mayúscula).
     R4  Fechas de iniciativas en texto d/mm/yyyy -> DATE con estilo 103.
         El resto de fechas viene en ISO (yyyy-mm-dd) -> DATE con estilo 23.
     R5  Fechas basura (< 2000-01-01, p. ej. 1899-12-30 o 1900-01-11, seriales 0
         de Excel) en inicio_real / fin_real -> NULL.
     R6  estado_por_avance trae seriales de Excel ('45883', '0') -> se descarta
         la columna de origen y se recalcula desde pct_avance:
         0 = 'No iniciado', 1 = 'Ejecutado', otro valor = 'En proceso'.
     R7  Fechas de revisión que no caen en viernes -> viernes de corte de su
         semana (util.fn_ViernesCorte).
     R8  Gantt: fila sin fecha de revisión -> se descarta.
     R9  Gantt: iniciativa que no existe en el maestro (PC.01.SV.01.03) -> se
         excluye de los hechos y se reporta en audit.
     R10 Gantt: duplicados tarea x viernes de corte (420 en la misma fecha más
         los que caen en la misma semana) -> se conserva 1 fila: la revisión más
         reciente de la semana; si empatan, la de mayor % de avance, luego la de
         más días fuera de plazo y luego la de fin real más reciente.
     R11 Valores numéricos con ruido de coma flotante (0.41666666666666674) ->
         DECIMAL con 6 decimales.
     R12 Identificación de la tarea = iniciativa + actividad + tarea (el texto de
         la tarea se repite entre actividades distintas).
   ============================================================================= */
USE PlaneamientoEstrategico;
GO

/* -----------------------------------------------------------------------------
   stg.v_iniciativa : maestro de iniciativas tipado y normalizado
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_iniciativa
AS
SELECT
    codigo              = TRIM(i.codigo),
    -- Segmento 3 del código (PP.04.RT.01.05 -> RT) = código de unidad de negocio
    codigo_unidad       = SUBSTRING(TRIM(i.codigo), 7, 2),
    unidad_negocio      = UPPER(LEFT(TRIM(i.negocio), 1))
                        + LOWER(SUBSTRING(TRIM(i.negocio), 2, 100)),        -- R2
    gerencia            = TRIM(i.gerencia),
    area                = TRIM(i.area),
    perspectiva_codigo  = TRIM(LEFT(i.perspectiva, CHARINDEX(' - ', i.perspectiva + ' - ') - 1)),
    perspectiva         = TRIM(i.perspectiva),
    pilar_codigo        = TRIM(LEFT(i.pilar_estrategico, CHARINDEX(' - ', i.pilar_estrategico + ' - ') - 1)),
    pilar_estrategico   = TRIM(i.pilar_estrategico),
    objetivo_estrategico= TRIM(i.objetivo_estrategico),
    squad               = TRIM(i.squad),
    prioridad           = TRY_CAST(TRIM(i.prioridad) AS TINYINT),
    nombre_iniciativa   = TRIM(i.nombre_iniciativa),
    responsable         = TRIM(i.responsable),
    sponsor             = TRIM(i.sponsor),
    inicio_proyectado   = TRY_CONVERT(DATE, TRIM(i.inicio_proyectado), 103),  -- R4
    fin_proyectado      = TRY_CONVERT(DATE, TRIM(i.fin_proyectado), 103),     -- R4
    fecha_registro      = TRY_CONVERT(DATE, TRIM(i.fecha_registro), 23)
FROM stg.iniciativas AS i;
GO

/* -----------------------------------------------------------------------------
   stg.v_avance : reporte semanal de estado por iniciativa
   Solo se toman las métricas del reporte; los atributos repetidos (gerencia,
   responsable, fechas plan...) son "fotos" del momento y el maestro manda.
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_avance
AS
WITH base AS (
    SELECT
        codigo             = TRIM(a.codigo),
        fecha_revision     = TRY_CONVERT(DATE, TRIM(a.fecha_revision), 23),
        estado_interno     = UPPER(LEFT(TRIM(a.estado_interno), 1))
                           + LOWER(SUBSTRING(TRIM(a.estado_interno), 2, 100)),   -- R3
        pct_avance_general = TRY_CAST(TRIM(a.pct_avance_general) AS DECIMAL(9,6)),
        pct_avance_plan    = TRY_CAST(TRIM(a.pct_avance_plan)    AS DECIMAL(9,6)),
        spi                = TRY_CAST(TRIM(a.spi)                AS DECIMAL(9,4)),
        pct_real_ponderado = TRY_CAST(TRIM(a.pct_real_ponderado) AS DECIMAL(9,6)),
        pct_plan_ponderado = TRY_CAST(TRIM(a.pct_plan_ponderado) AS DECIMAL(9,6))
    FROM stg.avance_iniciativas AS a
)
SELECT
    b.*,
    fecha_corte = util.fn_ViernesCorte(b.fecha_revision),                        -- R7
    -- Si dos revisiones caen en la misma semana manda la más reciente
    rn_semana   = ROW_NUMBER() OVER (PARTITION BY b.codigo, util.fn_ViernesCorte(b.fecha_revision)
                                     ORDER BY b.fecha_revision DESC)
FROM base AS b;
GO

/* -----------------------------------------------------------------------------
   stg.v_gantt : historial de tareas tipado, con regla de descarte por fila
   motivo_descarte = NULL  -> la fila pasa a fact.TareaSeguimiento
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_gantt
AS
WITH tipado AS (
    SELECT
        codigo              = TRIM(g.codigo),
        unidad_negocio      = UPPER(LEFT(TRIM(g.negocio), 1))
                            + LOWER(SUBSTRING(TRIM(g.negocio), 2, 100)),          -- R2
        responsable         = TRIM(g.responsable),
        actividad           = TRIM(g.actividad),
        tarea               = TRIM(g.tarea),
        inicio_proyectado   = TRY_CONVERT(DATE, TRIM(g.inicio_proyectado), 23),
        fin_proyectado      = TRY_CONVERT(DATE, TRIM(g.fin_proyectado), 23),
        fecha_revision      = TRY_CONVERT(DATE, TRIM(g.fecha_revision), 23),
        pct_avance          = TRY_CAST(TRIM(g.pct_avance) AS DECIMAL(9,6)),       -- R11
        estado_por_avance_origen = TRIM(g.estado_por_avance),                     -- solo auditoría
        inicio_real         = TRY_CONVERT(DATE, TRIM(g.inicio_real), 23),
        fin_real            = TRY_CONVERT(DATE, TRIM(g.fin_real), 23),
        dias_fuera_plazo    = TRY_CAST(TRIM(g.dias_fuera_plazo) AS INT),
        estado_cumplimiento = UPPER(LEFT(TRIM(g.estado_cumplimiento), 1))
                            + LOWER(SUBSTRING(TRIM(g.estado_cumplimiento), 2, 100)) -- R3
    FROM stg.gantt_seguimiento AS g
),
limpio AS (
    SELECT
        t.codigo, t.unidad_negocio, t.responsable, t.actividad, t.tarea,
        t.inicio_proyectado, t.fin_proyectado, t.fecha_revision,
        fecha_corte        = util.fn_ViernesCorte(t.fecha_revision),              -- R7
        t.pct_avance,
        estado_avance      = CASE WHEN t.pct_avance IS NULL THEN NULL             -- R6
                                  WHEN t.pct_avance <= 0   THEN N'No iniciado'
                                  WHEN t.pct_avance >= 1   THEN N'Ejecutado'
                                  ELSE N'En proceso' END,
        t.estado_por_avance_origen,
        inicio_real        = IIF(t.inicio_real < '20000101', NULL, t.inicio_real), -- R5
        fin_real           = IIF(t.fin_real    < '20000101', NULL, t.fin_real),    -- R5
        inicio_real_basura = IIF(t.inicio_real < '20000101', 1, 0),
        fin_real_basura    = IIF(t.fin_real    < '20000101', 1, 0),
        t.dias_fuera_plazo,
        t.estado_cumplimiento,
        -- Numeración "NN. Actividad" y "N.M. Tarea"
        numero_actividad   = TRY_CAST(LEFT(t.actividad, CHARINDEX('.', t.actividad) - 1) AS INT),
        nombre_actividad   = TRIM(SUBSTRING(t.actividad, CHARINDEX('.', t.actividad) + 1, 400)),
        prefijo_tarea      = LEFT(t.tarea, CHARINDEX(' ', t.tarea + ' ') - 1),    -- '2.2.' o '21.'
        nombre_tarea       = TRIM(SUBSTRING(t.tarea, CHARINDEX(' ', t.tarea + ' ') + 1, 400)),
        existe_iniciativa  = IIF(EXISTS (SELECT 1 FROM stg.iniciativas AS i
                                         WHERE TRIM(i.codigo) = t.codigo), 1, 0)
    FROM tipado AS t
),
ranqueado AS (
    SELECT
        l.*,
        rn_semana = ROW_NUMBER() OVER (                                           -- R10
            PARTITION BY l.codigo, l.actividad, l.tarea, l.fecha_corte
            ORDER BY l.fecha_revision DESC, l.pct_avance DESC,
                     l.dias_fuera_plazo DESC, l.fin_real DESC)
    FROM limpio AS l
    WHERE l.fecha_revision IS NOT NULL
)
SELECT
    r.*,
    motivo_descarte = CASE WHEN r.existe_iniciativa = 0 THEN N'R9 Iniciativa inexistente en el maestro'
                           WHEN r.rn_semana > 1         THEN N'R10 Duplicado tarea x viernes de corte'
                      END
FROM ranqueado AS r
UNION ALL
SELECT
    l.*, rn_semana = NULL,
    motivo_descarte = N'R8 Sin fecha de revisión'
FROM limpio AS l
WHERE l.fecha_revision IS NULL;
GO

/* -----------------------------------------------------------------------------
   stg.v_indicador : catálogo de KPI tipado
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_indicador
AS
SELECT
    id_indicador          = TRIM(i.id_indicador),
    codigo_proyecto       = TRIM(i.codigo_proyecto),
    numero                = TRY_CAST(TRIM(i.num) AS INT),
    estado_indicador      = TRIM(i.estado_indicador),
    frecuencia            = ISNULL(TRIM(i.frecuencia), N'Sin definir'),
    unidad_negocio        = UPPER(LEFT(TRIM(i.empresa), 1))
                          + LOWER(SUBSTRING(TRIM(i.empresa), 2, 100)),             -- R2
    area                  = TRIM(i.area),
    descripcion           = TRIM(i.descripcion),
    formula               = TRIM(i.formula),
    unidad_medida         = ISNULL(TRIM(i.um), N'Sin definir'),
    meta_anual            = TRY_CAST(TRIM(i.kpi_meta) AS DECIMAL(19,6)),
    proporcionalidad      = TRIM(i.proporcionalidad),          -- Directo / Inverso / NULL
    totalizador           = TRIM(i.totalizador),               -- Suma / Promedio / Maximo / NULL
    perspectiva_indicador = TRIM(i.perspectiva_indicador),
    objetivo_indicador    = TRIM(i.objetivo_indicador),
    pilar_estrategico     = TRIM(i.pilar_estrategico)
FROM stg.indicadores AS i;
GO

/* -----------------------------------------------------------------------------
   stg.v_indicador_mes : unpivot de las 24 columnas mensuales a filas
   (reemplaza las 24 UNION de DAX del reporte original). Se conservan los meses
   sin valor para que cada KPI tenga su serie completa de 24 meses.
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_indicador_mes
AS
SELECT
    id_indicador = TRIM(i.id_indicador),
    fecha_mes    = CONVERT(DATE, m.fecha_mes, 23),
    valor        = TRY_CAST(TRIM(m.valor) AS DECIMAL(19,6))
FROM stg.indicadores AS i
CROSS APPLY (VALUES
    ('2025-01-01', i.m_2025_01), ('2025-02-01', i.m_2025_02), ('2025-03-01', i.m_2025_03),
    ('2025-04-01', i.m_2025_04), ('2025-05-01', i.m_2025_05), ('2025-06-01', i.m_2025_06),
    ('2025-07-01', i.m_2025_07), ('2025-08-01', i.m_2025_08), ('2025-09-01', i.m_2025_09),
    ('2025-10-01', i.m_2025_10), ('2025-11-01', i.m_2025_11), ('2025-12-01', i.m_2025_12),
    ('2026-01-01', i.m_2026_01), ('2026-02-01', i.m_2026_02), ('2026-03-01', i.m_2026_03),
    ('2026-04-01', i.m_2026_04), ('2026-05-01', i.m_2026_05), ('2026-06-01', i.m_2026_06),
    ('2026-07-01', i.m_2026_07), ('2026-08-01', i.m_2026_08), ('2026-09-01', i.m_2026_09),
    ('2026-10-01', i.m_2026_10), ('2026-11-01', i.m_2026_11), ('2026-12-01', i.m_2026_12)
) AS m (fecha_mes, valor);
GO

/* -----------------------------------------------------------------------------
   stg.v_meta_mensual : metas mensuales tipadas
   ----------------------------------------------------------------------------- */
CREATE OR ALTER VIEW stg.v_meta_mensual
AS
SELECT
    id_indicador = TRIM(m.id_indicador),
    fecha_mes    = DATEFROMPARTS(YEAR(TRY_CONVERT(DATE, TRIM(m.fecha), 23)),
                                 MONTH(TRY_CONVERT(DATE, TRIM(m.fecha), 23)), 1),
    meta         = TRY_CAST(TRIM(m.meta) AS DECIMAL(19,6))
FROM stg.metas_mensuales AS m;
GO

PRINT N'Vistas de limpieza creadas.';
