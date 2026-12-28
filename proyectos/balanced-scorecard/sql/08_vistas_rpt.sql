/* =============================================================================
   08_vistas_rpt.sql
   Objetivo : Contrato con Power BI: solo lo que usan las páginas Resumen y BSC.
   Nota     : Los importes salen como FLOAT para que DAX divida sin perder
              precisión. El cumplimiento y el estado NO se exponen: dependen del
              corte elegido y se calculan con medidas. La referencia para
              contrastarlos es audit.vw_ReferenciaCumplimiento.
   ============================================================================= */
USE BSC_QoriValle;
GO
CREATE OR ALTER VIEW rpt.Fecha AS
SELECT fecha, anio, mes, mes_nombre, mes_corto, trimestre, inicio_mes, anio_mes FROM dim.Fecha WHERE en_reporte = 1;
GO
CREATE OR ALTER VIEW rpt.Unidad AS
SELECT codigo AS unidad, nombre AS unidad_nombre, tipo, orden FROM dim.Unidad;
GO
CREATE OR ALTER VIEW rpt.Estado AS
SELECT codigo AS estado, nombre AS estado_nombre, CONVERT(FLOAT, desde) AS desde, CONVERT(FLOAT, hasta) AS hasta, color, orden FROM dim.Estado;
GO
CREATE OR ALTER VIEW rpt.Indicador AS      -- una fila por KPI, con su objetivo y perspectiva
SELECT i.codigo AS indicador, i.nombre AS indicador_nombre, i.orden AS indicador_orden, CONVERT(FLOAT, i.peso) AS indicador_peso,
       o.codigo AS objetivo, o.nombre AS objetivo_nombre, o.orden AS objetivo_orden, CONVERT(FLOAT, o.peso) AS objetivo_peso,
       p.codigo AS perspectiva, p.nombre AS perspectiva_nombre, p.orden AS perspectiva_orden, CONVERT(FLOAT, p.peso) AS perspectiva_peso,
       i.unidad_medida, i.decimales, i.sentido, i.regla, i.frecuencia, r.gerencia, r.nombre AS responsable, i.numerador, i.denominador,
       i.impacto_tipo, i.impacto_regla, i.impacto_en_total, c.nombre AS impacto_contenido_en,
       i.origen_meta      -- la proyección de cierre distingue la meta de presupuesto de la meta propia
FROM dim.Indicador AS i
JOIN dim.Objetivo AS o ON o.codigo = i.objetivo
JOIN dim.Perspectiva AS p ON p.codigo = o.perspectiva
JOIN dim.Responsable AS r ON r.codigo = i.responsable
LEFT JOIN dim.Indicador AS c ON c.codigo = i.impacto_contenido_en;
GO
CREATE OR ALTER VIEW rpt.IndicadorMensual AS
SELECT mes, indicador, unidad, CONVERT(FLOAT, numerador) AS numerador, CONVERT(FLOAT, denominador) AS denominador,
       CONVERT(FLOAT, meta_numerador) AS meta_numerador, CONVERT(FLOAT, meta_denominador) AS meta_denominador,
       CONVERT(FLOAT, impacto_soles) AS impacto_soles
FROM fact.IndicadorMensual;
GO
CREATE OR ALTER VIEW rpt.Iniciativa AS
SELECT i.codigo AS iniciativa, i.nombre AS iniciativa_nombre, i.unidad, r.gerencia, r.nombre AS responsable, r.cargo AS responsable_cargo,
       s.nombre AS sponsor, i.fecha_inicio, i.fecha_fin, CONVERT(FLOAT, i.presupuesto) AS presupuesto
FROM dim.Iniciativa AS i
JOIN dim.Responsable AS r ON r.codigo = i.responsable
JOIN dim.Responsable AS s ON s.codigo = i.sponsor;
GO
CREATE OR ALTER VIEW rpt.IniciativaIndicador AS
SELECT iniciativa, indicador, es_principal FROM dim.IniciativaIndicador;
GO
CREATE OR ALTER VIEW rpt.AvanceIniciativa AS
SELECT mes, iniciativa, CONVERT(FLOAT, avance_plan) AS avance_plan, CONVERT(FLOAT, avance_real) AS avance_real,
       CONVERT(FLOAT, ejecutado_mes) AS ejecutado_mes, CONVERT(FLOAT, ejecutado_acumulado) AS ejecutado_acumulado
FROM fact.AvanceIniciativa;
GO
/* Referencia para contrastar las medidas DAX. Filtrar por corte y alcance:
   SELECT * FROM audit.vw_ReferenciaCumplimiento WHERE corte = '20261201' AND alcance = 'GRUPO' ORDER BY orden_nivel, codigo */
CREATE OR ALTER VIEW audit.vw_ReferenciaCumplimiento AS
SELECT c.corte, c.alcance, c.nivel, CASE c.nivel WHEN 'TOTAL' THEN 1 WHEN 'PERSPECTIVA' THEN 2 WHEN 'OBJETIVO' THEN 3 ELSE 4 END AS orden_nivel,
       c.codigo, COALESCE(i.nombre, o.nombre, p.nombre, N'Cumplimiento total') AS nombre,
       c.valor_real, c.valor_meta, c.cumplimiento, e.nombre AS estado, c.peso_efectivo, c.kpi_con_dato, c.impacto_soles
FROM fact.Cumplimiento AS c
JOIN dim.Estado AS e ON e.codigo = c.estado
LEFT JOIN dim.Indicador AS i ON c.nivel = 'KPI' AND i.codigo = c.codigo
LEFT JOIN dim.Objetivo AS o ON c.nivel = 'OBJETIVO' AND o.codigo = c.codigo
LEFT JOIN dim.Perspectiva AS p ON c.nivel = 'PERSPECTIVA' AND p.codigo = c.codigo;
GO
