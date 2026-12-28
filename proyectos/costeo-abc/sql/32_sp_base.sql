-- Procedimientos base de reparto: ingresos (R00) y patrón genérico por driver (pool bd_costos).
-- Diseño por conjuntos (H5): cada regla se procesa en UN solo INSERT para todos los periodos
-- (pool con GROUP BY año-mes y denominador por año-mes), leyendo el universo ya resuelto
-- (dw.universo_venta_resuelto, 33). @anio/@mes opcionales: NULL = todos los periodos de dw.vw_periodo_reparto.
-- Toda la configuración (filtros, universo, CeCo de origen) se lee de cfg (H6); filtros vía cfg.fn_filtro_sql.
-- La aritmética conserva los tipos del diseño anterior (pool DECIMAL(19,4), multiplicador DECIMAL(28,12),
-- denominador DECIMAL(28,10)) para obtener exactamente los mismos importes.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- ============================================================
-- Clave de CeCo de origen según cfg.regla_reparto.ceco_origen (-1 si hay varios o no existe)
-- ============================================================
CREATE OR ALTER FUNCTION [dw].[fn_ceco_pool_key] (@regla_id VARCHAR(3))
RETURNS INT
AS
BEGIN
    RETURN COALESCE((
        SELECT c.[centro_costo_key]
        FROM [cfg].[regla_reparto] AS r
        INNER JOIN [dw].[dim_centro_costo] AS c ON c.[centro_costo] = r.[ceco_origen]
        WHERE r.[regla_id] = @regla_id AND CHARINDEX(N',', r.[ceco_origen]) = 0), -1);
END;
GO

-- ============================================================
-- Borrado de una regla en los periodos indicados (todos si NULL)
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_borrar_regla]
    @regla_id VARCHAR(3),
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DELETE f
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    WHERE f.[regla_id] = @regla_id
      AND (@anio IS NULL OR d.[anio] = @anio)
      AND (@mes IS NULL OR d.[mes] = @mes);
END;
GO

-- ============================================================
-- Ingresos (regla R00)
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_ingresos]
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @regla_id VARCHAR(3), @codigo NVARCHAR(20), @universo NVARCHAR(100);
    SELECT @regla_id = [regla_id], @codigo = [codigo], @universo = [archivo_universo]
    FROM [cfg].[regla_reparto]
    WHERE [tipo_driver] = N'INGRESO';

    IF @regla_id IS NULL
        THROW 51000, N'No hay regla de ingresos en cfg.regla_reparto.', 1;

    EXEC [dw].[usp_borrar_regla] @regla_id = @regla_id, @anio = @anio, @mes = @mes;

    DECLARE @actividad_key INT = COALESCE((SELECT [actividad_key] FROM [dw].[dim_actividad] WHERE [codigo] = @codigo), -1);

    INSERT INTO [dw].[fact_costo_distribuido] WITH (TABLOCK)
        ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key],
         [actividad_key], [ceco_pool_key], [regla_id], [serie], [num_documento], [fuente_venta],
         [intercompany], [costo], [peso])
    SELECT
        u.[fecha_key], u.[cliente_key], u.[canal_key], u.[agencia_key], u.[origen_key], u.[destino_key],
        @actividad_key, -1, @regla_id, u.[Serie], u.[num_documento], u.[fuente_venta],
        u.[intercompany], u.[Venta_contable], u.[Peso_Produccion]
    FROM [dw].[universo_venta_resuelto] AS u
    INNER JOIN [dw].[vw_periodo_reparto] AS p ON p.[anio] = u.[Ejercicio] AND p.[mes] = u.[Período contable]
    WHERE u.[universo] = @universo
      AND (@anio IS NULL OR p.[anio] = @anio)
      AND (@mes IS NULL OR p.[mes] = @mes);
END;
GO

-- ============================================================
-- Patrón genérico por driver (pool bd_costos): VENTA, PESO, PESO_X_PCT_PERSONAL
-- ============================================================
CREATE OR ALTER PROCEDURE [dw].[usp_reparto_por_driver]
    @regla_id VARCHAR(3),
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @codigo NVARCHAR(20), @tipo_driver VARCHAR(30), @archivo_pool NVARCHAR(100);
    DECLARE @archivo_universo NVARCHAR(100), @usa_pct BIT;

    SELECT
        @codigo = [codigo],
        @tipo_driver = [tipo_driver],
        @archivo_pool = [archivo_pool],
        @archivo_universo = [archivo_universo],
        @usa_pct = [usa_pct_personal]
    FROM [cfg].[regla_reparto]
    WHERE [regla_id] = @regla_id;

    IF @@ROWCOUNT = 0
        THROW 51000, N'La regla indicada no existe.', 1;
    IF @archivo_pool <> N'bd_costos'
        THROW 51000, N'usp_reparto_por_driver solo soporta pool desde bd_costos.', 1;

    DECLARE @driver_col SYSNAME =
        CASE WHEN @tipo_driver = N'VENTA' THEN N'Venta_contable'
             WHEN @tipo_driver IN (N'PESO', N'PESO_X_PCT_PERSONAL') THEN N'Peso_Produccion' END;
    IF @driver_col IS NULL
        THROW 51000, N'Tipo de driver no soportado por el patrón genérico.', 1;

    -- Universo: tabla base o universo especial de cfg.universo (p. ej. SEDE_CENTRAL).
    DECLARE @base NVARCHAR(100) = @archivo_universo;
    DECLARE @especial BIT = 0;
    IF EXISTS (SELECT 1 FROM [cfg].[universo] WHERE [universo] = @archivo_universo)
    BEGIN
        SELECT TOP (1) @base = [universo_base] FROM [cfg].[universo] WHERE [universo] = @archivo_universo ORDER BY [universo_base];
        SET @especial = 1;
    END;
    IF @base NOT IN (N'bd_ventas', N'bd_ventas_trazabilidad')
        THROW 51000, N'Universo no soportado por el patrón genérico.', 1;

    DECLARE @pool_where NVARCHAR(MAX) = [cfg].[fn_filtro_sql](@regla_id, 'POOL', N'stg.bd_costos', N'c');
    DECLARE @uni_where NVARCHAR(MAX) = [cfg].[fn_filtro_sql](@regla_id, 'UNIVERSO', N'stg.' + @base, N'u');

    EXEC [dw].[usp_borrar_regla] @regla_id = @regla_id, @anio = @anio, @mes = @mes;

    DECLARE @actividad_key INT = COALESCE((SELECT [actividad_key] FROM [dw].[dim_actividad] WHERE [codigo] = @codigo), -1);
    DECLARE @ceco_pool_key INT = [dw].[fn_ceco_pool_key](@regla_id);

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
    ),
    fac AS (
        SELECT pool.[anio], pool.[mes],
               CAST(CAST(pool.[pool] AS DECIMAL(28,12)) * pc.[pct] AS DECIMAL(28,12)) AS [mult]
        FROM pool
        CROSS APPLY (
            SELECT CAST(CASE WHEN @usa_pct = 1
                        THEN COALESCE(CAST((SELECT MAX(bp.[Porcentaje]) FROM [stg].[bd_personal] AS bp
                                            WHERE bp.[Año] = pool.[anio] AND bp.[Periodo] = pool.[mes]
                                              AND bp.[Codigo] = @codigo) AS DECIMAL(18,12)), 0.0)
                        ELSE 1.0 END AS DECIMAL(18,12)) AS [pct]
        ) AS pc
        WHERE pool.[pool] <> 0 AND pc.[pct] <> 0
    ),
    uni AS (
        SELECT u.*
        FROM [dw].[universo_venta_resuelto] AS u
        INNER JOIN fac ON fac.[anio] = u.[Ejercicio] AND fac.[mes] = u.[Período contable]
        WHERE u.[universo] = @base' +
        CASE WHEN @uni_where = N'' THEN N'' ELSE N' AND ' + @uni_where END +
        CASE WHEN @especial = 1 THEN N'
          AND EXISTS (SELECT 1 FROM [cfg].[universo] AS cu
                      WHERE cu.[universo] = @universo AND cu.[agencia] = u.[agencia]
                        AND (cu.[razon_social] = N''*'' OR cu.[razon_social] = u.[razon_social]))' ELSE N'' END + N'
    ),
    den AS (
        SELECT [Ejercicio], [Período contable],
               ISNULL(CAST(SUM(CASE WHEN [seq_rp] = 1 THEN ' + QUOTENAME(@driver_col) + N' END) AS DECIMAL(28,10)), 0) AS [den]
        FROM uni
        GROUP BY [Ejercicio], [Período contable]
    )
    INSERT INTO [dw].[fact_costo_distribuido] WITH (TABLOCK)
        ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key],
         [actividad_key], [ceco_pool_key], [regla_id], [serie], [num_documento], [fuente_venta],
         [intercompany], [costo], [peso])
    SELECT
        u.[fecha_key], u.[cliente_key], u.[canal_key], u.[agencia_key], u.[origen_key], u.[destino_key],
        @actividad_key, @ceco_pool_key, @regla_id, u.[Serie], u.[num_documento], u.[fuente_venta],
        u.[intercompany],
        CAST(CASE WHEN d.[den] = 0 THEN 0 ELSE fac.[mult] * u.' + QUOTENAME(@driver_col) + N' / d.[den] END AS DECIMAL(19,4)),
        u.[Peso_Produccion]
    FROM uni AS u
    INNER JOIN fac ON fac.[anio] = u.[Ejercicio] AND fac.[mes] = u.[Período contable]
    INNER JOIN den AS d ON d.[Ejercicio] = u.[Ejercicio] AND d.[Período contable] = u.[Período contable];';

    EXEC sys.sp_executesql @sql,
        N'@a INT, @m INT, @regla_id VARCHAR(3), @codigo NVARCHAR(20), @usa_pct BIT, @base NVARCHAR(100),
          @universo NVARCHAR(100), @actividad_key INT, @ceco_pool_key INT',
        @a = @anio, @m = @mes, @regla_id = @regla_id, @codigo = @codigo, @usa_pct = @usa_pct, @base = @base,
        @universo = @archivo_universo, @actividad_key = @actividad_key, @ceco_pool_key = @ceco_pool_key;
END;
GO
