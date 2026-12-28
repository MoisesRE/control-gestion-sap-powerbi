/* =============================================================================
   02_staging.sql
   Objetivo : Tablas de paso, una por CSV y con sus mismas columnas.
   Reglas   : Todo NVARCHAR. La conversión de tipos ocurre al pasar a dim y fact:
              un dato inválido detiene la carga y deshace la transacción.
              Las llena scripts/ejecutar_todo.py, así la cuenta de servicio de
              SQL Server no necesita permisos sobre la carpeta del proyecto.
   ============================================================================= */
USE BSC_QoriValle;
GO
DROP TABLE IF EXISTS stg.unidades;
CREATE TABLE stg.unidades (
    codigo                    NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    tipo                      NVARCHAR(400) NULL,
    orden                     NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.estados;
CREATE TABLE stg.estados (
    codigo                    NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    desde                     NVARCHAR(400) NULL,
    hasta                     NVARCHAR(400) NULL,
    color                     NVARCHAR(400) NULL,
    orden                     NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.perspectivas;
CREATE TABLE stg.perspectivas (
    codigo                    NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    peso                      NVARCHAR(400) NULL,
    orden                     NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.objetivos;
CREATE TABLE stg.objetivos (
    codigo                    NVARCHAR(400) NULL,
    perspectiva               NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    peso                      NVARCHAR(400) NULL,
    orden                     NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.responsables;
CREATE TABLE stg.responsables (
    codigo                    NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    cargo                     NVARCHAR(400) NULL,
    gerencia                  NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.indicadores;
CREATE TABLE stg.indicadores (
    codigo                    NVARCHAR(400) NULL,
    objetivo                  NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    numerador                 NVARCHAR(400) NULL,
    denominador               NVARCHAR(400) NULL,
    unidad_medida             NVARCHAR(400) NULL,
    decimales                 NVARCHAR(400) NULL,
    sentido                   NVARCHAR(400) NULL,
    regla                     NVARCHAR(400) NULL,
    frecuencia                NVARCHAR(400) NULL,
    peso                      NVARCHAR(400) NULL,
    responsable               NVARCHAR(400) NULL,
    origen_valor              NVARCHAR(400) NULL,
    origen_meta               NVARCHAR(400) NULL,
    impacto_tipo              NVARCHAR(400) NULL,
    impacto_regla             NVARCHAR(400) NULL,
    impacto_en_total          NVARCHAR(400) NULL,
    impacto_contenido_en      NVARCHAR(400) NULL,
    orden                     NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.indicador_unidad;
CREATE TABLE stg.indicador_unidad (
    indicador                 NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    se_evalua                 NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.iniciativas;
CREATE TABLE stg.iniciativas (
    codigo                    NVARCHAR(400) NULL,
    nombre                    NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    responsable               NVARCHAR(400) NULL,
    sponsor                   NVARCHAR(400) NULL,
    fecha_inicio              NVARCHAR(400) NULL,
    fecha_fin                 NVARCHAR(400) NULL,
    presupuesto               NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.iniciativa_indicador;
CREATE TABLE stg.iniciativa_indicador (
    iniciativa                NVARCHAR(400) NULL,
    indicador                 NVARCHAR(400) NULL,
    es_principal              NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.resultados;
CREATE TABLE stg.resultados (
    mes                       NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    escenario                 NVARCHAR(400) NULL,
    ventas_netas              NVARCHAR(400) NULL,
    costo_ventas              NVARCHAR(400) NULL,
    gasto_ventas              NVARCHAR(400) NULL,
    gasto_distribucion        NVARCHAR(400) NULL,
    gasto_administrativo      NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.ventas_apertura;
CREATE TABLE stg.ventas_apertura (
    mes                       NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    ventas_productos_nuevos   NVARCHAR(400) NULL,
    ventas_canales_nuevos     NVARCHAR(400) NULL,
    ventas_exportacion        NVARCHAR(400) NULL,
    costo_exportacion         NVARCHAR(400) NULL,
    ventas_top10              NVARCHAR(400) NULL,
    forecast_ventas           NVARCHAR(400) NULL,
    mercado_nacional          NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.ventas_historicas;
CREATE TABLE stg.ventas_historicas (
    mes                       NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    ventas_netas              NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.capital_trabajo;
CREATE TABLE stg.capital_trabajo (
    mes                       NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    cxc_inicial               NVARCHAR(400) NULL,
    ventas_credito            NVARCHAR(400) NULL,
    cobranzas                 NVARCHAR(400) NULL,
    cxc_final                 NVARCHAR(400) NULL,
    cxc_vencida               NVARCHAR(400) NULL,
    inventario_inicial        NVARCHAR(400) NULL,
    costo_produccion          NVARCHAR(400) NULL,
    costo_ventas              NVARCHAR(400) NULL,
    inventario_final          NVARCHAR(400) NULL,
    cxp_inicial               NVARCHAR(400) NULL,
    compras                   NVARCHAR(400) NULL,
    pagos                     NVARCHAR(400) NULL,
    cxp_final                 NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.operacion;
CREATE TABLE stg.operacion (
    mes                       NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    inventario_inicial_cajas  NVARCHAR(400) NULL,
    produccion_cajas          NVARCHAR(400) NULL,
    ventas_cajas              NVARCHAR(400) NULL,
    inventario_final_cajas    NVARCHAR(400) NULL,
    capacidad_cajas           NVARCHAR(400) NULL,
    produccion_ton            NVARCHAR(400) NULL,
    merma_ton                 NVARCHAR(400) NULL,
    horas_hombre              NVARCHAR(400) NULL,
    horas_estandar            NVARCHAR(400) NULL,
    horas_planificadas        NVARCHAR(400) NULL,
    costo_materiales          NVARCHAR(400) NULL,
    costo_mano_obra           NVARCHAR(400) NULL,
    costo_energia             NVARCHAR(400) NULL,
    costo_indirecto           NVARCHAR(400) NULL,
    energia_kwh               NVARCHAR(400) NULL,
    agua_m3                   NVARCHAR(400) NULL,
    residuos_ton              NVARCHAR(400) NULL,
    residuos_reciclados_ton   NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.indicadores_medidos;
CREATE TABLE stg.indicadores_medidos (
    mes                       NVARCHAR(400) NULL,
    indicador                 NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    numerador                 NVARCHAR(400) NULL,
    denominador               NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.metas;
CREATE TABLE stg.metas (
    mes                       NVARCHAR(400) NULL,
    indicador                 NVARCHAR(400) NULL,
    unidad                    NVARCHAR(400) NULL,
    meta                      NVARCHAR(400) NULL
);
GO
DROP TABLE IF EXISTS stg.avance_iniciativas;
CREATE TABLE stg.avance_iniciativas (
    mes                       NVARCHAR(400) NULL,
    iniciativa                NVARCHAR(400) NULL,
    avance_plan               NVARCHAR(400) NULL,
    avance_real               NVARCHAR(400) NULL,
    ejecutado_mes             NVARCHAR(400) NULL,
    ejecutado_acumulado       NVARCHAR(400) NULL
);
GO
