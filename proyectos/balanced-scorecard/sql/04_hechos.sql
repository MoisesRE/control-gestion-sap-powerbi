/* =============================================================================
   04_hechos.sql
   Objetivo : Hechos base, mediciones, metas, KPI mensual y cumplimiento.
   Grano    : mes × unidad (hechos base) y mes × KPI × unidad (indicadores).
              El mes se guarda como su primer día.
   ============================================================================= */
USE BSC_QoriValle;
GO
DROP TABLE IF EXISTS fact.Cumplimiento, fact.IndicadorMensual, fact.IndicadorMedido, fact.Meta, fact.AvanceIniciativa,
                     fact.Resultado, fact.VentaApertura, fact.VentaHistorica, fact.CapitalTrabajo, fact.Operacion;
GO
CREATE TABLE fact.Resultado (
    mes                  DATE          NOT NULL CONSTRAINT FK_Resultado_Fecha REFERENCES dim.Fecha (fecha),
    unidad               CHAR(3)       NOT NULL CONSTRAINT FK_Resultado_Unidad REFERENCES dim.Unidad (codigo),
    escenario            CHAR(4)       NOT NULL CONSTRAINT CK_Resultado_escenario CHECK (escenario IN ('REAL', 'PPTO')),
    ventas_netas         DECIMAL(19,2) NOT NULL,
    costo_ventas         DECIMAL(19,2) NOT NULL,       -- sin depreciación
    gasto_ventas         DECIMAL(19,2) NOT NULL,
    gasto_distribucion   DECIMAL(19,2) NOT NULL,
    gasto_administrativo DECIMAL(19,2) NOT NULL,       -- sin depreciación ni amortización
    margen_bruto    AS (ventas_netas - costo_ventas) PERSISTED,
    gasto_operativo AS (gasto_ventas + gasto_distribucion + gasto_administrativo) PERSISTED,
    ebitda          AS (ventas_netas - costo_ventas - gasto_ventas - gasto_distribucion - gasto_administrativo) PERSISTED,
    CONSTRAINT PK_Resultado PRIMARY KEY (mes, unidad, escenario),
    CONSTRAINT CK_Resultado_signo CHECK (ventas_netas >= 0 AND costo_ventas >= 0 AND gasto_ventas >= 0 AND gasto_distribucion >= 0 AND gasto_administrativo >= 0)
);
CREATE TABLE fact.VentaApertura (              -- cortes de la venta real; se solapan entre sí y no se suman
    mes                     DATE          NOT NULL CONSTRAINT FK_VentaApertura_Fecha REFERENCES dim.Fecha (fecha),
    unidad                  CHAR(3)       NOT NULL CONSTRAINT FK_VentaApertura_Unidad REFERENCES dim.Unidad (codigo),
    ventas_productos_nuevos DECIMAL(19,2) NOT NULL,
    ventas_canales_nuevos   DECIMAL(19,2) NOT NULL,
    ventas_exportacion      DECIMAL(19,2) NOT NULL,
    costo_exportacion       DECIMAL(19,2) NOT NULL,
    ventas_top10            DECIMAL(19,2) NOT NULL,
    forecast_ventas         DECIMAL(19,2) NOT NULL,
    mercado_nacional        DECIMAL(19,2) NOT NULL CONSTRAINT CK_VentaApertura_mercado CHECK (mercado_nacional > 0),
    CONSTRAINT PK_VentaApertura PRIMARY KEY (mes, unidad)
);
CREATE TABLE fact.VentaHistorica (             -- 2024: solo para medir el crecimiento de 2025
    mes          DATE          NOT NULL CONSTRAINT FK_VentaHistorica_Fecha REFERENCES dim.Fecha (fecha),
    unidad       CHAR(3)       NOT NULL CONSTRAINT FK_VentaHistorica_Unidad REFERENCES dim.Unidad (codigo),
    ventas_netas DECIMAL(19,2) NOT NULL CONSTRAINT CK_VentaHistorica CHECK (ventas_netas > 0),
    CONSTRAINT PK_VentaHistorica PRIMARY KEY (mes, unidad)
);
CREATE TABLE fact.CapitalTrabajo (
    mes                DATE          NOT NULL CONSTRAINT FK_CapitalTrabajo_Fecha REFERENCES dim.Fecha (fecha),
    unidad             CHAR(3)       NOT NULL CONSTRAINT FK_CapitalTrabajo_Unidad REFERENCES dim.Unidad (codigo),
    cxc_inicial        DECIMAL(19,2) NOT NULL,
    ventas_credito     DECIMAL(19,2) NOT NULL,
    cobranzas          DECIMAL(19,2) NOT NULL,
    cxc_final          DECIMAL(19,2) NOT NULL,
    cxc_vencida        DECIMAL(19,2) NOT NULL,
    inventario_inicial DECIMAL(19,2) NOT NULL,
    costo_produccion   DECIMAL(19,2) NOT NULL,
    costo_ventas       DECIMAL(19,2) NOT NULL,
    inventario_final   DECIMAL(19,2) NOT NULL,
    cxp_inicial        DECIMAL(19,2) NOT NULL,
    compras            DECIMAL(19,2) NOT NULL,
    pagos              DECIMAL(19,2) NOT NULL,
    cxp_final          DECIMAL(19,2) NOT NULL,
    CONSTRAINT PK_CapitalTrabajo PRIMARY KEY (mes, unidad),
    CONSTRAINT CK_CapitalTrabajo_flujos CHECK (cobranzas > 0 AND pagos > 0 AND cxc_vencida <= cxc_final)
);
CREATE TABLE fact.Operacion (
    mes                     DATE          NOT NULL CONSTRAINT FK_Operacion_Fecha REFERENCES dim.Fecha (fecha),
    unidad                  CHAR(3)       NOT NULL CONSTRAINT FK_Operacion_Unidad REFERENCES dim.Unidad (codigo),
    inventario_inicial_cajas INT          NOT NULL,
    produccion_cajas        INT           NOT NULL,
    ventas_cajas            INT           NOT NULL,
    inventario_final_cajas  INT           NOT NULL,
    capacidad_cajas         INT           NOT NULL,
    produccion_ton          DECIMAL(19,2) NOT NULL,
    merma_ton               DECIMAL(19,2) NOT NULL,
    horas_hombre            DECIMAL(19,2) NOT NULL,
    horas_estandar          DECIMAL(19,2) NOT NULL,
    horas_planificadas      DECIMAL(19,2) NOT NULL,
    costo_materiales        DECIMAL(19,2) NOT NULL,
    costo_mano_obra         DECIMAL(19,2) NOT NULL,
    costo_energia           DECIMAL(19,2) NOT NULL,
    costo_indirecto         DECIMAL(19,2) NOT NULL,
    energia_kwh             DECIMAL(19,2) NOT NULL,
    agua_m3                 DECIMAL(19,2) NOT NULL,
    residuos_ton            DECIMAL(19,2) NOT NULL,
    residuos_reciclados_ton DECIMAL(19,2) NOT NULL,
    costo_produccion AS (costo_materiales + costo_mano_obra + costo_energia + costo_indirecto) PERSISTED,
    CONSTRAINT PK_Operacion PRIMARY KEY (mes, unidad),
    CONSTRAINT CK_Operacion_limites CHECK (produccion_cajas > 0 AND inventario_final_cajas >= 0 AND produccion_cajas <= capacidad_cajas
                                           AND horas_estandar <= horas_planificadas AND residuos_reciclados_ton <= residuos_ton)
);
CREATE TABLE fact.IndicadorMedido (            -- KPI que llegan medidos de otros sistemas
    mes          DATE          NOT NULL CONSTRAINT FK_IndicadorMedido_Fecha REFERENCES dim.Fecha (fecha),
    indicador    CHAR(6)       NOT NULL,
    unidad       CHAR(3)       NOT NULL,
    numerador    DECIMAL(19,4) NOT NULL,
    denominador  DECIMAL(19,4) NULL,
    CONSTRAINT PK_IndicadorMedido PRIMARY KEY (indicador, unidad, mes),
    CONSTRAINT FK_IndicadorMedido_IndUni FOREIGN KEY (indicador, unidad) REFERENCES dim.IndicadorUnidad (indicador, unidad),
    CONSTRAINT CK_IndicadorMedido_den CHECK (denominador > 0)
);
CREATE TABLE fact.Meta (                       -- metas que no salen del presupuesto
    mes          DATE          NOT NULL CONSTRAINT FK_Meta_Fecha REFERENCES dim.Fecha (fecha),
    indicador    CHAR(6)       NOT NULL,
    unidad       CHAR(3)       NOT NULL,
    meta         DECIMAL(19,4) NOT NULL CONSTRAINT CK_Meta_signo CHECK (meta >= 0),
    CONSTRAINT PK_Meta PRIMARY KEY (indicador, unidad, mes),
    CONSTRAINT FK_Meta_IndUni FOREIGN KEY (indicador, unidad) REFERENCES dim.IndicadorUnidad (indicador, unidad)
);
/* KPI mensual. Todo se guarda como componentes aditivos: se suman entre unidades y
   meses, y recién después se divide. denominador NULL = KPI de regla SUMA. */
CREATE TABLE fact.IndicadorMensual (
    mes              DATE          NOT NULL CONSTRAINT FK_IndicadorMensual_Fecha REFERENCES dim.Fecha (fecha),
    indicador        CHAR(6)       NOT NULL,
    unidad           CHAR(3)       NOT NULL,
    numerador        DECIMAL(19,4) NOT NULL,
    denominador      DECIMAL(19,4) NULL,
    meta_numerador   DECIMAL(23,8) NOT NULL,
    meta_denominador DECIMAL(19,4) NULL,
    impacto_soles    DECIMAL(19,2) NULL,
    CONSTRAINT PK_IndicadorMensual PRIMARY KEY (indicador, unidad, mes),
    CONSTRAINT FK_IndicadorMensual_IndUni FOREIGN KEY (indicador, unidad) REFERENCES dim.IndicadorUnidad (indicador, unidad),
    CONSTRAINT CK_IndicadorMensual_den CHECK ((denominador IS NULL AND meta_denominador IS NULL) OR (denominador IS NOT NULL AND meta_denominador IS NOT NULL))
);
CREATE INDEX IX_IndicadorMensual_mes ON fact.IndicadorMensual (mes, unidad)
    INCLUDE (numerador, denominador, meta_numerador, meta_denominador, impacto_soles);
CREATE TABLE fact.AvanceIniciativa (
    mes                 DATE          NOT NULL CONSTRAINT FK_Avance_Fecha REFERENCES dim.Fecha (fecha),
    iniciativa          CHAR(6)       NOT NULL CONSTRAINT FK_Avance_Iniciativa REFERENCES dim.Iniciativa (codigo),
    avance_plan         DECIMAL(5,4)  NOT NULL CONSTRAINT CK_Avance_plan CHECK (avance_plan BETWEEN 0 AND 1),
    avance_real         DECIMAL(5,4)  NOT NULL CONSTRAINT CK_Avance_real CHECK (avance_real BETWEEN 0 AND 1),
    ejecutado_mes       DECIMAL(19,2) NOT NULL CONSTRAINT CK_Avance_ejecutado CHECK (ejecutado_mes >= 0),
    ejecutado_acumulado DECIMAL(19,2) NOT NULL,
    CONSTRAINT PK_AvanceIniciativa PRIMARY KEY (iniciativa, mes)
);
/* Consolidación de referencia para contrastar las medidas DAX. Power BI no la carga. */
CREATE TABLE fact.Cumplimiento (
    corte          DATE         NOT NULL CONSTRAINT FK_Cumplimiento_Fecha REFERENCES dim.Fecha (fecha),
    alcance        VARCHAR(5)   NOT NULL,      -- GRUPO o código de unidad
    nivel          VARCHAR(11)  NOT NULL CONSTRAINT CK_Cumplimiento_nivel CHECK (nivel IN ('KPI', 'OBJETIVO', 'PERSPECTIVA', 'TOTAL')),
    codigo         VARCHAR(6)   NOT NULL,
    valor_real     FLOAT        NULL,          -- solo nivel KPI, acumulado del año al corte
    valor_meta     FLOAT        NULL,
    cumplimiento   FLOAT        NULL CONSTRAINT CK_Cumplimiento_tope CHECK (cumplimiento BETWEEN 0 AND 1.2),
    estado         CHAR(3)      NULL CONSTRAINT FK_Cumplimiento_Estado REFERENCES dim.Estado (codigo),
    peso_efectivo  FLOAT        NOT NULL,      -- peso sobre el total tras repartir lo que no tiene dato
    kpi_con_dato   INT          NOT NULL,
    impacto_soles  DECIMAL(19,2) NULL,         -- solo nivel KPI
    CONSTRAINT PK_Cumplimiento PRIMARY KEY (corte, alcance, nivel, codigo)
);
GO
