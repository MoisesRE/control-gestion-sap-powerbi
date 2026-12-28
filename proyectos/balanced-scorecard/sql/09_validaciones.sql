/* =============================================================================
   09_validaciones.sql
   Objetivo : Procedimiento maestro de carga, huellas y validaciones en audit.
   Las validaciones V26 a V28 (CSV = base, recálculo independiente y segunda
   carga) las registra scripts/ejecutar_todo.py, porque comparan contra algo externo.
   ============================================================================= */
USE BSC_QoriValle;
GO
/* Filas y SHA-256 del contenido completo de cada tabla de dim y fact, en orden de clave */
CREATE OR ALTER PROCEDURE audit.usp_RegistrarHuella @id_carga INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sql NVARCHAR(MAX) = N'';
    SELECT @sql += N'INSERT audit.Huella (id_carga, tabla, filas, huella)
SELECT @id, N''' + s.name + N'.' + t.name + N''', (SELECT COUNT(*) FROM ' + QUOTENAME(s.name) + N'.' + QUOTENAME(t.name) + N'),
       CONVERT(CHAR(64), HASHBYTES(''SHA2_256'', (SELECT * FROM ' + QUOTENAME(s.name) + N'.' + QUOTENAME(t.name) + N' ORDER BY ' + pk.cols + N' FOR JSON PATH, INCLUDE_NULL_VALUES)), 2);
'
    FROM sys.tables AS t
    JOIN sys.schemas AS s ON s.schema_id = t.schema_id AND s.name IN (N'dim', N'fact')
    CROSS APPLY (SELECT STRING_AGG(QUOTENAME(c.name), N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS cols
                 FROM sys.indexes AS ix
                 JOIN sys.index_columns AS ic ON ic.object_id = ix.object_id AND ic.index_id = ix.index_id
                 JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                 WHERE ix.object_id = t.object_id AND ix.is_primary_key = 1) AS pk;
    EXEC sys.sp_executesql @sql, N'@id INT', @id = @id_carga;
END;
GO
CREATE OR ALTER PROCEDURE audit.usp_Validar @id_carga INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @n INT, @x DECIMAL(19,2), @t NVARCHAR(100);

    /* ---------- Pesos y estructura ---------- */
    SELECT @t = CONVERT(NVARCHAR(100), SUM(peso)) FROM dim.Perspectiva;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V01', N'Pesos', N'Los pesos de las 4 perspectivas suman 100 %', N'1.0000', @t;
    SELECT @n = COUNT(*) FROM (SELECT perspectiva FROM dim.Objetivo GROUP BY perspectiva HAVING SUM(peso) <> 1) AS q;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V02', N'Pesos', N'Perspectivas cuyos objetivos no suman 100 %', N'0', @n;
    SELECT @n = COUNT(*) FROM (SELECT objetivo FROM dim.Indicador GROUP BY objetivo HAVING SUM(peso) <> 1) AS q;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V03', N'Pesos', N'Objetivos cuyos KPI no suman 100 %', N'0', @n;
    SELECT @t = CONCAT((SELECT COUNT(*) FROM dim.Perspectiva), N' / ', (SELECT COUNT(*) FROM dim.Objetivo), N' / ', (SELECT COUNT(*) FROM dim.Indicador), N' / ',
                       (SELECT COUNT(*) FROM (SELECT objetivo FROM dim.Indicador GROUP BY objetivo HAVING COUNT(*) = 3) AS q));
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V04', N'Estructura', N'Perspectivas / objetivos / KPI / objetivos con exactamente 3 KPI', N'4 / 15 / 45 / 15', @t;

    /* ---------- Huérfanos, duplicados y cobertura ---------- */
    SELECT @n = (SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled = 1 OR is_not_trusted = 1)
              + (SELECT COUNT(*) FROM dim.Indicador AS i WHERE NOT EXISTS (SELECT 1 FROM dim.IndicadorUnidad AS u WHERE u.indicador = i.codigo))
              + (SELECT COUNT(*) FROM dim.Iniciativa AS i WHERE NOT EXISTS (SELECT 1 FROM dim.IniciativaIndicador AS p WHERE p.iniciativa = i.codigo AND p.es_principal = 1))
              + (SELECT COUNT(*) FROM dim.Iniciativa AS i WHERE NOT EXISTS (SELECT 1 FROM fact.AvanceIniciativa AS a WHERE a.iniciativa = i.codigo))
              + (SELECT COUNT(*) FROM stg.metas AS m WHERE NOT EXISTS (SELECT 1 FROM fact.IndicadorMensual AS f WHERE f.indicador = m.indicador AND f.unidad = m.unidad AND f.mes = CONVERT(DATE, m.mes, 23)));
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V05', N'Integridad', N'Huérfanos: claves foráneas sin validar, KPI sin unidad, iniciativas sin KPI principal o sin avance, metas sin valor real', N'0', @n;
    SELECT @n = (SELECT COUNT(*) FROM (SELECT mes, indicador, unidad FROM stg.metas GROUP BY mes, indicador, unidad HAVING COUNT(*) > 1) AS q)
              + (SELECT COUNT(*) FROM (SELECT mes, indicador, unidad FROM stg.indicadores_medidos GROUP BY mes, indicador, unidad HAVING COUNT(*) > 1) AS q)
              + (SELECT COUNT(*) FROM (SELECT mes, unidad, escenario FROM stg.resultados GROUP BY mes, unidad, escenario HAVING COUNT(*) > 1) AS q)
              + (SELECT COUNT(*) FROM (SELECT mes, iniciativa FROM stg.avance_iniciativas GROUP BY mes, iniciativa HAVING COUNT(*) > 1) AS q)
              + (SELECT COUNT(*) FROM (SELECT mes, indicador, unidad FROM fact.IndicadorMensual GROUP BY mes, indicador, unidad HAVING COUNT(*) > 1) AS q);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V06', N'Integridad', N'Claves duplicadas en los CSV o en el KPI mensual', N'0', @n;
    WITH esperado AS (
        SELECT f.fecha AS mes, iu.indicador, iu.unidad
        FROM dim.IndicadorUnidad AS iu
        JOIN dim.Indicador AS i ON i.codigo = iu.indicador
        JOIN dim.Fecha AS f ON f.en_reporte = 1 AND f.fecha = f.inicio_mes
             AND f.mes % CASE i.frecuencia WHEN 'Mensual' THEN 1 WHEN 'Trimestral' THEN 3 ELSE 6 END = 0
    )
    SELECT @n = (SELECT COUNT(*) FROM (SELECT mes, indicador, unidad FROM esperado EXCEPT SELECT mes, indicador, unidad FROM fact.IndicadorMensual) AS q)
              + (SELECT COUNT(*) FROM (SELECT mes, indicador, unidad FROM fact.IndicadorMensual EXCEPT SELECT mes, indicador, unidad FROM esperado) AS q);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V07', N'Cobertura', N'Combinaciones KPI × unidad × mes que faltan o sobran según la frecuencia', N'0', @n;
    SELECT @t = CONCAT(SUM(IIF(corte = '20251201', 1, 0)), N' / ', SUM(IIF(corte = '20261201', 1, 0)))
    FROM fact.Cumplimiento WHERE nivel = 'KPI' AND alcance = 'GRUPO';
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V08', N'Cobertura', N'KPI del Grupo con real, meta y cumplimiento a diciembre de 2025 / 2026', N'45 / 45', @t;

    /* ---------- Cuadres contables y físicos ---------- */
    SELECT @x = SUM(CONVERT(DECIMAL(19,2), s.ventas_netas) - CONVERT(DECIMAL(19,2), s.costo_ventas) - CONVERT(DECIMAL(19,2), s.gasto_ventas)
                  - CONVERT(DECIMAL(19,2), s.gasto_distribucion) - CONVERT(DECIMAL(19,2), s.gasto_administrativo))
              - (SELECT SUM(numerador) FROM fact.IndicadorMensual WHERE indicador = 'FIN-05')
    FROM stg.resultados AS s WHERE s.escenario = 'REAL';
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V09', N'Cuadre', N'Ventas − costos − gastos (desde el CSV) menos EBITDA del KPI, en S/', N'0.00', @x;
    SELECT @n = COUNT(*)
    FROM fact.Resultado AS r
    JOIN fact.IndicadorMensual AS e ON e.mes = r.mes AND e.unidad = r.unidad AND e.indicador = 'FIN-05'
    JOIN fact.IndicadorMensual AS g ON g.mes = r.mes AND g.unidad = r.unidad AND g.indicador = 'FIN-06'
    LEFT JOIN fact.IndicadorMensual AS b ON b.mes = r.mes AND b.unidad = r.unidad AND b.indicador = 'FIN-04'
    LEFT JOIN fact.IndicadorMensual AS v ON v.mes = r.mes AND v.unidad = r.unidad AND v.indicador = 'FIN-01'
    WHERE r.escenario = 'REAL'
      AND (ISNULL(b.numerador, 0) - g.numerador <> e.numerador OR ISNULL(v.numerador, 0) - r.costo_ventas <> ISNULL(b.numerador, 0)
           OR ISNULL(b.meta_numerador, 0) - g.meta_numerador <> e.meta_numerador);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V10', N'Cuadre', N'Meses-unidad donde ventas, margen bruto, gasto y EBITDA no encadenan, real y presupuesto', N'0', @n;
    SELECT @n = COUNT(*) FROM fact.CapitalTrabajo
    WHERE cxc_inicial + ventas_credito - cobranzas <> cxc_final OR inventario_inicial + costo_produccion - costo_ventas <> inventario_final
       OR cxp_inicial + compras - pagos <> cxp_final;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V11', N'Cuadre', N'Saldos que no cuadran: inicial + entradas − salidas = final (cobrar, inventario, pagar)', N'0', @n;
    SELECT @n = COUNT(*)
    FROM fact.CapitalTrabajo AS c
    JOIN fact.CapitalTrabajo AS a ON a.unidad = c.unidad AND a.mes = DATEADD(MONTH, -1, c.mes)
    JOIN fact.Operacion AS o ON o.unidad = c.unidad AND o.mes = c.mes
    JOIN fact.Operacion AS oa ON oa.unidad = a.unidad AND oa.mes = a.mes
    WHERE c.cxc_inicial <> a.cxc_final OR c.inventario_inicial <> a.inventario_final OR c.cxp_inicial <> a.cxp_final
       OR o.inventario_inicial_cajas <> oa.inventario_final_cajas;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V12', N'Cuadre', N'Saldos iniciales distintos del saldo final del mes anterior', N'0', @n;
    SELECT @n = COUNT(*)
    FROM fact.Resultado AS r
    JOIN fact.CapitalTrabajo AS c ON c.mes = r.mes AND c.unidad = r.unidad
    JOIN fact.Operacion AS o ON o.mes = r.mes AND o.unidad = r.unidad
    WHERE r.escenario = 'REAL' AND (r.ventas_netas <> c.ventas_credito OR r.costo_ventas <> c.costo_ventas OR o.costo_produccion <> c.costo_produccion
          OR o.inventario_inicial_cajas + o.produccion_cajas - o.ventas_cajas <> o.inventario_final_cajas);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V13', N'Cuadre', N'Diferencias entre resultados, capital de trabajo y operación', N'0', @n;
    SELECT @n = (SELECT COUNT(*) FROM fact.VentaApertura AS a JOIN fact.Resultado AS r ON r.mes = a.mes AND r.unidad = a.unidad AND r.escenario = 'REAL'
                 WHERE a.ventas_productos_nuevos > r.ventas_netas OR a.ventas_canales_nuevos > r.ventas_netas OR a.ventas_exportacion + a.ventas_top10 > r.ventas_netas
                    OR a.costo_exportacion > a.ventas_exportacion)
              + (SELECT COUNT(*) FROM fact.Operacion AS o JOIN fact.IndicadorMedido AS h ON h.mes = o.mes AND h.unidad = o.unidad AND h.indicador = 'PRO-04'
                 WHERE o.horas_planificadas > 720 OR o.horas_hombre > h.denominador);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V14', N'Coherencia', N'Valores imposibles: aperturas mayores que la venta, más de 720 horas de línea al mes o más horas de planta que las totales', N'0', @n;

    /* ---------- Reglas del cumplimiento ---------- */
    SELECT @n = COUNT(*) FROM fact.Cumplimiento WHERE cumplimiento > 1.2 OR cumplimiento < 0 OR cumplimiento IS NULL;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V15', N'Cumplimiento', N'Resultados fuera de 0 %–120 %, en todos los cortes, alcances y niveles', N'0', @n;
    SELECT @n = COUNT(*) FROM (VALUES
        (100.0, 100.0, 'Directo', 1.0), (150.0, 100.0, 'Directo', 1.2), (-5.0, 100.0, 'Directo', 0.0), (80.0, 100.0, 'Inverso', 1.2), (125.0, 100.0, 'Inverso', 0.8),
        (0.0, 5.0, 'Inverso', 1.2), (0.0, 0.0, 'Inverso', 1.0), (1.0, 0.0, 'Inverso', 0.0), (0.0, 0.0, 'Directo', 1.0), (3.0, 0.0, 'Directo', 1.2)) AS c (r, m, s, esperado)
    WHERE fact.fn_Cumplimiento(c.r, c.m, c.s) <> CONVERT(FLOAT, c.esperado);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V16', N'Cumplimiento', N'Casos de prueba fallidos de la fórmula (directo, inverso, tope, negativo y meta 0), de 10', N'0', @n;
    SELECT @n = COUNT(*) FROM (
        SELECT k.corte, k.alcance FROM fact.Cumplimiento AS k WHERE k.nivel IN ('KPI', 'OBJETIVO', 'PERSPECTIVA')
        GROUP BY k.corte, k.alcance, k.nivel HAVING ABS(SUM(k.peso_efectivo) - 1) > 0.000001) AS q;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V17', N'Cumplimiento', N'Cortes y alcances donde el peso efectivo no suma 100 %', N'0', @n;
    SELECT @n = COUNT(*) FROM (
        SELECT k.corte, k.alcance FROM fact.Cumplimiento AS k
        JOIN fact.Cumplimiento AS t ON t.corte = k.corte AND t.alcance = k.alcance AND t.nivel = 'TOTAL'
        WHERE k.nivel IN ('KPI', 'OBJETIVO', 'PERSPECTIVA')
        GROUP BY k.corte, k.alcance, k.nivel, t.cumplimiento HAVING ABS(SUM(k.peso_efectivo * k.cumplimiento) - t.cumplimiento) > 0.000005) AS q;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V18', N'Cumplimiento', N'Cortes donde la suma ponderada de KPI, objetivos o perspectivas no da el total', N'0', @n;
    SELECT @n = COUNT(DISTINCT estado) FROM fact.Cumplimiento WHERE corte = '20261201' AND alcance = 'GRUPO' AND nivel = 'KPI';
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V19', N'Cumplimiento', N'Estados del semáforo presentes en los KPI del Grupo a diciembre de 2026', N'4', @n;

    /* ---------- Impacto en S/ ---------- */
    SELECT @t = CONCAT(SUM(IIF(impacto_en_total = 1 AND impacto_tipo = 'EBITDA', 1, 0)), N' / ', SUM(IIF(impacto_en_total = 1 AND impacto_tipo = 'Caja', 1, 0)), N' / ',
                       SUM(IIF(impacto_en_total = 0 AND impacto_tipo IS NOT NULL, 1, 0))) FROM dim.Indicador;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V20', N'Impacto', N'KPI que suman a EBITDA / que suman a caja / contenidos en otro KPI', N'3 / 3 / 7', @t;
    SELECT @n = COUNT(*) FROM (
        SELECT m.mes, m.unidad FROM fact.IndicadorMensual AS m
        JOIN dim.Indicador AS i ON i.codigo = m.indicador AND i.impacto_en_total = 1 AND i.impacto_tipo = 'EBITDA'
        JOIN fact.Resultado AS r ON r.mes = m.mes AND r.unidad = m.unidad AND r.escenario = 'REAL'
        JOIN fact.Resultado AS p ON p.mes = m.mes AND p.unidad = m.unidad AND p.escenario = 'PPTO'
        GROUP BY m.mes, m.unidad, r.ebitda, p.ebitda HAVING ABS(SUM(m.impacto_soles) - (r.ebitda - p.ebitda)) > 0.02) AS q;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V21', N'Impacto', N'Meses-unidad donde ventas + margen + gasto no explican el EBITDA real − presupuestado (tolerancia S/ 0.02)', N'0', @n;
    SELECT @n = COUNT(*) FROM fact.IndicadorMensual AS m JOIN dim.Indicador AS i ON i.codigo = m.indicador
    WHERE IIF(m.impacto_soles IS NULL, 0, 1) <> IIF(i.impacto_tipo IS NULL, 0, 1);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V22', N'Impacto', N'Filas con impacto en un KPI sin supuesto documentado, o sin impacto teniéndolo', N'0', @n;

    /* ---------- Iniciativas ---------- */
    SELECT @n = COUNT(*) FROM (
        SELECT avance_real - LAG(avance_real, 1, 0) OVER (PARTITION BY iniciativa ORDER BY mes) AS d,
               ejecutado_acumulado - SUM(ejecutado_mes) OVER (PARTITION BY iniciativa ORDER BY mes ROWS UNBOUNDED PRECEDING) AS e
        FROM fact.AvanceIniciativa) AS q WHERE d < 0 OR e <> 0;
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V23', N'Iniciativas', N'Avances que retroceden o ejecutado acumulado que no es la suma de los meses', N'0', @n;
    SELECT @n = COUNT(*) FROM dim.Objetivo AS o WHERE NOT EXISTS (
        SELECT 1 FROM dim.IniciativaIndicador AS p JOIN dim.Indicador AS i ON i.codigo = p.indicador WHERE i.objetivo = o.codigo);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V24', N'Iniciativas', N'Objetivos sin ninguna iniciativa vinculada', N'0', @n;
    SELECT @t = CONCAT((SELECT COUNT(*) FROM rpt.IndicadorMensual) - (SELECT COUNT(*) FROM fact.IndicadorMensual), N' / ',
                       (SELECT COUNT(*) FROM rpt.Indicador) - 45, N' / ', (SELECT COUNT(*) FROM rpt.Fecha) - 730, N' / ',
                       (SELECT COUNT(*) FROM rpt.Iniciativa) - (SELECT COUNT(*) FROM dim.Iniciativa));
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V25', N'Vistas', N'Filas de más o de menos en rpt: KPI mensual / KPI / fechas / iniciativas', N'0 / 0 / 0 / 0', @t;
END;
GO
/* Procedimiento maestro: todo o nada. Deja bitácora aunque falle. */
CREATE OR ALTER PROCEDURE audit.usp_EjecutarCarga @id_carga INT = NULL OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    INSERT audit.Carga DEFAULT VALUES;
    SET @id_carga = SCOPE_IDENTITY();
    BEGIN TRY
        BEGIN TRANSACTION;
        DELETE fact.Cumplimiento; DELETE fact.IndicadorMensual; DELETE fact.IndicadorMedido; DELETE fact.Meta; DELETE fact.AvanceIniciativa;
        DELETE fact.Resultado; DELETE fact.VentaApertura; DELETE fact.VentaHistorica; DELETE fact.CapitalTrabajo; DELETE fact.Operacion;
        DELETE dim.IniciativaIndicador; DELETE dim.Iniciativa; DELETE dim.IndicadorUnidad;
        UPDATE dim.Indicador SET impacto_en_total = 1, impacto_contenido_en = NULL WHERE impacto_contenido_en IS NOT NULL;   -- suelta la autorreferencia
        DELETE dim.Indicador; DELETE dim.Responsable; DELETE dim.Objetivo; DELETE dim.Perspectiva; DELETE dim.Estado; DELETE dim.Unidad; DELETE dim.Fecha;
        EXEC dim.usp_CargarDimensiones;
        EXEC fact.usp_CargarHechosBase;
        EXEC fact.usp_CalcularIndicadores;
        EXEC fact.usp_CalcularCumplimiento;
        COMMIT;
        EXEC audit.usp_RegistrarHuella @id_carga;
        EXEC audit.usp_Validar @id_carga;
        UPDATE audit.Carga SET fin = SYSDATETIME(), estado = 'CORRECTA' WHERE id_carga = @id_carga;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0 ROLLBACK;
        UPDATE audit.Carga SET fin = SYSDATETIME(), estado = 'ERROR', mensaje = CONCAT(ERROR_PROCEDURE(), N' línea ', ERROR_LINE(), N': ', ERROR_MESSAGE()) WHERE id_carga = @id_carga;
        THROW;
    END CATCH
END;
GO
