/* =============================================================================
   05_carga.sql
   Objetivo : Procedimientos de carga stg -> dim y fact.
   Idempotencia: recarga completa dentro de una transacción (vaciar y volver a
              insertar). Cargar dos veces deja las mismas filas; si algo falla,
              se deshace todo y la base queda como estaba.
   ============================================================================= */
USE BSC_QoriValle;
GO
CREATE OR ALTER PROCEDURE dim.usp_CargarDimensiones
AS
BEGIN
    SET NOCOUNT ON;
    INSERT dim.Fecha (fecha, anio, mes, mes_nombre, mes_corto, trimestre, inicio_mes, anio_mes, en_reporte)
    SELECT f.fecha, YEAR(f.fecha), MONTH(f.fecha), n.nombre, LEFT(n.nombre, 3), DATEPART(QUARTER, f.fecha),
           DATEFROMPARTS(YEAR(f.fecha), MONTH(f.fecha), 1), YEAR(f.fecha) * 100 + MONTH(f.fecha), IIF(YEAR(f.fecha) >= 2025, 1, 0)
    FROM GENERATE_SERIES(0, DATEDIFF(DAY, '20240101', '20261231')) AS s
    CROSS APPLY (SELECT DATEADD(DAY, s.value, CONVERT(DATE, '20240101')) AS fecha) AS f
    JOIN (VALUES (1, N'Enero'), (2, N'Febrero'), (3, N'Marzo'), (4, N'Abril'), (5, N'Mayo'), (6, N'Junio'), (7, N'Julio'),
                 (8, N'Agosto'), (9, N'Setiembre'), (10, N'Octubre'), (11, N'Noviembre'), (12, N'Diciembre')) AS n (mes, nombre)
      ON n.mes = MONTH(f.fecha);

    INSERT dim.Unidad (codigo, nombre, tipo, orden) SELECT codigo, nombre, tipo, orden FROM stg.unidades;
    INSERT dim.Estado (codigo, nombre, desde, hasta, color, orden) SELECT codigo, nombre, desde, hasta, color, orden FROM stg.estados;
    INSERT dim.Perspectiva (codigo, nombre, peso, orden) SELECT codigo, nombre, peso, orden FROM stg.perspectivas;
    INSERT dim.Objetivo (codigo, perspectiva, nombre, peso, orden) SELECT codigo, perspectiva, nombre, peso, orden FROM stg.objetivos;
    INSERT dim.Responsable (codigo, nombre, cargo, gerencia, unidad) SELECT codigo, nombre, cargo, gerencia, unidad FROM stg.responsables;
    INSERT dim.Indicador (codigo, objetivo, nombre, numerador, denominador, unidad_medida, decimales, sentido, regla, frecuencia, peso, responsable,
                          origen_valor, origen_meta, impacto_tipo, impacto_regla, impacto_en_total, impacto_contenido_en, orden)
    SELECT codigo, objetivo, nombre, numerador, denominador, unidad_medida, decimales, sentido, regla, frecuencia, peso, responsable,
           origen_valor, origen_meta, impacto_tipo, impacto_regla, impacto_en_total, impacto_contenido_en, orden
    FROM stg.indicadores;
    INSERT dim.IndicadorUnidad (indicador, unidad, se_evalua) SELECT indicador, unidad, se_evalua FROM stg.indicador_unidad;
    INSERT dim.Iniciativa (codigo, nombre, unidad, responsable, sponsor, fecha_inicio, fecha_fin, presupuesto)
    SELECT codigo, nombre, unidad, responsable, sponsor, CONVERT(DATE, fecha_inicio, 23), CONVERT(DATE, fecha_fin, 23), presupuesto FROM stg.iniciativas;
    INSERT dim.IniciativaIndicador (iniciativa, indicador, es_principal) SELECT iniciativa, indicador, es_principal FROM stg.iniciativa_indicador;
END;
GO
CREATE OR ALTER PROCEDURE fact.usp_CargarHechosBase
AS
BEGIN
    SET NOCOUNT ON;
    INSERT fact.Resultado (mes, unidad, escenario, ventas_netas, costo_ventas, gasto_ventas, gasto_distribucion, gasto_administrativo)
    SELECT CONVERT(DATE, mes, 23), unidad, escenario, ventas_netas, costo_ventas, gasto_ventas, gasto_distribucion, gasto_administrativo FROM stg.resultados;
    INSERT fact.VentaApertura (mes, unidad, ventas_productos_nuevos, ventas_canales_nuevos, ventas_exportacion, costo_exportacion, ventas_top10, forecast_ventas, mercado_nacional)
    SELECT CONVERT(DATE, mes, 23), unidad, ventas_productos_nuevos, ventas_canales_nuevos, ventas_exportacion, costo_exportacion, ventas_top10, forecast_ventas, mercado_nacional FROM stg.ventas_apertura;
    INSERT fact.VentaHistorica (mes, unidad, ventas_netas) SELECT CONVERT(DATE, mes, 23), unidad, ventas_netas FROM stg.ventas_historicas;
    INSERT fact.CapitalTrabajo (mes, unidad, cxc_inicial, ventas_credito, cobranzas, cxc_final, cxc_vencida, inventario_inicial, costo_produccion,
                                costo_ventas, inventario_final, cxp_inicial, compras, pagos, cxp_final)
    SELECT CONVERT(DATE, mes, 23), unidad, cxc_inicial, ventas_credito, cobranzas, cxc_final, cxc_vencida, inventario_inicial, costo_produccion,
           costo_ventas, inventario_final, cxp_inicial, compras, pagos, cxp_final FROM stg.capital_trabajo;
    INSERT fact.Operacion (mes, unidad, inventario_inicial_cajas, produccion_cajas, ventas_cajas, inventario_final_cajas, capacidad_cajas, produccion_ton,
                           merma_ton, horas_hombre, horas_estandar, horas_planificadas, costo_materiales, costo_mano_obra, costo_energia, costo_indirecto,
                           energia_kwh, agua_m3, residuos_ton, residuos_reciclados_ton)
    SELECT CONVERT(DATE, mes, 23), unidad, inventario_inicial_cajas, produccion_cajas, ventas_cajas, inventario_final_cajas, capacidad_cajas, produccion_ton,
           merma_ton, horas_hombre, horas_estandar, horas_planificadas, costo_materiales, costo_mano_obra, costo_energia, costo_indirecto,
           energia_kwh, agua_m3, residuos_ton, residuos_reciclados_ton FROM stg.operacion;
    INSERT fact.IndicadorMedido (mes, indicador, unidad, numerador, denominador)
    SELECT CONVERT(DATE, mes, 23), indicador, unidad, numerador, CONVERT(DECIMAL(19,4), denominador) FROM stg.indicadores_medidos;
    INSERT fact.Meta (mes, indicador, unidad, meta) SELECT CONVERT(DATE, mes, 23), indicador, unidad, meta FROM stg.metas;
    INSERT fact.AvanceIniciativa (mes, iniciativa, avance_plan, avance_real, ejecutado_mes, ejecutado_acumulado)
    SELECT CONVERT(DATE, mes, 23), iniciativa, avance_plan, avance_real, ejecutado_mes, ejecutado_acumulado FROM stg.avance_iniciativas;
END;
GO
