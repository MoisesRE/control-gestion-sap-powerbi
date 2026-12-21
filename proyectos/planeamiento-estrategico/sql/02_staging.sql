/* =============================================================================
   02_staging.sql
   Objetivo : Cargar los 5 CSV de data/anonimizado/ tal como vienen.
   Reglas   : - Todas las columnas NVARCHAR: la capa stg no interpreta nada, así
                ningún dato "malo" rompe la carga y la limpieza queda explícita
                y auditable en 03_limpieza.sql.
              - Las celdas vacías del CSV llegan como NULL.
              - Se recrean las tablas en cada ejecución (idempotente).
   Variable : $(RutaDatos) = carpeta de los CSV, sin barra final (la pasa
              scripts/cargar_bd.ps1 con sqlcmd -v).
   Requisito: la cuenta de servicio de SQL Server (NT Service\MSSQLSERVER) debe
              poder leer esa carpeta; ver sql/README.md si BULK INSERT falla.
   ============================================================================= */
USE PlaneamientoEstrategico;
GO
SET NOCOUNT ON;
GO

/* ---------- 1. iniciativas.csv : 1 fila por iniciativa ---------- */
DROP TABLE IF EXISTS stg.iniciativas;
CREATE TABLE stg.iniciativas (
    codigo              NVARCHAR(400) NULL,
    negocio             NVARCHAR(400) NULL,
    gerencia            NVARCHAR(400) NULL,
    area                NVARCHAR(400) NULL,
    perspectiva         NVARCHAR(400) NULL,
    pilar_estrategico   NVARCHAR(400) NULL,
    squad               NVARCHAR(400) NULL,
    prioridad           NVARCHAR(400) NULL,
    nombre_iniciativa   NVARCHAR(400) NULL,
    objetivo_estrategico NVARCHAR(400) NULL,
    responsable         NVARCHAR(400) NULL,
    sponsor             NVARCHAR(400) NULL,
    inicio_proyectado   NVARCHAR(400) NULL,   -- texto d/mm/yyyy
    fin_proyectado      NVARCHAR(400) NULL,   -- texto d/mm/yyyy
    fecha_registro      NVARCHAR(400) NULL
);

/* ---------- 2. avance_iniciativas.csv : iniciativa x fecha de revisión ---------- */
DROP TABLE IF EXISTS stg.avance_iniciativas;
CREATE TABLE stg.avance_iniciativas (
    codigo              NVARCHAR(400) NULL,
    negocio             NVARCHAR(400) NULL,
    gerencia            NVARCHAR(400) NULL,
    prioridad           NVARCHAR(400) NULL,
    nombre_iniciativa   NVARCHAR(400) NULL,
    responsable         NVARCHAR(400) NULL,
    inicio_proyectado   NVARCHAR(400) NULL,
    fin_proyectado      NVARCHAR(400) NULL,
    fecha_revision      NVARCHAR(400) NULL,
    pct_avance_general  NVARCHAR(400) NULL,
    estado_interno      NVARCHAR(400) NULL,
    pct_avance_plan     NVARCHAR(400) NULL,
    spi                 NVARCHAR(400) NULL,
    pct_real_ponderado  NVARCHAR(400) NULL,
    pct_plan_ponderado  NVARCHAR(400) NULL
);

/* ---------- 3. gantt_seguimiento.csv : tarea x fecha de revisión ---------- */
DROP TABLE IF EXISTS stg.gantt_seguimiento;
CREATE TABLE stg.gantt_seguimiento (
    codigo              NVARCHAR(400) NULL,
    nombre_iniciativa   NVARCHAR(400) NULL,
    negocio             NVARCHAR(400) NULL,
    responsable         NVARCHAR(400) NULL,
    actividad           NVARCHAR(400) NULL,
    tarea               NVARCHAR(400) NULL,
    inicio_proyectado   NVARCHAR(400) NULL,
    fin_proyectado      NVARCHAR(400) NULL,
    fecha_revision      NVARCHAR(400) NULL,
    pct_avance          NVARCHAR(400) NULL,
    estado_por_avance   NVARCHAR(400) NULL,
    inicio_real         NVARCHAR(400) NULL,
    fin_real            NVARCHAR(400) NULL,
    dias_fuera_plazo    NVARCHAR(400) NULL,
    estado_cumplimiento NVARCHAR(400) NULL
);

/* ---------- 4. indicadores.csv : 1 fila por KPI, meses en columnas ---------- */
DROP TABLE IF EXISTS stg.indicadores;
CREATE TABLE stg.indicadores (
    id_indicador          NVARCHAR(400) NULL,
    codigo_proyecto       NVARCHAR(400) NULL,
    num                   NVARCHAR(400) NULL,
    estado_indicador      NVARCHAR(400) NULL,
    frecuencia            NVARCHAR(400) NULL,
    empresa               NVARCHAR(400) NULL,
    area                  NVARCHAR(400) NULL,
    descripcion           NVARCHAR(400) NULL,
    formula               NVARCHAR(400) NULL,
    um                    NVARCHAR(400) NULL,
    kpi_meta              NVARCHAR(400) NULL,
    proporcionalidad      NVARCHAR(400) NULL,
    totalizador           NVARCHAR(400) NULL,
    perspectiva_indicador NVARCHAR(400) NULL,
    objetivo_indicador    NVARCHAR(400) NULL,
    pilar_estrategico     NVARCHAR(400) NULL,
    m_2025_01 NVARCHAR(400) NULL, m_2025_02 NVARCHAR(400) NULL, m_2025_03 NVARCHAR(400) NULL,
    m_2025_04 NVARCHAR(400) NULL, m_2025_05 NVARCHAR(400) NULL, m_2025_06 NVARCHAR(400) NULL,
    m_2025_07 NVARCHAR(400) NULL, m_2025_08 NVARCHAR(400) NULL, m_2025_09 NVARCHAR(400) NULL,
    m_2025_10 NVARCHAR(400) NULL, m_2025_11 NVARCHAR(400) NULL, m_2025_12 NVARCHAR(400) NULL,
    m_2026_01 NVARCHAR(400) NULL, m_2026_02 NVARCHAR(400) NULL, m_2026_03 NVARCHAR(400) NULL,
    m_2026_04 NVARCHAR(400) NULL, m_2026_05 NVARCHAR(400) NULL, m_2026_06 NVARCHAR(400) NULL,
    m_2026_07 NVARCHAR(400) NULL, m_2026_08 NVARCHAR(400) NULL, m_2026_09 NVARCHAR(400) NULL,
    m_2026_10 NVARCHAR(400) NULL, m_2026_11 NVARCHAR(400) NULL, m_2026_12 NVARCHAR(400) NULL
);

/* ---------- 5. metas_mensuales.csv : KPI x mes ---------- */
DROP TABLE IF EXISTS stg.metas_mensuales;
CREATE TABLE stg.metas_mensuales (
    id_indicador NVARCHAR(400) NULL,
    fecha        NVARCHAR(400) NULL,
    meta         NVARCHAR(400) NULL
);
GO

/* ---------- Carga con BULK INSERT ----------
   FORMAT = 'CSV' respeta los campos entre comillas (textos con coma);
   CODEPAGE 65001 = UTF-8 (tildes y eñes); filas terminadas en LF.        */
BULK INSERT stg.iniciativas        FROM '$(RutaDatos)\iniciativas.csv'
    WITH (FORMAT = 'CSV', FIRSTROW = 2, CODEPAGE = '65001', FIELDQUOTE = '"', ROWTERMINATOR = '0x0a', TABLOCK);
BULK INSERT stg.avance_iniciativas FROM '$(RutaDatos)\avance_iniciativas.csv'
    WITH (FORMAT = 'CSV', FIRSTROW = 2, CODEPAGE = '65001', FIELDQUOTE = '"', ROWTERMINATOR = '0x0a', TABLOCK);
BULK INSERT stg.gantt_seguimiento  FROM '$(RutaDatos)\gantt_seguimiento.csv'
    WITH (FORMAT = 'CSV', FIRSTROW = 2, CODEPAGE = '65001', FIELDQUOTE = '"', ROWTERMINATOR = '0x0a', TABLOCK);
BULK INSERT stg.indicadores        FROM '$(RutaDatos)\indicadores.csv'
    WITH (FORMAT = 'CSV', FIRSTROW = 2, CODEPAGE = '65001', FIELDQUOTE = '"', ROWTERMINATOR = '0x0a', TABLOCK);
BULK INSERT stg.metas_mensuales    FROM '$(RutaDatos)\metas_mensuales.csv'
    WITH (FORMAT = 'CSV', FIRSTROW = 2, CODEPAGE = '65001', FIELDQUOTE = '"', ROWTERMINATOR = '0x0a', TABLOCK);
GO

SELECT tabla = 'stg.iniciativas',        filas = COUNT(*) FROM stg.iniciativas        UNION ALL
SELECT 'stg.avance_iniciativas',         COUNT(*)         FROM stg.avance_iniciativas UNION ALL
SELECT 'stg.gantt_seguimiento',          COUNT(*)         FROM stg.gantt_seguimiento  UNION ALL
SELECT 'stg.indicadores',                COUNT(*)         FROM stg.indicadores        UNION ALL
SELECT 'stg.metas_mensuales',            COUNT(*)         FROM stg.metas_mensuales;
GO
