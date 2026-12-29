/* =============================================================================
   08_cifras_control.sql
   Objetivo : Cifras de control del caso y patrones de docs/supuestos.md §7.
   Uso      : audit.vw_CifraControl es la referencia para Power BI y la web.
              scripts/recalcular.py obtiene las mismas cifras desde los CSV, con los
              mismos códigos.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
CREATE OR ALTER VIEW audit.vw_CifraControl AS
WITH op AS (
    SELECT * FROM rpt.Oportunidad
), f AS (
    SELECT SUM(declarado) AS d, SUM(estancado) AS e, SUM(ajuste) AS a, SUM(creible) AS c, SUM(declarado) - SUM(creible) AS faltante, MAX(declarado) AS md, MAX(creible) AS mc,
           SUM(ganado) AS g, COUNT(*) AS n, SUM(IIF(estado = 'PRO', 1.0, 0)) AS pro, SUM(IIF(estado = 'STB', 1.0, 0)) AS stb,
           SUM(IIF(estado = 'APR', 1.0, 0)) AS apr, SUM(IIF(estado = 'REC', 1.0, 0)) AS rec,
           SUM(IIF(situacion = 'Vigente', 1.0, 0)) AS vig, SUM(IIF(situacion = 'Estancada', 1.0, 0)) AS est,
           SUM(IIF(estado = 'PRO' AND sin_valor = 1, 1.0, 0)) AS sv, SUM(IIF(estado = 'PRO' AND sin_responsable = 1, 1.0, 0)) AS sr,
           SUM(IIF(sin_responsable = 1, declarado, 0)) AS srd, SUM(IIF(sin_responsable = 1, creible, 0)) AS src,
           SUM(CONVERT(FLOAT, fuera_de_orden)) AS fo, SUM(CONVERT(FLOAT, aprobada_sin_avance)) AS sa
    FROM op
), mayor AS (              -- la venta que más aporta al forecast creíble: la que quita la prueba de estrés
    SELECT TOP (1) CONVERT(INT, RIGHT(oportunidad, 3)) AS numero, valor_anual AS v, declarado AS d, creible AS c FROM op ORDER BY creible DESC, oportunidad
), pot AS (
    SELECT COUNT(*) AS n, SUM(potencial) AS total FROM rpt.PotencialCartera
), ganado12 AS (
    SELECT SUM(o.ganado) AS g FROM op AS o CROSS JOIN dim.Parametro AS p
    WHERE o.estado = 'APR' AND o.fecha_estado > EOMONTH(p.fecha_corte, -p.plazo_meses) AND o.fecha_estado <= p.fecha_corte
), hist AS (
    SELECT COUNT(*) AS n, SUM(m.declarado) AS d, SUM(m.creible) AS c, SUM(IIF(m.aprobada_en_plazo = 1, m.valor_anual, 0)) AS a
    FROM rpt.FotoMensual AS m JOIN dim.Parametro AS p ON m.foto = EOMONTH(p.fecha_corte, -p.plazo_meses) WHERE m.estado = 'PRO'
), cartera AS (            -- total y por segmento
    SELECT ISNULL(CONVERT(VARCHAR(3), c.segmento), '') AS segmento, COUNT(*) AS clientes, SUM(IIF(k.brindados > 0, 1.0, 0)) AS activos, SUM(k.brindados) AS brindados, SUM(k.aplicables) AS aplicables,
           SUM(k.brecha) AS brecha, SUM(IIF(k.brindados >= 2, 1.0, 0)) AS dos, SUM(IIF(k.brindados >= 3, 1.0, 0)) AS tres, SUM(k.puntaje) AS puntaje,
           SUM(IIF(k.oportunidad_nivel = 'Alta', 1, 0)) AS alta, SUM(IIF(k.oportunidad_nivel = 'Media', 1, 0)) AS media, SUM(IIF(k.oportunidad_nivel = 'Baja', 1, 0)) AS baja
    FROM rpt.CarteraCliente AS k JOIN dim.Cliente AS c ON c.codigo = k.cliente
    GROUP BY GROUPING SETS ((), (c.segmento))
)
SELECT v.orden, v.codigo, v.grupo, v.nombre, v.unidad, CONVERT(FLOAT, v.valor) AS valor
FROM f CROSS JOIN mayor AS m CROSS JOIN pot CROSS JOIN ganado12 AS g CROSS JOIN hist AS h
CROSS APPLY (VALUES
    (101, 'forecast_declarado',        N'Forecast', N'Forecast declarado', N'S/', f.d),
    (102, 'forecast_estancado',        N'Forecast', N'Estancado (más de 90 días sin mover)', N'S/', f.e),
    (103, 'forecast_ajuste',           N'Forecast', N'Ajuste por conversión observada', N'S/', f.a),
    (104, 'forecast_creible',          N'Forecast', N'Forecast creíble', N'S/', f.c),
    (105, 'faltante',                  N'Forecast', N'Faltante: declarado − creíble', N'S/', f.faltante),
    (106, 'creible_sobre_declarado',   N'Forecast', N'Creíble / declarado', N'%', f.c / f.d),
    (111, 'mayor_venta_numero',        N'Concentración', N'Venta que más aporta (número de OP)', N'n.º', m.numero),
    (112, 'mayor_venta_valor_anual',   N'Concentración', N'Valor anual de esa venta', N'S/', m.v),
    (113, 'mayor_venta_declarado',     N'Concentración', N'Su aporte al declarado', N'S/', m.d),
    (114, 'mayor_venta_creible',       N'Concentración', N'Su aporte al creíble', N'S/', m.c),
    (115, 'concentracion_declarado',   N'Concentración', N'Concentración en el declarado', N'%', f.md / f.d),
    (116, 'concentracion_creible',     N'Concentración', N'Concentración en el creíble', N'%', f.mc / f.c),
    (117, 'estres_declarado',          N'Concentración', N'Declarado sin esa venta', N'S/', f.d - m.d),
    (118, 'estres_creible',            N'Concentración', N'Creíble sin esa venta', N'S/', f.c - m.c),
    (119, 'estres_caida_declarado',    N'Concentración', N'Caída del declarado', N'%', m.d / f.d),
    (120, 'estres_caida_creible',      N'Concentración', N'Caída del creíble', N'%', m.c / f.c),
    (201, 'ventas_total',              N'Estados y riesgo', N'Oportunidades', N'n.º', f.n),
    (202, 'ventas_en_proceso',         N'Estados y riesgo', N'En proceso', N'n.º', f.pro),
    (203, 'ventas_stand_by',           N'Estados y riesgo', N'Stand-by', N'n.º', f.stb),
    (204, 'ventas_aprobadas',          N'Estados y riesgo', N'Aprobadas', N'n.º', f.apr),
    (205, 'ventas_rechazadas',         N'Estados y riesgo', N'Rechazadas', N'n.º', f.rec),
    (206, 'ventas_vigentes',           N'Estados y riesgo', N'En proceso vigentes', N'n.º', f.vig),
    (207, 'ventas_estancadas',         N'Estados y riesgo', N'En proceso estancadas', N'n.º', f.est),
    (208, 'pct_estancadas',            N'Estados y riesgo', N'Estancadas / En proceso', N'%', f.est / f.pro),
    (209, 'ventas_sin_valor',          N'Estados y riesgo', N'En proceso sin valor', N'n.º', f.sv),
    (210, 'pct_sin_valor',             N'Estados y riesgo', N'Sin valor / En proceso', N'%', f.sv / f.pro),
    (211, 'ventas_sin_responsable',    N'Estados y riesgo', N'En proceso sin responsable', N'n.º', f.sr),
    (212, 'pct_sin_responsable',       N'Estados y riesgo', N'Sin responsable / En proceso', N'%', f.sr / f.pro),
    (213, 'sin_responsable_declarado', N'Estados y riesgo', N'Declarado sin responsable', N'S/', f.srd),
    (214, 'sin_responsable_creible',   N'Estados y riesgo', N'Creíble sin responsable', N'S/', f.src),
    (215, 'aprobado_valor_anual',      N'Estados y riesgo', N'Ganado: valor anual de lo aprobado', N'S/', f.g),
    (216, 'aprobado_valor_anual_12m',  N'Estados y riesgo', N'Ganado en los últimos 12 meses', N'S/', g.g),
    (217, 'tasa_cierre',               N'Estados y riesgo', N'Tasa de cierre', N'%', f.apr / (f.apr + f.rec)),
    (218, 'tasa_cierre_con_pausadas',  N'Estados y riesgo', N'Tasa de cierre con pausadas', N'%', f.apr / (f.apr + f.rec + f.stb)),
    (219, 'pct_stand_by',              N'Estados y riesgo', N'Stand-by / total', N'%', f.stb / f.n),
    (220, 'pares_fuera_de_orden',      N'Estados y riesgo', N'Pares de etapas fuera de orden', N'n.º', (SELECT SUM(CONVERT(INT, par_fuera_de_orden)) FROM rpt.MovimientoEtapa)),
    (221, 'ventas_fuera_de_orden',     N'Estados y riesgo', N'Oportunidades con fechas fuera de orden', N'n.º', f.fo),
    (222, 'pct_fuera_de_orden',        N'Estados y riesgo', N'Fuera de orden / total', N'%', f.fo / f.n),
    (223, 'fechas_despues_del_corte',  N'Estados y riesgo', N'Fechas de etapa después del corte', N'n.º', (SELECT COUNT(*) FROM fact.MovimientoEtapa AS x CROSS JOIN dim.Parametro AS p WHERE x.fecha > p.fecha_corte)),
    (224, 'aprobadas_sin_avance',      N'Estados y riesgo', N'Aprobadas que se quedaron en A o B', N'n.º', f.sa),
    (225, 'pct_aprobadas_sin_avance',  N'Estados y riesgo', N'Sin avance / aprobadas', N'%', f.sa / f.apr),
    (501, 'servicios_brindados_inicio', N'Cartera', N'Servicios brindados en la primera foto', N'n.º',
          (SELECT SUM(CONVERT(INT, x.brindado)) FROM fact.ServicioClienteMes AS x CROSS JOIN dim.Parametro AS p WHERE x.fin_mes = EOMONTH(p.inicio_periodo))),
    (601, 'potencial_combinaciones',   N'Potencial', N'Servicios por ofrecer a clientes activos', N'n.º', pot.n),
    (602, 'potencial_cartera',         N'Potencial', N'Potencial de cartera', N'S/', pot.total),
    (603, 'potencial_sobre_faltante',  N'Potencial', N'Potencial / faltante', N'%', pot.total / f.faltante),
    (701, 'historico_ventas',          N'Contraste histórico', N'En proceso al 30/11/2025', N'n.º', h.n),
    (702, 'historico_declarado',       N'Contraste histórico', N'Declarado al 30/11/2025', N'S/', h.d),
    (703, 'historico_creible',         N'Contraste histórico', N'Creíble al 30/11/2025', N'S/', h.c),
    (704, 'historico_aprobado',        N'Contraste histórico', N'Aprobado de esas ventas en 12 meses', N'S/', h.a)
) AS v (orden, codigo, grupo, nombre, unidad, valor)
UNION ALL
SELECT v.orden + e.orden, CONCAT(v.codigo, '_', e.etapa), N'Funnel', CONCAT(v.nombre, N': ', e.etapa, N' ', e.etapa_nombre), v.unidad, CONVERT(FLOAT, v.valor)
FROM rpt.FunnelEtapa AS e
CROSS APPLY (VALUES
    (300, 'llegaron',              N'Llegaron a la etapa', N'n.º', CONVERT(FLOAT, e.llegaron)),
    (310, 'conversion_etapa',      N'Pasaron a la siguiente', N'%', e.conversion_etapa),
    (320, 'dias_mediana',          N'Mediana de días en la etapa', N'días', e.dias_mediana),
    (330, 'observada_ventas',      N'Conversión observada, ventas distintas', N'n.º', e.observada_ventas),
    (340, 'observada_casos',       N'Conversión observada, casos', N'n.º', e.observada_casos),
    (350, 'observada_convertidos', N'Conversión observada, convertidos', N'n.º', e.observada_convertidos),
    (360, 'observada_tasa',        N'Conversión observada, tasa', N'%', e.observada_tasa)
) AS v (orden, codigo, nombre, unidad, valor)
WHERE v.valor IS NOT NULL
UNION ALL
SELECT v.orden + CASE k.segmento WHEN 'LAB' THEN 20 WHEN 'DIS' THEN 40 ELSE 0 END, CONCAT(v.codigo, IIF(k.segmento = '', '', '_'), k.segmento), N'Cartera',
       CONCAT(v.nombre, IIF(k.segmento = '', N'', N': '), s.nombre), v.unidad, CONVERT(FLOAT, v.valor)
FROM cartera AS k
LEFT JOIN dim.Segmento AS s ON s.codigo = k.segmento
CROSS APPLY (VALUES
    (511, 'clientes_cartera',      N'Clientes en cartera', N'n.º', CONVERT(FLOAT, k.clientes)),
    (512, 'clientes_activos',      N'Clientes activos', N'n.º', k.activos),
    (513, 'servicios_brindados',   N'Servicios brindados', N'n.º', k.brindados),
    (514, 'servicios_aplicables',  N'Servicios aplicables', N'n.º', k.aplicables),
    (515, 'brecha',                N'Brecha', N'n.º', k.brecha),
    (516, 'servicios_por_cliente', N'Servicios por cliente', N'veces', k.brindados / k.activos),
    (517, 'cobertura',             N'Cobertura', N'%', CONVERT(FLOAT, k.brindados) / k.aplicables),
    (518, 'multiservicio',         N'Multiservicio', N'%', CONVERT(FLOAT, k.dos) / k.clientes),
    (519, 'tres_o_mas',            N'Tres o más servicios', N'%', CONVERT(FLOAT, k.tres) / k.clientes)
) AS v (orden, codigo, nombre, unidad, valor)
UNION ALL
SELECT v.orden, v.codigo, N'Cartera', v.nombre, N'n.º', CONVERT(FLOAT, v.valor)
FROM cartera AS k
CROSS APPLY (VALUES
    (571, 'puntaje_total',              N'Puntaje total', k.puntaje),
    (572, 'clientes_oportunidad_alta',  N'Clientes con oportunidad alta', k.alta),
    (573, 'clientes_oportunidad_media', N'Clientes con oportunidad media', k.media),
    (574, 'clientes_oportunidad_baja',  N'Clientes con oportunidad baja', k.baja)
) AS v (orden, codigo, nombre, valor)
WHERE k.segmento = '';
GO
/* Patrones de docs/supuestos.md §7. Los rangos se escriben aquí y solo aquí: si uno falla, se ajusta el generador */
CREATE OR ALTER VIEW audit.vw_Patron AS
WITH k AS (
    SELECT codigo, valor FROM audit.vw_CifraControl
), mayor AS (
    SELECT TOP (1) o.*, s.valor_maximo FROM rpt.Oportunidad AS o JOIN dim.Servicio AS s ON s.codigo = o.servicio ORDER BY o.declarado DESC, o.oportunidad
), tasas AS (
    SELECT SUM(IIF(etapa IN ('A', 'B') AND observada_tasa >= probabilidad, 1, 0)) AS primeras, SUM(IIF(etapa IN ('D', 'E', 'F') AND observada_tasa < probabilidad, 1, 0)) AS finales
    FROM rpt.FunnelEtapa
), metas AS (              -- indicadores de cartera por debajo de su meta, en el total
    SELECT COUNT(*) AS n, SUM(IIF(k.valor < m.meta, 1, 0)) AS debajo FROM dim.MetaCartera AS m JOIN k ON k.codigo = m.codigo
)
SELECT p.orden, p.patron, p.minimo, p.maximo, x.valor, CONVERT(BIT, IIF(x.valor BETWEEN p.minimo AND p.maximo, 1, 0)) AS cumple
FROM (VALUES
    ( 1, N'Una venta concentra el forecast declarado',            'concentracion_declarado',  0.25, 0.35),
    ( 3, N'En proceso estancadas',                                'pct_estancadas',           0.35, 0.45),
    ( 4, N'En proceso sin valor',                                 'pct_sin_valor',            0.10, 0.15),
    ( 5, N'En proceso sin responsable',                           'pct_sin_responsable',      0.08, 0.12),
    ( 6, N'Aprobadas que se quedaron en A o B',                   'pct_aprobadas_sin_avance', 0.15, 0.20),
    ( 7, N'Stand-by sobre el total',                              'pct_stand_by',             0.20, 0.25),
    ( 8, N'Oportunidades con fechas fuera de orden',              'pct_fuera_de_orden',       0.03, 0.05),
    (11, N'Conversión observada en A',                            'observada_tasa_A',         0.12, 0.20),
    (12, N'Conversión observada en B',                            'observada_tasa_B',         0.18, 0.28),
    (13, N'Conversión observada en C',                            'observada_tasa_C',         0.25, 0.35),
    (14, N'Conversión observada en D',                            'observada_tasa_D',         0.35, 0.45),
    (15, N'Conversión observada en E',                            'observada_tasa_E',         0.45, 0.60),
    (16, N'Conversión observada en F',                            'observada_tasa_F',         0.60, 0.75)
) AS p (orden, patron, codigo, minimo, maximo)
JOIN k AS x ON x.codigo = p.codigo
UNION ALL
SELECT 2, N'Esa venta es vigente, está en D o E y supera el valor usual de su servicio (1 = sí)', 1, 1,
       v.si, CONVERT(BIT, v.si)
FROM mayor AS m CROSS APPLY (SELECT IIF(m.situacion = 'Vigente' AND m.etapa IN ('D', 'E') AND m.valor_mensual > m.valor_maximo, 1, 0) AS si) AS v
UNION ALL
SELECT 9, N'Indicadores de cartera por debajo de su meta (de 4)', n, n, debajo, CONVERT(BIT, IIF(debajo = n, 1, 0)) FROM metas
UNION ALL
SELECT 10, N'Diferencia de cobertura entre segmentos, en puntos (mínimo elegido: 5)', 0.05, 1, d.x, CONVERT(BIT, IIF(d.x >= 0.05, 1, 0))
FROM (SELECT ABS(MAX(IIF(codigo = 'cobertura_LAB', valor, NULL)) - MAX(IIF(codigo = 'cobertura_DIS', valor, NULL))) AS x FROM k) AS d
UNION ALL
SELECT 17, N'A y B convierten igual o más que lo declarado; D, E y F, menos (etapas que cumplen, de 5)', 5, 5, primeras + finales, CONVERT(BIT, IIF(primeras + finales = 5, 1, 0)) FROM tasas;
GO
