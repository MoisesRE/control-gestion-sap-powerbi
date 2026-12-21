-- ============================================================
-- 04_hechos.sql
-- Tablas de hechos (esquema dw). Idempotente.
-- ============================================================
USE RutaAndina_DW;
GO

-- ------------------------------------------------------------
-- fact_venta_contable  (una fila por línea contable de venta)
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.fact_venta_contable', N'U') IS NOT NULL DROP TABLE dw.fact_venta_contable;
CREATE TABLE dw.fact_venta_contable (
    venta_contable_id         BIGINT IDENTITY(1,1) NOT NULL,
    fecha_contabilizacion_key INT NOT NULL,
    fecha_documento_key       INT NULL,
    cliente_key               INT NOT NULL,
    canal_key                 INT NOT NULL,
    agencia_key               INT NOT NULL,
    ejecutivo_key             INT NOT NULL,
    cuenta_key                INT NOT NULL,
    ejercicio                 VARCHAR(10) NULL,
    periodo_contable          VARCHAR(20) NULL,
    serie                     VARCHAR(10) NULL,
    numero_documento          INT NULL,
    documento_texto           VARCHAR(20) NULL,
    usuario_registro          VARCHAR(20) NULL,
    tipo_cambio               DECIMAL(18,5) NULL,
    venta_contable            DECIMAL(18,2) NULL,
    peso_kg                   DECIMAL(18,3) NULL,
    CONSTRAINT PK_fact_venta_contable PRIMARY KEY (venta_contable_id)
);
GO

CREATE INDEX IX_fvc_fecha ON dw.fact_venta_contable (fecha_contabilizacion_key);
CREATE INDEX IX_fvc_canal ON dw.fact_venta_contable (canal_key);
CREATE INDEX IX_fvc_cliente ON dw.fact_venta_contable (cliente_key);
GO

-- ------------------------------------------------------------
-- fact_venta_produccion  (una fila por documento emitido)
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.fact_venta_produccion', N'U') IS NOT NULL DROP TABLE dw.fact_venta_produccion;
CREATE TABLE dw.fact_venta_produccion (
    venta_produccion_id       BIGINT IDENTITY(1,1) NOT NULL,
    fecha_emision_key         INT NOT NULL,
    fecha_contabilizacion_key INT NULL,
    cliente_key               INT NOT NULL,
    canal_key                 INT NOT NULL,
    agencia_key               INT NOT NULL,
    ejecutivo_key             INT NOT NULL,
    serie                     VARCHAR(10) NULL,
    numero_documento          INT NULL,
    documento_texto           VARCHAR(20) NULL,
    fuente                    VARCHAR(20) NULL,
    venta_produccion          DECIMAL(18,2) NULL,
    peso_kg                   DECIMAL(18,3) NULL,
    esta_contabilizado        BIT NULL,
    dias_para_contabilizar    INT NULL,
    CONSTRAINT PK_fact_venta_produccion PRIMARY KEY (venta_produccion_id)
);
GO

CREATE INDEX IX_fvp_fecha ON dw.fact_venta_produccion (fecha_emision_key);
CREATE INDEX IX_fvp_canal ON dw.fact_venta_produccion (canal_key);
GO

-- ------------------------------------------------------------
-- fact_presupuesto_venta  (una fila por mes x canal x agencia x cliente x tipo)
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.fact_presupuesto_venta', N'U') IS NOT NULL DROP TABLE dw.fact_presupuesto_venta;
CREATE TABLE dw.fact_presupuesto_venta (
    presupuesto_venta_id  BIGINT IDENTITY(1,1) NOT NULL,
    fecha_key             INT NOT NULL,
    canal_key             INT NOT NULL,
    agencia_key           INT NOT NULL,
    cliente_key           INT NOT NULL,
    tipo_presupuesto      VARCHAR(20) NULL,
    monto_presupuesto     DECIMAL(18,2) NULL,
    CONSTRAINT PK_fact_presupuesto_venta PRIMARY KEY (presupuesto_venta_id)
);
GO

CREATE INDEX IX_fpv_fecha ON dw.fact_presupuesto_venta (fecha_key);
CREATE INDEX IX_fpv_canal ON dw.fact_presupuesto_venta (canal_key);
GO

-- ------------------------------------------------------------
-- fact_pipeline_comercial  (leads)
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.fact_pipeline_comercial', N'U') IS NOT NULL DROP TABLE dw.fact_pipeline_comercial;
CREATE TABLE dw.fact_pipeline_comercial (
    pipeline_id               BIGINT IDENTITY(1,1) NOT NULL,
    lead_id                   INT NULL,
    cliente                   VARCHAR(150) NULL,
    rubro                     VARCHAR(60) NULL,
    tipo_servicio             VARCHAR(60) NULL,
    ejecutivo_key             INT NOT NULL,
    estatus                   VARCHAR(30) NULL,
    porcentaje_avance         INT NULL,
    mes_prospectado           VARCHAR(10) NULL,
    mes_ingreso               VARCHAR(10) NULL,
    monto_mensual_proyectado  DECIMAL(18,2) NULL,
    observaciones             VARCHAR(200) NULL,
    CONSTRAINT PK_fact_pipeline_comercial PRIMARY KEY (pipeline_id)
);
GO
