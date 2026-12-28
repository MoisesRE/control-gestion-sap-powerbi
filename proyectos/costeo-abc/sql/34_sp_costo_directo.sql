-- Reparto de costo directo por guía (etapas 3, 4, 9 y 10).
-- Crea tablas auxiliares de lookup y los SP de costo directo e intercompany (R19).
-- Los SP leen columna de costo, canal CH, CeCo de origen y filtros de cfg (H6) y procesan todos los
-- periodos en un INSERT por regla (H5); @anio/@mes opcionales (NULL = todos).
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- Índices de soporte para filtros por mes y búsquedas por documento.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_id_resumen_produccion_clave' AND object_id = OBJECT_ID(N'stg.id_resumen_produccion'))
    CREATE INDEX [ix_id_resumen_produccion_clave] ON [stg].[id_resumen_produccion] ([Clave_Compuesta]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_z2_propio_ejper' AND object_id = OBJECT_ID(N'stg.z2_transporte_propio'))
    CREATE INDEX [ix_z2_propio_ejper] ON [stg].[z2_transporte_propio] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_z2_tercero_ejper' AND object_id = OBJECT_ID(N'stg.z2_transporte_tercero'))
    CREATE INDEX [ix_z2_tercero_ejper] ON [stg].[z2_transporte_tercero] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_z2_aereo_ejper' AND object_id = OBJECT_ID(N'stg.z2_transporte_aereo'))
    CREATE INDEX [ix_z2_aereo_ejper] ON [stg].[z2_transporte_aereo] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_z2_inter_ejper' AND object_id = OBJECT_ID(N'stg.z2_intercompany'))
    CREATE INDEX [ix_z2_inter_ejper] ON [stg].[z2_intercompany] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_z3_mto_ejper' AND object_id = OBJECT_ID(N'stg.z3_soporte_mantenimiento'))
    CREATE INDEX [ix_z3_mto_ejper] ON [stg].[z3_soporte_mantenimiento] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_equipos_ejper' AND object_id = OBJECT_ID(N'stg.costos_equipos_propios'))
    CREATE INDEX [ix_equipos_ejper] ON [stg].[costos_equipos_propios] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_age_costos_sernum' AND object_id = OBJECT_ID(N'stg.bd_age_costos'))
    CREATE INDEX [ix_bd_age_costos_sernum] ON [stg].[bd_age_costos] ([serie], [numero]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_age_costos_ejper' AND object_id = OBJECT_ID(N'stg.bd_age_costos'))
    CREATE INDEX [ix_bd_age_costos_ejper] ON [stg].[bd_age_costos] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_hub_sur_ejper' AND object_id = OBJECT_ID(N'stg.bd_hub_sur_costos'))
    CREATE INDEX [ix_bd_hub_sur_ejper] ON [stg].[bd_hub_sur_costos] ([Ejercicio], [Periodo]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_ventas_sernum' AND object_id = OBJECT_ID(N'stg.bd_ventas'))
    CREATE INDEX [ix_bd_ventas_sernum] ON [stg].[bd_ventas] ([Serie], [num_documento]);
-- H5: filtros por periodo y CeCo del pool (bd_costos) y por periodo del universo de ventas.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_costos_ceco_ejper' AND object_id = OBJECT_ID(N'stg.bd_costos'))
    CREATE INDEX [ix_bd_costos_ceco_ejper] ON [stg].[bd_costos] ([CeCo FINAL], [Ejercicio], [Período])
        INCLUDE ([Valor/Moneda objeto]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bd_ventas_ejper' AND object_id = OBJECT_ID(N'stg.bd_ventas'))
    CREATE INDEX [ix_bd_ventas_ejper] ON [stg].[bd_ventas] ([Ejercicio], [Período contable]);
GO

-- Atributos de documento de venta (fuente_venta MIN para DRV, MAX para R19).
DROP TABLE IF EXISTS [dw].[doc_atributos_venta];
CREATE TABLE [dw].[doc_atributos_venta] (
    [serie] NVARCHAR(20) NOT NULL,
    [num_documento] NVARCHAR(20) NOT NULL,
    [fuente_venta] NVARCHAR(20) NULL,
    [fuente_venta_max] NVARCHAR(20) NULL,
    [agencia_max] NVARCHAR(50) NULL,
    [razon_social_max] NVARCHAR(50) NULL,
    CONSTRAINT [pk_dw_doc_atributos_venta] PRIMARY KEY CLUSTERED ([serie], [num_documento])
);

INSERT INTO [dw].[doc_atributos_venta]
    ([serie], [num_documento], [fuente_venta], [fuente_venta_max], [agencia_max], [razon_social_max])
SELECT
    [Serie],
    [num_documento],
    MIN(NULLIF([fuente_venta], N'')),
    MAX(NULLIF([fuente_venta], N'')),
    MAX([agencia]),
    MAX([razon_social])
FROM [stg].[bd_ventas]
GROUP BY [Serie], [num_documento];

-- Claves intercompany.
DROP TABLE IF EXISTS [dw].[doc_intercompany];
CREATE TABLE [dw].[doc_intercompany] (
    [Clave_Compuesta] NVARCHAR(40) NOT NULL,
    CONSTRAINT [pk_dw_doc_intercompany] PRIMARY KEY CLUSTERED ([Clave_Compuesta])
);

INSERT INTO [dw].[doc_intercompany] ([Clave_Compuesta])
SELECT DISTINCT [Clave_Compuesta] FROM [stg].[z2_intercompany];

-- Peso por documento según la cascada de L1 (para R19).
DROP TABLE IF EXISTS [dw].[doc_peso_cascada];
CREATE TABLE [dw].[doc_peso_cascada] (
    [serie] NVARCHAR(20) NOT NULL,
    [numero] NVARCHAR(20) NOT NULL,
    [total_peso] DECIMAL(18,4) NOT NULL,
    CONSTRAINT [pk_dw_doc_peso_cascada] PRIMARY KEY CLUSTERED ([serie], [numero])
);

INSERT INTO [dw].[doc_peso_cascada] ([serie], [numero], [total_peso])
SELECT
    clave.[serie],
    clave.[numero],
    CASE
        WHEN v.[serie] IS NOT NULL THEN v.[peso]
        WHEN a.[serie] IS NOT NULL THEN a.[peso]
        WHEN t.[serie] IS NOT NULL THEN t.[peso]
        ELSE 0.0
    END
FROM (
    SELECT DISTINCT [prefijo_documento_equiv] AS [serie], [numero_documento_equiv] AS [numero]
    FROM [stg].[z2_intercompany]
) AS clave
LEFT JOIN (
    SELECT [Serie] AS [serie], [num_documento] AS [numero], SUM([Peso_Produccion]) AS [peso]
    FROM [stg].[bd_ventas]
    GROUP BY [Serie], [num_documento]
) AS v ON v.[serie] = clave.[serie] AND v.[numero] = clave.[numero]
LEFT JOIN (
    SELECT [serie], [numero], MAX([peso_total]) AS [peso]
    FROM [stg].[bd_age_costos]
    GROUP BY [serie], [numero]
) AS a ON a.[serie] = clave.[serie] AND a.[numero] = clave.[numero]
LEFT JOIN (
    SELECT [serie], [numero], MAX([total_peso]) AS [peso]
    FROM (
        SELECT [prefijo_documento_equiv] AS [serie], [numero_documento_equiv] AS [numero], [total_peso]
        FROM [stg].[z2_transporte_tercero]
        UNION ALL
        SELECT [prefijo_documento_equiv] AS [serie], [numero_documento_equiv] AS [numero], [total_peso]
        FROM [stg].[z2_transporte_propio]
    ) AS x
    GROUP BY [serie], [numero]
) AS t ON t.[serie] = clave.[serie] AND t.[numero] = clave.[numero];
GO

-- ============================================================
-- Costo directo por guía (R20-R26, R37) y equipos inactivos (R39)
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_costo_directo]
    @regla_id VARCHAR(3),
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @codigo NVARCHAR(20), @archivo_pool NVARCHAR(100), @tipo_driver VARCHAR(30);
    DECLARE @costo_col NVARCHAR(100), @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50), @canal_fijo NVARCHAR(50);

    SELECT @codigo = [codigo], @archivo_pool = [archivo_pool], @tipo_driver = [tipo_driver],
           @costo_col = [columna_costo], @codigo_ch = [codigo_ch], @canal_ch = [canal_ch], @canal_fijo = [canal_fijo]
    FROM [cfg].[regla_reparto]
    WHERE [regla_id] = @regla_id;

    IF @@ROWCOUNT = 0
        THROW 51000, N'La regla indicada no existe.', 1;
    IF @tipo_driver NOT IN (N'COSTO_DIRECTO_GUIA', N'OTRO')
        THROW 51000, N'Tipo de driver no soportado por el reparto directo.', 1;
    IF @costo_col IS NULL
        THROW 51000, N'La regla no tiene columna_costo en cfg.regla_reparto.', 1;

    DECLARE @filtro NVARCHAR(MAX) = [cfg].[fn_filtro_sql](@regla_id, 'UNIVERSO', N'stg.' + @archivo_pool, N'u');
    DECLARE @fuente NVARCHAR(300) = N'[stg].' + QUOTENAME(@archivo_pool);
    DECLARE @ceco_pool_key INT = [dw].[fn_ceco_pool_key](@regla_id);
    DECLARE @sql NVARCHAR(MAX);

    EXEC [dw].[usp_borrar_regla] @regla_id = @regla_id, @anio = @anio, @mes = @mes;

    IF @tipo_driver = N'OTRO'
    BEGIN
        -- R39: costo sin documento (equipos inactivos) asignado a un canal fijo.
        SET @sql = N'
        INSERT INTO [dw].[fact_costo_distribuido] WITH (TABLOCK)
            ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key],
             [actividad_key], [ceco_pool_key], [regla_id], [serie], [num_documento], [fuente_venta],
             [intercompany], [costo], [peso])
        SELECT
            COALESCE(f.[fecha_key], -1), -1, COALESCE(cn.[canal_key], -1), -1, -1, -1,
            COALESCE(ac.[actividad_key], -1), @ceco_pool_key, @regla_id, N'''', N'''', N'''', 0,
            u.' + QUOTENAME(@costo_col) + N', 0
        FROM ' + @fuente + N' AS u
        INNER JOIN [dw].[vw_periodo_reparto] AS p ON p.[anio] = u.[Ejercicio] AND p.[mes] = u.[Periodo]
        LEFT JOIN [dw].[dim_fecha] AS f ON f.[fecha] = DATEFROMPARTS(u.[Ejercicio], u.[Periodo], 1)
        LEFT JOIN [dw].[dim_canal] AS cn ON cn.[canal_venta] = @canal_fijo
        LEFT JOIN [dw].[dim_actividad] AS ac ON ac.[codigo] = @codigo
        WHERE (@a IS NULL OR u.[Ejercicio] = @a) AND (@m IS NULL OR u.[Periodo] = @m)' +
        CASE WHEN @filtro = N'' THEN N'' ELSE N' AND ' + @filtro END + N';';

        EXEC sys.sp_executesql @sql,
            N'@a INT, @m INT, @regla_id VARCHAR(3), @codigo NVARCHAR(20), @canal_fijo NVARCHAR(50), @ceco_pool_key INT',
            @a = @anio, @m = @mes, @regla_id = @regla_id, @codigo = @codigo, @canal_fijo = @canal_fijo,
            @ceco_pool_key = @ceco_pool_key;
        RETURN;
    END;

    DECLARE @codigo_expr NVARCHAR(200) =
        CASE WHEN @codigo_ch IS NOT NULL THEN N'CASE WHEN u.[Canal_Venta] = @canal_ch THEN @codigo_ch ELSE @codigo_normal END'
             ELSE N'@codigo_normal' END;

    SET @sql = N'
    INSERT INTO [dw].[fact_costo_distribuido] WITH (TABLOCK)
        ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key],
         [actividad_key], [ceco_pool_key], [regla_id], [serie], [num_documento], [fuente_venta],
         [intercompany], [costo], [peso])
    SELECT
        COALESCE(f.[fecha_key], -1),
        COALESCE(cl.[cliente_key], -1),
        COALESCE(cn.[canal_key], -1),
        COALESCE(ag.[agencia_key], -1),
        COALESCE(lo.[localidad_key], -1),
        COALESCE(ld.[localidad_key], -1),
        COALESCE(ac.[actividad_key], -1),
        @ceco_pool_key,
        @regla_id,
        u.[prefijo_documento_equiv],
        u.[numero_documento_equiv],
        dv.[fuente_venta],
        CASE WHEN ic.[Clave_Compuesta] IS NULL THEN 0 ELSE 1 END,
        COALESCE(u.' + QUOTENAME(@costo_col) + N', 0),
        COALESCE(u.[total_peso], 0)
    FROM ' + @fuente + N' AS u
    INNER JOIN [dw].[vw_periodo_reparto] AS p ON p.[anio] = u.[Ejercicio] AND p.[mes] = u.[Periodo]
    LEFT JOIN [dw].[doc_atributos_venta] AS dv
        ON dv.[serie] = u.[prefijo_documento_equiv] AND dv.[num_documento] = u.[numero_documento_equiv]
    LEFT JOIN [stg].[id_resumen_produccion] AS rp
        ON rp.[Clave_Compuesta] = u.[prefijo_documento_equiv] + N''|'' + u.[numero_documento_equiv]
    LEFT JOIN [dw].[dim_localidad] AS lo ON lo.[localidad] = rp.[localidad_origen]
    LEFT JOIN [dw].[dim_localidad] AS ld ON ld.[localidad] = rp.[localidad_destino]
    LEFT JOIN [dw].[doc_intercompany] AS ic
        ON ic.[Clave_Compuesta] = u.[prefijo_documento_equiv] + N''|'' + u.[numero_documento_equiv]
    LEFT JOIN [dw].[dim_fecha] AS f ON f.[fecha] = DATEFROMPARTS(u.[Ejercicio], u.[Periodo], 1)
    LEFT JOIN [dw].[dim_cliente] AS cl ON cl.[razon_social] = u.[razon_social]
    LEFT JOIN [dw].[dim_canal] AS cn ON cn.[canal_venta] = u.[Canal_Venta]
    LEFT JOIN [dw].[dim_agencia] AS ag ON ag.[agencia] = u.[Agencia_Corregida]
    LEFT JOIN [dw].[dim_actividad] AS ac ON ac.[codigo] = ' + @codigo_expr + N'
    WHERE (@a IS NULL OR u.[Ejercicio] = @a) AND (@m IS NULL OR u.[Periodo] = @m)' +
    CASE WHEN @filtro = N'' THEN N'' ELSE N' AND ' + @filtro END + N';';

    EXEC sys.sp_executesql @sql,
        N'@a INT, @m INT, @regla_id VARCHAR(3), @codigo_normal NVARCHAR(20), @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50), @ceco_pool_key INT',
        @a = @anio, @m = @mes, @regla_id = @regla_id, @codigo_normal = @codigo,
        @codigo_ch = @codigo_ch, @canal_ch = @canal_ch, @ceco_pool_key = @ceco_pool_key;
END;
GO

-- ============================================================
-- R19: intercompany (pool bd_costos repartido por peso sobre z2_intercompany)
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_r19_intercompany]
    @regla_id VARCHAR(3) = 'R19',
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @codigo NVARCHAR(20), @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50), @universo NVARCHAR(100);
    SELECT @codigo = [codigo], @codigo_ch = [codigo_ch], @canal_ch = [canal_ch], @universo = [archivo_universo]
    FROM [cfg].[regla_reparto]
    WHERE [regla_id] = @regla_id;

    IF @@ROWCOUNT = 0
        THROW 51000, N'La regla indicada no existe.', 1;
    IF @universo <> N'z2_intercompany'
        THROW 51000, N'usp_reparto_r19_intercompany requiere universo z2_intercompany.', 1;

    DECLARE @pool_where NVARCHAR(MAX) = [cfg].[fn_filtro_sql](@regla_id, 'POOL', N'stg.bd_costos', N'c');
    DECLARE @ceco_pool_key INT = [dw].[fn_ceco_pool_key](@regla_id);

    EXEC [dw].[usp_borrar_regla] @regla_id = @regla_id, @anio = @anio, @mes = @mes;

    DECLARE @sql NVARCHAR(MAX) = N'
    WITH per AS (
        SELECT [anio], [mes] FROM [dw].[vw_periodo_reparto]
        WHERE (@a IS NULL OR [anio] = @a) AND (@m IS NULL OR [mes] = @m)
    ),
    pool AS (
        SELECT c.[Ejercicio] AS [anio], c.[Período] AS [mes],
               CAST(SUM(c.[Valor/Moneda objeto]) AS DECIMAL(19,4)) AS [pool]
        FROM [stg].[bd_costos] AS c
        INNER JOIN per AS p ON p.[anio] = c.[Ejercicio] AND p.[mes] = c.[Período]
        WHERE ' + CASE WHEN @pool_where = N'' THEN N'1 = 1' ELSE @pool_where END + N'
        GROUP BY c.[Ejercicio], c.[Período]
        HAVING CAST(SUM(c.[Valor/Moneda objeto]) AS DECIMAL(19,4)) <> 0
    ),
    den AS (
        SELECT u.[Ejercicio], u.[Periodo], SUM(pc.[total_peso]) AS [total]
        FROM [stg].[z2_intercompany] AS u
        INNER JOIN pool ON pool.[anio] = u.[Ejercicio] AND pool.[mes] = u.[Periodo]
        INNER JOIN [dw].[doc_peso_cascada] AS pc
            ON pc.[serie] = u.[prefijo_documento_equiv] AND pc.[numero] = u.[numero_documento_equiv]
        GROUP BY u.[Ejercicio], u.[Periodo]
    )
    INSERT INTO [dw].[fact_costo_distribuido] WITH (TABLOCK)
        ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key],
         [actividad_key], [ceco_pool_key], [regla_id], [serie], [num_documento], [fuente_venta],
         [intercompany], [costo], [peso])
    SELECT
        COALESCE(f.[fecha_key], -1),
        COALESCE(cl.[cliente_key], -1),
        COALESCE(cn.[canal_key], -1),
        COALESCE(ag.[agencia_key], -1),
        COALESCE(lo.[localidad_key], -1),
        COALESCE(ld.[localidad_key], -1),
        COALESCE(ac.[actividad_key], -1),
        @ceco_pool_key,
        @regla_id,
        u.[prefijo_documento_equiv],
        u.[numero_documento_equiv],
        dv.[fuente_venta_max],
        1,
        CAST(CASE WHEN d.[total] = 0 THEN 0 ELSE pool.[pool] * pc.[total_peso] / d.[total] END AS DECIMAL(19,4)),
        pc.[total_peso]
    FROM [stg].[z2_intercompany] AS u
    INNER JOIN pool ON pool.[anio] = u.[Ejercicio] AND pool.[mes] = u.[Periodo]
    LEFT JOIN den AS d ON d.[Ejercicio] = u.[Ejercicio] AND d.[Periodo] = u.[Periodo]
    LEFT JOIN [dw].[doc_atributos_venta] AS dv
        ON dv.[serie] = u.[prefijo_documento_equiv] AND dv.[num_documento] = u.[numero_documento_equiv]
    LEFT JOIN [dw].[doc_peso_cascada] AS pc
        ON pc.[serie] = u.[prefijo_documento_equiv] AND pc.[numero] = u.[numero_documento_equiv]
    LEFT JOIN [stg].[id_resumen_produccion] AS rp
        ON rp.[Clave_Compuesta] = u.[prefijo_documento_equiv] + N''|'' + u.[numero_documento_equiv]
    LEFT JOIN [dw].[dim_localidad] AS lo ON lo.[localidad] = rp.[localidad_origen]
    LEFT JOIN [dw].[dim_localidad] AS ld ON ld.[localidad] = rp.[localidad_destino]
    LEFT JOIN [dw].[dim_fecha] AS f ON f.[fecha] = DATEFROMPARTS(u.[Ejercicio], u.[Periodo], 1)
    LEFT JOIN [dw].[dim_cliente] AS cl ON cl.[razon_social] = dv.[razon_social_max]
    LEFT JOIN [dw].[dim_canal] AS cn ON cn.[canal_venta] = u.[Canal_Venta]
    LEFT JOIN [dw].[dim_agencia] AS ag ON ag.[agencia] = dv.[agencia_max]
    LEFT JOIN [dw].[dim_actividad] AS ac
        ON ac.[codigo] = CASE WHEN u.[Canal_Venta] = @canal_ch THEN @codigo_ch ELSE @codigo END;';

    EXEC sys.sp_executesql @sql,
        N'@a INT, @m INT, @regla_id VARCHAR(3), @codigo NVARCHAR(20), @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50), @ceco_pool_key INT',
        @a = @anio, @m = @mes, @regla_id = @regla_id, @codigo = @codigo, @codigo_ch = @codigo_ch,
        @canal_ch = @canal_ch, @ceco_pool_key = @ceco_pool_key;
END;
GO
