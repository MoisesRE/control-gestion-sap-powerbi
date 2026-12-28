-- Integridad declarativa del modelo estrella (H8): FK del hecho y del agregado rpt hacia las dimensiones.
-- Se ejecuta al final (después del reparto y de 50_rpt_vistas.sql): WITH CHECK valida todas las filas,
-- así que las FK quedan confiables (is_not_trusted = 0) sin penalizar las inserciones del reparto.
-- Idempotente: crea solo las FK que falten. 20_dw_dimensiones.sql las elimina antes de recargar dimensiones.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

DECLARE @fk TABLE ([tabla] NVARCHAR(128), [columna] SYSNAME, [dimension] NVARCHAR(128), [clave] SYSNAME);
INSERT INTO @fk VALUES
    (N'dw.fact_costo_distribuido', N'fecha_key',     N'dw.dim_fecha',        N'fecha_key'),
    (N'dw.fact_costo_distribuido', N'cliente_key',   N'dw.dim_cliente',      N'cliente_key'),
    (N'dw.fact_costo_distribuido', N'canal_key',     N'dw.dim_canal',        N'canal_key'),
    (N'dw.fact_costo_distribuido', N'agencia_key',   N'dw.dim_agencia',      N'agencia_key'),
    (N'dw.fact_costo_distribuido', N'origen_key',    N'dw.dim_localidad',    N'localidad_key'),
    (N'dw.fact_costo_distribuido', N'destino_key',   N'dw.dim_localidad',    N'localidad_key'),
    (N'dw.fact_costo_distribuido', N'actividad_key', N'dw.dim_actividad',    N'actividad_key'),
    (N'dw.fact_costo_distribuido', N'ceco_pool_key', N'dw.dim_centro_costo', N'centro_costo_key'),
    (N'rpt.fact_costo_mensual',    N'fecha_key',     N'dw.dim_fecha',        N'fecha_key'),
    (N'rpt.fact_costo_mensual',    N'cliente_key',   N'dw.dim_cliente',      N'cliente_key'),
    (N'rpt.fact_costo_mensual',    N'canal_key',     N'dw.dim_canal',        N'canal_key'),
    (N'rpt.fact_costo_mensual',    N'agencia_key',   N'dw.dim_agencia',      N'agencia_key'),
    (N'rpt.fact_costo_mensual',    N'origen_key',    N'dw.dim_localidad',    N'localidad_key'),
    (N'rpt.fact_costo_mensual',    N'destino_key',   N'dw.dim_localidad',    N'localidad_key'),
    (N'rpt.fact_costo_mensual',    N'actividad_key', N'dw.dim_actividad',    N'actividad_key');

DECLARE @sql NVARCHAR(MAX);
SELECT @sql = STRING_AGG(CONVERT(NVARCHAR(MAX),
        N'ALTER TABLE ' + f.[tabla] + N' WITH CHECK ADD CONSTRAINT ' + QUOTENAME(n.[nombre])
        + N' FOREIGN KEY (' + QUOTENAME(f.[columna]) + N') REFERENCES ' + f.[dimension] + N' (' + QUOTENAME(f.[clave]) + N');'),
        NCHAR(10))
FROM @fk AS f
CROSS APPLY (SELECT N'fk_' + REPLACE(f.[tabla], N'.', N'_') + N'_' + f.[columna] AS [nombre]) AS n
WHERE OBJECT_ID(PARSENAME(f.[tabla], 2) + N'.' + n.[nombre], N'F') IS NULL;

IF @sql IS NOT NULL
    EXEC sys.sp_executesql @sql;
GO

-- Evidencia: FK confiables por tabla.
SELECT OBJECT_SCHEMA_NAME(parent_object_id) + N'.' + OBJECT_NAME(parent_object_id) AS [tabla],
       COUNT(*) AS [fk], SUM(CAST(is_not_trusted AS INT)) AS [no_confiables]
FROM sys.foreign_keys
WHERE parent_object_id IN (OBJECT_ID(N'dw.fact_costo_distribuido'), OBJECT_ID(N'rpt.fact_costo_mensual'))
GROUP BY parent_object_id;
GO
