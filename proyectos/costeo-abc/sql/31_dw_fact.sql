-- Hecho en estrella (detalle por documento) y periodos del reparto.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

DROP TABLE IF EXISTS [dw].[fact_costo_distribuido];
CREATE TABLE [dw].[fact_costo_distribuido] (
    [fecha_key] INT NOT NULL,
    [cliente_key] INT NOT NULL,
    [canal_key] INT NOT NULL,
    [agencia_key] INT NOT NULL,
    [origen_key] INT NOT NULL,
    [destino_key] INT NOT NULL,
    [actividad_key] INT NOT NULL,
    [ceco_pool_key] INT NOT NULL,
    [regla_id] VARCHAR(3) NOT NULL,
    [serie] NVARCHAR(20) NOT NULL,
    [num_documento] NVARCHAR(20) NOT NULL,
    [fuente_venta] NVARCHAR(20) NULL,
    [intercompany] BIT NOT NULL,
    [costo] DECIMAL(19,4) NOT NULL,
    [peso] DECIMAL(19,4) NOT NULL
);
GO

CREATE CLUSTERED COLUMNSTORE INDEX [cci_fact_costo_distribuido]
    ON [dw].[fact_costo_distribuido];
GO

-- Periodos (año, mes) que procesa el reparto: los del calendario dw.dim_fecha (sin años fijos en el código).
DROP VIEW IF EXISTS [dw].[vw_universo_ventas];  -- reemplazada por dw.universo_venta_resuelto (33)
GO

CREATE OR ALTER VIEW [dw].[vw_periodo_reparto]
AS
SELECT [anio], [mes]
FROM [dw].[dim_fecha]
GROUP BY [anio], [mes];
GO
