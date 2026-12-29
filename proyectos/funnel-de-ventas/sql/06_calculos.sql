/* =============================================================================
   06_calculos.sql
   Objetivo : Hechos que no se registran, se calculan: foto mensual, servicios por
              cliente y mes, y conversión observada por etapa.
   Reglas   : docs/supuestos.md §2 (lectura), §3 (cartera) y §4 (conversión).
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
/* Foto del funnel a cada fin de mes. Cada foto usa solo lo que se sabía ese día:
   - etapa: la más avanzada con fecha en la foto o antes (los códigos A a G siguen el orden de las etapas);
   - última fecha: la más reciente, aunque las fechas estén fuera de orden;
   - estado: el del último cambio. Pausar o reactivar no cambia la última fecha de etapa. */
CREATE OR ALTER PROCEDURE fact.usp_CalcularFotos
AS
BEGIN
    SET NOCOUNT ON;
    INSERT fact.FotoMensual (foto, oportunidad, estado, etapa, ultima_fecha_etapa, dias_sin_mover, situacion, aprobada_en_plazo, en_base_conversion)
    SELECT f.fecha, o.codigo, e.estado, m.etapa, m.ultima, d.dias, s.situacion,
           CASE WHEN l.limite <= p.fecha_corte THEN IIF(a.fecha IS NULL, 0, 1) END,
           IIF(l.limite <= p.fecha_corte AND s.situacion = 'Vigente', 1, 0)
    FROM dim.Parametro AS p
    JOIN dim.Fecha AS f ON f.en_periodo = 1 AND f.fecha = f.fin_mes
    JOIN fact.Oportunidad AS o ON o.fecha_creacion <= f.fecha
    CROSS APPLY (SELECT EOMONTH(f.fecha, p.plazo_meses) AS limite) AS l
    CROSS APPLY (SELECT TOP (1) c.estado FROM fact.CambioEstado AS c WHERE c.oportunidad = o.codigo AND c.fecha <= f.fecha ORDER BY c.fecha DESC) AS e
    CROSS APPLY (SELECT MAX(x.etapa) AS etapa, MAX(x.fecha) AS ultima FROM fact.MovimientoEtapa AS x WHERE x.oportunidad = o.codigo AND x.fecha <= f.fecha) AS m
    CROSS APPLY (SELECT DATEDIFF(DAY, m.ultima, f.fecha) AS dias) AS d
    CROSS APPLY (SELECT CASE WHEN e.estado = 'PRO' THEN dim.fn_Situacion(d.dias, p.umbral_dias) END AS situacion) AS s
    OUTER APPLY (SELECT MIN(c.fecha) AS fecha FROM fact.CambioEstado AS c
                 WHERE c.oportunidad = o.codigo AND c.estado = 'APR' AND c.fecha > f.fecha AND c.fecha <= l.limite) AS a;
END;
GO
/* Un servicio se brinda en el mes si su contrato sigue activo el último día de ese mes */
CREATE OR ALTER PROCEDURE fact.usp_CalcularCartera
AS
BEGIN
    SET NOCOUNT ON;
    INSERT fact.ServicioClienteMes (fin_mes, cliente, servicio, brindado)
    SELECT f.fecha, c.codigo, a.servicio,
           IIF(EXISTS (SELECT 1 FROM fact.Contrato AS k WHERE k.cliente = c.codigo AND k.servicio = a.servicio
                       AND k.fecha_inicio <= f.fecha AND (k.fecha_fin IS NULL OR k.fecha_fin >= f.fecha)), 1, 0)
    FROM dim.Fecha AS f
    CROSS JOIN dim.Cliente AS c
    JOIN dim.ServicioSegmento AS a ON a.segmento = c.segmento AND a.aplica = 1
    WHERE f.en_periodo = 1 AND f.fecha = f.fin_mes;
END;
GO
/* Conversión observada: casos convertidos / casos, por número de ventas.
   Desde la última etapa hacia atrás, si un tramo no reúne la muestra mínima de ventas
   distintas se une a la etapa anterior, y todas las del tramo usan la tasa conjunta. */
CREATE OR ALTER PROCEDURE fact.usp_CalcularConversion
AS
BEGIN
    SET NOCOUNT ON;
    WITH base AS (
        SELECT e.orden, f.oportunidad, CONVERT(INT, f.aprobada_en_plazo) AS convertida
        FROM fact.FotoMensual AS f JOIN dim.Etapa AS e ON e.codigo = f.etapa
        WHERE f.en_base_conversion = 1
    ), tramos AS (                             -- todos los tramos posibles de etapas seguidas
        SELECT d.orden AS desde, h.orden AS hasta, COUNT(DISTINCT b.oportunidad) AS ventas, COUNT(b.oportunidad) AS casos, ISNULL(SUM(b.convertida), 0) AS convertidos
        FROM dim.Etapa AS d
        JOIN dim.Etapa AS h ON h.orden >= d.orden AND h.abierta = 1
        LEFT JOIN base AS b ON b.orden BETWEEN d.orden AND h.orden
        WHERE d.abierta = 1
        GROUP BY d.orden, h.orden
    ), elegidos AS (                           -- para cada final, el tramo más corto que alcanza la muestra
        SELECT t.hasta, ISNULL(MAX(IIF(t.ventas >= p.muestra_minima, t.desde, NULL)), 1) AS desde
        FROM tramos AS t CROSS JOIN dim.Parametro AS p GROUP BY t.hasta
    ), grupos AS (
        SELECT x.desde, x.hasta FROM elegidos AS x WHERE x.hasta = (SELECT MAX(orden) FROM dim.Etapa WHERE abierta = 1)
        UNION ALL
        SELECT x.desde, x.hasta FROM grupos AS g JOIN elegidos AS x ON x.hasta = g.desde - 1
    )
    INSERT fact.ConversionEtapa (etapa, ventas_distintas, casos, convertidos, grupo_desde, grupo_hasta, grupo_ventas, grupo_casos, grupo_convertidos)
    SELECT e.codigo, propia.ventas, propia.casos, propia.convertidos, ed.codigo, eh.codigo, junta.ventas, junta.casos, junta.convertidos
    FROM dim.Etapa AS e
    JOIN grupos AS g ON e.orden BETWEEN g.desde AND g.hasta
    JOIN dim.Etapa AS ed ON ed.orden = g.desde
    JOIN dim.Etapa AS eh ON eh.orden = g.hasta
    JOIN tramos AS propia ON propia.desde = e.orden AND propia.hasta = e.orden
    JOIN tramos AS junta ON junta.desde = g.desde AND junta.hasta = g.hasta;
END;
GO
