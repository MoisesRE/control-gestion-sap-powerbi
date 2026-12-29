/* =============================================================================
   07_vistas_rpt.sql
   Objetivo : Contrato con Power BI y la web.
   Nota     : Los importes y las tasas salen como FLOAT para que DAX divida sin
              perder precisión. Las marcas técnicas de fact.Oportunidad NO se
              exponen: los errores de registro se detectan aquí con reglas.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
CREATE OR ALTER VIEW rpt.Parametro AS
SELECT empresa, fecha_corte, inicio_periodo, umbral_dias, plazo_meses, muestra_minima, minimo_aprobadas,
       CONVERT(FLOAT, cobertura_alta) AS cobertura_alta, CONVERT(FLOAT, cobertura_baja) AS cobertura_baja
FROM dim.Parametro;
GO
CREATE OR ALTER VIEW rpt.Fecha AS
SELECT fecha, anio, mes, mes_nombre, mes_corto, trimestre, inicio_mes, fin_mes, anio_mes, en_periodo FROM dim.Fecha;
GO
CREATE OR ALTER VIEW rpt.Etapa AS
SELECT codigo AS etapa, nombre AS etapa_nombre, CONVERT(FLOAT, probabilidad) AS probabilidad, orden, abierta FROM dim.Etapa;
GO
CREATE OR ALTER VIEW rpt.Estado AS
SELECT codigo AS estado, nombre AS estado_nombre, orden FROM dim.Estado;
GO
CREATE OR ALTER VIEW rpt.Servicio AS
SELECT codigo AS servicio, nombre AS servicio_nombre, CONVERT(FLOAT, valor_minimo) AS valor_minimo, CONVERT(FLOAT, valor_maximo) AS valor_maximo, orden FROM dim.Servicio;
GO
CREATE OR ALTER VIEW rpt.Ejecutivo AS
SELECT codigo AS ejecutivo, nombre AS ejecutivo_nombre, asignado FROM dim.Ejecutivo;
GO
CREATE OR ALTER VIEW rpt.MotivoPerdida AS
SELECT codigo AS motivo_perdida, nombre AS motivo_nombre, orden FROM dim.MotivoPerdida;
GO
CREATE OR ALTER VIEW rpt.MetaCartera AS
SELECT codigo, nombre, CONVERT(FLOAT, meta) AS meta, orden FROM dim.MetaCartera;
GO
CREATE OR ALTER VIEW rpt.Cliente AS
SELECT c.codigo AS cliente, c.nombre AS cliente_nombre, s.codigo AS segmento, s.nombre AS segmento_nombre, s.orden AS segmento_orden,
       p.nombre AS prioridad, p.orden AS prioridad_orden, p.peso AS prioridad_peso, c.contacto, c.contacto_cargo
FROM dim.Cliente AS c
JOIN dim.Segmento AS s ON s.codigo = c.segmento
JOIN dim.Prioridad AS p ON p.codigo = c.prioridad;
GO
/* Una fila por par de etapas registradas y seguidas, en el corte o antes. La última etapa de cada venta no tiene siguiente */
CREATE OR ALTER VIEW rpt.MovimientoEtapa AS
SELECT x.oportunidad, x.etapa, x.fecha, x.etapa_siguiente, x.fecha_siguiente,
       IIF(x.fecha_siguiente >= x.fecha, DATEDIFF(DAY, x.fecha, x.fecha_siguiente), NULL) AS dias_en_etapa,
       CONVERT(BIT, IIF(x.fecha_siguiente < x.fecha, 1, 0)) AS par_fuera_de_orden
FROM (SELECT m.oportunidad, m.etapa, m.fecha, LEAD(m.etapa) OVER (PARTITION BY m.oportunidad ORDER BY m.etapa) AS etapa_siguiente,
             LEAD(m.fecha) OVER (PARTITION BY m.oportunidad ORDER BY m.etapa) AS fecha_siguiente
      FROM fact.MovimientoEtapa AS m CROSS JOIN dim.Parametro AS p WHERE m.fecha <= p.fecha_corte) AS x;
GO
/* Una fila por venta, leída en la fecha de corte desde sus movimientos (no desde la foto) */
CREATE OR ALTER VIEW rpt.Oportunidad AS
WITH lectura AS (
    SELECT o.codigo, m.etapa, m.ultima, DATEDIFF(DAY, m.ultima, p.fecha_corte) AS dias, p.umbral_dias, e.estado, e.fecha AS fecha_estado,
           CONVERT(FLOAT, o.valor_anual) AS v, n.posteriores
    FROM fact.Oportunidad AS o
    CROSS JOIN dim.Parametro AS p
    CROSS APPLY (SELECT MAX(x.etapa) AS etapa, MAX(x.fecha) AS ultima FROM fact.MovimientoEtapa AS x WHERE x.oportunidad = o.codigo AND x.fecha <= p.fecha_corte) AS m
    CROSS APPLY (SELECT COUNT(*) AS posteriores FROM fact.MovimientoEtapa AS x WHERE x.oportunidad = o.codigo AND x.fecha > p.fecha_corte) AS n
    CROSS APPLY (SELECT TOP (1) c.estado, c.fecha FROM fact.CambioEstado AS c WHERE c.oportunidad = o.codigo AND c.fecha <= p.fecha_corte ORDER BY c.fecha DESC) AS e
), forecast AS (
    SELECT l.*, s.situacion, CONVERT(FLOAT, t.probabilidad) AS p, IIF(s.situacion = 'Vigente', k.tasa, NULL) AS c
    FROM lectura AS l
    JOIN dim.Etapa AS t ON t.codigo = l.etapa
    LEFT JOIN fact.ConversionEtapa AS k ON k.etapa = l.etapa
    CROSS APPLY (SELECT CASE WHEN l.estado = 'PRO' THEN dim.fn_Situacion(l.dias, l.umbral_dias) END AS situacion) AS s
)
SELECT o.codigo AS oportunidad, o.cliente, o.servicio, o.ejecutivo, o.fecha_creacion, r.estado, r.fecha_estado, r.etapa, r.ultima AS ultima_fecha_etapa,
       r.dias AS dias_sin_mover, r.situacion, CONVERT(FLOAT, o.valor_mensual) AS valor_mensual, r.v AS valor_anual,
       IIF(r.estado = 'PRO', r.p, NULL) AS probabilidad, r.c AS conversion_observada,
       IIF(r.estado = 'PRO', r.v * r.p, 0) AS declarado,                       -- paso 1
       IIF(r.situacion = 'Estancada', -r.v * r.p, 0) AS estancado,             -- paso 2 (resta)
       IIF(r.situacion = 'Vigente', r.v * (r.c - r.p), 0) AS ajuste,           -- paso 3 (suma o resta)
       IIF(r.situacion = 'Vigente', r.v * r.c, 0) AS creible,                  -- paso 4
       IIF(r.estado = 'APR', r.v, 0) AS ganado,
       IIF(EXISTS (SELECT 1 FROM fact.Contrato AS k WHERE k.cliente = o.cliente AND k.fecha_inicio <= o.fecha_creacion
                   AND (k.fecha_fin IS NULL OR k.fecha_fin >= o.fecha_creacion)), N'Venta cruzada', N'Cliente nuevo') AS tipo_venta,
       o.motivo_perdida,
       CONVERT(BIT, IIF(o.valor_mensual IS NULL, 1, 0)) AS sin_valor,
       CONVERT(BIT, IIF(j.asignado = 0, 1, 0)) AS sin_responsable,
       CONVERT(BIT, IIF(EXISTS (SELECT 1 FROM rpt.MovimientoEtapa AS m WHERE m.oportunidad = o.codigo AND m.par_fuera_de_orden = 1), 1, 0)) AS fuera_de_orden,
       CONVERT(BIT, IIF(r.posteriores > 0, 1, 0)) AS fecha_despues_del_corte,
       CONVERT(BIT, IIF(r.estado = 'APR' AND r.etapa IN ('A', 'B'), 1, 0)) AS aprobada_sin_avance
FROM fact.Oportunidad AS o
JOIN forecast AS r ON r.codigo = o.codigo
JOIN dim.Ejecutivo AS j ON j.codigo = o.ejecutivo;
GO
CREATE OR ALTER VIEW rpt.CambioEstado AS
SELECT oportunidad, fecha, estado FROM fact.CambioEstado;
GO
/* Foto de cada fin de mes con los dos cálculos. El creíble usa las tasas del corte: en fotos antiguas es solo un contraste */
CREATE OR ALTER VIEW rpt.FotoMensual AS
SELECT f.foto, f.oportunidad, f.estado, f.etapa, f.dias_sin_mover, f.situacion, f.aprobada_en_plazo, f.en_base_conversion,
       CONVERT(FLOAT, o.valor_anual) AS valor_anual,
       IIF(f.estado = 'PRO', CONVERT(FLOAT, o.valor_anual) * CONVERT(FLOAT, e.probabilidad), 0) AS declarado,
       IIF(f.situacion = 'Vigente', CONVERT(FLOAT, o.valor_anual) * k.tasa, 0) AS creible
FROM fact.FotoMensual AS f
JOIN fact.Oportunidad AS o ON o.codigo = f.oportunidad
JOIN dim.Etapa AS e ON e.codigo = f.etapa
LEFT JOIN fact.ConversionEtapa AS k ON k.etapa = f.etapa;
GO
/* El funnel por etapa: llegadas, paso a la siguiente, días y conversión observada */
CREATE OR ALTER VIEW rpt.FunnelEtapa AS
WITH llegadas AS (
    SELECT m.etapa, COUNT(*) AS llegaron, SUM(IIF(m.etapa_siguiente IS NULL, 0, 1)) AS pasaron, SUM(CONVERT(INT, m.par_fuera_de_orden)) AS pares_fuera_de_orden
    FROM rpt.MovimientoEtapa AS m GROUP BY m.etapa
), medianas AS (
    SELECT DISTINCT etapa, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY dias_en_etapa) OVER (PARTITION BY etapa) AS dias
    FROM rpt.MovimientoEtapa WHERE dias_en_etapa IS NOT NULL
)
SELECT e.codigo AS etapa, e.nombre AS etapa_nombre, e.orden, CONVERT(FLOAT, e.probabilidad) AS probabilidad, l.llegaron, l.pasaron,
       IIF(e.abierta = 1, CONVERT(FLOAT, l.pasaron) / l.llegaron, NULL) AS conversion_etapa, n.dias AS dias_mediana, l.pares_fuera_de_orden,
       k.ventas_distintas AS observada_ventas, k.casos AS observada_casos, k.convertidos AS observada_convertidos, k.tasa AS observada_tasa,
       IIF(k.grupo_desde = k.grupo_hasta, k.grupo_desde, CONCAT(k.grupo_desde, '-', k.grupo_hasta)) AS observada_grupo
FROM dim.Etapa AS e
LEFT JOIN llegadas AS l ON l.etapa = e.codigo
LEFT JOIN medianas AS n ON n.etapa = e.codigo
LEFT JOIN fact.ConversionEtapa AS k ON k.etapa = e.codigo;
GO
CREATE OR ALTER VIEW rpt.ForecastCascada AS      -- los cuatro pasos de docs/supuestos.md §4, en orden fijo
SELECT v.orden, v.concepto, v.tipo, v.importe
FROM (SELECT SUM(declarado) AS d, SUM(estancado) AS e, SUM(ajuste) AS a, SUM(creible) AS c FROM rpt.Oportunidad) AS s
CROSS APPLY (VALUES (1, N'Forecast declarado', N'Total', s.d), (2, N'Estancado', N'Variación', s.e),
                    (3, N'Ajuste por conversión', N'Variación', s.a), (4, N'Forecast creíble', N'Total', s.c)) AS v (orden, concepto, tipo, importe);
GO
CREATE OR ALTER VIEW rpt.ServicioClienteMes AS
SELECT fin_mes, cliente, servicio, CONVERT(INT, brindado) AS brindado, 1 AS aplicable FROM fact.ServicioClienteMes;
GO
CREATE OR ALTER VIEW rpt.CarteraCliente AS       -- la cartera de cada cliente en el corte
SELECT c.codigo AS cliente, x.aplicables, x.brindados, x.aplicables - x.brindados AS brecha, y.cobertura,
       CASE WHEN y.cobertura < p.cobertura_alta THEN 'Alta' WHEN y.cobertura <= p.cobertura_baja THEN 'Media' ELSE 'Baja' END AS oportunidad_nivel,
       (x.aplicables - x.brindados) * r.peso AS puntaje
FROM dim.Cliente AS c
JOIN dim.Prioridad AS r ON r.codigo = c.prioridad
CROSS JOIN dim.Parametro AS p
CROSS APPLY (SELECT COUNT(*) AS aplicables, SUM(CONVERT(INT, s.brindado)) AS brindados FROM fact.ServicioClienteMes AS s WHERE s.cliente = c.codigo AND s.fin_mes = p.fecha_corte) AS x
CROSS APPLY (SELECT CONVERT(FLOAT, x.brindados) / x.aplicables AS cobertura) AS y;
GO
CREATE OR ALTER VIEW rpt.ValorTipico AS          -- valor anual típico de cada servicio
WITH ventas AS (
    SELECT servicio, IIF(estado = 'APR', 1, 0) AS aprobada, CONVERT(FLOAT, valor_anual) AS v FROM fact.Oportunidad WHERE valor_mensual IS NOT NULL
), medianas AS (
    SELECT DISTINCT servicio, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY v) OVER (PARTITION BY servicio) AS todas,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY IIF(aprobada = 1, v, NULL)) OVER (PARTITION BY servicio) AS solo_aprobadas,
           SUM(aprobada) OVER (PARTITION BY servicio) AS aprobadas
    FROM ventas
)
SELECT m.servicio, m.aprobadas, IIF(m.aprobadas >= p.minimo_aprobadas, N'Aprobadas', N'Todas con valor') AS base,
       IIF(m.aprobadas >= p.minimo_aprobadas, m.solo_aprobadas, m.todas) AS valor_tipico
FROM medianas AS m CROSS JOIN dim.Parametro AS p;
GO
/* Servicios aplicables que un cliente activo no tiene, sin los que ya están en el funnel.
   Tampoco entra lo ya vendido que aún no empieza: dejó de ser potencial */
CREATE OR ALTER VIEW rpt.PotencialCartera AS
SELECT s.cliente, s.servicio, t.valor_tipico, k.tasa AS conversion_observada, t.valor_tipico * k.tasa AS potencial
FROM fact.ServicioClienteMes AS s
JOIN dim.Parametro AS p ON p.fecha_corte = s.fin_mes
JOIN rpt.ValorTipico AS t ON t.servicio = s.servicio
JOIN fact.ConversionEtapa AS k ON k.etapa = 'A'
WHERE s.brindado = 0
  AND EXISTS (SELECT 1 FROM fact.ServicioClienteMes AS x WHERE x.fin_mes = s.fin_mes AND x.cliente = s.cliente AND x.brindado = 1)
  AND NOT EXISTS (SELECT 1 FROM fact.Oportunidad AS o WHERE o.cliente = s.cliente AND o.servicio = s.servicio
                  AND (o.estado IN ('PRO', 'STB')
                       OR (o.estado = 'APR' AND NOT EXISTS (SELECT 1 FROM fact.Contrato AS c WHERE c.oportunidad = o.codigo))));
GO
