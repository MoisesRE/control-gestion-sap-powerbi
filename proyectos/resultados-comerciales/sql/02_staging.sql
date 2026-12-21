-- ============================================================
-- 02_staging.sql
-- Tablas crudas (esquema stg). Una por CSV anonimizado. Idempotente.
-- ============================================================
USE RutaAndina_DW;
GO

IF OBJECT_ID(N'stg.contable', N'U') IS NOT NULL DROP TABLE stg.contable;
CREATE TABLE stg.contable (
    fecha_contabilizacion   DATETIME        NULL,
    fecha_documento         DATETIME        NULL,
    ejercicio               VARCHAR(10)     NULL,
    periodo_contable        VARCHAR(20)     NULL,
    cuenta_codigo           VARCHAR(20)     NULL,
    serie                   VARCHAR(10)     NULL,
    numero_documento        INT             NULL,
    venta_contable          DECIMAL(18,2)   NULL,
    peso_kg                 DECIMAL(18,3)   NULL,
    canal_venta             VARCHAR(60)     NULL,
    agencia                 VARCHAR(60)     NULL,
    cliente_id              INT             NULL,
    ejecutivo_nombre        VARCHAR(100)    NULL,
    usuario                 VARCHAR(20)     NULL,
    tipo_cambio             DECIMAL(18,5)   NULL,
    fuente_venta            VARCHAR(20)     NULL,
    esta_contabilizado      VARCHAR(10)     NULL
);
GO

IF OBJECT_ID(N'stg.produccion', N'U') IS NOT NULL DROP TABLE stg.produccion;
CREATE TABLE stg.produccion (
    fecha_emision           DATETIME        NULL,
    fecha_contabilizacion   DATETIME        NULL,
    serie                   VARCHAR(10)     NULL,
    numero_documento        INT             NULL,
    venta_produccion        DECIMAL(18,2)   NULL,
    peso_kg                 DECIMAL(18,3)   NULL,
    canal_venta             VARCHAR(60)     NULL,
    agencia                 VARCHAR(60)     NULL,
    cliente_id              INT             NULL,
    ejecutivo_nombre        VARCHAR(100)    NULL,
    fuente                  VARCHAR(20)     NULL,
    categoria_cliente       VARCHAR(10)     NULL,
    esta_contabilizado      VARCHAR(10)     NULL,
    dias_para_contabilizar  DECIMAL(10,2)   NULL
);
GO

IF OBJECT_ID(N'stg.presupuesto_venta', N'U') IS NOT NULL DROP TABLE stg.presupuesto_venta;
CREATE TABLE stg.presupuesto_venta (
    fecha_presupuesto       DATETIME        NULL,
    canal_venta             VARCHAR(60)     NULL,
    agencia                 VARCHAR(60)     NULL,
    cliente_id              INT             NULL,
    tipo                    VARCHAR(20)     NULL,
    fuente_dato             VARCHAR(20)     NULL,
    tipo_presupuesto        DECIMAL(10,2)   NULL,
    monto_presupuesto       DECIMAL(18,2)   NULL
);
GO

IF OBJECT_ID(N'stg.agencias', N'U') IS NOT NULL DROP TABLE stg.agencias;
CREATE TABLE stg.agencias (
    serie   VARCHAR(10)  NULL,
    agencia VARCHAR(60)  NULL,
    zona    VARCHAR(60)  NULL
);
GO

IF OBJECT_ID(N'stg.canales', N'U') IS NOT NULL DROP TABLE stg.canales;
CREATE TABLE stg.canales (
    canal_venta VARCHAR(60) NULL,
    tipo        VARCHAR(10) NULL,
    orden       INT         NULL
);
GO

IF OBJECT_ID(N'stg.clientes', N'U') IS NOT NULL DROP TABLE stg.clientes;
CREATE TABLE stg.clientes (
    cliente_id      INT          NULL,
    cliente_codigo  VARCHAR(20)  NULL,
    cliente_nombre  VARCHAR(150) NULL,
    segmento        VARCHAR(10)  NULL,
    rubro           VARCHAR(60)  NULL
);
GO

IF OBJECT_ID(N'stg.ejecutivos', N'U') IS NOT NULL DROP TABLE stg.ejecutivos;
CREATE TABLE stg.ejecutivos (
    ejecutivo_id      INT          NULL,
    ejecutivo_nombre  VARCHAR(100) NULL
);
GO

IF OBJECT_ID(N'stg.cuentas', N'U') IS NOT NULL DROP TABLE stg.cuentas;
CREATE TABLE stg.cuentas (
    cuenta_codigo       VARCHAR(20)  NULL,
    cuenta_descripcion  VARCHAR(100) NULL
);
GO

IF OBJECT_ID(N'stg.usuarios', N'U') IS NOT NULL DROP TABLE stg.usuarios;
CREATE TABLE stg.usuarios (
    usuario VARCHAR(20) NULL
);
GO

IF OBJECT_ID(N'stg.leads', N'U') IS NOT NULL DROP TABLE stg.leads;
CREATE TABLE stg.leads (
    lead_id                     INT          NULL,
    cliente                     VARCHAR(150) NULL,
    rubro                       VARCHAR(60)  NULL,
    tipo_servicio               VARCHAR(60)  NULL,
    ejecutivo_id                INT          NULL,
    estatus                     VARCHAR(30)  NULL,
    porcentaje_avance           INT          NULL,
    mes_prospectado             VARCHAR(10)  NULL,
    mes_ingreso                 VARCHAR(10)  NULL,
    monto_mensual_proyectado    DECIMAL(18,2) NULL,
    observaciones               VARCHAR(200) NULL
);
GO
