/* =============================================================================
   02_staging.sql
   Objetivo : Tablas de paso, una por CSV y con sus mismas columnas.
   Reglas   : Todo NVARCHAR. La conversión de tipos ocurre al pasar a dim y fact:
              un dato inválido detiene la carga y deshace la transacción.
              Las llena scripts/ejecutar_todo.py, así la cuenta de servicio de
              SQL Server no necesita permisos sobre la carpeta del proyecto.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
DROP TABLE IF EXISTS stg.parametros;
CREATE TABLE stg.parametros (
    empresa                   NVARCHAR(200) NULL,
    fecha_corte               NVARCHAR(200) NULL,
    inicio_periodo            NVARCHAR(200) NULL,
    inicio_saldo              NVARCHAR(200) NULL,
    umbral_dias               NVARCHAR(200) NULL,
    plazo_meses               NVARCHAR(200) NULL,
    muestra_minima            NVARCHAR(200) NULL,
    minimo_aprobadas          NVARCHAR(200) NULL,
    cobertura_alta            NVARCHAR(200) NULL,
    cobertura_baja            NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.etapas;
CREATE TABLE stg.etapas (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    probabilidad              NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.estados;
CREATE TABLE stg.estados (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    peso                      NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.segmentos;
CREATE TABLE stg.segmentos (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.servicios;
CREATE TABLE stg.servicios (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    valor_minimo              NVARCHAR(200) NULL,
    valor_maximo              NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.servicio_segmento;
CREATE TABLE stg.servicio_segmento (
    servicio                  NVARCHAR(200) NULL,
    segmento                  NVARCHAR(200) NULL,
    aplica                    NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.prioridades;
CREATE TABLE stg.prioridades (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    peso                      NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.motivos_perdida;
CREATE TABLE stg.motivos_perdida (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.metas_cartera;
CREATE TABLE stg.metas_cartera (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    meta                      NVARCHAR(200) NULL,
    orden                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.ejecutivos;
CREATE TABLE stg.ejecutivos (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.clientes;
CREATE TABLE stg.clientes (
    codigo                    NVARCHAR(200) NULL,
    nombre                    NVARCHAR(200) NULL,
    segmento                  NVARCHAR(200) NULL,
    prioridad                 NVARCHAR(200) NULL,
    contacto                  NVARCHAR(200) NULL,
    contacto_cargo            NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.oportunidades;
CREATE TABLE stg.oportunidades (
    codigo                    NVARCHAR(200) NULL,
    cliente                   NVARCHAR(200) NULL,
    servicio                  NVARCHAR(200) NULL,
    ejecutivo                 NVARCHAR(200) NULL,
    fecha_creacion            NVARCHAR(200) NULL,
    valor_mensual             NVARCHAR(200) NULL,
    estado                    NVARCHAR(200) NULL,
    etapa                     NVARCHAR(200) NULL,
    motivo_perdida            NVARCHAR(200) NULL,
    marca_sin_valor           NVARCHAR(200) NULL,
    marca_sin_responsable     NVARCHAR(200) NULL,
    marca_fuera_de_orden      NVARCHAR(200) NULL,
    marca_fecha_futura        NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.movimientos_etapa;
CREATE TABLE stg.movimientos_etapa (
    oportunidad               NVARCHAR(200) NULL,
    etapa                     NVARCHAR(200) NULL,
    fecha                     NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.cambios_estado;
CREATE TABLE stg.cambios_estado (
    oportunidad               NVARCHAR(200) NULL,
    fecha                     NVARCHAR(200) NULL,
    estado                    NVARCHAR(200) NULL
);
GO
DROP TABLE IF EXISTS stg.contratos;
CREATE TABLE stg.contratos (
    codigo                    NVARCHAR(200) NULL,
    cliente                   NVARCHAR(200) NULL,
    servicio                  NVARCHAR(200) NULL,
    oportunidad               NVARCHAR(200) NULL,
    fecha_inicio              NVARCHAR(200) NULL,
    fecha_fin                 NVARCHAR(200) NULL
);
GO
