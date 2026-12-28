-- Hallazgos de negocio del README: cada cifra sale de una de estas consultas (H1–H7).
-- Alcance: 2025 y 2026, igual que el filtro del informe. Enero de 2027 queda fuera: tiene venta y todavía no tiene costo.
-- Importes en soles. Solo lectura: usa las vistas rpt y una tabla temporal.
-- Uso: powershell -NoProfile -ExecutionPolicy Bypass -File tools/q.ps1 -Archivo docs/hallazgos.sql -MaxFilas 200
SET NOCOUNT ON;
DECLARE @pct_fijo_mixto DECIMAL(9,4) = 0.4; -- supuesto del modelo: costo mixto 40 % fijo / 60 % variable

SELECT h.[Fecha Key] / 10000 AS anio, h.[Origen Key] AS origen_key, h.[Destino Key] AS destino_key,
       h.[Agencia Key] AS agencia_key, h.[Cliente Key] AS cliente_key,
       c.[Canal Venta] AS canal, c.[Canal Agrupado] AS canal_agrupado,
       a.[Etapa] AS etapa, a.[Proceso] AS proceso,
       CAST(h.[Venta] AS FLOAT) AS venta, CAST(h.[Costo] AS FLOAT) AS costo,
       CAST(h.[Peso Venta (kg)] AS FLOAT) AS kg, CAST(h.[Peso Actividad (kg)] AS FLOAT) AS kg_actividad,
       CAST(h.[Costo] AS FLOAT) * CASE a.[Comportamiento] WHEN N'3-Costo Variable' THEN 1
            WHEN N'2-Costo Mixto' THEN 1 - @pct_fijo_mixto ELSE 0 END AS variable,
       CAST(h.[Costo] AS FLOAT) * CASE a.[Comportamiento] WHEN N'1-Costo Fijo' THEN 1
            WHEN N'2-Costo Mixto' THEN @pct_fijo_mixto ELSE 0 END AS fijo,
       CASE WHEN a.[Comportamiento] = N'2-Costo Mixto' THEN CAST(h.[Costo] AS FLOAT) ELSE 0 END AS mixto,
       CASE WHEN a.[Comportamiento] = N'4-Hundido' THEN CAST(h.[Costo] AS FLOAT) ELSE 0 END AS hundido
INTO #base
FROM rpt.vw_fact_costo_mensual AS h
INNER JOIN rpt.vw_dim_canal AS c ON c.[Canal Key] = h.[Canal Key]
INNER JOIN rpt.vw_dim_actividad AS a ON a.[Actividad Key] = h.[Actividad Key]
WHERE h.[Fecha Key] / 10000 IN (2025, 2026);
CREATE CLUSTERED COLUMNSTORE INDEX cci_base ON #base;

PRINT '== H1a. De la venta a la utilidad y punto de equilibrio (por año y total)';
WITH t AS (
    SELECT COALESCE(CAST(anio AS VARCHAR(5)), 'Total') AS periodo, SUM(venta) AS v, SUM(costo) AS c,
           SUM(variable) AS cv, SUM(fijo) AS cf, SUM(hundido) AS ch
    FROM #base GROUP BY ROLLUP (anio))
SELECT periodo, CAST(v AS DECIMAL(14,0)) AS venta, CAST(c AS DECIMAL(14,0)) AS costo, CAST(v - c AS DECIMAL(14,0)) AS utilidad,
       CAST(100 * (v - c) / NULLIF(v, 0) AS DECIMAL(9,1)) AS margen_pct,
       CAST(cv AS DECIMAL(14,0)) AS variable, CAST(v - cv AS DECIMAL(14,0)) AS contribucion,
       CAST(100 * (v - cv) / NULLIF(v, 0) AS DECIMAL(9,1)) AS contribucion_pct,
       CAST(cf AS DECIMAL(14,0)) AS fijo, CAST(100 * cf / NULLIF(cf + cv, 0) AS DECIMAL(9,1)) AS fijo_pct,
       CAST(v - cv - cf AS DECIMAL(14,0)) AS util_sin_hundido,
       CAST(100 * (v - cv - cf) / NULLIF(v, 0) AS DECIMAL(9,1)) AS margen_sin_hundido_pct,
       CAST(ch AS DECIMAL(14,0)) AS hundido, CAST(cf / NULLIF((v - cv) / NULLIF(v, 0), 0) AS DECIMAL(14,0)) AS equilibrio,
       CAST(cf / NULLIF((v - cv) / NULLIF(v, 0), 0) - v AS DECIMAL(14,0)) AS venta_faltante,
       CAST(100 * (cf / NULLIF((v - cv) / NULLIF(v, 0), 0) - v) / NULLIF(v, 0) AS DECIMAL(9,1)) AS faltante_pct,
       CAST((cf + ch) / NULLIF((v - cv) / NULLIF(v, 0), 0) AS DECIMAL(14,0)) AS equilibrio_con_hundido
FROM t ORDER BY periodo;

PRINT '== H1b. Sensibilidad del equilibrio al supuesto del costo mixto (la utilidad no cambia)';
WITH t AS (SELECT SUM(venta) AS v, SUM(variable) - (1 - @pct_fijo_mixto) * SUM(mixto) AS cv,
                  SUM(fijo) - @pct_fijo_mixto * SUM(mixto) AS cf, SUM(mixto) AS cm FROM #base)
SELECT p.pct AS pct_fijo_mixto, CAST(100 * (v - cv - (1 - p.pct) * cm) / NULLIF(v, 0) AS DECIMAL(9,1)) AS contribucion_pct,
       CAST((cf + p.pct * cm) / NULLIF((v - cv - (1 - p.pct) * cm) / NULLIF(v, 0), 0) AS DECIMAL(14,0)) AS equilibrio,
       CAST(100 * ((cf + p.pct * cm) / NULLIF((v - cv - (1 - p.pct) * cm) / NULLIF(v, 0), 0) / NULLIF(v, 0) - 1) AS DECIMAL(9,1)) AS faltante_pct
FROM t CROSS JOIN (VALUES (0.2), (0.4), (0.6)) AS p (pct) ORDER BY 1;

PRINT '== H2. Resultado por canal agrupado';
SELECT canal_agrupado, CAST(SUM(venta) AS DECIMAL(14,0)) AS venta,
       CAST(100 * SUM(venta) / NULLIF(SUM(SUM(venta)) OVER (), 0) AS DECIMAL(9,1)) AS venta_pct,
       CAST(SUM(costo) AS DECIMAL(14,0)) AS costo, CAST(SUM(venta - costo) AS DECIMAL(14,0)) AS utilidad,
       CAST(100 * SUM(venta - costo) / NULLIF(SUM(venta), 0) AS DECIMAL(9,1)) AS margen_pct,
       CAST(100 * SUM(venta - costo) / NULLIF(SUM(SUM(venta - costo)) OVER (), 0) AS DECIMAL(9,1)) AS parte_de_perdida_pct,
       CAST(SUM(venta - variable) AS DECIMAL(14,0)) AS contribucion,
       CAST(100 * SUM(venta - variable) / NULLIF(SUM(venta), 0) AS DECIMAL(9,1)) AS contribucion_pct,
       CAST(SUM(fijo) AS DECIMAL(14,0)) AS fijo,
       CAST(SUM(venta) / NULLIF(SUM(kg), 0) AS DECIMAL(9,3)) AS venta_kg, CAST(SUM(costo) / NULLIF(SUM(kg), 0) AS DECIMAL(9,3)) AS costo_kg
FROM #base GROUP BY canal_agrupado ORDER BY utilidad;

PRINT '== H3. Costo por etapa y por kilo facturado (S/ por kg, base: kilos facturados totales)';
SELECT etapa, CAST(SUM(costo) AS DECIMAL(14,0)) AS costo,
       CAST(100 * SUM(costo) / NULLIF(SUM(SUM(costo)) OVER (), 0) AS DECIMAL(9,1)) AS costo_pct,
       CAST(SUM(costo) / NULLIF((SELECT SUM(kg) FROM #base), 0) AS DECIMAL(9,3)) AS costo_por_kg_facturado,
       CAST(SUM(costo) / NULLIF((SELECT SUM(venta) FROM #base), 0) * 100 AS DECIMAL(9,1)) AS pct_de_la_venta
FROM #base WHERE etapa <> N'0-Ventas' GROUP BY etapa ORDER BY costo DESC;

PRINT '== H4a. Rutas de Transporte y Distribucion por tamaño de venta (las chicas se separan: su margen es muy volátil)';
WITH r AS (
    SELECT origen_key, destino_key, SUM(venta) AS v, SUM(costo) AS c, SUM(variable) AS cv
    FROM #base WHERE canal = N'Transporte y Distribucion' AND origen_key <> -1 AND destino_key <> -1
    GROUP BY origen_key, destino_key),
g AS (SELECT *, CASE WHEN v >= 500000 THEN '1. >= 500 mil' WHEN v >= 50000 THEN '2. 50 a 500 mil' ELSE '3. < 50 mil' END AS tamano,
             CASE WHEN v - c < 0 THEN 'pierde' ELSE 'gana' END AS resultado FROM r)
SELECT tamano, resultado, COUNT(*) AS rutas, CAST(SUM(v) AS DECIMAL(14,0)) AS venta, CAST(SUM(c) AS DECIMAL(14,0)) AS costo, CAST(SUM(v - c) AS DECIMAL(14,0)) AS utilidad
FROM g GROUP BY tamano, resultado ORDER BY tamano, resultado;

PRINT '== H4b. Las 9 rutas grandes (venta >= 500 mil) que pierden';
SELECT o.[Localidad] AS origen, d.[Localidad] AS destino, CAST(SUM(b.venta) AS DECIMAL(14,0)) AS venta, CAST(SUM(b.costo) AS DECIMAL(14,0)) AS costo,
       CAST(SUM(b.venta - b.costo) AS DECIMAL(14,0)) AS utilidad, CAST(100 * SUM(b.venta - b.costo) / NULLIF(SUM(b.venta), 0) AS DECIMAL(9,1)) AS margen_pct,
       CAST(SUM(b.venta - b.variable) AS DECIMAL(14,0)) AS contribucion,
       CAST(SUM(b.venta) / NULLIF(SUM(b.kg), 0) AS DECIMAL(9,3)) AS venta_kg, CAST(SUM(b.costo) / NULLIF(SUM(b.kg), 0) AS DECIMAL(9,3)) AS costo_kg
FROM #base AS b
INNER JOIN rpt.vw_dim_localidad AS o ON o.[Localidad Key] = b.origen_key
INNER JOIN rpt.vw_dim_localidad AS d ON d.[Localidad Key] = b.destino_key
WHERE b.canal = N'Transporte y Distribucion' AND b.origen_key <> -1 AND b.destino_key <> -1
GROUP BY o.[Localidad], d.[Localidad]
HAVING SUM(b.venta) >= 500000 AND SUM(b.venta - b.costo) < 0 ORDER BY utilidad;

PRINT '== H5a. Clientes de Transporte y Distribucion con venta >= 500 mil: los 5 de mayor pérdida';
SELECT TOP (5) k.[Cliente] AS cliente, CAST(SUM(b.venta) AS DECIMAL(14,0)) AS venta, CAST(SUM(b.costo) AS DECIMAL(14,0)) AS costo,
       CAST(SUM(b.venta - b.costo) AS DECIMAL(14,0)) AS utilidad, CAST(100 * SUM(b.venta - b.costo) / NULLIF(SUM(b.venta), 0) AS DECIMAL(9,1)) AS margen_pct,
       CAST(SUM(b.variable) AS DECIMAL(14,0)) AS variable, CAST(SUM(b.venta - b.variable) AS DECIMAL(14,0)) AS contribucion, CAST(SUM(b.fijo) AS DECIMAL(14,0)) AS fijo,
       CAST(SUM(b.kg) AS DECIMAL(14,0)) AS kg,
       CAST(SUM(b.venta) / NULLIF(SUM(b.kg), 0) AS DECIMAL(9,3)) AS venta_kg, CAST(SUM(b.costo) / NULLIF(SUM(b.kg), 0) AS DECIMAL(9,3)) AS costo_kg
FROM #base AS b INNER JOIN rpt.vw_dim_cliente AS k ON k.[Cliente Key] = b.cliente_key
WHERE b.canal = N'Transporte y Distribucion' GROUP BY k.[Cliente] HAVING SUM(b.venta) >= 500000 ORDER BY utilidad;

PRINT '== H5b. Cliente 2777: rutas y etapas que explican su resultado (canal Transporte y Distribucion)';
SELECT TOP (5) o.[Localidad] AS origen, d.[Localidad] AS destino, CAST(SUM(b.venta) AS DECIMAL(14,0)) AS venta, CAST(SUM(b.costo) AS DECIMAL(14,0)) AS costo,
       CAST(SUM(b.venta - b.costo) AS DECIMAL(14,0)) AS utilidad
FROM #base AS b INNER JOIN rpt.vw_dim_cliente AS k ON k.[Cliente Key] = b.cliente_key
INNER JOIN rpt.vw_dim_localidad AS o ON o.[Localidad Key] = b.origen_key
INNER JOIN rpt.vw_dim_localidad AS d ON d.[Localidad Key] = b.destino_key
WHERE b.canal = N'Transporte y Distribucion' AND k.[Cliente] = N'Cliente 2777' GROUP BY o.[Localidad], d.[Localidad] ORDER BY utilidad;
SELECT b.etapa, CAST(SUM(b.costo) AS DECIMAL(14,0)) AS costo, CAST(SUM(b.kg_actividad) AS BIGINT) AS kg_actividad,
       CAST(SUM(CASE WHEN b.anio = 2025 THEN b.venta - b.costo END) AS DECIMAL(14,0)) AS util_2025,
       CAST(SUM(CASE WHEN b.anio = 2026 THEN b.venta - b.costo END) AS DECIMAL(14,0)) AS util_2026
FROM #base AS b INNER JOIN rpt.vw_dim_cliente AS k ON k.[Cliente Key] = b.cliente_key
WHERE b.canal = N'Transporte y Distribucion' AND k.[Cliente] = N'Cliente 2777' GROUP BY b.etapa ORDER BY costo DESC;

PRINT '== H5c. Cliente 2777: alza de tarifa para cubrir su costo variable y su costo total, y efecto en la utilidad de la empresa (mismo volumen)';
WITH t AS (SELECT SUM(b.venta) AS v, SUM(b.costo) AS c, SUM(b.variable) AS cv
           FROM #base AS b INNER JOIN rpt.vw_dim_cliente AS k ON k.[Cliente Key] = b.cliente_key
           WHERE b.canal = N'Transporte y Distribucion' AND k.[Cliente] = N'Cliente 2777'),
e AS (SELECT SUM(venta - costo) AS u, SUM(CASE WHEN canal = N'Transporte y Distribucion' THEN kg END) AS kg_canal,
             SUM(CASE WHEN canal = N'Transporte y Distribucion' THEN venta END) AS v_canal FROM #base)
SELECT CAST(100 * (cv / NULLIF(v, 0) - 1) AS DECIMAL(9,1)) AS alza_cubre_variable_pct, CAST(100 * (c / NULLIF(v, 0) - 1) AS DECIMAL(9,1)) AS alza_cubre_total_pct,
       CAST(cv - v AS DECIMAL(14,0)) AS mejora_si_cubre_variable, CAST(u AS DECIMAL(14,0)) AS utilidad_empresa,
       CAST(u + cv - v AS DECIMAL(14,0)) AS utilidad_empresa_con_alza, CAST(100 * v / NULLIF(v_canal, 0) AS DECIMAL(9,1)) AS venta_del_canal_pct
FROM t CROSS JOIN e;

PRINT '== H6a. Agencias (canal Agencias) por resultado, separando las de venta menor a 200 mil';
WITH g AS (
    SELECT agencia_key, SUM(venta) AS v, SUM(costo) AS c FROM #base WHERE canal = N'Agencias' AND agencia_key <> -1 GROUP BY agencia_key)
SELECT CASE WHEN v >= 200000 THEN '1. >= 200 mil' ELSE '2. < 200 mil' END AS tamano, CASE WHEN v - c < 0 THEN 'pierde' ELSE 'gana' END AS resultado,
       COUNT(*) AS agencias, CAST(SUM(v) AS DECIMAL(14,0)) AS venta, CAST(SUM(c) AS DECIMAL(14,0)) AS costo, CAST(SUM(v - c) AS DECIMAL(14,0)) AS utilidad
FROM g WHERE v <> 0 OR c <> 0
GROUP BY CASE WHEN v >= 200000 THEN '1. >= 200 mil' ELSE '2. < 200 mil' END, CASE WHEN v - c < 0 THEN 'pierde' ELSE 'gana' END ORDER BY 1, 2;

PRINT '== H6b. Agencias con venta >= 200 mil: las 5 de mayor pérdida y su costo propio (Agencia | Cedis + Apoyo Directo)';
SELECT TOP (5) g.[Agencia] AS agencia, CAST(SUM(b.venta) AS DECIMAL(14,0)) AS venta, CAST(SUM(b.costo) AS DECIMAL(14,0)) AS costo,
       CAST(SUM(b.venta - b.costo) AS DECIMAL(14,0)) AS utilidad, CAST(100 * SUM(b.venta - b.costo) / NULLIF(SUM(b.venta), 0) AS DECIMAL(9,1)) AS margen_pct,
       CAST(SUM(b.venta - b.variable) AS DECIMAL(14,0)) AS contribucion,
       CAST(SUM(CASE WHEN b.etapa IN (N'6-Agencia | Cedis', N'9-Apoyo Directo') THEN b.costo ELSE 0 END) AS DECIMAL(14,0)) AS costo_agencia_soporte
FROM #base AS b INNER JOIN rpt.vw_dim_agencia AS g ON g.[Agencia Key] = b.agencia_key
WHERE b.canal = N'Agencias' AND b.agencia_key <> -1 GROUP BY g.[Agencia] HAVING SUM(b.venta) >= 200000 ORDER BY utilidad;

PRINT '== H7a. 2026 frente a 2025: volumen, tarifa y costo por kilo';
WITH t AS (SELECT anio, SUM(venta) AS v, SUM(costo) AS c, SUM(kg) AS kg, SUM(venta) / NULLIF(SUM(kg), 0) AS vk, SUM(costo) / NULLIF(SUM(kg), 0) AS ck
           FROM #base GROUP BY anio)
SELECT CAST(100 * (b.v / NULLIF(a.v, 0) - 1) AS DECIMAL(9,1)) AS venta_var, CAST(100 * (b.c / NULLIF(a.c, 0) - 1) AS DECIMAL(9,1)) AS costo_var,
       CAST(100 * (b.kg / NULLIF(a.kg, 0) - 1) AS DECIMAL(9,1)) AS kg_var,
       CAST(a.vk AS DECIMAL(9,3)) AS venta_kg_2025, CAST(b.vk AS DECIMAL(9,3)) AS venta_kg_2026, CAST(100 * (b.vk / NULLIF(a.vk, 0) - 1) AS DECIMAL(9,1)) AS venta_kg_var,
       CAST(a.ck AS DECIMAL(9,3)) AS costo_kg_2025, CAST(b.ck AS DECIMAL(9,3)) AS costo_kg_2026, CAST(100 * (b.ck / NULLIF(a.ck, 0) - 1) AS DECIMAL(9,1)) AS costo_kg_var
FROM t AS a INNER JOIN t AS b ON a.anio = 2025 AND b.anio = 2026;

PRINT '== H7b. Costo hundido por proceso';
SELECT proceso, CAST(SUM(hundido) AS DECIMAL(14,0)) AS hundido, CAST(100 * SUM(hundido) / NULLIF(SUM(SUM(hundido)) OVER (), 0) AS DECIMAL(9,1)) AS hundido_pct,
       CAST(SUM(CASE WHEN anio = 2025 THEN hundido END) AS DECIMAL(14,0)) AS y2025, CAST(SUM(CASE WHEN anio = 2026 THEN hundido END) AS DECIMAL(14,0)) AS y2026
FROM #base WHERE hundido <> 0 GROUP BY proceso ORDER BY hundido DESC;

DROP TABLE #base;
