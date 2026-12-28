-- Orquestador del reparto (H4, H5).
-- 1) Prepara una sola vez el universo de ventas resuelto (dw.usp_preparar_universo_venta).
-- 2) En una ejecución completa (@anio y @mes NULL) vacía el hecho con TRUNCATE.
-- 3) Recorre las reglas activas de cfg (WHILE solo sobre reglas) y llama al SP de cada driver, que procesa
--    todos los periodos en un INSERT. Cada regla corre en su propia transacción: si falla se revierte entera.
-- 4) Registra en ctl.log_ejecucion una fila por regla×periodo (filas y monto) o el error de la regla.
-- 5) Si alguna regla falló, termina con THROW indicando cuántas (sqlcmd -b devuelve código <> 0).
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- El índice rowstore sobre el columnstore se mantenía en cada inserción y ninguna consulta lo necesita (H5).
IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_fact_regla_fecha' AND object_id = OBJECT_ID(N'dw.fact_costo_distribuido'))
    DROP INDEX [ix_fact_regla_fecha] ON [dw].[fact_costo_distribuido];
GO

CREATE OR ALTER PROCEDURE [dw].[usp_ejecutar_reparto]
    @anio INT = NULL,
    @mes INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @anio IS NULL AND @mes IS NOT NULL
        THROW 51000, N'Periodo no válido: indique el año si indica el mes.', 1;

    DECLARE @inicio_ejecucion DATETIME2(3) = SYSDATETIME();
    DECLARE @inicio DATETIME2(3);
    DECLARE @fallos INT = 0;
    DECLARE @error NVARCHAR(4000);

    -- Universo de ventas con claves resueltas (una vez por ejecución).
    SET @inicio = SYSDATETIME();
    EXEC [dw].[usp_preparar_universo_venta];
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    SELECT N'39_orquestador', @inicio, SYSDATETIME(), COUNT_BIG(*), N'OK', N'universo_venta_resuelto'
    FROM [dw].[universo_venta_resuelto];

    IF @anio IS NULL
        TRUNCATE TABLE [dw].[fact_costo_distribuido];

    DECLARE @reglas TABLE ([seq] INT IDENTITY(1,1), [regla_id] VARCHAR(3), [tipo_driver] VARCHAR(30),
                           [archivo_pool] NVARCHAR(100), [archivo_universo] NVARCHAR(100));
    INSERT INTO @reglas ([regla_id], [tipo_driver], [archivo_pool], [archivo_universo])
    SELECT [regla_id], [tipo_driver], [archivo_pool], [archivo_universo]
    FROM [cfg].[regla_reparto]
    WHERE [activo] = 1
    ORDER BY [regla_id];

    DECLARE @ri INT = 1;
    DECLARE @rn INT = (SELECT COUNT(*) FROM @reglas);
    DECLARE @regla VARCHAR(3), @tipo VARCHAR(30), @pool NVARCHAR(100), @universo NVARCHAR(100);

    WHILE @ri <= @rn
    BEGIN
        SELECT @regla = [regla_id], @tipo = [tipo_driver], @pool = [archivo_pool], @universo = [archivo_universo]
        FROM @reglas WHERE [seq] = @ri;

        SET @inicio = SYSDATETIME();
        SET @error = NULL;

        BEGIN TRY
            BEGIN TRANSACTION;
            IF @tipo = N'INGRESO'
                EXEC [dw].[usp_reparto_ingresos] @anio = @anio, @mes = @mes;
            ELSE IF @pool = N'bd_costos' AND @universo = N'z2_intercompany'
                EXEC [dw].[usp_reparto_r19_intercompany] @regla_id = @regla, @anio = @anio, @mes = @mes;
            ELSE IF @pool IN (N'bd_age_costos', N'bd_hub_sur_costos')
                EXEC [dw].[usp_reparto_agencia] @regla_id = @regla, @anio = @anio, @mes = @mes;
            ELSE IF @tipo IN (N'COSTO_DIRECTO_GUIA', N'OTRO')
                EXEC [dw].[usp_reparto_costo_directo] @regla_id = @regla, @anio = @anio, @mes = @mes;
            ELSE IF @pool = N'bd_costos'
                EXEC [dw].[usp_reparto_por_driver] @regla_id = @regla, @anio = @anio, @mes = @mes;
            ELSE
                THROW 51000, N'No hay procedimiento asignado para la regla.', 1;
            COMMIT TRANSACTION;
        END TRY
        BEGIN CATCH
            IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
            SET @fallos = @fallos + 1;
            SET @error = ERROR_MESSAGE();
        END CATCH;

        IF @error IS NULL
            -- Una fila por regla×periodo (como antes), con filas y monto del hecho.
            INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
            SELECT N'39_orquestador', @inicio, SYSDATETIME(), ISNULL(h.[filas], 0), N'OK',
                   N'regla=' + @regla + N';periodo=' + CONVERT(varchar(7), DATEFROMPARTS(p.[anio], p.[mes], 1), 120)
                   + N';monto=' + CONVERT(varchar(40), ISNULL(h.[monto], 0))
            FROM [dw].[vw_periodo_reparto] AS p
            LEFT JOIN (
                SELECT d.[anio], d.[mes], COUNT_BIG(*) AS [filas], SUM(f.[costo]) AS [monto]
                FROM [dw].[fact_costo_distribuido] AS f
                INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
                WHERE f.[regla_id] = @regla
                GROUP BY d.[anio], d.[mes]
            ) AS h ON h.[anio] = p.[anio] AND h.[mes] = p.[mes]
            WHERE (@anio IS NULL OR p.[anio] = @anio) AND (@mes IS NULL OR p.[mes] = @mes);
        ELSE
            INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
            VALUES (N'39_orquestador', @inicio, SYSDATETIME(), NULL, N'ERROR', N'regla=' + @regla + N';error=' + @error);

        SET @ri = @ri + 1;
    END;

    IF @fallos > 0
    BEGIN
        DECLARE @msg NVARCHAR(400) = CONCAT(N'El reparto terminó con ', @fallos,
            N' reglas con error (ver ctl.log_ejecucion desde ', CONVERT(varchar(23), @inicio_ejecucion, 121), N').');
        THROW 51000, @msg, 1;
    END;
END;
GO
