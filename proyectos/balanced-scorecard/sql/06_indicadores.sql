/* =============================================================================
   06_indicadores.sql
   Objetivo : Calcular los 45 KPI por mes y unidad.
     1. KPI financieros, de mercado y de planta: desde los hechos base.
     2. KPI medidos en otros sistemas: pasan tal cual.
     3. Metas: del presupuesto (FIN-01, 02, 04, 05 y 06) o de fact.Meta. En los
        ratios, meta × denominador real, para poder sumar metas entre unidades.
     4. Impacto en S/: solo los 13 KPI con efecto económico calculable.
   ============================================================================= */
USE BSC_QoriValle;
GO
CREATE OR ALTER PROCEDURE fact.usp_CalcularIndicadores
AS
BEGIN
    SET NOCOUNT ON;

    SELECT r.mes, r.unidad,
           r.ventas_netas AS v, p.ventas_netas AS vp, r.margen_bruto AS mb, p.margen_bruto AS mbp,
           r.gasto_operativo AS g, p.gasto_operativo AS gp, r.ebitda AS e, p.ebitda AS ep, r.costo_ventas AS cv,
           COALESCE(a.ventas_netas, h.ventas_netas) AS vaa,
           CONVERT(FLOAT, p.margen_bruto) / NULLIF(p.ventas_netas, 0) AS mbp_pct
    INTO #res
    FROM fact.Resultado AS r
    JOIN fact.Resultado AS p ON p.mes = r.mes AND p.unidad = r.unidad AND p.escenario = 'PPTO'
    LEFT JOIN fact.Resultado AS a ON a.mes = DATEADD(YEAR, -1, r.mes) AND a.unidad = r.unidad AND a.escenario = 'REAL'
    LEFT JOIN fact.VentaHistorica AS h ON h.mes = DATEADD(YEAR, -1, r.mes) AND h.unidad = r.unidad
    WHERE r.escenario = 'REAL';

    CREATE TABLE #kpi (mes DATE, indicador CHAR(6) COLLATE DATABASE_DEFAULT, unidad CHAR(3) COLLATE DATABASE_DEFAULT,
                       num DECIMAL(19,4) NOT NULL, den DECIMAL(19,4) NULL, mnum DECIMAL(19,4) NULL, mden DECIMAL(19,4) NULL);

    -- 1a. KPI cuya meta es el presupuesto
    INSERT #kpi
    SELECT r.mes, k.indicador, r.unidad, k.num, k.den, k.mnum, k.mden
    FROM #res AS r
    CROSS APPLY (VALUES
        ('FIN-01', r.v,          NULL,  r.vp,          NULL),
        ('FIN-02', r.v - r.vaa,  r.vaa, r.vp - r.vaa,  r.vaa),
        ('FIN-04', r.mb,         r.v,   r.mbp,         r.vp),
        ('FIN-05', r.e,          r.v,   r.ep,          r.vp),
        ('FIN-06', r.g,          r.v,   r.gp,          r.vp)) AS k (indicador, num, den, mnum, mden)
    JOIN dim.IndicadorUnidad AS iu ON iu.indicador = k.indicador AND iu.unidad = r.unidad;

    -- 1b. KPI calculados con meta propia
    INSERT #kpi (mes, indicador, unidad, num, den)
    SELECT r.mes, k.indicador, r.unidad, k.num, k.den
    FROM #res AS r
    JOIN fact.VentaApertura  AS a ON a.mes = r.mes AND a.unidad = r.unidad
    JOIN fact.CapitalTrabajo AS c ON c.mes = r.mes AND c.unidad = r.unidad
    JOIN fact.Operacion      AS o ON o.mes = r.mes AND o.unidad = r.unidad
    CROSS APPLY (VALUES
        ('FIN-03', a.ventas_productos_nuevos,                     NULL),
        ('FIN-07', c.cxc_final * 30,                              r.v),
        ('FIN-08', c.inventario_final * 30,                       r.cv),
        ('FIN-09', c.cxp_final * 30,                              r.cv),
        ('CLI-05', a.ventas_top10,                                r.v),
        ('CLI-06', a.ventas_canales_nuevos,                       NULL),
        ('CLI-07', a.ventas_exportacion,                          NULL),
        ('CLI-09', a.ventas_exportacion - a.costo_exportacion,    a.ventas_exportacion),
        ('CLI-10', r.v - a.ventas_exportacion,                    a.mercado_nacional),
        ('PRO-02', o.costo_produccion,                            o.produccion_cajas),
        ('PRO-03', o.merma_ton,                                   o.produccion_ton + o.merma_ton),
        ('PRO-06', c.cxc_vencida,                                 c.cxc_final),
        ('PRO-07', o.horas_estandar,                              o.horas_planificadas),
        ('PRO-08', o.produccion_cajas,                            o.capacidad_cajas),
        ('PRO-09', o.produccion_cajas,                            o.horas_hombre),
        ('PRO-11', r.v - ABS(r.v - a.forecast_ventas),            r.v),
        ('APR-10', o.energia_kwh,                                 o.produccion_ton),
        ('APR-11', o.residuos_reciclados_ton,                     o.residuos_ton),
        ('APR-12', o.agua_m3,                                     o.produccion_ton)) AS k (indicador, num, den);

    INSERT #kpi (mes, indicador, unidad, num, den)
    SELECT mes, 'PRO-10', unidad, ABS(g - gp), gp FROM #res;

    -- 2. KPI medidos
    INSERT #kpi (mes, indicador, unidad, num, den)
    SELECT mes, indicador, unidad, numerador, denominador FROM fact.IndicadorMedido;

    -- 3 y 4. Metas e impacto.
    INSERT fact.IndicadorMensual (mes, indicador, unidad, numerador, denominador, meta_numerador, meta_denominador, impacto_soles)
    SELECT k.mes, k.indicador, k.unidad, k.num, k.den, x.mnum, x.mden,
           CASE k.indicador
               WHEN 'FIN-01' THEN (r.v - r.vp) * r.mbp_pct
               WHEN 'FIN-04' THEN r.mb - r.mbp_pct * r.v
               WHEN 'FIN-06' THEN r.gp - r.g
               WHEN 'FIN-03' THEN (k.num - x.mnum) * r.mbp_pct
               WHEN 'CLI-06' THEN (k.num - x.mnum) * r.mbp_pct
               WHEN 'CLI-07' THEN (k.num - x.mnum) * r.mbp_pct
               WHEN 'APR-07' THEN k.num - x.mnum
               WHEN 'PRO-02' THEN x.mnum - k.num
               WHEN 'PRO-03' THEN (x.mnum - k.num) * o.costo_produccion / o.produccion_ton
               WHEN 'PRO-06' THEN x.mnum - k.num
               WHEN 'FIN-07' THEN (x.mnum - k.num) / 30
               WHEN 'FIN-08' THEN (x.mnum - k.num) / 30
               WHEN 'FIN-09' THEN (k.num - x.mnum) / 30
           END
    FROM #kpi AS k
    JOIN dim.Indicador AS i ON i.codigo = k.indicador
    JOIN #res AS r ON r.mes = k.mes AND r.unidad = k.unidad
    LEFT JOIN fact.Operacion AS o ON o.mes = k.mes AND o.unidad = k.unidad
    LEFT JOIN fact.Meta AS m ON m.mes = k.mes AND m.indicador = k.indicador AND m.unidad = k.unidad
    -- Si falta la meta de un KPI, meta_numerador es NULL y la restricción NOT NULL detiene la carga
    CROSS APPLY (SELECT CONVERT(DECIMAL(23,8), IIF(i.origen_meta = 'Presupuesto', k.mnum, CONVERT(DECIMAL(23,8), m.meta * ISNULL(k.den, 1)))) AS mnum,
                        IIF(i.origen_meta = 'Presupuesto', k.mden, k.den) AS mden) AS x;
END;
GO
