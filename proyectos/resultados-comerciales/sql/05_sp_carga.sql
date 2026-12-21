-- ============================================================
-- 05_sp_carga.sql
-- Procedimientos de carga + tabla de auditoría. Idempotente.
-- ============================================================
USE RutaAndina_DW;
GO

-- ------------------------------------------------------------
-- auditoría
-- ------------------------------------------------------------
IF OBJECT_ID(N'audit.log_carga', N'U') IS NOT NULL DROP TABLE audit.log_carga;
CREATE TABLE audit.log_carga (
    log_id        INT IDENTITY(1,1) NOT NULL,
    procedimiento VARCHAR(100) NOT NULL,
    inicio        DATETIME NOT NULL,
    fin           DATETIME NULL,
    filas         INT NULL,
    estado        VARCHAR(20) NOT NULL,
    mensaje       VARCHAR(500) NULL,
    CONSTRAINT PK_log_carga PRIMARY KEY (log_id)
);
GO

-- ------------------------------------------------------------
-- usp_cargar_dimensiones
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.usp_cargar_dimensiones', N'P') IS NOT NULL DROP PROCEDURE dw.usp_cargar_dimensiones;
GO
CREATE PROCEDURE dw.usp_cargar_dimensiones
AS
BEGIN
    SET NOCOUNT ON;

    TRUNCATE TABLE dw.dim_cliente;
    INSERT INTO dw.dim_cliente (cliente_id, cliente_codigo, cliente_nombre, segmento, rubro)
    VALUES (-1, 'CLI-00000', 'No asignado', NULL, NULL);
    INSERT INTO dw.dim_cliente (cliente_id, cliente_codigo, cliente_nombre, segmento, rubro)
    SELECT cliente_id, cliente_codigo, cliente_nombre, segmento, rubro
    FROM stg.clientes WHERE cliente_id IS NOT NULL;

    TRUNCATE TABLE dw.dim_canal_venta;
    INSERT INTO dw.dim_canal_venta (canal_venta, tipo, orden) VALUES ('No asignado', NULL, 99);
    INSERT INTO dw.dim_canal_venta (canal_venta, tipo, orden)
    SELECT canal_venta, tipo, orden FROM stg.canales WHERE canal_venta IS NOT NULL;

    TRUNCATE TABLE dw.dim_agencia;
    INSERT INTO dw.dim_agencia (serie, agencia, zona) VALUES (NULL, 'No asignada', NULL);
    INSERT INTO dw.dim_agencia (serie, agencia, zona)
    SELECT MIN(serie), agencia, MAX(zona)
    FROM stg.agencias
    WHERE agencia IS NOT NULL
    GROUP BY agencia;

    TRUNCATE TABLE dw.dim_ejecutivo;
    INSERT INTO dw.dim_ejecutivo (ejecutivo_id, ejecutivo_nombre) VALUES (-1, 'No asignado');
    INSERT INTO dw.dim_ejecutivo (ejecutivo_id, ejecutivo_nombre)
    SELECT ejecutivo_id, ejecutivo_nombre FROM stg.ejecutivos WHERE ejecutivo_nombre IS NOT NULL;

    TRUNCATE TABLE dw.dim_cuenta_contable;
    INSERT INTO dw.dim_cuenta_contable (cuenta_codigo, cuenta_descripcion) VALUES ('0000000', 'No asignada');
    INSERT INTO dw.dim_cuenta_contable (cuenta_codigo, cuenta_descripcion)
    SELECT cuenta_codigo, cuenta_descripcion FROM stg.cuentas WHERE cuenta_codigo IS NOT NULL;
END;
GO

-- ------------------------------------------------------------
-- usp_cargar_hechos
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.usp_cargar_hechos', N'P') IS NOT NULL DROP PROCEDURE dw.usp_cargar_hechos;
GO
CREATE PROCEDURE dw.usp_cargar_hechos
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @k_cliente  INT = (SELECT cliente_key FROM dw.dim_cliente WHERE cliente_id = -1);
    DECLARE @k_canal    INT = (SELECT canal_key FROM dw.dim_canal_venta WHERE canal_venta = 'No asignado');
    DECLARE @k_agencia  INT = (SELECT agencia_key FROM dw.dim_agencia WHERE agencia = 'No asignada');
    DECLARE @k_ejec     INT = (SELECT ejecutivo_key FROM dw.dim_ejecutivo WHERE ejecutivo_id = -1);
    DECLARE @k_cuenta   INT = (SELECT cuenta_key FROM dw.dim_cuenta_contable WHERE cuenta_codigo = '0000000');

    -- fact_venta_contable
    TRUNCATE TABLE dw.fact_venta_contable;
    INSERT INTO dw.fact_venta_contable (
        fecha_contabilizacion_key, fecha_documento_key, cliente_key, canal_key,
        agencia_key, ejecutivo_key, cuenta_key, ejercicio, periodo_contable,
        serie, numero_documento, documento_texto, usuario_registro, tipo_cambio,
        venta_contable, peso_kg)
    SELECT
        CAST(CONVERT(CHAR(8), s.fecha_contabilizacion, 112) AS INT),
        CAST(CONVERT(CHAR(8), s.fecha_documento, 112) AS INT),
        COALESCE(c.cliente_key, @k_cliente),
        COALESCE(cv.canal_key, @k_canal),
        COALESCE(a.agencia_key, @k_agencia),
        COALESCE(e.ejecutivo_key, @k_ejec),
        COALESCE(ct.cuenta_key, @k_cuenta),
        s.ejercicio, s.periodo_contable, s.serie, s.numero_documento,
        CONCAT(s.serie, '-', RIGHT('00000000' + CAST(s.numero_documento AS VARCHAR(20)), 8)),
        s.usuario, s.tipo_cambio, s.venta_contable, s.peso_kg
    FROM stg.contable s
    LEFT JOIN dw.dim_cliente c ON c.cliente_id = s.cliente_id
    LEFT JOIN dw.dim_canal_venta cv ON cv.canal_venta = s.canal_venta
    LEFT JOIN dw.dim_agencia a ON a.agencia = s.agencia
    LEFT JOIN dw.dim_ejecutivo e ON e.ejecutivo_nombre = s.ejecutivo_nombre
    LEFT JOIN dw.dim_cuenta_contable ct ON ct.cuenta_codigo = s.cuenta_codigo;

    -- fact_venta_produccion
    TRUNCATE TABLE dw.fact_venta_produccion;
    INSERT INTO dw.fact_venta_produccion (
        fecha_emision_key, fecha_contabilizacion_key, cliente_key, canal_key,
        agencia_key, ejecutivo_key, serie, numero_documento, documento_texto,
        fuente, venta_produccion, peso_kg, esta_contabilizado, dias_para_contabilizar)
    SELECT
        CAST(CONVERT(CHAR(8), s.fecha_emision, 112) AS INT),
        CASE WHEN s.fecha_contabilizacion IS NOT NULL
             THEN CAST(CONVERT(CHAR(8), s.fecha_contabilizacion, 112) AS INT) END,
        COALESCE(c.cliente_key, @k_cliente),
        COALESCE(cv.canal_key, @k_canal),
        COALESCE(a.agencia_key, @k_agencia),
        COALESCE(e.ejecutivo_key, @k_ejec),
        s.serie, s.numero_documento,
        CONCAT(s.serie, '-', RIGHT('00000000' + CAST(s.numero_documento AS VARCHAR(20)), 8)),
        s.fuente, s.venta_produccion, s.peso_kg,
        CASE WHEN s.fecha_contabilizacion IS NOT NULL THEN 1 ELSE 0 END,
        CASE WHEN s.fecha_contabilizacion IS NOT NULL
             THEN DATEDIFF(DAY, s.fecha_emision, s.fecha_contabilizacion) END
    FROM stg.produccion s
    LEFT JOIN dw.dim_cliente c ON c.cliente_id = s.cliente_id
    LEFT JOIN dw.dim_canal_venta cv ON cv.canal_venta = s.canal_venta
    LEFT JOIN dw.dim_agencia a ON a.agencia = s.agencia
    LEFT JOIN dw.dim_ejecutivo e ON e.ejecutivo_nombre = s.ejecutivo_nombre;

    -- fact_presupuesto_venta
    TRUNCATE TABLE dw.fact_presupuesto_venta;
    INSERT INTO dw.fact_presupuesto_venta (
        fecha_key, canal_key, agencia_key, cliente_key, tipo_presupuesto, monto_presupuesto)
    SELECT
        CAST(CONVERT(CHAR(8), s.fecha_presupuesto, 112) AS INT),
        COALESCE(cv.canal_key, @k_canal),
        COALESCE(a.agencia_key, @k_agencia),
        COALESCE(c.cliente_key, @k_cliente),
        s.tipo, s.monto_presupuesto
    FROM stg.presupuesto_venta s
    LEFT JOIN dw.dim_cliente c ON c.cliente_id = s.cliente_id
    LEFT JOIN dw.dim_canal_venta cv ON cv.canal_venta = s.canal_venta
    LEFT JOIN dw.dim_agencia a ON a.agencia = s.agencia;

    -- fact_pipeline_comercial
    TRUNCATE TABLE dw.fact_pipeline_comercial;
    INSERT INTO dw.fact_pipeline_comercial (
        lead_id, cliente, rubro, tipo_servicio, ejecutivo_key, estatus,
        porcentaje_avance, mes_prospectado, mes_ingreso, monto_mensual_proyectado, observaciones)
    SELECT
        s.lead_id, s.cliente, s.rubro, s.tipo_servicio,
        COALESCE(e.ejecutivo_key, @k_ejec),
        s.estatus, s.porcentaje_avance, s.mes_prospectado, s.mes_ingreso,
        s.monto_mensual_proyectado, s.observaciones
    FROM stg.leads s
    LEFT JOIN dw.dim_ejecutivo e ON e.ejecutivo_id = s.ejecutivo_id;
END;
GO

-- ------------------------------------------------------------
-- usp_cargar_todo
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.usp_cargar_todo', N'P') IS NOT NULL DROP PROCEDURE dw.usp_cargar_todo;
GO
CREATE PROCEDURE dw.usp_cargar_todo
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @inicio DATETIME = GETDATE();
    DECLARE @filas INT;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC dw.usp_cargar_dimensiones;
        EXEC dw.usp_cargar_hechos;
        SELECT @filas = (SELECT COUNT_BIG(*) FROM dw.fact_venta_contable)
                       + (SELECT COUNT_BIG(*) FROM dw.fact_venta_produccion)
                       + (SELECT COUNT_BIG(*) FROM dw.fact_presupuesto_venta)
                       + (SELECT COUNT_BIG(*) FROM dw.fact_pipeline_comercial);
        COMMIT TRANSACTION;
        INSERT INTO audit.log_carga (procedimiento, inicio, fin, filas, estado, mensaje)
        VALUES ('dw.usp_cargar_todo', @inicio, GETDATE(), @filas, 'OK', NULL);
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO audit.log_carga (procedimiento, inicio, fin, filas, estado, mensaje)
        VALUES ('dw.usp_cargar_todo', @inicio, GETDATE(), 0, 'ERROR', ERROR_MESSAGE());
        THROW;
    END CATCH;
END;
GO
