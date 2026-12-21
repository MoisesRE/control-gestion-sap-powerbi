-- ===========================================================================
-- 04_vistas.sql -- Capa de presentacion (pl) y controles (qa).
--
-- Traduccion a T-SQL de las vistas de la version PostgreSQL, con los mismos
-- nombres y columnas: las leen powerbi/validacion.dax y
-- scripts/generar_cifras_web.py. Lo que cambia es solo la sintaxis:
--
--   FILTER (WHERE ...)      ->  SUM(CASE WHEN ... THEN importe ELSE 0 END)
--   boolean                 ->  bit, con CAST(CASE ... AS bit) en los calculados
--   bool_or                 ->  MAX sobre el bit
--   generate_series         ->  una lista fija de 1 a 12, recortada
--   WINDOW ... ORDER BY     ->  OVER (... ROWS UNBOUNDED PRECEDING); el
--                               periodo es unico por escenario, asi que
--                               ROWS y RANGE dan lo mismo
--
-- El ELSE 0 dentro de los SUM no cambia ningun resultado (todas las sumas
-- filtradas de PostgreSQL iban envueltas en coalesce(..., 0) o en nullif) y
-- evita el aviso de "valor NULL eliminado" en cada consulta.
--
-- Convenio de signo: los importes conservan el de SAP (ingreso +, coste -),
-- de modo que el resultado es una suma directa y la desviacion favorable es
-- siempre la positiva. importe_presentacion invierte los costes, que es como
-- se lee un P&L impreso.
--
-- Convenio de qa: toda vista v_control_* devuelve cero filas cuando el modelo
-- esta sano; cada fila es un descuadre con sus cifras al lado. No hay vista
-- de claves huerfanas ni de CHECK: el esquema ya los impide, y un control que
-- no puede fallar es decoracion.
--
-- Idempotente: CREATE OR ALTER VIEW.
-- ===========================================================================


-- --- Patron de reconciliacion ----------------------------------------------

-- Mismo nombre y columnas que la tabla de la version PostgreSQL, que es lo que
-- lee la particion "Reconciliacion Oficial". La linea Ingresos del P&L
-- oficial es el grupo de cuentas 'Ingresos' a secas, sin los diversos.
CREATE OR ALTER VIEW qa.control_reconciliacion AS
SELECT escenario_clave,
       periodo,
       importe AS ingresos_oficiales
FROM qa.pl_oficial
WHERE linea = N'Ingresos';
GO


-- --- Hecho denormalizado ---------------------------------------------------

-- Base de todas las vistas de pl: la definicion de "linea del P&L" vive aqui
-- y en ningun otro sitio. El optimizador expande la vista dentro de la
-- consulta que la usa, de modo que el anidamiento no cuesta nada.
CREATE OR ALTER VIEW pl.v_hechos_escenario AS
SELECT
    f.escenario_clave,
    e.escenario,
    e.tipo_escenario,
    e.periodos_cubiertos,
    e.orden_escenario,
    f.fecha_clave,
    t.ejercicio,
    t.periodo,
    t.mes_abrev,
    t.etiqueta_mes,
    t.trimestre,
    t.etiqueta_trimestre,
    t.mes_inicio,
    f.ceco_codigo,
    ce.ceco_nombre,
    ce.ambito,
    ce.estructura,
    ce.unidad_negocio,
    f.cuenta_codigo,
    cu.cuenta_nombre,
    cu.grupo,
    cu.clase_costo_gasto,
    cu.clase_pcge,
    cu.es_ingreso,
    cu.linea_pl,
    cu.orden_pl,
    f.importe,
    CASE WHEN cu.es_ingreso = 1 THEN f.importe ELSE -f.importe END AS importe_presentacion
FROM core.fact_escenario f
    JOIN core.dim_escenario e  ON e.escenario_clave = f.escenario_clave
    JOIN core.dim_tiempo    t  ON t.fecha_clave     = f.fecha_clave
    JOIN core.dim_centro    ce ON ce.ceco_codigo    = f.ceco_codigo
    JOIN core.dim_cuenta    cu ON cu.cuenta_codigo  = f.cuenta_codigo;
GO


-- --- P&L mensual por linea -------------------------------------------------

CREATE OR ALTER VIEW pl.v_pl_mensual AS
SELECT
    escenario_clave,
    escenario,
    tipo_escenario,
    orden_escenario,
    ejercicio,
    periodo,
    etiqueta_mes,
    trimestre,
    orden_pl,
    linea_pl,
    es_ingreso,
    SUM(importe)              AS importe,
    SUM(importe_presentacion) AS importe_presentacion,
    COUNT_BIG(*)              AS combinaciones
FROM pl.v_hechos_escenario
GROUP BY
    escenario_clave, escenario, tipo_escenario, orden_escenario,
    ejercicio, periodo, etiqueta_mes, trimestre, orden_pl, linea_pl, es_ingreso;
GO


-- --- Resumen con margen y acumulado ---------------------------------------

-- El perimetro de ingresos es el grupo 'Ingresos' a secas, no es_ingreso:
-- es_ingreso tambien cubre 'Ingresos Diversos', que la linea Ingresos del P&L
-- oficial no incluye. Los diversos salen en su propia columna para que la
-- identidad resultado = ingresos - costes + ingresos_diversos sea verificable.
CREATE OR ALTER VIEW pl.v_pl_resumen AS
SELECT
    escenario_clave,
    escenario,
    tipo_escenario,
    orden_escenario,
    ejercicio,
    periodo,
    etiqueta_mes,
    SUM(CASE WHEN grupo = N'Ingresos'          THEN importe ELSE 0 END) AS ingresos,
    SUM(CASE WHEN grupo = N'Ingresos Diversos' THEN importe ELSE 0 END) AS ingresos_diversos,
    -SUM(CASE WHEN es_ingreso = 0              THEN importe ELSE 0 END) AS costes,
    SUM(importe)                                                       AS resultado,
    ROUND(
        100 * SUM(importe)
            / NULLIF(SUM(CASE WHEN grupo = N'Ingresos' THEN importe ELSE 0 END), 0),
        4
    )                                                                  AS margen_pct,
    SUM(SUM(CASE WHEN grupo = N'Ingresos' THEN importe ELSE 0 END)) OVER (
        PARTITION BY escenario_clave ORDER BY periodo ROWS UNBOUNDED PRECEDING
    )                                                                  AS ingresos_acumulados,
    SUM(SUM(importe)) OVER (
        PARTITION BY escenario_clave ORDER BY periodo ROWS UNBOUNDED PRECEDING
    )                                                                  AS resultado_acumulado
FROM pl.v_hechos_escenario
GROUP BY
    escenario_clave, escenario, tipo_escenario, orden_escenario,
    ejercicio, periodo, etiqueta_mes;
GO


-- --- Ejecucion presupuestaria ----------------------------------------------

-- Real frente a presupuesto por ejercicio, periodo y linea. FULL JOIN para
-- que una linea solo presupuestada o solo ejecutada no desaparezca.
CREATE OR ALTER VIEW pl.v_ejecucion_presupuestaria AS
WITH por_tipo AS (
    SELECT tipo_escenario, ejercicio, periodo, orden_pl, linea_pl, es_ingreso,
           SUM(importe) AS importe
    FROM pl.v_hechos_escenario
    GROUP BY tipo_escenario, ejercicio, periodo, orden_pl, linea_pl, es_ingreso
),
ejecutado AS (
    SELECT * FROM por_tipo WHERE tipo_escenario = N'Real'
),
presupuestado AS (
    SELECT * FROM por_tipo WHERE tipo_escenario = N'Presupuesto'
)
SELECT
    COALESCE(r.ejercicio,  p.ejercicio)  AS ejercicio,
    COALESCE(r.periodo,    p.periodo)    AS periodo,
    COALESCE(r.orden_pl,   p.orden_pl)   AS orden_pl,
    COALESCE(r.linea_pl,   p.linea_pl)   AS linea_pl,
    COALESCE(r.es_ingreso, p.es_ingreso) AS es_ingreso,
    COALESCE(r.importe, 0)               AS importe_real,
    COALESCE(p.importe, 0)               AS importe_presupuesto,
    COALESCE(r.importe, 0) - COALESCE(p.importe, 0) AS desviacion,
    CAST(CASE WHEN COALESCE(r.importe, 0) >= COALESCE(p.importe, 0) THEN 1 ELSE 0 END AS bit)
                                         AS es_favorable,
    ROUND(100 * COALESCE(r.importe, 0) / NULLIF(p.importe, 0), 2) AS ejecucion_pct,
    CAST(CASE WHEN r.importe IS NULL THEN 1 ELSE 0 END AS bit) AS solo_presupuestado,
    CAST(CASE WHEN p.importe IS NULL THEN 1 ELSE 0 END AS bit) AS solo_ejecutado,
    CAST(CASE WHEN COALESCE(r.periodo, p.periodo) <= (
        SELECT e.periodos_cubiertos
        FROM core.dim_escenario e
        WHERE e.tipo_escenario = N'Real'
          AND e.ejercicio = COALESCE(r.ejercicio, p.ejercicio)
    ) THEN 1 ELSE 0 END AS bit)          AS periodo_comparable
FROM ejecutado r
    FULL JOIN presupuestado p
        ON  p.ejercicio = r.ejercicio
        AND p.periodo   = r.periodo
        AND p.linea_pl  = r.linea_pl;
GO


-- --- Variacion interanual --------------------------------------------------

-- La comparacion se recorta al menor numero de periodos cubiertos entre los
-- escenarios reales: comparar doce meses contra diez inventaria una caida.
-- Con los datos simulados los dos reales cubren doce, pero la regla se queda
-- porque es la correcta. La rejilla completa de lineas, periodos y ejercicios
-- hace que una linea ausente en un ejercicio salga con cero en vez de
-- desaparecer.
CREATE OR ALTER VIEW pl.v_variacion_interanual AS
WITH limite AS (
    SELECT MIN(periodos_cubiertos) AS ultimo_periodo
    FROM core.dim_escenario
    WHERE tipo_escenario = N'Real'
),
periodos AS (
    SELECT CAST(v.periodo AS smallint) AS periodo
    FROM (VALUES (1), (2), (3), (4), (5), (6), (7), (8), (9), (10), (11), (12)) v (periodo)
    WHERE v.periodo <= (SELECT ultimo_periodo FROM limite)
),
rejilla AS (
    SELECT e.ejercicio, p.periodo, l.orden_pl, l.linea_pl, l.es_ingreso
    FROM (SELECT DISTINCT ejercicio FROM core.dim_tiempo) e
        CROSS JOIN periodos p
        CROSS JOIN (SELECT DISTINCT orden_pl, linea_pl, es_ingreso FROM core.dim_cuenta) l
),
observado AS (
    SELECT h.ejercicio, h.periodo, h.linea_pl,
           SUM(h.importe)                        AS importe
    FROM pl.v_hechos_escenario h
    WHERE h.tipo_escenario = N'Real'
      AND h.periodo <= (SELECT ultimo_periodo FROM limite)
    GROUP BY h.ejercicio, h.periodo, h.linea_pl
),
emparejado AS (
    SELECT
        g.ejercicio,
        g.periodo,
        g.orden_pl,
        g.linea_pl,
        g.es_ingreso,
        COALESCE(o.importe, 0)                         AS importe,
        LAG(COALESCE(o.importe, 0)) OVER (
            PARTITION BY g.linea_pl, g.periodo ORDER BY g.ejercicio
        ) AS importe_anterior,
        LAG(g.ejercicio) OVER (
            PARTITION BY g.linea_pl, g.periodo ORDER BY g.ejercicio
        ) AS ejercicio_anterior
    FROM rejilla g
        LEFT JOIN observado o
            ON  o.ejercicio = g.ejercicio
            AND o.periodo   = g.periodo
            AND o.linea_pl  = g.linea_pl
)
SELECT
    ejercicio,
    ejercicio_anterior,
    periodo,
    orden_pl,
    linea_pl,
    es_ingreso,
    importe                    AS importe_actual,
    importe_anterior,
    importe - importe_anterior AS variacion,
    ROUND(100 * (importe - importe_anterior) / NULLIF(ABS(importe_anterior), 0), 2)
                               AS variacion_pct
FROM emparejado
WHERE ejercicio_anterior IS NOT NULL;
GO


-- --- Resultado por centro de coste -----------------------------------------

-- Mismo perimetro de ingresos que v_pl_resumen, por el mismo motivo.
CREATE OR ALTER VIEW pl.v_resultado_por_centro AS
SELECT
    escenario_clave,
    escenario,
    tipo_escenario,
    ejercicio,
    ceco_codigo,
    ceco_nombre,
    ambito,
    estructura,
    unidad_negocio,
    SUM(CASE WHEN grupo = N'Ingresos'          THEN importe ELSE 0 END) AS ingresos,
    SUM(CASE WHEN grupo = N'Ingresos Diversos' THEN importe ELSE 0 END) AS ingresos_diversos,
    -SUM(CASE WHEN es_ingreso = 0              THEN importe ELSE 0 END) AS costes,
    SUM(importe)                                                       AS resultado,
    ROUND(
        100 * SUM(importe)
            / NULLIF(SUM(CASE WHEN grupo = N'Ingresos' THEN importe ELSE 0 END), 0),
        4
    )                                                                  AS margen_pct
FROM pl.v_hechos_escenario
GROUP BY
    escenario_clave, escenario, tipo_escenario, ejercicio,
    ceco_codigo, ceco_nombre, ambito, estructura, unidad_negocio;
GO


-- ===========================================================================
-- Controles (qa)
-- ===========================================================================

-- --- 1. Reconciliacion contra el P&L oficial -------------------------------

-- La tolerancia crece con las filas agregadas (n importes redondeados pueden
-- desviar su suma hasta n medias centesimas), con un suelo de 0,05. Con el
-- Excel simulado el cuadre es exacto, pero la regla es la que aplicaria a un
-- origen real.
CREATE OR ALTER VIEW qa.v_control_reconciliacion_ingresos AS
WITH modelo AS (
    SELECT f.escenario_clave,
           t.periodo,
           SUM(f.importe) AS ingresos_modelo,
           COUNT_BIG(*)   AS filas_agregadas
    FROM core.fact_escenario f
        JOIN core.dim_tiempo t ON t.fecha_clave   = f.fecha_clave
        JOIN core.dim_cuenta c ON c.cuenta_codigo = f.cuenta_codigo
    WHERE c.grupo = N'Ingresos'
    GROUP BY f.escenario_clave, t.periodo
),
comparacion AS (
    SELECT
        o.escenario_clave,
        o.periodo,
        o.ingresos_oficiales,
        COALESCE(m.ingresos_modelo, 0)                        AS ingresos_modelo,
        COALESCE(m.ingresos_modelo, 0) - o.ingresos_oficiales AS diferencia,
        COALESCE(m.filas_agregadas, 0)                        AS filas_agregadas,
        GREATEST(0.05, COALESCE(m.filas_agregadas, 0) * 0.005) AS tolerancia
    FROM qa.control_reconciliacion o
        LEFT JOIN modelo m
            ON  m.escenario_clave = o.escenario_clave
            AND m.periodo         = o.periodo
)
SELECT escenario_clave, periodo, ingresos_oficiales, ingresos_modelo,
       diferencia, filas_agregadas, tolerancia
FROM comparacion
WHERE ABS(diferencia) > tolerancia;
GO


-- --- 1b. Perimetro de ingresos de la capa de presentacion ------------------

-- Compara pl contra core sin tolerancia: las dos agregaciones recorren las
-- mismas filas, asi que cualquier diferencia es de definicion.
CREATE OR ALTER VIEW qa.v_control_perimetro_ingresos AS
WITH presentacion AS (
    SELECT escenario_clave, periodo, ingresos
    FROM pl.v_pl_resumen
),
almacen AS (
    SELECT f.escenario_clave,
           t.periodo,
           SUM(f.importe) AS ingresos
    FROM core.fact_escenario f
        JOIN core.dim_tiempo t ON t.fecha_clave   = f.fecha_clave
        JOIN core.dim_cuenta c ON c.cuenta_codigo = f.cuenta_codigo
    WHERE c.grupo = N'Ingresos'
    GROUP BY f.escenario_clave, t.periodo
)
SELECT
    COALESCE(p.escenario_clave, a.escenario_clave)    AS escenario_clave,
    COALESCE(p.periodo, a.periodo)                    AS periodo,
    p.ingresos                                        AS ingresos_presentacion,
    a.ingresos                                        AS ingresos_almacen,
    COALESCE(p.ingresos, 0) - COALESCE(a.ingresos, 0) AS diferencia
FROM presentacion p
    FULL JOIN almacen a
        ON  a.escenario_clave = p.escenario_clave
        AND a.periodo         = p.periodo
WHERE p.ingresos IS DISTINCT FROM a.ingresos;
GO


-- --- 2. Coherencia entre las dos tablas de hechos --------------------------

CREATE OR ALTER VIEW qa.v_control_cuadre_hechos AS
WITH agregado AS (
    SELECT escenario_clave, SUM(importe) AS importe, COUNT_BIG(*) AS filas
    FROM core.fact_escenario
    GROUP BY escenario_clave
),
detalle AS (
    SELECT escenario_clave, SUM(importe) AS importe, COUNT_BIG(*) AS filas
    FROM core.fact_resultado
    GROUP BY escenario_clave
),
comparacion AS (
    SELECT
        d.escenario_clave,
        a.importe                       AS importe_agregado,
        d.importe                       AS importe_detalle,
        a.importe - d.importe           AS diferencia,
        a.filas                         AS filas_agregado,
        d.filas                         AS filas_detalle,
        GREATEST(0.05, a.filas * 0.005) AS tolerancia
    FROM detalle d
        JOIN agregado a ON a.escenario_clave = d.escenario_clave
)
SELECT escenario_clave, importe_agregado, importe_detalle, diferencia,
       filas_agregado, filas_detalle, tolerancia
FROM comparacion
WHERE ABS(diferencia) > tolerancia;
GO


-- --- 3. El ejercicio del escenario y el del periodo coinciden --------------

CREATE OR ALTER VIEW qa.v_control_ejercicio_coherente AS
SELECT
    f.escenario_clave,
    e.ejercicio    AS ejercicio_escenario,
    t.ejercicio    AS ejercicio_periodo,
    COUNT_BIG(*)   AS filas,
    SUM(f.importe) AS importe
FROM core.fact_escenario f
    JOIN core.dim_escenario e ON e.escenario_clave = f.escenario_clave
    JOIN core.dim_tiempo    t ON t.fecha_clave     = f.fecha_clave
WHERE e.ejercicio <> t.ejercicio
GROUP BY f.escenario_clave, e.ejercicio, t.ejercicio;
GO


-- --- 4. La cobertura declarada coincide con los datos ----------------------

CREATE OR ALTER VIEW qa.v_control_cobertura_periodos AS
SELECT
    e.escenario_clave,
    e.escenario,
    e.periodos_cubiertos      AS periodos_declarados,
    COUNT(DISTINCT f.periodo) AS periodos_con_datos
FROM core.dim_escenario e
    LEFT JOIN core.fact_escenario f ON f.escenario_clave = e.escenario_clave
GROUP BY e.escenario_clave, e.escenario, e.periodos_cubiertos
HAVING COUNT(DISTINCT f.periodo) <> e.periodos_cubiertos;
GO


-- --- 5. Toda linea del P&L tiene orden de presentacion ---------------------

CREATE OR ALTER VIEW qa.v_control_orden_pl AS
SELECT
    c.linea_pl,
    COUNT_BIG(*)   AS cuentas,
    SUM(f.importe) AS importe_afectado
FROM core.dim_cuenta c
    LEFT JOIN core.fact_escenario f ON f.cuenta_codigo = c.cuenta_codigo
WHERE c.orden_pl = 999
GROUP BY c.linea_pl;
GO


-- --- Resumen informativo de la carga (siempre devuelve filas) --------------

CREATE OR ALTER VIEW qa.v_resumen_carga AS
SELECT CAST(N'core.dim_tiempo' AS nvarchar(40)) AS tabla,
       COUNT_BIG(*) AS filas, CAST(NULL AS decimal(38, 2)) AS importe_total
FROM core.dim_tiempo
UNION ALL SELECT N'core.dim_escenario',  COUNT_BIG(*), NULL         FROM core.dim_escenario
UNION ALL SELECT N'core.dim_centro',     COUNT_BIG(*), NULL         FROM core.dim_centro
UNION ALL SELECT N'core.dim_cuenta',     COUNT_BIG(*), NULL         FROM core.dim_cuenta
UNION ALL SELECT N'core.fact_escenario', COUNT_BIG(*), SUM(importe) FROM core.fact_escenario
UNION ALL SELECT N'core.fact_resultado', COUNT_BIG(*), SUM(importe) FROM core.fact_resultado
UNION ALL SELECT N'qa.pl_oficial',       COUNT_BIG(*), SUM(importe) FROM qa.pl_oficial;
GO
