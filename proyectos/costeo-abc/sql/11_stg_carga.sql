-- Carga completa de staging. Cada tabla se trunca y se carga desde su CSV.
-- Cada bloque registra el resultado de la carga en ctl.log_ejecucion.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- 01/22 — anon/bd_age_costos.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_age_costos];
    BULK INSERT [stg].[bd_age_costos]
    FROM '$(RutaDatos)\anon\bd_age_costos.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_age_costos.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_age_costos.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 02/22 — anon/bd_age_soporte.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_age_soporte];
    BULK INSERT [stg].[bd_age_soporte]
    FROM '$(RutaDatos)\anon\bd_age_soporte.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_age_soporte.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_age_soporte.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 03/22 — anon/bd_cecos.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_cecos];
    BULK INSERT [stg].[bd_cecos]
    FROM '$(RutaDatos)\anon\bd_cecos.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_cecos.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_cecos.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 04/22 — anon/bd_costos.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_costos];
    BULK INSERT [stg].[bd_costos]
    FROM '$(RutaDatos)\anon\bd_costos.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_costos.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_costos.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 05/22 — anon/bd_hub_sur_costos.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_hub_sur_costos];
    BULK INSERT [stg].[bd_hub_sur_costos]
    FROM '$(RutaDatos)\anon\bd_hub_sur_costos.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_hub_sur_costos.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_hub_sur_costos.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 06/22 — anon/bd_personal.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_personal];
    BULK INSERT [stg].[bd_personal]
    FROM '$(RutaDatos)\anon\bd_personal.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_personal.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_personal.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 07/22 — anon/bd_ventas_trazabilidad.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_ventas_trazabilidad];
    BULK INSERT [stg].[bd_ventas_trazabilidad]
    FROM '$(RutaDatos)\anon\bd_ventas_trazabilidad.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_ventas_trazabilidad.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_ventas_trazabilidad.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 08/22 — anon/bd_ventas.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[bd_ventas];
    BULK INSERT [stg].[bd_ventas]
    FROM '$(RutaDatos)\anon\bd_ventas.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/bd_ventas.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/bd_ventas.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 09/22 — anon/costos_equipos_propios.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[costos_equipos_propios];
    BULK INSERT [stg].[costos_equipos_propios]
    FROM '$(RutaDatos)\anon\costos_equipos_propios.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/costos_equipos_propios.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/costos_equipos_propios.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 10/22 — anon/id_actividades.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[id_actividades];
    BULK INSERT [stg].[id_actividades]
    FROM '$(RutaDatos)\anon\id_actividades.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/id_actividades.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/id_actividades.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 11/22 — anon/id_canal_venta.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[id_canal_venta];
    BULK INSERT [stg].[id_canal_venta]
    FROM '$(RutaDatos)\anon\id_canal_venta.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/id_canal_venta.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/id_canal_venta.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 12/22 — anon/id_cuentas_ag.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[id_cuentas_ag];
    BULK INSERT [stg].[id_cuentas_ag]
    FROM '$(RutaDatos)\anon\id_cuentas_ag.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/id_cuentas_ag.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/id_cuentas_ag.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 13/22 — anon/id_razon_social.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[id_razon_social];
    BULK INSERT [stg].[id_razon_social]
    FROM '$(RutaDatos)\anon\id_razon_social.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/id_razon_social.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/id_razon_social.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 14/22 — anon/id_resumen_produccion.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[id_resumen_produccion];
    BULK INSERT [stg].[id_resumen_produccion]
    FROM '$(RutaDatos)\anon\id_resumen_produccion.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/id_resumen_produccion.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/id_resumen_produccion.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 15/22 — anon/z2_intercompany.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[z2_intercompany];
    BULK INSERT [stg].[z2_intercompany]
    FROM '$(RutaDatos)\anon\z2_intercompany.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/z2_intercompany.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/z2_intercompany.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 16/22 — anon/z2_transporte_aereo.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[z2_transporte_aereo];
    BULK INSERT [stg].[z2_transporte_aereo]
    FROM '$(RutaDatos)\anon\z2_transporte_aereo.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/z2_transporte_aereo.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/z2_transporte_aereo.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 17/22 — anon/z2_transporte_propio.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[z2_transporte_propio];
    BULK INSERT [stg].[z2_transporte_propio]
    FROM '$(RutaDatos)\anon\z2_transporte_propio.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/z2_transporte_propio.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/z2_transporte_propio.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 18/22 — anon/z2_transporte_tercero.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[z2_transporte_tercero];
    BULK INSERT [stg].[z2_transporte_tercero]
    FROM '$(RutaDatos)\anon\z2_transporte_tercero.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/z2_transporte_tercero.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/z2_transporte_tercero.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 19/22 — anon/z3_soporte_mantenimiento.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[z3_soporte_mantenimiento];
    BULK INSERT [stg].[z3_soporte_mantenimiento]
    FROM '$(RutaDatos)\anon\z3_soporte_mantenimiento.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'anon/z3_soporte_mantenimiento.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'anon/z3_soporte_mantenimiento.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 20/22 — ref/ref_costos_distribuidos_canal_mes.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[ref_costos_distribuidos_canal_mes];
    BULK INSERT [stg].[ref_costos_distribuidos_canal_mes]
    FROM '$(RutaDatos)\ref\ref_costos_distribuidos_canal_mes.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'ref/ref_costos_distribuidos_canal_mes.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'ref/ref_costos_distribuidos_canal_mes.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 21/22 — ref/ref_costos_distribuidos_codigo_mes.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[ref_costos_distribuidos_codigo_mes];
    BULK INSERT [stg].[ref_costos_distribuidos_codigo_mes]
    FROM '$(RutaDatos)\ref\ref_costos_distribuidos_codigo_mes.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'ref/ref_costos_distribuidos_codigo_mes.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'ref/ref_costos_distribuidos_codigo_mes.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO

-- 22/22 — ref/ref_costos_distribuidos_etapa_mes.csv
DECLARE @inicio DATETIME2(3) = SYSDATETIME();
DECLARE @filas BIGINT;
BEGIN TRY
    TRUNCATE TABLE [stg].[ref_costos_distribuidos_etapa_mes];
    BULK INSERT [stg].[ref_costos_distribuidos_etapa_mes]
    FROM '$(RutaDatos)\ref\ref_costos_distribuidos_etapa_mes.csv'
    WITH (CODEPAGE = '65001', FIELDTERMINATOR = ';', ROWTERMINATOR = '0x0a', FIRSTROW = 2, FORMAT = 'CSV', TABLOCK);
    SET @filas = @@ROWCOUNT;
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), @filas, N'OK', N'ref/ref_costos_distribuidos_etapa_mes.csv');
END TRY
BEGIN CATCH
    INSERT INTO [ctl].[log_ejecucion] ([script], [inicio], [fin], [filas], [estado], [mensaje])
    VALUES (N'11_stg_carga.sql', @inicio, SYSDATETIME(), NULL, N'ERROR', N'ref/ref_costos_distribuidos_etapa_mes.csv: ' + ERROR_MESSAGE());
    THROW;
END CATCH;
GO
