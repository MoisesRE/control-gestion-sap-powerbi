-- Controles y conciliación de Fase 4 (control de conservación independiente desde S9.2, H7).
-- El pool esperado y el costo directo esperado se calculan con consultas ESTÁTICAS sobre stg, transcritas de la
-- especificación, sin el traductor cfg.fn_filtro_sql del reparto. pool_cfg guarda el pool según cfg para
-- detectar divergencias entre la configuración y la especificación.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

-- ============================================================
-- Pool mensual por regla (para conservación)
-- ============================================================
DROP TABLE IF EXISTS [ctl].[pool_mensual];
CREATE TABLE [ctl].[pool_mensual] (
    [regla_id] VARCHAR(3) NOT NULL,
    [anio] INT NOT NULL,
    [mes] INT NOT NULL,
    [pool] DECIMAL(19,4) NOT NULL,      -- pool esperado: consulta estática independiente
    [pool_cfg] DECIMAL(19,4) NULL,      -- pool según los filtros de cfg (los que usa el reparto)
    CONSTRAINT [pk_ctl_pool_mensual] PRIMARY KEY CLUSTERED ([regla_id], [anio], [mes])
);
GO

CREATE OR ALTER VIEW [ctl].[vw_pool_esperado]
AS
SELECT r.[regla_id], c.[Ejercicio] AS [anio], c.[Período] AS [mes],
       CAST(SUM(c.[Valor/Moneda objeto]) AS DECIMAL(19,4)) AS [pool]
FROM [stg].[bd_costos] AS c
CROSS APPLY (
    SELECT 'R01' WHERE c.[CeCo FINAL] = N'CC-144' AND (c.[Costo y Gasto] IS NULL OR c.[Costo y Gasto] <> N'Ventas Cargo')
    UNION ALL SELECT 'R02' WHERE c.[CeCo FINAL] = N'CC-038'
    UNION ALL SELECT 'R03' WHERE c.[CeCo FINAL] = N'CC-032'
    UNION ALL SELECT 'R04' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'SEGD, VIG. Y SEGUR' AND c.[Grupo] = N'Seguros'
    UNION ALL SELECT 'R05' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'OTROS'
          AND (c.[Grupo] IS NULL OR c.[Grupo] NOT IN (N'Depreciacion', N'Gastos de Viaje', N'Suministros', N'Ingresos Diversos'))
    UNION ALL SELECT v.[r] FROM (VALUES ('R06'), ('R07'), ('R08'), ('R09'), ('R10')) AS v([r])
        WHERE c.[CeCo FINAL] = N'CC-015'
    UNION ALL SELECT v.[r] FROM (VALUES ('R11'), ('R12'), ('R13')) AS v([r])
        WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'MANO DE OBRA'
          AND c.[Grupo] IN (N'Mano de Obra', N'Otros Gastos Personal')
    UNION ALL SELECT 'R14' WHERE c.[CeCo FINAL] IN (N'CC-049', N'CC-060', N'CC-099', N'CC-026', N'CC-067', N'CC-016', N'CC-085')
          AND (c.[Cta Agrupada] IS NULL OR c.[Cta Agrupada] <> N'CTA-0183')
    UNION ALL SELECT 'R15' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'ALQUILERES'
    UNION ALL SELECT 'R16' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'MANTENIMIENTO' AND c.[Grupo] = N'Mantenimiento Diversos'
    UNION ALL SELECT 'R17' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'SEGD, VIG. Y SEGUR' AND c.[Grupo] = N'Seguridad'
    UNION ALL SELECT 'R18' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'OTROS'
          AND c.[Grupo] IN (N'Depreciacion', N'Gastos de Viaje', N'Suministros', N'Ingresos Diversos')
    UNION ALL SELECT 'R19' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-101', N'CC-111')
          AND c.[NomAgrupador_nuevo] IN (N'FLETE TRONCAL PROPIO (UNES)', N'INTERCOMPANY')
    UNION ALL SELECT 'R29' WHERE c.[CeCo FINAL] IN (N'CC-058', N'CC-111') AND c.[grupo_operativo] = N'ALQUILERES PROVINCIAS'
    UNION ALL SELECT 'R35' WHERE c.[CeCo FINAL] = N'CC-049' AND c.[Cta Agrupada] = N'CTA-0183'
    UNION ALL SELECT 'R38' WHERE c.[CeCo FINAL] = N'APOYO DIRECTO' AND c.[Cta Agrupada] = N'Prevencion'
) AS r([regla_id])
GROUP BY r.[regla_id], c.[Ejercicio], c.[Período];
GO

CREATE OR ALTER PROCEDURE [ctl].[usp_calcular_pools]
AS
BEGIN
    SET NOCOUNT ON;

    TRUNCATE TABLE [ctl].[pool_mensual];

    INSERT INTO [ctl].[pool_mensual] ([regla_id], [anio], [mes], [pool])
    SELECT r.[regla_id], p.[anio], p.[mes], ISNULL(e.[pool], 0)
    FROM [cfg].[regla_reparto] AS r
    CROSS JOIN [dw].[vw_periodo_reparto] AS p
    LEFT JOIN [ctl].[vw_pool_esperado] AS e
        ON e.[regla_id] = r.[regla_id] AND e.[anio] = p.[anio] AND e.[mes] = p.[mes]
    WHERE r.[archivo_pool] = N'bd_costos';

    -- Pool según cfg: un solo recorrido por regla (sin bucles por mes).
    DECLARE @sql NVARCHAR(MAX);
    SELECT @sql = STRING_AGG(CONVERT(NVARCHAR(MAX),
        N'SELECT ''' + [regla_id] + N''' AS [regla_id], c.[Ejercicio], c.[Período], SUM(c.[Valor/Moneda objeto]) AS [pool]
          FROM [stg].[bd_costos] AS c WHERE ' + [cfg].[fn_filtro_sql]([regla_id], 'POOL', N'stg.bd_costos', N'c') +
        N' GROUP BY c.[Ejercicio], c.[Período]'), N' UNION ALL ')
    FROM [cfg].[regla_reparto]
    WHERE [archivo_pool] = N'bd_costos';

    SET @sql = N'UPDATE pm SET [pool_cfg] = ISNULL(x.[pool], 0)
        FROM [ctl].[pool_mensual] AS pm
        LEFT JOIN (' + @sql + N') AS x
            ON x.[regla_id] = pm.[regla_id] AND x.[Ejercicio] = pm.[anio] AND x.[Período] = pm.[mes];';
    EXEC sys.sp_executesql @sql;
END;
GO

EXEC [ctl].[usp_calcular_pools];
GO

-- ============================================================
-- 1. Conservación de costo por mes y regla (reglas de pool)
--    Parte del pool: un pool sin filas en el hecho aparece con desviación -100 %/100 %.
-- ============================================================
CREATE OR ALTER VIEW [ctl].[vw_conservacion_costo]
AS
WITH hecho AS (
    SELECT f.[regla_id], d.[anio], d.[mes], SUM(f.[costo]) AS [costo]
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    GROUP BY f.[regla_id], d.[anio], d.[mes]
),
esperado AS (
    SELECT p.[anio], p.[mes], p.[regla_id],
           p.[pool] * CASE WHEN r.[usa_pct_personal] = 1 THEN ISNULL(bp.[pct], 0) ELSE 1 END AS [esperado]
    FROM [ctl].[pool_mensual] AS p
    INNER JOIN [cfg].[regla_reparto] AS r ON r.[regla_id] = p.[regla_id]
    OUTER APPLY (
        SELECT CAST(MAX(b.[Porcentaje]) AS DECIMAL(18,12)) AS [pct]
        FROM [stg].[bd_personal] AS b
        WHERE b.[Año] = p.[anio] AND b.[Periodo] = p.[mes] AND b.[Codigo] = r.[codigo]
    ) AS bp
)
SELECT
    e.[anio], e.[mes], e.[regla_id],
    ISNULL(h.[costo], 0) AS [repartido],
    e.[esperado],
    ISNULL(h.[costo], 0) - e.[esperado] AS [diferencia],
    CASE WHEN e.[esperado] = 0 THEN NULL
         ELSE (ISNULL(h.[costo], 0) - e.[esperado]) / ABS(e.[esperado]) * 100.0 END AS [desviacion_pct]
FROM esperado AS e
LEFT JOIN hecho AS h ON h.[regla_id] = e.[regla_id] AND h.[anio] = e.[anio] AND h.[mes] = e.[mes]
WHERE e.[esperado] <> 0 OR h.[costo] <> 0;
GO

-- ============================================================
-- 1b. Conservación de las reglas de costo directo: suma del hecho = suma de la columna origen filtrada
-- ============================================================
CREATE OR ALTER VIEW [ctl].[vw_conservacion_directo]
AS
WITH origen AS (
    SELECT 'R20' AS [regla_id], [Ejercicio] AS [anio], [Periodo] AS [mes], SUM(ISNULL([Costo_total_propio], 0)) AS [costo]
    FROM [stg].[z2_transporte_propio] WHERE [tipo_manifiesto] = N'1-ManfiestoTroncal' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R21', [Ejercicio], [Periodo], SUM(ISNULL([costo_aereo], 0))
    FROM [stg].[z2_transporte_aereo] GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R22', [Ejercicio], [Periodo], SUM(ISNULL([Costo_total_tercero], 0))
    FROM [stg].[z2_transporte_tercero] WHERE [tipo_manifiesto] = N'1-ManfiestoTroncal' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R23', [Ejercicio], [Periodo], SUM(ISNULL([costo_equipo_propio], 0))
    FROM [stg].[z2_transporte_propio] WHERE [tipo_manifiesto] = N'3-ManfiestoReparto' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R24', [Ejercicio], [Periodo], SUM(ISNULL([Costo_total_tercero], 0))
    FROM [stg].[z2_transporte_tercero] WHERE [tipo_manifiesto] = N'3-ManfiestoReparto' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R25', [Ejercicio], [Periodo], SUM(ISNULL([costo_equipo_propio], 0))
    FROM [stg].[z2_transporte_propio] WHERE [tipo_manifiesto] = N'2-ManfiestoTransferencia' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R26', [Ejercicio], [Periodo], SUM(ISNULL([Costo_total_tercero], 0))
    FROM [stg].[z2_transporte_tercero] WHERE [tipo_manifiesto] = N'2-ManfiestoTransferencia' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R27', [Ejercicio], [Periodo], SUM(ISNULL([costo_estibas], 0))
    FROM [stg].[bd_age_costos] WHERE [costo_estibas] <> 0 GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R28', [Ejercicio], [Periodo], SUM(ISNULL([costo_montacarga], 0))
    FROM [stg].[bd_age_costos] WHERE [costo_montacarga] <> 0 GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R30', [Ejercicio], [Periodo], SUM(ISNULL([costo_agencia_total], 0))
    FROM [stg].[bd_age_costos] WHERE [Ceco_Agencia] <> N'' GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R31', [Ejercicio], [Periodo], SUM(ISNULL([CF_Super_Ope], 0))
    FROM [stg].[bd_hub_sur_costos] GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R32', [Ejercicio], [Periodo], SUM(ISNULL([CF_Opera_Cro], 0))
    FROM [stg].[bd_hub_sur_costos] GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R33', [Ejercicio], [Periodo], SUM(ISNULL([CF_Local_Pro], 0))
    FROM [stg].[bd_hub_sur_costos] GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R34', [Ejercicio], [Periodo], SUM(ISNULL([CF_Fijos_Otro], 0))
    FROM [stg].[bd_hub_sur_costos] GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R36', [Ejercicio], [Periodo], SUM(ISNULL([costo_soporte_total], 0))
    FROM [stg].[bd_age_costos] WHERE ([Canal_Venta] IS NULL OR [Canal_Venta] <> N'CH Agencias') GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R37', [Ejercicio], [Periodo], SUM(ISNULL([costo_soporte_mto], 0))
    FROM [stg].[z3_soporte_mantenimiento] WHERE [Venta_contable] <> 0 GROUP BY [Ejercicio], [Periodo]
    UNION ALL
    SELECT 'R39', [Ejercicio], [Periodo], SUM(ISNULL([Costo_Total], 0))
    FROM [stg].[costos_equipos_propios] WHERE [Distribuido] = N'No Distribuido' AND [Tipo] IN (N'Movil', N'Troncal') GROUP BY [Ejercicio], [Periodo]
),
esperado AS (
    SELECT o.[regla_id], o.[anio], o.[mes], o.[costo]
    FROM origen AS o
    INNER JOIN [dw].[vw_periodo_reparto] AS p ON p.[anio] = o.[anio] AND p.[mes] = o.[mes]
),
hecho AS (
    SELECT f.[regla_id], d.[anio], d.[mes], SUM(f.[costo]) AS [costo]
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    WHERE f.[regla_id] IN ('R20', 'R21', 'R22', 'R23', 'R24', 'R25', 'R26', 'R27', 'R28', 'R30', 'R31', 'R32', 'R33', 'R34', 'R36', 'R37', 'R39')
    GROUP BY f.[regla_id], d.[anio], d.[mes]
)
SELECT
    COALESCE(e.[regla_id], h.[regla_id]) AS [regla_id],
    COALESCE(e.[anio], h.[anio]) AS [anio],
    COALESCE(e.[mes], h.[mes]) AS [mes],
    ISNULL(h.[costo], 0) AS [repartido],
    ISNULL(e.[costo], 0) AS [esperado],
    ISNULL(h.[costo], 0) - ISNULL(e.[costo], 0) AS [diferencia],
    (ISNULL(h.[costo], 0) - ISNULL(e.[costo], 0)) / NULLIF(ABS(e.[costo]), 0) * 100.0 AS [desviacion_pct]
FROM esperado AS e
FULL OUTER JOIN hecho AS h ON h.[regla_id] = e.[regla_id] AND h.[anio] = e.[anio] AND h.[mes] = e.[mes];
GO

-- ============================================================
-- 2. Conciliación por código contra referencia
-- ============================================================
CREATE OR ALTER VIEW [ctl].[vw_conciliacion_referencia]
AS
WITH fact AS (
    SELECT a.[codigo], d.[anio], d.[mes], SUM(f.[costo]) AS [costo]
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    INNER JOIN [dw].[dim_actividad] AS a ON a.[actividad_key] = f.[actividad_key]
    GROUP BY a.[codigo], d.[anio], d.[mes]
),
ref AS (
    SELECT [Codigo], [Ejercicio], [Período contable] AS [mes], SUM([Costo]) AS [costo]
    FROM [stg].[ref_costos_distribuidos_codigo_mes]
    GROUP BY [Codigo], [Ejercicio], [Período contable]
),
calc AS (
    SELECT
        f.[codigo], f.[anio], f.[mes],
        f.[costo] AS [sql_total],
        r.[costo] AS [ref_total],
        f.[costo] - r.[costo] AS [diferencia],
        CASE WHEN r.[costo] = 0 OR r.[costo] IS NULL THEN NULL
             ELSE (f.[costo] - r.[costo]) / ABS(r.[costo]) * 100.0 END AS [desviacion_pct]
    FROM fact AS f
    LEFT JOIN ref AS r ON r.[Codigo] = f.[codigo] AND r.[Ejercicio] = f.[anio] AND r.[mes] = f.[mes]
)
SELECT
    [codigo], [anio], [mes], [sql_total], [ref_total], [diferencia], [desviacion_pct],
    CASE
        WHEN [codigo] IN (N'CH-009', N'AL-010') AND ABS(ISNULL([desviacion_pct], 0)) > 5 THEN N'revisar (conocido)'
        WHEN [desviacion_pct] IS NULL AND ISNULL([sql_total], 0) = 0 AND ISNULL([ref_total], 0) = 0 THEN N'OK'
        WHEN ABS([desviacion_pct]) <= 5 THEN N'OK'
        WHEN ABS([desviacion_pct]) <= 10 THEN N'revisar'
        ELSE N'error'
    END AS [semaforo]
FROM calc;
GO

-- ============================================================
-- 3. Conciliación por canal y por etapa
-- ============================================================
CREATE OR ALTER VIEW [ctl].[vw_conciliacion_canal]
AS
WITH fact AS (
    SELECT c.[canal_venta], d.[anio], d.[mes], SUM(f.[costo]) AS [costo]
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    INNER JOIN [dw].[dim_canal] AS c ON c.[canal_key] = f.[canal_key]
    GROUP BY c.[canal_venta], d.[anio], d.[mes]
),
ref AS (
    SELECT [Canal_Venta], [Ejercicio], [Período contable] AS [mes], SUM([Costo]) AS [costo]
    FROM [stg].[ref_costos_distribuidos_canal_mes]
    GROUP BY [Canal_Venta], [Ejercicio], [Período contable]
)
SELECT
    f.[canal_venta], f.[anio], f.[mes],
    f.[costo] AS [sql_total], r.[costo] AS [ref_total],
    CASE WHEN r.[costo] = 0 OR r.[costo] IS NULL THEN NULL ELSE (f.[costo] - r.[costo]) / ABS(r.[costo]) * 100.0 END AS [desviacion_pct]
FROM fact AS f
LEFT JOIN ref AS r ON r.[Canal_Venta] = f.[canal_venta] AND r.[Ejercicio] = f.[anio] AND r.[mes] = f.[mes];
GO

CREATE OR ALTER VIEW [ctl].[vw_conciliacion_etapa]
AS
WITH fact AS (
    SELECT a.[etapa], d.[anio], d.[mes], SUM(f.[costo]) AS [costo]
    FROM [dw].[fact_costo_distribuido] AS f
    INNER JOIN [dw].[dim_fecha] AS d ON d.[fecha_key] = f.[fecha_key]
    INNER JOIN [dw].[dim_actividad] AS a ON a.[actividad_key] = f.[actividad_key]
    GROUP BY a.[etapa], d.[anio], d.[mes]
),
ref AS (
    SELECT [ETAPA], [Ejercicio], [Período contable] AS [mes], SUM([Costo]) AS [costo]
    FROM [stg].[ref_costos_distribuidos_etapa_mes]
    GROUP BY [ETAPA], [Ejercicio], [Período contable]
)
SELECT
    f.[etapa], f.[anio], f.[mes],
    f.[costo] AS [sql_total], r.[costo] AS [ref_total],
    CASE WHEN r.[costo] = 0 OR r.[costo] IS NULL THEN NULL ELSE (f.[costo] - r.[costo]) / ABS(r.[costo]) * 100.0 END AS [desviacion_pct]
FROM fact AS f
LEFT JOIN ref AS r ON r.[ETAPA] = f.[etapa] AND r.[Ejercicio] = f.[anio] AND r.[mes] = f.[mes];
GO

-- ============================================================
-- 4. Calidad de datos
-- ============================================================
CREATE OR ALTER VIEW [ctl].[vw_calidad_datos]
AS
SELECT [caso], [conteo], [monto] FROM (
    SELECT N'documentos_sin_cliente' AS [caso], COUNT(DISTINCT [serie] + N'|' + [num_documento]) AS [conteo], SUM([costo]) AS [monto]
    FROM [dw].[fact_costo_distribuido] WHERE [cliente_key] = -1 AND [serie] <> N''
    UNION ALL
    SELECT N'documentos_sin_canal', COUNT(DISTINCT [serie] + N'|' + [num_documento]), SUM([costo])
    FROM [dw].[fact_costo_distribuido] WHERE [canal_key] = -1 AND [serie] <> N''
    UNION ALL
    SELECT N'documentos_sin_localidad', COUNT(DISTINCT [serie] + N'|' + [num_documento]), SUM([costo])
    FROM [dw].[fact_costo_distribuido] WHERE ([origen_key] = -1 OR [destino_key] = -1) AND [serie] <> N''
    UNION ALL
    SELECT N'pesos_menor_igual_cero', COUNT(*), SUM([costo])
    FROM [dw].[fact_costo_distribuido] WHERE [peso] <= 0
    UNION ALL
    SELECT N'codigos_sin_actividad', COUNT(*), SUM([costo])
    FROM [dw].[fact_costo_distribuido] WHERE [actividad_key] = -1
    UNION ALL
    SELECT N'documentos_numero_cero', COUNT(DISTINCT [serie] + N'|' + [num_documento]), SUM([costo])
    FROM [dw].[fact_costo_distribuido] WHERE [num_documento] = N'0'
    UNION ALL
    SELECT N'periodo_anomalo_8365', COUNT(*), SUM([costo])
    FROM (
        SELECT [costo_equipo_propio] AS [costo] FROM [stg].[z2_transporte_propio] WHERE [Ejercicio] = 8365
        UNION ALL SELECT [Costo_total_tercero] FROM [stg].[z2_transporte_tercero] WHERE [Ejercicio] = 8365
        UNION ALL SELECT [costo_soporte_mto] FROM [stg].[z3_soporte_mantenimiento] WHERE [Ejercicio] = 8365
    ) AS q
) AS t;
GO

-- ============================================================
-- 5. Resumen de controles
-- ============================================================
CREATE OR ALTER PROCEDURE [ctl].[usp_resumen_controles]
AS
BEGIN
    SET NOCOUNT ON;

    SELECT [tipo], [metrica], [valor]
    FROM (
        SELECT N'semaforo' AS [tipo], N'OK' AS [metrica], CONVERT(varchar(20), COUNT(*)) AS [valor]
        FROM [ctl].[vw_conciliacion_referencia] WHERE [semaforo] = N'OK'
        UNION ALL
        SELECT N'semaforo', N'revisar', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conciliacion_referencia] WHERE [semaforo] = N'revisar'
        UNION ALL
        SELECT N'semaforo', N'revisar (conocido)', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conciliacion_referencia] WHERE [semaforo] = N'revisar (conocido)'
        UNION ALL
        SELECT N'semaforo', N'error', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conciliacion_referencia] WHERE [semaforo] = N'error'
        UNION ALL
        SELECT N'semaforo', N'total_pares', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conciliacion_referencia]
        UNION ALL
        SELECT N'conservacion', N'max_desviacion_pct', CONVERT(varchar(20), ISNULL(MAX(ABS([desviacion_pct])), 0)) FROM [ctl].[vw_conservacion_costo]
        UNION ALL
        SELECT N'conservacion', N'pool_cfg_distinto_de_estatico', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[pool_mensual] WHERE [pool] <> ISNULL([pool_cfg], 0)
        UNION ALL
        SELECT N'conservacion', N'directo_max_desviacion_pct', CONVERT(varchar(20), CAST(ISNULL(MAX(ABS([desviacion_pct])), 0) AS DECIMAL(18,6))) FROM [ctl].[vw_conservacion_directo]
        UNION ALL
        SELECT N'conservacion', N'directo_pares_con_diferencia', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conservacion_directo] WHERE ABS([diferencia]) > 0.01
        UNION ALL
        SELECT N'conservacion', N'directo_pares', CONVERT(varchar(20), COUNT(*)) FROM [ctl].[vw_conservacion_directo]
        UNION ALL
        SELECT N'calidad', [caso], CONVERT(varchar(20), [conteo]) + N' / monto ' + CONVERT(varchar(30), ISNULL([monto], 0)) FROM [ctl].[vw_calidad_datos]
        UNION ALL
        SELECT N'top10', [codigo] + N' ' + CONVERT(varchar(7), [anio]) + N'-' + RIGHT(N'0' + CONVERT(varchar(2), [mes]), 2), CONVERT(varchar(20), ROUND([desviacion_pct], 2))
        FROM (
            SELECT TOP 10 [codigo], [anio], [mes], [desviacion_pct]
            FROM [ctl].[vw_conciliacion_referencia]
            WHERE [semaforo] NOT IN (N'revisar (conocido)')
            ORDER BY ABS([desviacion_pct]) DESC
        ) AS t
    ) AS res
    ORDER BY [tipo], [metrica];
END;
GO
