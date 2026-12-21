-- ============================================================
-- 07_tests.sql
-- Pruebas de integridad. Guarda resultados en audit.resultado_tests
-- y lanza THROW si alguna falla.
-- ============================================================
USE RutaAndina_DW;
GO

IF OBJECT_ID(N'audit.resultado_tests', N'U') IS NOT NULL DROP TABLE audit.resultado_tests;
CREATE TABLE audit.resultado_tests (
    test_id     INT NOT NULL,
    descripcion VARCHAR(200) NOT NULL,
    estado      VARCHAR(10) NOT NULL,
    detalle     VARCHAR(500) NULL,
    CONSTRAINT PK_resultado_tests PRIMARY KEY (test_id)
);
GO

IF OBJECT_ID(N'audit.usp_ejecutar_tests', N'P') IS NOT NULL DROP PROCEDURE audit.usp_ejecutar_tests;
GO
CREATE PROCEDURE audit.usp_ejecutar_tests
AS
BEGIN
    SET NOCOUNT ON;
    TRUNCATE TABLE audit.resultado_tests;

    DECLARE @fail INT = 0;
    DECLARE @detalle VARCHAR(500);

    -- Test 1: conteos stg = dw
    SET @detalle = NULL;
    IF (SELECT COUNT(*) FROM stg.contable) <> (SELECT COUNT(*) FROM dw.fact_venta_contable)
        OR (SELECT COUNT(*) FROM stg.produccion) <> (SELECT COUNT(*) FROM dw.fact_venta_produccion)
        OR (SELECT COUNT(*) FROM stg.presupuesto_venta) <> (SELECT COUNT(*) FROM dw.fact_presupuesto_venta)
        OR (SELECT COUNT(*) FROM stg.leads) <> (SELECT COUNT(*) FROM dw.fact_pipeline_comercial)
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Conteos stg <> dw'; END
    INSERT INTO audit.resultado_tests VALUES (1, 'Conteos stg = dw', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 2: sumas stg = dw (diferencia 0)
    SET @detalle = NULL;
    IF ABS((SELECT ISNULL(SUM(venta_contable),0) FROM stg.contable) - (SELECT ISNULL(SUM(venta_contable),0) FROM dw.fact_venta_contable)) > 0.01
        OR ABS((SELECT ISNULL(SUM(venta_produccion),0) FROM stg.produccion) - (SELECT ISNULL(SUM(venta_produccion),0) FROM dw.fact_venta_produccion)) > 0.01
        OR ABS((SELECT ISNULL(SUM(monto_presupuesto),0) FROM stg.presupuesto_venta) - (SELECT ISNULL(SUM(monto_presupuesto),0) FROM dw.fact_presupuesto_venta)) > 0.01
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Suma de montos stg <> dw'; END
    INSERT INTO audit.resultado_tests VALUES (2, 'Sumas stg = dw', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 3: claves huérfanas mapeadas a -1 (< 1%)
    DECLARE @k_cli INT = (SELECT cliente_key FROM dw.dim_cliente WHERE cliente_id = -1);
    DECLARE @k_canal INT = (SELECT canal_key FROM dw.dim_canal_venta WHERE canal_venta = 'No asignado');
    DECLARE @total_cont BIGINT = (SELECT COUNT(*) FROM dw.fact_venta_contable);
    DECLARE @orf_cont BIGINT = (SELECT COUNT(*) FROM dw.fact_venta_contable WHERE cliente_key = @k_cli OR canal_key = @k_canal);
    SET @detalle = NULL;
    IF @total_cont > 0 AND (100.0 * @orf_cont / @total_cont) >= 1.0
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Huérfanas >= 1% en contable'; END
    INSERT INTO audit.resultado_tests VALUES (3, 'Claves huérfanas < 1%', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 4: dim_fecha cubre todas las fechas de los hechos
    SET @detalle = NULL;
    IF EXISTS (SELECT 1 FROM dw.fact_venta_contable f WHERE NOT EXISTS (SELECT 1 FROM dw.dim_fecha d WHERE d.fecha_key = f.fecha_contabilizacion_key))
        OR EXISTS (SELECT 1 FROM dw.fact_venta_produccion f WHERE NOT EXISTS (SELECT 1 FROM dw.dim_fecha d WHERE d.fecha_key = f.fecha_emision_key))
        OR EXISTS (SELECT 1 FROM dw.fact_presupuesto_venta f WHERE NOT EXISTS (SELECT 1 FROM dw.dim_fecha d WHERE d.fecha_key = f.fecha_key))
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Fechas de hechos sin cobertura en dim_fecha'; END
    INSERT INTO audit.resultado_tests VALUES (4, 'dim_fecha cubre hechos', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 5: ninguna fecha posterior a la fecha de corte
    SET @detalle = NULL;
    IF EXISTS (SELECT 1 FROM dw.fact_venta_contable f JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_contabilizacion_key WHERE d.fecha > '2026-11-14')
        OR EXISTS (SELECT 1 FROM dw.fact_venta_produccion f JOIN dw.dim_fecha d ON d.fecha_key = f.fecha_emision_key WHERE d.fecha > '2026-11-14')
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Fecha transaccional posterior al corte'; END
    INSERT INTO audit.resultado_tests VALUES (5, 'Sin fechas posteriores al corte', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 6: presupuesto cubre 24 meses x todos los canales con venta
    DECLARE @meses_pres INT = (SELECT COUNT(DISTINCT fecha_key) FROM dw.fact_presupuesto_venta);
    DECLARE @canales_venta INT = (SELECT COUNT(DISTINCT canal_key) FROM dw.fact_venta_contable);
    DECLARE @canales_pres INT = (SELECT COUNT(DISTINCT canal_key) FROM dw.fact_presupuesto_venta);
    SET @detalle = NULL;
    IF @meses_pres < 24 OR @canales_pres < @canales_venta
    BEGIN SET @fail = @fail + 1; SET @detalle = 'meses=' + CAST(@meses_pres AS VARCHAR) + ' canales_pres=' + CAST(@canales_pres AS VARCHAR) + ' canales_venta=' + CAST(@canales_venta AS VARCHAR); END
    INSERT INTO audit.resultado_tests VALUES (6, 'Presupuesto 24 meses x canales', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    -- Test 7: unicidad (serie, numero_documento) en fact_venta_produccion
    SET @detalle = NULL;
    IF EXISTS (SELECT serie, numero_documento FROM dw.fact_venta_produccion GROUP BY serie, numero_documento HAVING COUNT(*) > 1)
    BEGIN SET @fail = @fail + 1; SET @detalle = 'Duplicados (serie, numero) en producción'; END
    INSERT INTO audit.resultado_tests VALUES (7, 'Unicidad (serie, numero) producción', CASE WHEN @detalle IS NULL THEN 'PASS' ELSE 'FAIL' END, @detalle);

    IF @fail > 0
    BEGIN
        THROW 51000, 'FALLARON pruebas de integridad: ver audit.resultado_tests', 1;
    END
END;
GO

EXEC audit.usp_ejecutar_tests;
GO
