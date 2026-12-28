-- Vistas de consumo para el informe Power BI (Fase 5).
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- ============================================================
-- Tabla materializada de hecho mensual (columnstore)
-- ============================================================
DROP TABLE IF EXISTS [rpt].[fact_costo_mensual];
CREATE TABLE [rpt].[fact_costo_mensual] (
    [fecha_key] INT NOT NULL,
    [cliente_key] INT NOT NULL,
    [canal_key] INT NOT NULL,
    [agencia_key] INT NOT NULL,
    [origen_key] INT NOT NULL,
    [destino_key] INT NOT NULL,
    [actividad_key] INT NOT NULL,
    [venta] DECIMAL(19,4) NOT NULL,
    [costo] DECIMAL(19,4) NOT NULL,
    [peso_venta] DECIMAL(19,4) NOT NULL,
    [peso_actividad] DECIMAL(19,4) NOT NULL
);
GO

CREATE CLUSTERED COLUMNSTORE INDEX [cci_rpt_fact_costo_mensual]
    ON [rpt].[fact_costo_mensual];
GO

INSERT INTO [rpt].[fact_costo_mensual]
    ([fecha_key], [cliente_key], [canal_key], [agencia_key], [origen_key], [destino_key], [actividad_key],
     [venta], [costo], [peso_venta], [peso_actividad])
SELECT
    d.[anio] * 10000 + d.[mes] * 100 + 1,
    f.[cliente_key],
    f.[canal_key],
    f.[agencia_key],
    f.[origen_key],
    f.[destino_key],
    f.[actividad_key],
    SUM(CASE WHEN a.[tipo] = N'Ingreso' THEN f.[costo] ELSE 0 END),
    -SUM(CASE WHEN a.[tipo] IN (N'Costo', N'Costo Hundido') THEN f.[costo] ELSE 0 END),
    SUM(CASE WHEN a.[tipo] = N'Ingreso' THEN f.[peso] ELSE 0 END),
    SUM(CASE WHEN a.[tipo] IN (N'Costo', N'Costo Hundido') THEN f.[peso] ELSE 0 END)
FROM [dw].[fact_costo_distribuido] AS f
INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
INNER JOIN [dw].[dim_actividad] AS a ON a.[actividad_key] = f.[actividad_key]
GROUP BY
    d.[anio] * 10000 + d.[mes] * 100 + 1,
    f.[cliente_key],
    f.[canal_key],
    f.[agencia_key],
    f.[origen_key],
    f.[destino_key],
    f.[actividad_key];
GO

-- ============================================================
-- Vistas de dimensión con nombres amigables
-- ============================================================
CREATE OR ALTER VIEW [rpt].[vw_dim_fecha]
AS
SELECT
    [fecha_key] AS [Fecha Key],
    [anio] AS [Año],
    [mes] AS [Mes],
    [nombre_mes] AS [Nombre Mes]
FROM [dw].[dim_fecha];
GO

CREATE OR ALTER VIEW [rpt].[vw_dim_cliente]
AS
SELECT
    [cliente_key] AS [Cliente Key],
    [razon_social] AS [Cliente]
FROM [dw].[dim_cliente];
GO

CREATE OR ALTER VIEW [rpt].[vw_dim_canal]
AS
SELECT
    [canal_key] AS [Canal Key],
    [canal_venta] AS [Canal Venta],
    [tipo] AS [Tipo Canal],
    [canal_agrupado] AS [Canal Agrupado]
FROM [dw].[dim_canal];
GO

CREATE OR ALTER VIEW [rpt].[vw_dim_agencia]
AS
SELECT
    [agencia_key] AS [Agencia Key],
    [agencia] AS [Agencia]
FROM [dw].[dim_agencia];
GO

CREATE OR ALTER VIEW [rpt].[vw_dim_localidad]
AS
SELECT
    [localidad_key] AS [Localidad Key],
    [localidad] AS [Localidad]
FROM [dw].[dim_localidad];
GO

CREATE OR ALTER VIEW [rpt].[vw_dim_actividad]
AS
SELECT
    [actividad_key] AS [Actividad Key],
    [codigo] AS [Código],
    [actividad] AS [Actividad],
    [proceso] AS [Proceso],
    [etapa] AS [Etapa],
    [etapa_r] AS [Etapa Resumen],
    [tipo] AS [Tipo],
    [comportamiento] AS [Comportamiento]
FROM [dw].[dim_actividad];
GO

-- ============================================================
-- Vista de hecho mensual
-- ============================================================
CREATE OR ALTER VIEW [rpt].[vw_fact_costo_mensual]
AS
SELECT
    [fecha_key] AS [Fecha Key],
    [cliente_key] AS [Cliente Key],
    [canal_key] AS [Canal Key],
    [agencia_key] AS [Agencia Key],
    [origen_key] AS [Origen Key],
    [destino_key] AS [Destino Key],
    [actividad_key] AS [Actividad Key],
    [venta] AS [Venta],
    [costo] AS [Costo],
    [peso_venta] AS [Peso Venta (kg)],
    [peso_actividad] AS [Peso Actividad (kg)]
FROM [rpt].[fact_costo_mensual];
GO
