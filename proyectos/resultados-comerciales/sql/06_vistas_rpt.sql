-- ============================================================
-- 06_vistas_rpt.sql
-- Vistas del esquema rpt que consume Power BI. Idempotente.
-- ============================================================
USE RutaAndina_DW;
GO

IF OBJECT_ID(N'rpt.dim_fecha', N'V') IS NOT NULL DROP VIEW rpt.dim_fecha;
GO
CREATE VIEW rpt.dim_fecha AS
SELECT fecha_key, fecha, anio, trimestre, mes, nombre_mes, anio_mes, id_mes,
       dia_semana_num, dia_semana_nombre, es_domingo, es_feriado, nombre_feriado,
       es_laborable, dia_laborable_del_mes, dias_laborables_mes, es_fecha_corte_o_anterior
FROM dw.dim_fecha;
GO

IF OBJECT_ID(N'rpt.dim_cliente', N'V') IS NOT NULL DROP VIEW rpt.dim_cliente;
GO
CREATE VIEW rpt.dim_cliente AS
SELECT cliente_key, cliente_id, cliente_codigo, cliente_nombre, segmento, rubro
FROM dw.dim_cliente;
GO

IF OBJECT_ID(N'rpt.dim_canal_venta', N'V') IS NOT NULL DROP VIEW rpt.dim_canal_venta;
GO
CREATE VIEW rpt.dim_canal_venta AS
SELECT canal_key, canal_venta, tipo, orden FROM dw.dim_canal_venta;
GO

IF OBJECT_ID(N'rpt.dim_agencia', N'V') IS NOT NULL DROP VIEW rpt.dim_agencia;
GO
CREATE VIEW rpt.dim_agencia AS
SELECT agencia_key, serie, agencia, zona FROM dw.dim_agencia;
GO

IF OBJECT_ID(N'rpt.dim_ejecutivo', N'V') IS NOT NULL DROP VIEW rpt.dim_ejecutivo;
GO
CREATE VIEW rpt.dim_ejecutivo AS
SELECT ejecutivo_key, ejecutivo_id, ejecutivo_nombre FROM dw.dim_ejecutivo;
GO

IF OBJECT_ID(N'rpt.dim_cuenta_contable', N'V') IS NOT NULL DROP VIEW rpt.dim_cuenta_contable;
GO
CREATE VIEW rpt.dim_cuenta_contable AS
SELECT cuenta_key, cuenta_codigo, cuenta_descripcion FROM dw.dim_cuenta_contable;
GO

IF OBJECT_ID(N'rpt.fact_venta_contable', N'V') IS NOT NULL DROP VIEW rpt.fact_venta_contable;
GO
CREATE VIEW rpt.fact_venta_contable AS
SELECT venta_contable_id, fecha_contabilizacion_key, fecha_documento_key, cliente_key,
       canal_key, agencia_key, ejecutivo_key, cuenta_key, ejercicio, periodo_contable,
       serie, numero_documento, documento_texto, usuario_registro, tipo_cambio,
       venta_contable, peso_kg
FROM dw.fact_venta_contable;
GO

IF OBJECT_ID(N'rpt.fact_venta_produccion', N'V') IS NOT NULL DROP VIEW rpt.fact_venta_produccion;
GO
CREATE VIEW rpt.fact_venta_produccion AS
SELECT venta_produccion_id, fecha_emision_key, fecha_contabilizacion_key, cliente_key,
       canal_key, agencia_key, ejecutivo_key, serie, numero_documento, documento_texto,
       fuente, venta_produccion, peso_kg, esta_contabilizado, dias_para_contabilizar
FROM dw.fact_venta_produccion;
GO

IF OBJECT_ID(N'rpt.fact_presupuesto_venta', N'V') IS NOT NULL DROP VIEW rpt.fact_presupuesto_venta;
GO
CREATE VIEW rpt.fact_presupuesto_venta AS
SELECT presupuesto_venta_id, fecha_key, canal_key, agencia_key, cliente_key,
       tipo_presupuesto, monto_presupuesto
FROM dw.fact_presupuesto_venta;
GO

IF OBJECT_ID(N'rpt.fact_pipeline_comercial', N'V') IS NOT NULL DROP VIEW rpt.fact_pipeline_comercial;
GO
CREATE VIEW rpt.fact_pipeline_comercial AS
SELECT pipeline_id, lead_id, cliente, rubro, tipo_servicio, ejecutivo_key, estatus,
       porcentaje_avance, mes_prospectado, mes_ingreso, monto_mensual_proyectado, observaciones
FROM dw.fact_pipeline_comercial;
GO

IF OBJECT_ID(N'rpt.vw_parametros', N'V') IS NOT NULL DROP VIEW rpt.vw_parametros;
GO
CREATE VIEW rpt.vw_parametros AS
SELECT CAST('2026-11-14' AS DATE) AS fecha_corte;
GO
