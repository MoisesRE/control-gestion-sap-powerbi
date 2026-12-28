-- Universo de ventas resuelto (etapas 0-2 y demás reglas por driver).
-- Antes este script modificaba cfg (filtros R01-R18 y universo SEDE_CENTRAL); ahora cfg vive solo en 30 (H6)
-- y aquí solo se crean objetos.
-- dw.usp_preparar_universo_venta materializa UNA vez por ejecución del reparto bd_ventas y
-- bd_ventas_trazabilidad con todas las claves de dimensión ya resueltas (fecha, cliente, canal, agencia,
-- origen/destino, intercompany), en lugar de resolverlas en cada regla y mes (H5).
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE [dw].[usp_preparar_universo_venta]
AS
BEGIN
    SET NOCOUNT ON;

    DROP TABLE IF EXISTS [dw].[universo_venta_resuelto];

    -- fila_id identifica la fila de origen; seq_rp > 1 marca duplicados creados por id_resumen_produccion
    -- (una clave repetida): se reparten igual que antes, pero el denominador cuenta solo seq_rp = 1.
    WITH fuente AS (
        SELECT CAST(N'bd_ventas' AS NVARCHAR(30)) AS [universo],
               ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS [fila_id],
               [Ejercicio], [Período contable], [Fe_contabilización], [fuente_venta], [RUC_DNI], [Canal_Venta],
               [agencia], [razon_social], [Serie], [num_documento], [Venta_contable], [Peso_Produccion]
        FROM [stg].[bd_ventas]
        UNION ALL
        SELECT N'bd_ventas_trazabilidad',
               ROW_NUMBER() OVER (ORDER BY (SELECT NULL)),
               [Ejercicio], [Período contable], [Fe_contabilización], [fuente_venta], [RUC_DNI], [Canal_Venta],
               [agencia], [razon_social], [Serie], [num_documento], CAST(NULL AS DECIMAL(18,4)), [Peso_Produccion]
        FROM [stg].[bd_ventas_trazabilidad]
    )
    SELECT
        u.[universo],
        u.[fila_id],
        CAST(ROW_NUMBER() OVER (PARTITION BY u.[universo], u.[fila_id] ORDER BY rp.[localidad_origen], rp.[localidad_destino]) AS INT) AS [seq_rp],
        u.[Ejercicio], u.[Período contable], u.[Fe_contabilización], u.[fuente_venta], u.[RUC_DNI], u.[Canal_Venta],
        u.[agencia], u.[razon_social], u.[Serie], u.[num_documento], u.[Venta_contable], u.[Peso_Produccion],
        COALESCE(f.[fecha_key], -1) AS [fecha_key],
        COALESCE(cl.[cliente_key], -1) AS [cliente_key],
        COALESCE(cn.[canal_key], -1) AS [canal_key],
        COALESCE(ag.[agencia_key], -1) AS [agencia_key],
        COALESCE(lo.[localidad_key], -1) AS [origen_key],
        COALESCE(ld.[localidad_key], -1) AS [destino_key],
        CAST(CASE WHEN ic.[Clave_Compuesta] IS NULL THEN 0 ELSE 1 END AS BIT) AS [intercompany]
    INTO [dw].[universo_venta_resuelto]
    FROM fuente AS u
    LEFT JOIN [stg].[id_resumen_produccion] AS rp ON rp.[Clave_Compuesta] = u.[Serie] + N'|' + u.[num_documento]
    LEFT JOIN [dw].[dim_localidad] AS lo ON lo.[localidad] = rp.[localidad_origen]
    LEFT JOIN [dw].[dim_localidad] AS ld ON ld.[localidad] = rp.[localidad_destino]
    LEFT JOIN [dw].[doc_intercompany] AS ic ON ic.[Clave_Compuesta] = u.[Serie] + N'|' + u.[num_documento]
    LEFT JOIN [dw].[dim_fecha] AS f ON f.[fecha] = u.[Fe_contabilización]
    LEFT JOIN [dw].[dim_cliente] AS cl ON cl.[razon_social] = u.[razon_social]
    LEFT JOIN [dw].[dim_canal] AS cn ON cn.[canal_venta] = u.[Canal_Venta]
    LEFT JOIN [dw].[dim_agencia] AS ag ON ag.[agencia] = u.[agencia];

    CREATE CLUSTERED INDEX [cx_universo_venta_resuelto]
        ON [dw].[universo_venta_resuelto] ([universo], [Ejercicio], [Período contable]);
END;
GO
