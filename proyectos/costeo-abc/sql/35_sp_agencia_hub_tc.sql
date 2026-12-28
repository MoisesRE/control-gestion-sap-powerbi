-- Reparto de etapas 5-9 con costo ya asignado por documento: agencia/soporte agencia (bd_age_costos,
-- R27, R28, R30, R36) y Hub Sur (bd_hub_sur_costos, R31-R34). El tipo de cambio (R35) y el alquiler de
-- montacargas (R29) usan el patrón por driver de 32.
-- Este script solo crea objetos: columna de costo, columna de canal, código/canal CH, CeCo de origen y
-- filtros se leen de cfg (H6; antes CASE @regla_id y un UPDATE de cfg aquí). Un INSERT por regla para
-- todos los periodos (H5); @anio/@mes opcionales (NULL = todos).
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- ============================================================
-- Agencia, soporte agencia y Hub Sur
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_agencia]
    @regla_id VARCHAR(3),
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @codigo NVARCHAR(20), @archivo_pool NVARCHAR(100), @costo_col NVARCHAR(100), @canal_col NVARCHAR(100);
    DECLARE @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50);

    SELECT @codigo = [codigo], @archivo_pool = [archivo_pool], @costo_col = [columna_costo],
           @canal_col = COALESCE([columna_canal], N'Canal_Venta'), @codigo_ch = [codigo_ch], @canal_ch = [canal_ch]
    FROM [cfg].[regla_reparto]
    WHERE [regla_id] = @regla_id;

    IF @@ROWCOUNT = 0
        THROW 51000, N'La regla indicada no existe.', 1;
    IF @archivo_pool NOT IN (N'bd_age_costos', N'bd_hub_sur_costos')
        THROW 51000, N'usp_reparto_agencia solo soporta bd_age_costos y bd_hub_sur_costos.', 1;
    IF @costo_col IS NULL
        THROW 51000, N'La regla no tiene columna_costo en cfg.regla_reparto.', 1;

    DECLARE @filtro NVARCHAR(MAX) = [cfg].[fn_filtro_sql](@regla_id, 'UNIVERSO', N'stg.' + @archivo_pool, N'u');
    DECLARE @ceco_pool_key INT = [dw].[fn_ceco_pool_key](@regla_id);
    DECLARE @codigo_expr NVARCHAR(300) =
        CASE WHEN @codigo_ch IS NOT NULL
             THEN N'CASE WHEN u.' + QUOTENAME(@canal_col) + N' = @canal_ch THEN @codigo_ch ELSE @codigo_normal END'
             ELSE N'@codigo_normal' END;

    EXEC [dw].[usp_borrar_regla] @regla_id = @regla_id, @anio = @anio, @mes = @mes;

    DECLARE @sql NVARCHAR(MAX) = N'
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
        u.[serie],
        u.[numero],
        dv.[fuente_venta],
        CASE WHEN ic.[Clave_Compuesta] IS NULL THEN 0 ELSE 1 END,
        COALESCE(u.' + QUOTENAME(@costo_col) + N', 0),
        u.[peso_total]
    FROM [stg].' + QUOTENAME(@archivo_pool) + N' AS u
    INNER JOIN [dw].[vw_periodo_reparto] AS p ON p.[anio] = u.[Ejercicio] AND p.[mes] = u.[Periodo]
    LEFT JOIN [dw].[doc_atributos_venta] AS dv
        ON dv.[serie] = u.[serie] AND dv.[num_documento] = u.[numero]
    LEFT JOIN [stg].[id_resumen_produccion] AS rp
        ON rp.[Clave_Compuesta] = u.[serie] + N''|'' + u.[numero]
    LEFT JOIN [dw].[dim_localidad] AS lo ON lo.[localidad] = rp.[localidad_origen]
    LEFT JOIN [dw].[dim_localidad] AS ld ON ld.[localidad] = rp.[localidad_destino]
    LEFT JOIN [dw].[doc_intercompany] AS ic
        ON ic.[Clave_Compuesta] = u.[serie] + N''|'' + u.[numero]
    LEFT JOIN [dw].[dim_fecha] AS f ON f.[fecha] = DATEFROMPARTS(u.[Ejercicio], u.[Periodo], 1)
    LEFT JOIN [dw].[dim_cliente] AS cl ON cl.[razon_social] = u.[razon_social]
    LEFT JOIN [dw].[dim_canal] AS cn ON cn.[canal_venta] = u.' + QUOTENAME(@canal_col) + N'
    LEFT JOIN [dw].[dim_agencia] AS ag ON ag.[agencia] = u.[agencia]
    LEFT JOIN [dw].[dim_actividad] AS ac ON ac.[codigo] = ' + @codigo_expr + N'
    WHERE (@a IS NULL OR u.[Ejercicio] = @a) AND (@m IS NULL OR u.[Periodo] = @m)' +
    CASE WHEN @filtro = N'' THEN N'' ELSE N' AND ' + @filtro END + N';';

    EXEC sys.sp_executesql @sql,
        N'@a INT, @m INT, @regla_id VARCHAR(3), @codigo_normal NVARCHAR(20), @codigo_ch NVARCHAR(20), @canal_ch NVARCHAR(50), @ceco_pool_key INT',
        @a = @anio, @m = @mes, @regla_id = @regla_id, @codigo_normal = @codigo,
        @codigo_ch = @codigo_ch, @canal_ch = @canal_ch, @ceco_pool_key = @ceco_pool_key;
END;
GO

-- Hub Sur (R31-R34): mismo patrón que agencia sobre bd_hub_sur_costos (se conserva el nombre por compatibilidad).
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_hub_sur]
    @regla_id VARCHAR(3),
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    EXEC [dw].[usp_reparto_agencia] @regla_id = @regla_id, @anio = @anio, @mes = @mes;
END;
GO
