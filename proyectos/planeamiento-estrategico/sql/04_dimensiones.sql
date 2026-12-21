/* =============================================================================
   04_dimensiones.sql
   Objetivo : Crear y poblar las dimensiones del esquema estrella.
   Diseño   : - Claves sustitutas INT (IDENTITY), salvo dim.Fecha, cuya clave es
                INT con formato yyyymmdd (convención estándar de data warehouse).
              - La clave natural de cada dimensión queda con índice UNIQUE.
              - Unidad de negocio se modela como dimensión propia porque la usan
                dos ramas del modelo (iniciativas e indicadores). Gerencia, área,
                pilar o persona quedan como atributos de dim.Iniciativa: en un
                esquema estrella se prefiere desnormalizar (sin copo de nieve).
   Idempotente: borra primero los hechos (que dependen de las dimensiones);
                05_hechos.sql los vuelve a crear.
   ============================================================================= */
USE PlaneamientoEstrategico;
GO
SET NOCOUNT ON;
GO

DROP TABLE IF EXISTS fact.TareaSeguimiento, fact.AvanceIniciativa, fact.IndicadorMensual;
DROP TABLE IF EXISTS dim.Tarea, dim.Indicador, dim.Iniciativa, dim.UnidadNegocio, dim.Fecha;
GO

/* -----------------------------------------------------------------------------
   dim.Fecha : calendario diario 2024-01-01 a 2028-12-31
   El rango cubre todo el periodo de los datos: hay iniciativas y tareas con
   fin proyectado hasta 2028, por eso se amplía el 2024-2027 inicial.
   ----------------------------------------------------------------------------- */
CREATE TABLE dim.Fecha (
    fecha_key        INT          NOT NULL CONSTRAINT PK_Fecha PRIMARY KEY,  -- yyyymmdd
    fecha            DATE         NOT NULL CONSTRAINT UQ_Fecha_fecha UNIQUE,
    anio             SMALLINT     NOT NULL,
    trimestre        TINYINT      NOT NULL,
    nombre_trimestre CHAR(2)      NOT NULL,          -- T1..T4
    mes              TINYINT      NOT NULL,
    nombre_mes       NVARCHAR(10) NOT NULL,          -- Enero..Diciembre
    mes_abreviado    NCHAR(3)     NOT NULL,          -- Ene..Dic
    anio_mes         CHAR(7)      NOT NULL,          -- 2025-01
    anio_mes_orden   INT          NOT NULL,          -- 202501 (para ordenar)
    inicio_mes       DATE         NOT NULL,
    semana_iso       TINYINT      NOT NULL,
    dia_semana       TINYINT      NOT NULL,          -- 1 = lunes ... 7 = domingo
    nombre_dia       NVARCHAR(10) NOT NULL,
    es_habil         BIT          NOT NULL,          -- lunes a viernes (sin feriados)
    viernes_corte    DATE         NOT NULL,          -- viernes de la semana
    es_viernes       BIT          NOT NULL
);

INSERT INTO dim.Fecha
SELECT
    fecha_key        = YEAR(d.fecha) * 10000 + MONTH(d.fecha) * 100 + DAY(d.fecha),
    fecha            = d.fecha,
    anio             = YEAR(d.fecha),
    trimestre        = DATEPART(QUARTER, d.fecha),
    nombre_trimestre = CONCAT('T', DATEPART(QUARTER, d.fecha)),
    mes              = MONTH(d.fecha),
    nombre_mes       = CHOOSE(MONTH(d.fecha), N'Enero', N'Febrero', N'Marzo', N'Abril', N'Mayo', N'Junio',
                              N'Julio', N'Agosto', N'Setiembre', N'Octubre', N'Noviembre', N'Diciembre'),
    mes_abreviado    = CHOOSE(MONTH(d.fecha), N'Ene', N'Feb', N'Mar', N'Abr', N'May', N'Jun',
                              N'Jul', N'Ago', N'Set', N'Oct', N'Nov', N'Dic'),
    anio_mes         = CONVERT(CHAR(7), d.fecha, 23),
    anio_mes_orden   = YEAR(d.fecha) * 100 + MONTH(d.fecha),
    inicio_mes       = DATEFROMPARTS(YEAR(d.fecha), MONTH(d.fecha), 1),
    semana_iso       = DATEPART(ISO_WEEK, d.fecha),
    dia_semana       = x.dia_semana,
    nombre_dia       = CHOOSE(x.dia_semana, N'Lunes', N'Martes', N'Miércoles', N'Jueves',
                              N'Viernes', N'Sábado', N'Domingo'),
    es_habil         = IIF(x.dia_semana <= 5, 1, 0),
    viernes_corte    = util.fn_ViernesCorte(d.fecha),
    es_viernes       = IIF(x.dia_semana = 5, 1, 0)
FROM (
    SELECT fecha = DATEADD(DAY, s.value, CONVERT(DATE, '20240101', 112))
    FROM GENERATE_SERIES(0, DATEDIFF(DAY, '20240101', '20281231')) AS s
) AS d
-- Día de la semana independiente de SET DATEFIRST (1900-01-01 fue lunes)
CROSS APPLY (SELECT dia_semana = DATEDIFF(DAY, CONVERT(DATE, '19000101', 112), d.fecha) % 7 + 1) AS x;
GO

/* -----------------------------------------------------------------------------
   dim.UnidadNegocio : 4 unidades del holding Grupo Andesur
   ----------------------------------------------------------------------------- */
CREATE TABLE dim.UnidadNegocio (
    unidad_negocio_key INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_UnidadNegocio PRIMARY KEY,
    codigo_unidad      CHAR(2)       NOT NULL CONSTRAINT UQ_UnidadNegocio_codigo UNIQUE,
    unidad_negocio     NVARCHAR(50)  NOT NULL CONSTRAINT UQ_UnidadNegocio_nombre UNIQUE,
    orden              TINYINT       NOT NULL
);

INSERT INTO dim.UnidadNegocio (codigo_unidad, unidad_negocio, orden)
SELECT DISTINCT
    v.codigo_unidad,
    v.unidad_negocio,
    orden = CASE v.codigo_unidad WHEN 'CP' THEN 1 WHEN 'RT' THEN 2 WHEN 'IN' THEN 3 WHEN 'SV' THEN 4 ELSE 9 END
FROM stg.v_iniciativa AS v;
GO

/* -----------------------------------------------------------------------------
   dim.Iniciativa : 1 fila por iniciativa estratégica (maestro iniciativas.csv)
   ----------------------------------------------------------------------------- */
CREATE TABLE dim.Iniciativa (
    iniciativa_key       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Iniciativa PRIMARY KEY,
    codigo               NVARCHAR(20)  NOT NULL CONSTRAINT UQ_Iniciativa_codigo UNIQUE,
    nombre_iniciativa    NVARCHAR(150) NOT NULL,
    unidad_negocio_key   INT           NOT NULL CONSTRAINT FK_Iniciativa_UnidadNegocio
                                                REFERENCES dim.UnidadNegocio (unidad_negocio_key),
    gerencia             NVARCHAR(100) NOT NULL,
    area                 NVARCHAR(100) NOT NULL,
    perspectiva_codigo   NVARCHAR(5)   NOT NULL,
    perspectiva          NVARCHAR(100) NOT NULL,
    pilar_codigo         NVARCHAR(5)   NOT NULL,
    pilar_estrategico    NVARCHAR(100) NOT NULL,
    objetivo_estrategico NVARCHAR(150) NOT NULL,
    squad                NVARCHAR(50)  NOT NULL,
    prioridad            TINYINT       NOT NULL,
    responsable          NVARCHAR(60)  NOT NULL,
    sponsor              NVARCHAR(60)  NOT NULL,
    inicio_proyectado    DATE          NOT NULL,
    fin_proyectado       DATE          NOT NULL,
    duracion_habil       INT           NOT NULL,     -- días lunes a viernes
    fecha_registro       DATE          NULL
);

INSERT INTO dim.Iniciativa (codigo, nombre_iniciativa, unidad_negocio_key, gerencia, area,
    perspectiva_codigo, perspectiva, pilar_codigo, pilar_estrategico, objetivo_estrategico,
    squad, prioridad, responsable, sponsor, inicio_proyectado, fin_proyectado, duracion_habil, fecha_registro)
SELECT
    v.codigo, v.nombre_iniciativa, u.unidad_negocio_key, v.gerencia, v.area,
    v.perspectiva_codigo, v.perspectiva, v.pilar_codigo, v.pilar_estrategico, v.objetivo_estrategico,
    v.squad, v.prioridad, v.responsable, v.sponsor, v.inicio_proyectado, v.fin_proyectado,
    util.fn_DiasHabiles(v.inicio_proyectado, v.fin_proyectado), v.fecha_registro
FROM stg.v_iniciativa AS v
JOIN dim.UnidadNegocio AS u ON u.codigo_unidad = v.codigo_unidad;
GO

/* -----------------------------------------------------------------------------
   dim.Tarea : 1 fila por tarea del Gantt (iniciativa + actividad + tarea)
   Atributos (fechas plan, responsable) tomados de la ÚLTIMA revisión válida de
   la tarea: es el plan vigente. ~60 tareas se replanificaron en el tiempo; el
   plan de cada semana se conserva en fact.TareaSeguimiento.
   ----------------------------------------------------------------------------- */
CREATE TABLE dim.Tarea (
    tarea_key          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Tarea PRIMARY KEY,
    iniciativa_key     INT           NOT NULL CONSTRAINT FK_Tarea_Iniciativa
                                              REFERENCES dim.Iniciativa (iniciativa_key),
    numero_actividad   INT           NOT NULL,
    actividad          NVARCHAR(150) NOT NULL,   -- texto original "NN. Nombre"
    nombre_actividad   NVARCHAR(150) NOT NULL,
    numero_tarea       NVARCHAR(10)  NOT NULL,   -- "2.2" (o "21" si el origen no trae subíndice)
    tarea              NVARCHAR(200) NOT NULL,   -- texto original "N.M. Texto"
    nombre_tarea       NVARCHAR(200) NOT NULL,
    orden_tarea        INT           NOT NULL,   -- actividad * 1000 + subíndice, para ordenar el Gantt
    responsable        NVARCHAR(60)  NULL,
    inicio_proyectado  DATE          NOT NULL,
    fin_proyectado     DATE          NOT NULL,
    duracion_habil     INT           NOT NULL,   -- NETWORKDAYS(inicio, fin); 0 si fechas invertidas
    fechas_invertidas  BIT           NOT NULL,   -- fin < inicio en el origen (se marca, no se corrige)
    CONSTRAINT UQ_Tarea UNIQUE (iniciativa_key, actividad, tarea)
);

WITH ultima AS (
    SELECT g.*,
           rn = ROW_NUMBER() OVER (PARTITION BY g.codigo, g.actividad, g.tarea ORDER BY g.fecha_revision DESC)
    FROM stg.v_gantt AS g
    WHERE g.motivo_descarte IS NULL
),
num AS (
    SELECT u.*,
           numero_tarea = IIF(RIGHT(u.prefijo_tarea, 1) = '.', LEFT(u.prefijo_tarea, LEN(u.prefijo_tarea) - 1), u.prefijo_tarea)
    FROM ultima AS u
    WHERE u.rn = 1
)
INSERT INTO dim.Tarea (iniciativa_key, numero_actividad, actividad, nombre_actividad, numero_tarea,
    tarea, nombre_tarea, orden_tarea, responsable, inicio_proyectado, fin_proyectado, duracion_habil, fechas_invertidas)
SELECT
    i.iniciativa_key, n.numero_actividad, n.actividad, n.nombre_actividad, n.numero_tarea,
    n.tarea, n.nombre_tarea,
    orden_tarea = n.numero_actividad * 1000
                + ISNULL(TRY_CAST(SUBSTRING(n.numero_tarea, CHARINDEX('.', n.numero_tarea) + 1, 10) AS INT)
                         * IIF(CHARINDEX('.', n.numero_tarea) > 0, 1, 0), 0),
    n.responsable, n.inicio_proyectado, n.fin_proyectado,
    util.fn_DiasHabiles(n.inicio_proyectado, n.fin_proyectado),
    IIF(n.fin_proyectado < n.inicio_proyectado, 1, 0)
FROM num AS n
JOIN dim.Iniciativa AS i ON i.codigo = n.codigo;
GO

/* -----------------------------------------------------------------------------
   dim.Indicador : 1 fila por KPI (catálogo de indicadores.csv)
   ----------------------------------------------------------------------------- */
CREATE TABLE dim.Indicador (
    indicador_key         INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Indicador PRIMARY KEY,
    id_indicador          NVARCHAR(25)  NOT NULL CONSTRAINT UQ_Indicador_id UNIQUE,
    iniciativa_key        INT           NOT NULL CONSTRAINT FK_Indicador_Iniciativa
                                                 REFERENCES dim.Iniciativa (iniciativa_key),
    unidad_negocio_key    INT           NOT NULL CONSTRAINT FK_Indicador_UnidadNegocio
                                                 REFERENCES dim.UnidadNegocio (unidad_negocio_key),
    numero                INT           NULL,
    descripcion           NVARCHAR(150) NOT NULL,
    formula               NVARCHAR(200) NULL,
    estado_indicador      NVARCHAR(20)  NOT NULL,
    frecuencia            NVARCHAR(20)  NOT NULL,
    area                  NVARCHAR(60)  NULL,
    unidad_medida         NVARCHAR(15)  NOT NULL,   -- %, Numero, S/., Sin definir
    meta_anual            DECIMAL(19,6) NULL,       -- kpi_meta del origen
    proporcionalidad      NVARCHAR(10)  NULL,       -- Directo (más es mejor) / Inverso (menos es mejor)
    totalizador           NVARCHAR(10)  NULL,       -- cómo se agrega el año: Suma / Promedio / Maximo
    perspectiva_indicador NVARCHAR(60)  NULL,
    objetivo_indicador    NVARCHAR(100) NULL,
    pilar_estrategico     NVARCHAR(100) NULL,
    tiene_meta_mensual    BIT           NOT NULL
);

INSERT INTO dim.Indicador (id_indicador, iniciativa_key, unidad_negocio_key, numero, descripcion, formula,
    estado_indicador, frecuencia, area, unidad_medida, meta_anual, proporcionalidad, totalizador,
    perspectiva_indicador, objetivo_indicador, pilar_estrategico, tiene_meta_mensual)
SELECT
    v.id_indicador, i.iniciativa_key, u.unidad_negocio_key, v.numero, v.descripcion, v.formula,
    v.estado_indicador, v.frecuencia, v.area, v.unidad_medida, v.meta_anual, v.proporcionalidad, v.totalizador,
    v.perspectiva_indicador, v.objetivo_indicador, v.pilar_estrategico,
    tiene_meta_mensual = IIF(EXISTS (SELECT 1 FROM stg.v_meta_mensual AS m WHERE m.id_indicador = v.id_indicador), 1, 0)
FROM stg.v_indicador AS v
JOIN dim.Iniciativa    AS i ON i.codigo = v.codigo_proyecto
JOIN dim.UnidadNegocio AS u ON u.unidad_negocio = v.unidad_negocio;
GO

SELECT tabla = 'dim.Fecha', filas = COUNT(*) FROM dim.Fecha UNION ALL
SELECT 'dim.UnidadNegocio', COUNT(*) FROM dim.UnidadNegocio UNION ALL
SELECT 'dim.Iniciativa',    COUNT(*) FROM dim.Iniciativa    UNION ALL
SELECT 'dim.Tarea',         COUNT(*) FROM dim.Tarea         UNION ALL
SELECT 'dim.Indicador',     COUNT(*) FROM dim.Indicador;
GO
