-- Tablas de staging con los nombres y el orden de columnas de cada CSV.
-- Los importes y pesos usan DECIMAL(18,4); años, periodos y conteos usan INT.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- 01/22 — anon/bd_age_costos.csv
DROP TABLE IF EXISTS [stg].[bd_age_costos];
CREATE TABLE [stg].[bd_age_costos] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [serie] NVARCHAR(20) NULL,
    [numero] NVARCHAR(20) NULL,
    [agencia] NVARCHAR(50) NULL,
    [Ceco_Agencia] NVARCHAR(20) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [Canal_Venta_Estibas] NVARCHAR(50) NULL,
    [Canal_Venta_Montacarga] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(50) NULL,
    [peso_total] DECIMAL(18,4) NULL,
    [costo_agencia_total] DECIMAL(18,4) NULL,
    [costo_estibas] DECIMAL(18,4) NULL,
    [costo_montacarga] DECIMAL(18,4) NULL,
    [costo_soporte_total] DECIMAL(18,4) NULL
);

-- 02/22 — anon/bd_age_soporte.csv
DROP TABLE IF EXISTS [stg].[bd_age_soporte];
CREATE TABLE [stg].[bd_age_soporte] (
    [CECO] NVARCHAR(20) NULL,
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [Costo] DECIMAL(18,4) NULL,
    [Canal] NVARCHAR(20) NULL
);

-- 03/22 — anon/bd_cecos.csv
DROP TABLE IF EXISTS [stg].[bd_cecos];
CREATE TABLE [stg].[bd_cecos] (
    [Centro de coste] NVARCHAR(20) NULL,
    [Denom CeCo] NVARCHAR(50) NULL,
    [Costo y Gasto] NVARCHAR(50) NULL,
    [Costo Operativo] NVARCHAR(20) NULL,
    [Cuenta UNE y Soporte] NVARCHAR(20) NULL,
    [Status de Ceco] NVARCHAR(50) NULL,
    [RED DE AGENCIAS] NVARCHAR(20) NULL,
    [AREA] NVARCHAR(20) NULL,
    [CANAL] NVARCHAR(50) NULL
);

-- 04/22 — anon/bd_costos.csv
DROP TABLE IF EXISTS [stg].[bd_costos];
CREATE TABLE [stg].[bd_costos] (
    [Ejercicio] INT NULL,
    [Período] INT NULL,
    [Fe_contabilización] DATE NULL,
    [CeCo FINAL] NVARCHAR(20) NULL,
    [Descripción de CeCo] NVARCHAR(50) NULL,
    [AREA] NVARCHAR(20) NULL,
    [Grupo] NVARCHAR(50) NULL,
    [grupo_operativo] NVARCHAR(50) NULL,
    [Cta Agrupada] NVARCHAR(20) NULL,
    [NomAgrupador_nuevo] NVARCHAR(100) NULL,
    [Costo y Gasto] NVARCHAR(50) NULL,
    [Texto de pedido] NVARCHAR(50) NULL,
    [Valor/Moneda objeto] DECIMAL(18,4) NULL
);

-- 05/22 — anon/bd_hub_sur_costos.csv
DROP TABLE IF EXISTS [stg].[bd_hub_sur_costos];
CREATE TABLE [stg].[bd_hub_sur_costos] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [serie] NVARCHAR(20) NULL,
    [numero] NVARCHAR(20) NULL,
    [agencia] NVARCHAR(20) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(50) NULL,
    [peso_total] DECIMAL(18,4) NULL,
    [CF_Fijos_Otro] DECIMAL(18,4) NULL,
    [CF_Local_Pro] DECIMAL(18,4) NULL,
    [CF_Opera_Cro] DECIMAL(18,4) NULL,
    [CF_Super_Ope] DECIMAL(18,4) NULL
);

-- 06/22 — anon/bd_personal.csv
DROP TABLE IF EXISTS [stg].[bd_personal];
CREATE TABLE [stg].[bd_personal] (
    [Centro de coste] NVARCHAR(20) NULL,
    [Año] INT NULL,
    [Periodo] INT NULL,
    [Codigo] NVARCHAR(20) NULL,
    [Fecha] DATE NULL,
    [ID] NVARCHAR(20) NULL,
    [Porcentaje] FLOAT NULL
);

-- 07/22 — anon/bd_ventas_trazabilidad.csv
DROP TABLE IF EXISTS [stg].[bd_ventas_trazabilidad];
CREATE TABLE [stg].[bd_ventas_trazabilidad] (
    [Ejercicio] INT NULL,
    [Período contable] INT NULL,
    [Fe_contabilización] DATE NULL,
    [fuente_venta] NVARCHAR(20) NULL,
    [RUC_DNI] NVARCHAR(20) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [agencia] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(20) NULL,
    [Serie] NVARCHAR(20) NULL,
    [num_documento] NVARCHAR(20) NULL,
    [Peso_Produccion] DECIMAL(18,4) NULL
);

-- 08/22 — anon/bd_ventas.csv
DROP TABLE IF EXISTS [stg].[bd_ventas];
CREATE TABLE [stg].[bd_ventas] (
    [Ejercicio] INT NULL,
    [Período contable] INT NULL,
    [Fe_contabilización] DATE NULL,
    [fuente_venta] NVARCHAR(20) NULL,
    [RUC_DNI] NVARCHAR(20) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [agencia] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(20) NULL,
    [Serie] NVARCHAR(20) NULL,
    [Serie_original] NVARCHAR(20) NULL,
    [num_documento] NVARCHAR(20) NULL,
    [Venta_contable] DECIMAL(18,4) NULL,
    [Peso_Produccion] DECIMAL(18,4) NULL
);

-- 09/22 — anon/costos_equipos_propios.csv
DROP TABLE IF EXISTS [stg].[costos_equipos_propios];
CREATE TABLE [stg].[costos_equipos_propios] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [Equipo] NVARCHAR(20) NULL,
    [Tipo] NVARCHAR(20) NULL,
    [Distribuido] NVARCHAR(20) NULL,
    [Costo_Total] DECIMAL(18,4) NULL
);

-- 10/22 — anon/id_actividades.csv
DROP TABLE IF EXISTS [stg].[id_actividades];
CREATE TABLE [stg].[id_actividades] (
    [ETAPA] NVARCHAR(20) NULL,
    [ÁREA] NVARCHAR(50) NULL,
    [CODIGO] NVARCHAR(20) NULL,
    [PROCESO] NVARCHAR(50) NULL,
    [TIPO] NVARCHAR(20) NULL,
    [ETAPA_R] NVARCHAR(20) NULL,
    [COMPORTAMIENTO] NVARCHAR(20) NULL,
    [INTERCOMPANY] NVARCHAR(20) NULL
);

-- 11/22 — anon/id_canal_venta.csv
DROP TABLE IF EXISTS [stg].[id_canal_venta];
CREATE TABLE [stg].[id_canal_venta] (
    [canal_venta] NVARCHAR(50) NULL,
    [Tipo] NVARCHAR(20) NULL,
    [canal_agrupado] NVARCHAR(50) NULL
);

-- 12/22 — anon/id_cuentas_ag.csv
DROP TABLE IF EXISTS [stg].[id_cuentas_ag];
CREATE TABLE [stg].[id_cuentas_ag] (
    [cta_agrupada] NVARCHAR(20) NULL,
    [nombre_cta_agrupada] NVARCHAR(100) NULL,
    [grupo_nuevo] NVARCHAR(50) NULL,
    [grupo_operativo] NVARCHAR(50) NULL,
    [grupo_reporte] NVARCHAR(20) NULL,
    [tipo_transporte] NVARCHAR(20) NULL
);

-- 13/22 — anon/id_razon_social.csv
DROP TABLE IF EXISTS [stg].[id_razon_social];
CREATE TABLE [stg].[id_razon_social] (
    [razon_social] NVARCHAR(20) NULL
);

-- 14/22 — anon/id_resumen_produccion.csv
DROP TABLE IF EXISTS [stg].[id_resumen_produccion];
CREATE TABLE [stg].[id_resumen_produccion] (
    [Clave_Compuesta] NVARCHAR(20) NULL,
    [localidad_origen] NVARCHAR(20) NULL,
    [localidad_destino] NVARCHAR(20) NULL
);

-- 15/22 — anon/z2_intercompany.csv
DROP TABLE IF EXISTS [stg].[z2_intercompany];
CREATE TABLE [stg].[z2_intercompany] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [prefijo_documento_equiv] NVARCHAR(20) NULL,
    [numero_documento_equiv] NVARCHAR(20) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [Clave_Compuesta] NVARCHAR(20) NULL
);

-- 16/22 — anon/z2_transporte_aereo.csv
DROP TABLE IF EXISTS [stg].[z2_transporte_aereo];
CREATE TABLE [stg].[z2_transporte_aereo] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [prefijo_documento_equiv] NVARCHAR(20) NULL,
    [numero_documento_equiv] NVARCHAR(20) NULL,
    [Agencia_Corregida] NVARCHAR(50) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(20) NULL,
    [total_peso] DECIMAL(18,4) NULL,
    [costo_aereo] DECIMAL(18,4) NULL
);

-- 17/22 — anon/z2_transporte_propio.csv
DROP TABLE IF EXISTS [stg].[z2_transporte_propio];
CREATE TABLE [stg].[z2_transporte_propio] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [prefijo_documento_equiv] NVARCHAR(20) NULL,
    [numero_documento_equiv] NVARCHAR(20) NULL,
    [Agencia_Corregida] NVARCHAR(50) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(50) NULL,
    [tipo_manifiesto] NVARCHAR(50) NULL,
    [total_peso] DECIMAL(18,4) NULL,
    [costo_equipo_propio] DECIMAL(18,4) NULL,
    [Costo_total_propio] DECIMAL(18,4) NULL
);

-- 18/22 — anon/z2_transporte_tercero.csv
DROP TABLE IF EXISTS [stg].[z2_transporte_tercero];
CREATE TABLE [stg].[z2_transporte_tercero] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [prefijo_documento_equiv] NVARCHAR(20) NULL,
    [numero_documento_equiv] NVARCHAR(20) NULL,
    [Agencia_Corregida] NVARCHAR(50) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(50) NULL,
    [tipo_manifiesto] NVARCHAR(50) NULL,
    [total_peso] DECIMAL(18,4) NULL,
    [Costo_total_tercero] DECIMAL(18,4) NULL
);

-- 19/22 — anon/z3_soporte_mantenimiento.csv
DROP TABLE IF EXISTS [stg].[z3_soporte_mantenimiento];
CREATE TABLE [stg].[z3_soporte_mantenimiento] (
    [Ejercicio] INT NULL,
    [Periodo] INT NULL,
    [prefijo_documento_equiv] NVARCHAR(20) NULL,
    [numero_documento_equiv] NVARCHAR(20) NULL,
    [Agencia_Corregida] NVARCHAR(50) NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [razon_social] NVARCHAR(50) NULL,
    [total_peso] DECIMAL(18,4) NULL,
    [Venta_contable] DECIMAL(18,4) NULL,
    [costo_soporte_mto] DECIMAL(18,4) NULL
);

-- 20/22 — ref/ref_costos_distribuidos_canal_mes.csv
DROP TABLE IF EXISTS [stg].[ref_costos_distribuidos_canal_mes];
CREATE TABLE [stg].[ref_costos_distribuidos_canal_mes] (
    [Ejercicio] INT NULL,
    [Período contable] INT NULL,
    [Canal_Venta] NVARCHAR(50) NULL,
    [Costo] DECIMAL(18,4) NULL,
    [Peso] DECIMAL(18,4) NULL,
    [Filas] INT NULL
);

-- 21/22 — ref/ref_costos_distribuidos_codigo_mes.csv
DROP TABLE IF EXISTS [stg].[ref_costos_distribuidos_codigo_mes];
CREATE TABLE [stg].[ref_costos_distribuidos_codigo_mes] (
    [Ejercicio] INT NULL,
    [Período contable] INT NULL,
    [Codigo] NVARCHAR(20) NULL,
    [Costo] DECIMAL(18,4) NULL,
    [Peso] DECIMAL(18,4) NULL,
    [Filas] INT NULL
);

-- 22/22 — ref/ref_costos_distribuidos_etapa_mes.csv
DROP TABLE IF EXISTS [stg].[ref_costos_distribuidos_etapa_mes];
CREATE TABLE [stg].[ref_costos_distribuidos_etapa_mes] (
    [Ejercicio] INT NULL,
    [Período contable] INT NULL,
    [ETAPA] NVARCHAR(20) NULL,
    [Costo] DECIMAL(18,4) NULL,
    [Peso] DECIMAL(18,4) NULL,
    [Filas] INT NULL
);
GO
