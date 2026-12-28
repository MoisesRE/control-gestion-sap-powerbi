/* =============================================================================
   07_cumplimiento.sql
   Objetivo : Consolidación de referencia KPI -> objetivo -> perspectiva -> total
              para cada mes de corte y alcance (GRUPO y cada unidad).
              Es la vara con la que se contrastan las medidas DAX.
   Definición oficial: acumulado del año al mes de corte.
   ============================================================================= */
USE BSC_QoriValle;
GO
/* Cumplimiento de un KPI: única definición. Se redondea a 6 decimales para que
   SQL y DAX clasifiquen igual un valor que cae justo en un límite del semáforo. */
CREATE OR ALTER FUNCTION fact.fn_Cumplimiento (@real FLOAT, @meta FLOAT, @sentido VARCHAR(8))
RETURNS FLOAT
WITH SCHEMABINDING
AS
BEGIN
    DECLARE @c FLOAT;
    IF @real IS NULL OR @meta IS NULL RETURN NULL;
    IF @meta = 0
        SET @c = CASE WHEN @sentido = 'Inverso' THEN IIF(@real <= 0, 1.0, 0.0)      -- p. ej. cero accidentes
                      ELSE CASE WHEN @real > 0 THEN 1.2 WHEN @real = 0 THEN 1.0 ELSE 0.0 END END;
    ELSE IF @sentido = 'Directo'
        SET @c = @real / @meta;
    ELSE
        SET @c = IIF(@real <= 0, 1.2, @meta / @real);
    RETURN ROUND(CASE WHEN @c > 1.2 THEN 1.2 WHEN @c < 0 THEN 0.0 ELSE @c END, 6);
END;
GO
CREATE OR ALTER PROCEDURE fact.usp_CalcularCumplimiento
AS
BEGIN
    SET NOCOUNT ON;
    DELETE fact.Cumplimiento;

    -- Componentes por alcance y mes: primero se suma entre unidades
    SELECT a.alcance, m.indicador, m.mes, SUM(m.numerador) AS num, SUM(m.denominador) AS den,
           SUM(m.meta_numerador) AS mnum, SUM(m.meta_denominador) AS mden, SUM(m.impacto_soles) AS impacto
    INTO #mes
    FROM fact.IndicadorMensual AS m
    JOIN dim.IndicadorUnidad AS iu ON iu.indicador = m.indicador AND iu.unidad = m.unidad
    CROSS APPLY (SELECT 'GRUPO' AS alcance UNION ALL SELECT m.unidad WHERE iu.se_evalua = 1) AS a
    GROUP BY a.alcance, m.indicador, m.mes;

    -- Acumulado del año al corte, según la regla de cada KPI
    WITH cortes AS (
        SELECT fecha AS corte FROM dim.Fecha WHERE en_reporte = 1 AND fecha = inicio_mes
    ), acum AS (
        SELECT c.corte, m.alcance, m.indicador, m.num, m.den, m.mnum, m.mden, m.impacto,
               ROW_NUMBER() OVER (PARTITION BY c.corte, m.alcance, m.indicador ORDER BY m.mes DESC) AS rn
        FROM cortes AS c
        JOIN #mes AS m ON m.mes BETWEEN DATEFROMPARTS(YEAR(c.corte), 1, 1) AND c.corte
    )
    SELECT a.corte, a.alcance, a.indicador,
           CASE i.regla
               WHEN 'SUMA'     THEN SUM(CONVERT(FLOAT, a.num))
               WHEN 'RATIO'    THEN CONVERT(FLOAT, SUM(a.num)) / NULLIF(SUM(a.den), 0)
               WHEN 'PROMEDIO' THEN AVG(CONVERT(FLOAT, a.num) / NULLIF(a.den, 0))
               WHEN 'ULTIMO'   THEN SUM(IIF(a.rn = 1, CONVERT(FLOAT, a.num), 0)) / NULLIF(SUM(IIF(a.rn = 1, a.den, 0)), 0)
           END AS valor_real,
           CASE i.regla
               WHEN 'SUMA'     THEN SUM(CONVERT(FLOAT, a.mnum))
               WHEN 'RATIO'    THEN CONVERT(FLOAT, SUM(a.mnum)) / NULLIF(SUM(a.mden), 0)
               WHEN 'PROMEDIO' THEN AVG(CONVERT(FLOAT, a.mnum) / NULLIF(a.mden, 0))
               WHEN 'ULTIMO'   THEN SUM(IIF(a.rn = 1, CONVERT(FLOAT, a.mnum), 0)) / NULLIF(SUM(IIF(a.rn = 1, a.mden, 0)), 0)
           END AS valor_meta,
           CASE i.impacto_regla WHEN 'SUMA' THEN SUM(a.impacto) WHEN 'PROMEDIO' THEN AVG(a.impacto) END AS impacto
    INTO #valor
    FROM acum AS a
    JOIN dim.Indicador AS i ON i.codigo = a.indicador
    GROUP BY a.corte, a.alcance, a.indicador, i.regla, i.impacto_regla;

    -- KPI con dato; el peso de lo que falta se reparte al dividir entre la suma de pesos presentes
    SELECT v.corte, v.alcance, v.indicador, i.objetivo, o.perspectiva, v.valor_real, v.valor_meta, v.impacto, c.cumpl,
           CONVERT(FLOAT, i.peso) / SUM(i.peso) OVER (PARTITION BY v.corte, v.alcance, i.objetivo) AS w
    INTO #kpi
    FROM #valor AS v
    JOIN dim.Indicador AS i ON i.codigo = v.indicador
    JOIN dim.Objetivo AS o ON o.codigo = i.objetivo
    CROSS APPLY (SELECT fact.fn_Cumplimiento(v.valor_real, v.valor_meta, i.sentido) AS cumpl) AS c
    WHERE c.cumpl IS NOT NULL;

    SELECT t.*, CONVERT(FLOAT, o.peso) / SUM(o.peso) OVER (PARTITION BY t.corte, t.alcance, t.perspectiva) AS w
    INTO #obj
    FROM (SELECT corte, alcance, perspectiva, objetivo, SUM(w * cumpl) AS cumpl, COUNT(*) AS n FROM #kpi GROUP BY corte, alcance, perspectiva, objetivo) AS t
    JOIN dim.Objetivo AS o ON o.codigo = t.objetivo;

    SELECT t.*, CONVERT(FLOAT, p.peso) / SUM(p.peso) OVER (PARTITION BY t.corte, t.alcance) AS w
    INTO #per
    FROM (SELECT corte, alcance, perspectiva, SUM(w * cumpl) AS cumpl, SUM(n) AS n FROM #obj GROUP BY corte, alcance, perspectiva) AS t
    JOIN dim.Perspectiva AS p ON p.codigo = t.perspectiva;

    INSERT fact.Cumplimiento (corte, alcance, nivel, codigo, valor_real, valor_meta, cumplimiento, estado, peso_efectivo, kpi_con_dato, impacto_soles)
    SELECT x.corte, x.alcance, x.nivel, x.codigo, x.valor_real, x.valor_meta, r.cumpl, e.codigo, x.peso, x.n, x.impacto
    FROM (
        SELECT k.corte, k.alcance, 'KPI' AS nivel, CONVERT(VARCHAR(6), k.indicador) AS codigo, k.valor_real, k.valor_meta, k.cumpl, k.w * o.w * p.w AS peso, 1 AS n, k.impacto
        FROM #kpi AS k
        JOIN #obj AS o ON o.corte = k.corte AND o.alcance = k.alcance AND o.objetivo = k.objetivo
        JOIN #per AS p ON p.corte = k.corte AND p.alcance = k.alcance AND p.perspectiva = k.perspectiva
        UNION ALL
        SELECT o.corte, o.alcance, 'OBJETIVO', o.objetivo, NULL, NULL, o.cumpl, o.w * p.w, o.n, NULL
        FROM #obj AS o JOIN #per AS p ON p.corte = o.corte AND p.alcance = o.alcance AND p.perspectiva = o.perspectiva
        UNION ALL
        SELECT corte, alcance, 'PERSPECTIVA', perspectiva, NULL, NULL, cumpl, w, n, NULL FROM #per
        UNION ALL
        SELECT corte, alcance, 'TOTAL', 'TOTAL', NULL, NULL, SUM(w * cumpl), 1, SUM(n), NULL FROM #per GROUP BY corte, alcance
    ) AS x
    CROSS APPLY (SELECT ROUND(x.cumpl, 6) AS cumpl) AS r
    JOIN dim.Estado AS e ON r.cumpl >= e.desde AND r.cumpl < e.hasta;
END;
GO
