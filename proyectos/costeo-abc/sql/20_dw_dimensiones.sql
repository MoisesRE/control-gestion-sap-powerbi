-- Dimensiones del modelo estrella. Cada dimensión de negocio lleva la fila -1 «No asignado».
-- Recarga idempotente: TRUNCATE + INSERT, respetando la fila -1.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- Las FK del hecho y del agregado hacia las dimensiones (59_dw_rpt_integridad.sql) impedirían el TRUNCATE:
-- se eliminan aquí; 59 las vuelve a crear tras el reparto (run_all.ps1 exige -Reparto al ejecutar 20).
DECLARE @sql_fk NVARCHAR(MAX);
SELECT @sql_fk = STRING_AGG(CONVERT(NVARCHAR(MAX),
           N'ALTER TABLE ' + QUOTENAME(OBJECT_SCHEMA_NAME(fk.parent_object_id)) + N'.' + QUOTENAME(OBJECT_NAME(fk.parent_object_id))
           + N' DROP CONSTRAINT ' + QUOTENAME(fk.name) + N';'), NCHAR(10))
FROM sys.foreign_keys AS fk
WHERE OBJECT_SCHEMA_NAME(fk.referenced_object_id) = N'dw'
  AND OBJECT_NAME(fk.referenced_object_id) LIKE N'dim[_]%';
IF @sql_fk IS NOT NULL
    EXEC sys.sp_executesql @sql_fk;
GO

-- ============================================================
-- dim_fecha: 2024-01-01 .. 2027-01-31 (sin el período 8365)
-- ============================================================
IF OBJECT_ID(N'dw.dim_fecha', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_fecha] (
        [fecha_key] INT NOT NULL,
        [fecha] DATE NOT NULL,
        [anio] INT NOT NULL,
        [mes] INT NOT NULL,
        [nombre_mes] NVARCHAR(10) NOT NULL,
        [trimestre] INT NOT NULL,
        [anio_mes] INT NOT NULL,
        [primer_dia_mes] DATE NOT NULL,
        [es_fin_mes] BIT NOT NULL,
        [es_feriado] BIT NOT NULL,
        CONSTRAINT [pk_dw_dim_fecha] PRIMARY KEY CLUSTERED ([fecha_key]),
        CONSTRAINT [uq_dw_dim_fecha_fecha] UNIQUE ([fecha])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_fecha];

WITH calendario AS (
    SELECT 0 AS n, CAST('2024-01-01' AS DATE) AS fecha
    UNION ALL
    SELECT n + 1, DATEADD(DAY, 1, fecha)
    FROM calendario
    WHERE n < 1126
),
feriados(fecha) AS (
    SELECT CAST(h.fecha AS DATE) FROM (VALUES
        ('2024-01-01'), ('2024-03-28'), ('2024-03-29'), ('2024-05-01'),
        ('2024-06-07'), ('2024-06-29'), ('2024-07-23'), ('2024-07-28'),
        ('2024-07-29'), ('2024-08-06'), ('2024-08-30'), ('2024-10-08'),
        ('2024-11-01'), ('2024-12-08'), ('2024-12-09'), ('2024-12-25'),
        ('2025-01-01'), ('2025-04-17'), ('2025-04-18'), ('2025-05-01'),
        ('2025-06-07'), ('2025-06-29'), ('2025-07-23'), ('2025-07-28'),
        ('2025-07-29'), ('2025-08-06'), ('2025-08-30'), ('2025-10-08'),
        ('2025-11-01'), ('2025-12-08'), ('2025-12-09'), ('2025-12-25'),
        ('2026-01-01'), ('2026-04-02'), ('2026-04-03'), ('2026-05-01'),
        ('2026-06-07'), ('2026-06-29'), ('2026-07-23'), ('2026-07-28'),
        ('2026-07-29'), ('2026-08-06'), ('2026-08-30'), ('2026-10-08'),
        ('2026-11-01'), ('2026-12-08'), ('2026-12-09'), ('2026-12-25'),
        ('2027-01-01'), ('2027-03-25'), ('2027-03-26'), ('2027-05-01'),
        ('2027-06-07'), ('2027-06-29'), ('2027-07-23'), ('2027-07-28'),
        ('2027-07-29'), ('2027-08-06'), ('2027-08-30'), ('2027-10-08'),
        ('2027-11-01'), ('2027-12-08'), ('2027-12-09'), ('2027-12-25')
    ) AS h(fecha)
)
INSERT INTO [dw].[dim_fecha]
    ([fecha_key], [fecha], [anio], [mes], [nombre_mes], [trimestre], [anio_mes], [primer_dia_mes], [es_fin_mes], [es_feriado])
SELECT
    CAST(CONVERT(CHAR(8), c.fecha, 112) AS INT),
    c.fecha,
    YEAR(c.fecha),
    MONTH(c.fecha),
    RIGHT('0' + CAST(MONTH(c.fecha) AS VARCHAR(2)), 2) + ' - ' +
        CASE MONTH(c.fecha)
            WHEN 1 THEN 'Ene' WHEN 2 THEN 'Feb' WHEN 3 THEN 'Mar' WHEN 4 THEN 'Abr'
            WHEN 5 THEN 'May' WHEN 6 THEN 'Jun' WHEN 7 THEN 'Jul' WHEN 8 THEN 'Ago'
            WHEN 9 THEN 'Set' WHEN 10 THEN 'Oct' WHEN 11 THEN 'Nov' ELSE 'Dic'
        END,
    ((MONTH(c.fecha) - 1) / 3) + 1,
    YEAR(c.fecha) * 100 + MONTH(c.fecha),
    DATEFROMPARTS(YEAR(c.fecha), MONTH(c.fecha), 1),
    CASE WHEN c.fecha = EOMONTH(c.fecha) THEN 1 ELSE 0 END,
    CASE WHEN f.fecha IS NULL THEN 0 ELSE 1 END
FROM calendario AS c
LEFT JOIN feriados AS f ON f.fecha = c.fecha
ORDER BY c.fecha
OPTION (MAXRECURSION 0);
GO

-- ============================================================
-- dim_cliente: unión de razon_social de todos los orígenes
-- ============================================================
IF OBJECT_ID(N'dw.dim_cliente', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_cliente] (
        [cliente_key] INT IDENTITY(1,1) NOT NULL,
        [razon_social] NVARCHAR(50) NOT NULL,
        CONSTRAINT [pk_dw_dim_cliente] PRIMARY KEY CLUSTERED ([cliente_key]),
        CONSTRAINT [uq_dw_dim_cliente_razon_social] UNIQUE ([razon_social])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_cliente];

WITH clientes(valor) AS (
    SELECT razon_social FROM [stg].[id_razon_social]
    UNION SELECT razon_social FROM [stg].[bd_age_costos]
    UNION SELECT razon_social FROM [stg].[bd_hub_sur_costos]
    UNION SELECT razon_social FROM [stg].[bd_ventas]
    UNION SELECT razon_social FROM [stg].[bd_ventas_trazabilidad]
    UNION SELECT razon_social FROM [stg].[z2_transporte_aereo]
    UNION SELECT razon_social FROM [stg].[z2_transporte_propio]
    UNION SELECT razon_social FROM [stg].[z2_transporte_tercero]
    UNION SELECT razon_social FROM [stg].[z3_soporte_mantenimiento]
)
INSERT INTO [dw].[dim_cliente] ([razon_social])
SELECT valor
FROM (
    SELECT NULLIF(LTRIM(RTRIM(valor)), N'') AS valor
    FROM clientes
) AS c
WHERE c.valor IS NOT NULL AND c.valor <> N'No asignado'
ORDER BY c.valor;

SET IDENTITY_INSERT [dw].[dim_cliente] ON;
INSERT INTO [dw].[dim_cliente] ([cliente_key], [razon_social]) VALUES (-1, N'No asignado');
SET IDENTITY_INSERT [dw].[dim_cliente] OFF;
GO

-- ============================================================
-- dim_canal: maestro de canal + canales que solo aparecen en hechos
-- ============================================================
IF OBJECT_ID(N'dw.dim_canal', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_canal] (
        [canal_key] INT IDENTITY(1,1) NOT NULL,
        [canal_venta] NVARCHAR(50) NOT NULL,
        [tipo] NVARCHAR(20) NULL,
        [canal_agrupado] NVARCHAR(50) NULL,
        CONSTRAINT [pk_dw_dim_canal] PRIMARY KEY CLUSTERED ([canal_key]),
        CONSTRAINT [uq_dw_dim_canal_canal_venta] UNIQUE ([canal_venta])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_canal];

INSERT INTO [dw].[dim_canal] ([canal_venta], [tipo], [canal_agrupado])
SELECT
    NULLIF(LTRIM(RTRIM([canal_venta])), N''),
    NULLIF(LTRIM(RTRIM([tipo])), N''),
    NULLIF(LTRIM(RTRIM([canal_agrupado])), N'')
FROM [stg].[id_canal_venta]
WHERE NULLIF(LTRIM(RTRIM([canal_venta])), N'') IS NOT NULL
ORDER BY [canal_venta];

WITH hechos(valor) AS (
    SELECT Canal_Venta FROM [stg].[bd_age_costos]
    UNION SELECT Canal_Venta_Estibas FROM [stg].[bd_age_costos]
    UNION SELECT Canal_Venta_Montacarga FROM [stg].[bd_age_costos]
    UNION SELECT Canal_Venta FROM [stg].[bd_hub_sur_costos]
    UNION SELECT Canal_Venta FROM [stg].[bd_ventas]
    UNION SELECT Canal_Venta FROM [stg].[bd_ventas_trazabilidad]
    UNION SELECT Canal_Venta FROM [stg].[ref_costos_distribuidos_canal_mes]
    UNION SELECT Canal_Venta FROM [stg].[z2_intercompany]
    UNION SELECT Canal_Venta FROM [stg].[z2_transporte_aereo]
    UNION SELECT Canal_Venta FROM [stg].[z2_transporte_propio]
    UNION SELECT Canal_Venta FROM [stg].[z2_transporte_tercero]
    UNION SELECT Canal_Venta FROM [stg].[z3_soporte_mantenimiento]
)
INSERT INTO [dw].[dim_canal] ([canal_venta])
SELECT valor
FROM (
    SELECT NULLIF(LTRIM(RTRIM(valor)), N'') AS valor FROM hechos
) AS h
WHERE h.valor IS NOT NULL
  AND h.valor <> N'No asignado'
  AND NOT EXISTS (SELECT 1 FROM [dw].[dim_canal] AS d WHERE d.[canal_venta] = h.valor)
ORDER BY h.valor;

SET IDENTITY_INSERT [dw].[dim_canal] ON;
INSERT INTO [dw].[dim_canal] ([canal_key], [canal_venta], [tipo], [canal_agrupado])
VALUES (-1, N'No asignado', N'No asignado', N'No asignado');
SET IDENTITY_INSERT [dw].[dim_canal] OFF;
GO

-- ============================================================
-- dim_agencia: valores distintos de agencia / Agencia_Corregida
-- ============================================================
IF OBJECT_ID(N'dw.dim_agencia', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_agencia] (
        [agencia_key] INT IDENTITY(1,1) NOT NULL,
        [agencia] NVARCHAR(50) NOT NULL,
        CONSTRAINT [pk_dw_dim_agencia] PRIMARY KEY CLUSTERED ([agencia_key]),
        CONSTRAINT [uq_dw_dim_agencia_agencia] UNIQUE ([agencia])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_agencia];

WITH agencias(valor) AS (
    SELECT agencia FROM [stg].[bd_age_costos]
    UNION SELECT agencia FROM [stg].[bd_hub_sur_costos]
    UNION SELECT agencia FROM [stg].[bd_ventas]
    UNION SELECT agencia FROM [stg].[bd_ventas_trazabilidad]
    UNION SELECT Agencia_Corregida FROM [stg].[z2_transporte_aereo]
    UNION SELECT Agencia_Corregida FROM [stg].[z2_transporte_propio]
    UNION SELECT Agencia_Corregida FROM [stg].[z2_transporte_tercero]
    UNION SELECT Agencia_Corregida FROM [stg].[z3_soporte_mantenimiento]
)
INSERT INTO [dw].[dim_agencia] ([agencia])
SELECT valor
FROM (
    SELECT NULLIF(LTRIM(RTRIM(valor)), N'') AS valor FROM agencias
) AS a
WHERE a.valor IS NOT NULL AND a.valor <> N'No asignado'
ORDER BY a.valor;

SET IDENTITY_INSERT [dw].[dim_agencia] ON;
INSERT INTO [dw].[dim_agencia] ([agencia_key], [agencia]) VALUES (-1, N'No asignado');
SET IDENTITY_INSERT [dw].[dim_agencia] OFF;
GO

-- ============================================================
-- dim_localidad: role-playing origen/destino
-- ============================================================
IF OBJECT_ID(N'dw.dim_localidad', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_localidad] (
        [localidad_key] INT IDENTITY(1,1) NOT NULL,
        [localidad] NVARCHAR(50) NOT NULL,
        CONSTRAINT [pk_dw_dim_localidad] PRIMARY KEY CLUSTERED ([localidad_key]),
        CONSTRAINT [uq_dw_dim_localidad_localidad] UNIQUE ([localidad])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_localidad];

WITH localidades(valor) AS (
    SELECT localidad_origen FROM [stg].[id_resumen_produccion]
    UNION SELECT localidad_destino FROM [stg].[id_resumen_produccion]
)
INSERT INTO [dw].[dim_localidad] ([localidad])
SELECT valor
FROM (
    SELECT NULLIF(LTRIM(RTRIM(valor)), N'') AS valor FROM localidades
) AS l
WHERE l.valor IS NOT NULL AND l.valor <> N'No asignado'
ORDER BY l.valor;

SET IDENTITY_INSERT [dw].[dim_localidad] ON;
INSERT INTO [dw].[dim_localidad] ([localidad_key], [localidad]) VALUES (-1, N'No asignado');
SET IDENTITY_INSERT [dw].[dim_localidad] OFF;
GO

-- ============================================================
-- dim_actividad: catálogo de actividades ABC
-- ============================================================
IF OBJECT_ID(N'dw.dim_actividad', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_actividad] (
        [actividad_key] INT IDENTITY(1,1) NOT NULL,
        [codigo] NVARCHAR(20) NOT NULL,
        [actividad] NVARCHAR(120) NOT NULL,
        [proceso] NVARCHAR(50) NOT NULL,
        [etapa] NVARCHAR(20) NULL,
        [etapa_r] NVARCHAR(20) NULL,
        [area] NVARCHAR(50) NULL,
        [tipo] NVARCHAR(20) NULL,
        [comportamiento] NVARCHAR(20) NULL,
        [intercompany] NVARCHAR(20) NULL,
        CONSTRAINT [pk_dw_dim_actividad] PRIMARY KEY CLUSTERED ([actividad_key]),
        CONSTRAINT [uq_dw_dim_actividad_codigo] UNIQUE ([codigo])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_actividad];

INSERT INTO [dw].[dim_actividad]
    ([codigo], [actividad], [proceso], [etapa], [etapa_r], [area], [tipo], [comportamiento], [intercompany])
SELECT
    NULLIF(LTRIM(RTRIM([CODIGO])), N''),
    NULLIF(LTRIM(RTRIM([CODIGO])), N'') + N' - ' + NULLIF(LTRIM(RTRIM([PROCESO])), N''),
    NULLIF(LTRIM(RTRIM([PROCESO])), N''),
    NULLIF(LTRIM(RTRIM([ETAPA])), N''),
    NULLIF(LTRIM(RTRIM([ETAPA_R])), N''),
    NULLIF(LTRIM(RTRIM([ÁREA])), N''),
    NULLIF(LTRIM(RTRIM([TIPO])), N''),
    NULLIF(LTRIM(RTRIM([COMPORTAMIENTO])), N''),
    NULLIF(LTRIM(RTRIM([INTERCOMPANY])), N'')
FROM [stg].[id_actividades]
WHERE NULLIF(LTRIM(RTRIM([CODIGO])), N'') IS NOT NULL
  AND NULLIF(LTRIM(RTRIM([CODIGO])), N'') <> N'No asignado'
ORDER BY [CODIGO];

SET IDENTITY_INSERT [dw].[dim_actividad] ON;
INSERT INTO [dw].[dim_actividad]
    ([actividad_key], [codigo], [actividad], [proceso], [etapa], [etapa_r], [area], [tipo], [comportamiento], [intercompany])
VALUES (-1, N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado');
SET IDENTITY_INSERT [dw].[dim_actividad] OFF;
GO

-- ============================================================
-- dim_centro_costo: unión bd_cecos + CeCos de bd_costos y drivers
-- ============================================================
IF OBJECT_ID(N'dw.dim_centro_costo', N'U') IS NULL
BEGIN
    CREATE TABLE [dw].[dim_centro_costo] (
        [centro_costo_key] INT IDENTITY(1,1) NOT NULL,
        [centro_costo] NVARCHAR(20) NOT NULL,
        [descripcion] NVARCHAR(50) NULL,
        [costo_y_gasto] NVARCHAR(50) NULL,
        [costo_operativo] NVARCHAR(20) NULL,
        [cuenta_une_soporte] NVARCHAR(20) NULL,
        [status_ceco] NVARCHAR(50) NULL,
        [red_agencias] NVARCHAR(20) NULL,
        [area] NVARCHAR(20) NULL,
        [canal] NVARCHAR(50) NULL,
        [es_maestro] BIT NOT NULL,
        CONSTRAINT [pk_dw_dim_centro_costo] PRIMARY KEY CLUSTERED ([centro_costo_key]),
        CONSTRAINT [uq_dw_dim_centro_costo_centro_costo] UNIQUE ([centro_costo])
    );
END;
GO

TRUNCATE TABLE [dw].[dim_centro_costo];

WITH centros(codigo) AS (
    SELECT CECO FROM [stg].[bd_age_soporte]
    UNION SELECT [Centro de coste] FROM [stg].[bd_personal]
    UNION SELECT Ceco_Agencia FROM [stg].[bd_age_costos]
    UNION SELECT [CeCo FINAL] FROM [stg].[bd_costos]
    UNION SELECT [Centro de coste] FROM [stg].[bd_cecos]
),
descr(codigo, descripcion) AS (
    SELECT [CeCo FINAL], MIN([Descripción de CeCo])
    FROM [stg].[bd_costos]
    GROUP BY [CeCo FINAL]
)
INSERT INTO [dw].[dim_centro_costo]
    ([centro_costo], [descripcion], [costo_y_gasto], [costo_operativo], [cuenta_une_soporte],
     [status_ceco], [red_agencias], [area], [canal], [es_maestro])
SELECT
    NULLIF(LTRIM(RTRIM(c.codigo)), N''),
    COALESCE(NULLIF(LTRIM(RTRIM(m.[Denom CeCo])), N''), NULLIF(LTRIM(RTRIM(d.descripcion)), N'')),
    NULLIF(LTRIM(RTRIM(m.[Costo y Gasto])), N''),
    NULLIF(LTRIM(RTRIM(m.[Costo Operativo])), N''),
    NULLIF(LTRIM(RTRIM(m.[Cuenta UNE y Soporte])), N''),
    NULLIF(LTRIM(RTRIM(m.[Status de Ceco])), N''),
    NULLIF(LTRIM(RTRIM(m.[RED DE AGENCIAS])), N''),
    NULLIF(LTRIM(RTRIM(m.[AREA])), N''),
    NULLIF(LTRIM(RTRIM(m.[CANAL])), N''),
    CASE WHEN m.[Centro de coste] IS NULL THEN 0 ELSE 1 END
FROM centros AS c
LEFT JOIN [stg].[bd_cecos] AS m ON m.[Centro de coste] = c.codigo
LEFT JOIN descr AS d ON d.codigo = c.codigo
WHERE NULLIF(LTRIM(RTRIM(c.codigo)), N'') IS NOT NULL
  AND NULLIF(LTRIM(RTRIM(c.codigo)), N'') <> N'No asignado'
ORDER BY c.codigo;

SET IDENTITY_INSERT [dw].[dim_centro_costo] ON;
INSERT INTO [dw].[dim_centro_costo]
    ([centro_costo_key], [centro_costo], [descripcion], [costo_y_gasto], [costo_operativo],
     [cuenta_une_soporte], [status_ceco], [red_agencias], [area], [canal], [es_maestro])
VALUES (-1, N'No asignado', N'No asignado', N'No asignado', N'No asignado', N'No asignado',
        N'No asignado', N'No asignado', N'No asignado', N'No asignado', 0);
SET IDENTITY_INSERT [dw].[dim_centro_costo] OFF;
GO
