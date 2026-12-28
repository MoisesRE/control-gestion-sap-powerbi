-- Configuración de las 40 reglas de reparto (cfg): FUENTE ÚNICA de verdad del reparto (H6).
-- Aquí viven las reglas, sus filtros de pool y de universo, los atributos de ejecución (columna de costo,
-- columna de canal, código/canal CH, CeCo de origen, canal fijo) y los universos especiales (SEDE_CENTRAL).
-- Los procedimientos (32-35) solo leen cfg; ningún otro script modifica cfg.
-- cfg.fn_filtro_sql traduce los filtros a SQL (único traductor, usado por el reparto y por ctl).
-- Idempotente: DROP + CREATE + INSERT.
USE [CostosABC_Portafolio];
GO

SET NOCOUNT ON;
GO

DROP TABLE IF EXISTS [cfg].[regla_filtro_pool];
DROP TABLE IF EXISTS [cfg].[regla_filtro_universo];
DROP TABLE IF EXISTS [cfg].[universo];
DROP TABLE IF EXISTS [cfg].[regla_reparto];
GO

CREATE TABLE [cfg].[regla_reparto] (
    [regla_id] VARCHAR(3) NOT NULL,
    [tabla_origen] NVARCHAR(100) NOT NULL,
    [codigo] NVARCHAR(20) NOT NULL,
    [actividad] NVARCHAR(120) NULL,
    [etapa] NVARCHAR(50) NOT NULL,
    [tipo_driver] VARCHAR(30) NOT NULL,
    [archivo_pool] NVARCHAR(100) NULL,
    [archivo_universo] NVARCHAR(100) NULL,
    [usa_pct_personal] BIT NOT NULL CONSTRAINT [df_regla_reparto_usa_pct_personal] DEFAULT ((0)),
    [signo] SMALLINT NOT NULL CONSTRAINT [df_regla_reparto_signo] DEFAULT ((-1)),
    [activo] BIT NOT NULL CONSTRAINT [df_regla_reparto_activo] DEFAULT ((1)),
    -- Atributos de ejecución (antes CASE @regla_id dentro de los SP).
    [columna_costo] NVARCHAR(100) NULL,   -- columna de costo en la tabla origen (reglas de costo directo)
    [columna_canal] NVARCHAR(100) NULL,   -- columna de canal en la tabla origen (NULL = Canal_Venta)
    [codigo_ch] NVARCHAR(20) NULL,        -- código de costo hundido cuando el canal = canal_ch
    [canal_ch] NVARCHAR(50) NULL,
    [canal_fijo] NVARCHAR(50) NULL,       -- canal asignado a todas las filas (R39)
    [ceco_origen] NVARCHAR(100) NULL,     -- CeCo de origen del pool; con varios separados por coma queda -1
    [nota] NVARCHAR(255) NULL,
    CONSTRAINT [pk_cfg_regla_reparto] PRIMARY KEY CLUSTERED ([regla_id]),
    CONSTRAINT [ck_regla_reparto_tipo_driver] CHECK
        ([tipo_driver] IN (N'INGRESO', N'PESO', N'VENTA', N'PESO_X_PCT_PERSONAL',
                           N'COSTO_DIRECTO_GUIA', N'COSTO_AGENCIA', N'OTRO'))
);

-- Filtros (H8: PK regla×columna×operador y FK a la regla). Operadores admitidos por fn_filtro_sql.
CREATE TABLE [cfg].[regla_filtro_pool] (
    [regla_id] VARCHAR(3) NOT NULL,
    [columna] NVARCHAR(100) NOT NULL,
    [operador] NVARCHAR(20) NOT NULL,
    [valor] NVARCHAR(255) NULL,
    CONSTRAINT [pk_cfg_regla_filtro_pool] PRIMARY KEY CLUSTERED ([regla_id], [columna], [operador]),
    CONSTRAINT [fk_cfg_regla_filtro_pool_regla] FOREIGN KEY ([regla_id]) REFERENCES [cfg].[regla_reparto] ([regla_id]),
    CONSTRAINT [ck_cfg_regla_filtro_pool_operador] CHECK
        ([operador] IN (N'=', N'<>', N'IN', N'NOT IN', N'IS NULL', N'IS NOT NULL'))
);

CREATE TABLE [cfg].[regla_filtro_universo] (
    [regla_id] VARCHAR(3) NOT NULL,
    [columna] NVARCHAR(100) NOT NULL,
    [operador] NVARCHAR(20) NOT NULL,
    [valor] NVARCHAR(255) NULL,
    CONSTRAINT [pk_cfg_regla_filtro_universo] PRIMARY KEY CLUSTERED ([regla_id], [columna], [operador]),
    CONSTRAINT [fk_cfg_regla_filtro_universo_regla] FOREIGN KEY ([regla_id]) REFERENCES [cfg].[regla_reparto] ([regla_id]),
    CONSTRAINT [ck_cfg_regla_filtro_universo_operador] CHECK
        ([operador] IN (N'=', N'<>', N'IN', N'NOT IN', N'IS NULL', N'IS NOT NULL'))
);

-- Universos especiales: subconjunto de un universo base definido por agencia (y cliente; '*' = todos).
CREATE TABLE [cfg].[universo] (
    [universo] NVARCHAR(100) NOT NULL,
    [universo_base] NVARCHAR(100) NOT NULL,
    [agencia] NVARCHAR(100) NOT NULL,
    [razon_social] NVARCHAR(40) NOT NULL CONSTRAINT [df_cfg_universo_razon_social] DEFAULT (N'*'),
    CONSTRAINT [pk_cfg_universo] PRIMARY KEY CLUSTERED ([universo], [agencia], [razon_social])
);
GO

WITH reglas
    (regla_id, tabla_origen, codigo, etapa, tipo_driver, archivo_pool, archivo_universo, usa_pct_personal, signo, nota)
AS (
    SELECT * FROM (VALUES
        (N'R00', N'BD_Ingresos', N'VE-001', N'0-Ventas', N'INGRESO', N'bd_ventas', N'bd_ventas', 0, 1, NULL),
        (N'R01', N'Y1_Administracion_Gestion_Est', N'AD-001', N'1-Administración', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CC-144; Costo y Gasto <> Ventas Cargo'),
        (N'R02', N'Y1_Administracion_Institucional', N'AD-004', N'1-Administración', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CC-038; fuente_venta = Institucional'),
        (N'R03', N'Y1_Administracion_Comun', N'AD-004', N'1-Administración', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CC-032; fuente_venta = Comun'),
        (N'R04', N'Y1_Administracion_Seguros', N'AD-003', N'1-Administración', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, SEGD/VIG. Y SEGUR, Grupo Seguros'),
        (N'R05', N'Y1_Administracion_Otros', N'AD-002', N'1-Administración', N'PESO', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, OTROS, Grupo fuera de 4 grupos (detalle S3.3)'),
        (N'R06', N'Y2_Almacen_Distribucion', N'AL-008', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'bd_ventas_trazabilidad', 1, -1, N'CC-015'),
        (N'R07', N'Y2_Almacen_Almacen', N'AL-012', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'CC-015; SEDE_CENTRAL'),
        (N'R08', N'Y2_Almacen_Innovacion', N'AL-005', N'2-Almacen Central', N'VENTA', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'CC-015; SEDE_CENTRAL; VENTA_X_PCT_PERSONAL'),
        (N'R09', N'Y2_Almacen_Fulfillment', N'AL-013', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'CC-015; SEDE_CENTRAL'),
        (N'R10', N'Y2_Almacen_Supervision_2', N'AL-006', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'CC-015; SEDE_CENTRAL'),
        (N'R11', N'Y2_Almacen_Supervision_3', N'AL-009', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'CeCos 058/111, MANO DE OBRA, 2 grupos (detalle S3.3); SEDE_CENTRAL'),
        (N'R12', N'Y2_Almacen_Crossdocking', N'AL-011', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'Idem R11; SEDE_CENTRAL'),
        (N'R13', N'Y2_Almacen_Montacarga', N'AL-001', N'2-Almacen Central', N'PESO_X_PCT_PERSONAL', N'bd_costos', N'SEDE_CENTRAL', 1, -1, N'Idem R11; SEDE_CENTRAL'),
        (N'R14', N'Y2_Almacen_Otros_Cargo', N'AL-010', N'2-Almacen Central', N'PESO', N'bd_costos', N'bd_ventas', 0, -1, N'7 CeCos (detalle S3.3); Cta Agrupada <> CTA-0183'),
        (N'R15', N'Y2_Almacen_Alquiler', N'AL-003', N'2-Almacen Central', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, ALQUILERES'),
        (N'R16', N'Y2_Almacen_Mantenimiento', N'AL-004', N'2-Almacen Central', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, MANTENIMIENTO, Grupo Mantenimiento Diversos'),
        (N'R17', N'Y2_Almacen_Seguridad', N'AL-002', N'2-Almacen Central', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, SEGD/VIG. Y SEGUR, Grupo Seguridad'),
        (N'R18', N'Y2_Almacen_Act_Complem', N'AL-007', N'2-Almacen Central', N'PESO', N'bd_costos', N'bd_ventas', 0, -1, N'CeCos 058/111, OTROS, Grupo dentro de 4 grupos (detalle S3.3)'),
        (N'R19', N'Y3_Troncal_Intercompany', N'TR-001', N'3-Troncales', N'PESO', N'bd_costos', N'z2_intercompany', 0, -1, N'CH-009 hundido; CC-058/101/111; NomAgrupador IN (FLETE TRONCAL PROPIO (UNES), INTERCOMPANY)'),
        (N'R20', N'Y3_Troncal_Propios', N'TR-002', N'3-Troncales', N'COSTO_DIRECTO_GUIA', N'z2_transporte_propio', N'z2_transporte_propio', 0, -1, N'CH-007 hundido; Costo_total_propio; tipo_manifiesto = 1-ManfiestoTroncal'),
        (N'R21', N'Y3_Troncal_Aereo', N'TR-003', N'3-Troncales', N'COSTO_DIRECTO_GUIA', N'z2_transporte_aereo', N'z2_transporte_aereo', 0, -1, N'CH-012 hundido; costo_aereo; todo'),
        (N'R22', N'Y3_Troncal_Terceros', N'TR-004', N'3-Troncales', N'COSTO_DIRECTO_GUIA', N'z2_transporte_tercero', N'z2_transporte_tercero', 0, -1, N'CH-003 hundido; Costo_total_tercero; tipo_manifiesto = 1-ManfiestoTroncal'),
        (N'R23', N'Y4_Reparto_Propios', N'RR-003', N'4-Recojo y Reparto', N'COSTO_DIRECTO_GUIA', N'z2_transporte_propio', N'z2_transporte_propio', 0, -1, N'CH-011 hundido; costo_equipo_propio; tipo_manifiesto = 3-ManfiestoReparto'),
        (N'R24', N'Y4_Reparto_Terceros', N'RR-001', N'4-Recojo y Reparto', N'COSTO_DIRECTO_GUIA', N'z2_transporte_tercero', N'z2_transporte_tercero', 0, -1, N'CH-010 hundido; Costo_total_tercero; tipo_manifiesto = 3-ManfiestoReparto'),
        (N'R25', N'Y4_Transferencia_Propios', N'RR-002', N'4-Recojo y Reparto', N'COSTO_DIRECTO_GUIA', N'z2_transporte_propio', N'z2_transporte_propio', 0, -1, N'CH-004 hundido; costo_equipo_propio; tipo_manifiesto = 2-ManfiestoTransferencia'),
        (N'R26', N'Y4_Transferencia_Terceros', N'RR-004', N'4-Recojo y Reparto', N'COSTO_DIRECTO_GUIA', N'z2_transporte_tercero', N'z2_transporte_tercero', 0, -1, N'CH-006 hundido; Costo_total_tercero; tipo_manifiesto = 2-ManfiestoTransferencia'),
        (N'R27', N'Y5_Estibas_Estibas', N'CA-004', N'5-Estibas', N'COSTO_AGENCIA', N'bd_age_costos', N'bd_age_costos', 0, -1, N'CH-005 hundido; costo_estibas <> 0'),
        (N'R28', N'Y5_Estibas_Montacargas', N'CA-002', N'5-Estibas', N'COSTO_AGENCIA', N'bd_age_costos', N'bd_age_costos', 0, -1, N'CH-013 hundido; costo_montacarga <> 0'),
        (N'R29', N'Y5_Estibas_Alquiler_Mont', N'CA-005', N'5-Estibas', N'PESO', N'bd_costos', N'SEDE_CENTRAL', 0, -1, N'CeCos 058/111, ALQUILERES PROVINCIAS; SEDE_CENTRAL'),
        (N'R30', N'Y6_Agencia_Operacion', N'CA-003', N'6-Agencia | Cedis', N'COSTO_AGENCIA', N'bd_age_costos', N'bd_age_costos', 0, -1, N'CH-002 hundido; Ceco_Agencia no vacio'),
        (N'R31', N'Y7_HubSur_Operaciones', N'HS-002', N'7-Hub Sur', N'COSTO_AGENCIA', N'bd_hub_sur_costos', N'bd_hub_sur_costos', 0, -1, N'CH-008 hundido; CF_Super_Ope; todo'),
        (N'R32', N'Y7_HubSur_Crossdocking', N'HS-001', N'7-Hub Sur', N'COSTO_AGENCIA', N'bd_hub_sur_costos', N'bd_hub_sur_costos', 0, -1, N'CH-008 hundido; CF_Opera_Cro; todo'),
        (N'R33', N'Y7_HubSur_TransLocal', N'HS-004', N'7-Hub Sur', N'COSTO_AGENCIA', N'bd_hub_sur_costos', N'bd_hub_sur_costos', 0, -1, N'CH-008 hundido; CF_Local_Pro; todo'),
        (N'R34', N'Y7_HubSur_Fijos', N'HS-003', N'7-Hub Sur', N'COSTO_AGENCIA', N'bd_hub_sur_costos', N'bd_hub_sur_costos', 0, -1, N'CH-008 hundido; CF_Fijos_Otro; todo'),
        (N'R35', N'Y8_Tipo_de_Cambio', N'TC-001', N'8-Tipo de Cambio', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CC-049; Cta Agrupada = CTA-0183'),
        (N'R36', N'Y9_Soporte_Agencia', N'SD-003', N'9-Apoyo Directo', N'COSTO_AGENCIA', N'bd_age_costos', N'bd_age_costos', 0, -1, N'costo_soporte_total; Canal_Venta <> CH Agencias'),
        (N'R37', N'Y9_Soporte_Mantenimiento', N'SD-001', N'9-Apoyo Directo', N'COSTO_DIRECTO_GUIA', N'z3_soporte_mantenimiento', N'z3_soporte_mantenimiento', 0, -1, N'costo_soporte_mto; Venta_contable <> 0'),
        (N'R38', N'Y9_Soporte_Prevencion', N'SD-002', N'9-Apoyo Directo', N'VENTA', N'bd_costos', N'bd_ventas', 0, -1, N'CeCo APOYO DIRECTO; Cta Agrupada = Prevencion'),
        (N'R39', N'Y10_Equipos_Inactivos', N'CH-001', N'10-Costos Hundidos', N'OTRO', N'costos_equipos_propios', N'costos_equipos_propios', 0, -1, N'Costo_Total; Distribuido = No Distribuido, Tipo IN (Movil, Troncal)')
    ) AS v(regla_id, tabla_origen, codigo, etapa, tipo_driver, archivo_pool, archivo_universo, usa_pct_personal, signo, nota)
)
INSERT INTO [cfg].[regla_reparto]
    ([regla_id], [tabla_origen], [codigo], [actividad], [etapa], [tipo_driver],
     [archivo_pool], [archivo_universo], [usa_pct_personal], [signo], [activo], [nota])
SELECT
    r.regla_id,
    r.tabla_origen,
    r.codigo,
    COALESCE(a.actividad, r.codigo),
    r.etapa,
    r.tipo_driver,
    r.archivo_pool,
    r.archivo_universo,
    r.usa_pct_personal,
    r.signo,
    1,
    r.nota
FROM reglas AS r
LEFT JOIN [dw].[dim_actividad] AS a ON a.codigo = r.codigo;
GO

INSERT INTO [cfg].[regla_filtro_pool] ([regla_id], [columna], [operador], [valor])
VALUES
    (N'R01', N'CeCo FINAL', N'=', N'CC-144'),
    (N'R01', N'Costo y Gasto', N'<>', N'Ventas Cargo'),
    (N'R02', N'CeCo FINAL', N'=', N'CC-038'),
    (N'R03', N'CeCo FINAL', N'=', N'CC-032'),
    (N'R04', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R04', N'grupo_operativo', N'=', N'SEGD, VIG. Y SEGUR'),
    (N'R04', N'Grupo', N'=', N'Seguros'),
    (N'R05', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R05', N'grupo_operativo', N'=', N'OTROS'),
    (N'R05', N'Grupo', N'NOT IN', N'Depreciacion|Gastos de Viaje|Suministros|Ingresos Diversos'),
    (N'R06', N'CeCo FINAL', N'=', N'CC-015'),
    (N'R07', N'CeCo FINAL', N'=', N'CC-015'),
    (N'R08', N'CeCo FINAL', N'=', N'CC-015'),
    (N'R09', N'CeCo FINAL', N'=', N'CC-015'),
    (N'R10', N'CeCo FINAL', N'=', N'CC-015'),
    (N'R11', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R11', N'grupo_operativo', N'=', N'MANO DE OBRA'),
    (N'R11', N'Grupo', N'IN', N'Mano de Obra|Otros Gastos Personal'),
    (N'R12', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R12', N'grupo_operativo', N'=', N'MANO DE OBRA'),
    (N'R12', N'Grupo', N'IN', N'Mano de Obra|Otros Gastos Personal'),
    (N'R13', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R13', N'grupo_operativo', N'=', N'MANO DE OBRA'),
    (N'R13', N'Grupo', N'IN', N'Mano de Obra|Otros Gastos Personal'),
    (N'R14', N'CeCo FINAL', N'IN', N'CC-049|CC-060|CC-099|CC-026|CC-067|CC-016|CC-085'),
    (N'R14', N'Cta Agrupada', N'<>', N'CTA-0183'),
    (N'R15', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R15', N'grupo_operativo', N'=', N'ALQUILERES'),
    (N'R16', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R16', N'grupo_operativo', N'=', N'MANTENIMIENTO'),
    (N'R16', N'Grupo', N'=', N'Mantenimiento Diversos'),
    (N'R17', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R17', N'grupo_operativo', N'=', N'SEGD, VIG. Y SEGUR'),
    (N'R17', N'Grupo', N'=', N'Seguridad'),
    (N'R18', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R18', N'grupo_operativo', N'=', N'OTROS'),
    (N'R18', N'Grupo', N'IN', N'Depreciacion|Gastos de Viaje|Suministros|Ingresos Diversos'),
    (N'R19', N'CeCo FINAL', N'IN', N'CC-058|CC-101|CC-111'),
    (N'R19', N'NomAgrupador_nuevo', N'IN', N'FLETE TRONCAL PROPIO (UNES)|INTERCOMPANY'),
    (N'R29', N'CeCo FINAL', N'IN', N'CC-058|CC-111'),
    (N'R29', N'grupo_operativo', N'=', N'ALQUILERES PROVINCIAS'),
    (N'R35', N'CeCo FINAL', N'=', N'CC-049'),
    (N'R35', N'Cta Agrupada', N'=', N'CTA-0183'),
    (N'R38', N'CeCo FINAL', N'=', N'APOYO DIRECTO'),
    (N'R38', N'Cta Agrupada', N'=', N'Prevencion');
GO

INSERT INTO [cfg].[regla_filtro_universo] ([regla_id], [columna], [operador], [valor])
VALUES
    (N'R02', N'fuente_venta', N'=', N'Institucional'),
    (N'R03', N'fuente_venta', N'=', N'Comun'),
    (N'R20', N'tipo_manifiesto', N'=', N'1-ManfiestoTroncal'),
    (N'R22', N'tipo_manifiesto', N'=', N'1-ManfiestoTroncal'),
    (N'R23', N'tipo_manifiesto', N'=', N'3-ManfiestoReparto'),
    (N'R24', N'tipo_manifiesto', N'=', N'3-ManfiestoReparto'),
    (N'R25', N'tipo_manifiesto', N'=', N'2-ManfiestoTransferencia'),
    (N'R26', N'tipo_manifiesto', N'=', N'2-ManfiestoTransferencia'),
    (N'R27', N'costo_estibas', N'<>', N'0'),
    (N'R28', N'costo_montacarga', N'<>', N'0'),
    (N'R30', N'Ceco_Agencia', N'IS NOT NULL', NULL),
    (N'R30', N'Ceco_Agencia', N'<>', N''),
    (N'R36', N'Canal_Venta', N'<>', N'CH Agencias'),
    (N'R37', N'Venta_contable', N'<>', N'0'),
    (N'R39', N'Distribuido', N'=', N'No Distribuido'),
    (N'R39', N'Tipo', N'IN', N'Movil|Troncal');
GO

-- ============================================================
-- Atributos de ejecución por regla (antes CASE @regla_id en los SP 32-35)
-- ============================================================
UPDATE r
SET [columna_costo] = v.[columna_costo],
    [columna_canal] = v.[columna_canal],
    [codigo_ch] = v.[codigo_ch],
    [canal_ch] = v.[canal_ch],
    [canal_fijo] = v.[canal_fijo],
    [ceco_origen] = v.[ceco_origen]
FROM [cfg].[regla_reparto] AS r
INNER JOIN (VALUES
    -- regla, columna_costo, columna_canal, codigo_ch, canal_ch, canal_fijo, ceco_origen
    (N'R01', NULL, NULL, NULL, NULL, NULL, N'CC-144'),
    (N'R02', NULL, NULL, NULL, NULL, NULL, N'CC-038'),
    (N'R03', NULL, NULL, NULL, NULL, NULL, N'CC-032'),
    (N'R04', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R05', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R06', NULL, NULL, NULL, NULL, NULL, N'CC-015'),
    (N'R07', NULL, NULL, NULL, NULL, NULL, N'CC-015'),
    (N'R08', NULL, NULL, NULL, NULL, NULL, N'CC-015'),
    (N'R09', NULL, NULL, NULL, NULL, NULL, N'CC-015'),
    (N'R10', NULL, NULL, NULL, NULL, NULL, N'CC-015'),
    (N'R11', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R12', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R13', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R14', NULL, NULL, NULL, NULL, NULL, N'CC-049'),
    (N'R15', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R16', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R17', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R18', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R19', NULL, NULL, N'CH-009', N'CH Intercompany', NULL, N'CC-058'),
    (N'R20', N'Costo_total_propio', NULL, N'CH-007', N'CH Troncal P.', NULL, N'CC-058, CC-013'),
    (N'R21', N'costo_aereo', NULL, N'CH-012', N'CH Aereo', NULL, N'CC-058'),
    (N'R22', N'Costo_total_tercero', NULL, N'CH-003', N'CH Troncal T.', NULL, N'CC-058'),
    (N'R23', N'costo_equipo_propio', NULL, N'CH-011', N'CH Reparto P.', NULL, N'CC-058, CC-013'),
    (N'R24', N'Costo_total_tercero', NULL, N'CH-010', N'CH Reparto T.', NULL, N'CC-058'),
    (N'R25', N'costo_equipo_propio', NULL, N'CH-004', N'CH Transferencia P.', NULL, N'CC-058, CC-013'),
    (N'R26', N'Costo_total_tercero', NULL, N'CH-006', N'CH Transferencia T.', NULL, N'CC-058'),
    (N'R27', N'costo_estibas', N'Canal_Venta_Estibas', N'CH-005', N'CH Estibas', NULL, N'CC-058'),
    (N'R28', N'costo_montacarga', N'Canal_Venta_Montacarga', N'CH-013', N'CH Montacargas', NULL, N'CC-058'),
    (N'R29', NULL, NULL, NULL, NULL, NULL, N'CC-058'),
    (N'R30', N'costo_agencia_total', NULL, N'CH-002', N'CH Agencias', NULL, N'CECO-AGEN'),
    (N'R31', N'CF_Super_Ope', NULL, N'CH-008', N'CH Hub Sur', NULL, N'CC-101'),
    (N'R32', N'CF_Opera_Cro', NULL, N'CH-008', N'CH Hub Sur', NULL, N'CC-101'),
    (N'R33', N'CF_Local_Pro', NULL, N'CH-008', N'CH Hub Sur', NULL, N'CC-101'),
    (N'R34', N'CF_Fijos_Otro', NULL, N'CH-008', N'CH Hub Sur', NULL, N'CC-101'),
    (N'R35', NULL, NULL, NULL, NULL, NULL, N'CC-049'),
    (N'R36', N'costo_soporte_total', NULL, NULL, NULL, NULL, N'APOYO DIRECTO'),
    (N'R37', N'costo_soporte_mto', NULL, NULL, NULL, NULL, N'APOYO DIRECTO'),
    (N'R38', NULL, NULL, NULL, NULL, NULL, N'APOYO DIRECTO'),
    (N'R39', N'Costo_Total', NULL, NULL, NULL, N'Flota Inactiva', NULL)
) AS v ([regla_id], [columna_costo], [columna_canal], [codigo_ch], [canal_ch], [canal_fijo], [ceco_origen])
    ON v.[regla_id] = r.[regla_id];
GO

-- Universo SEDE_CENTRAL (R07-R13, R29): ventas de las agencias de la sede central y dos clientes In-House.
INSERT INTO [cfg].[universo] ([universo], [universo_base], [agencia], [razon_social])
VALUES
    (N'SEDE_CENTRAL', N'bd_ventas', N'Oficina Central', N'*'),
    (N'SEDE_CENTRAL', N'bd_ventas', N'O.P. Sede Costa', N'*'),
    (N'SEDE_CENTRAL', N'bd_ventas', N'Televentas', N'*'),
    (N'SEDE_CENTRAL', N'bd_ventas', N'Oficina In-House 04', N'Cliente 1397'),
    (N'SEDE_CENTRAL', N'bd_ventas', N'Oficina In-House 01', N'Cliente 2777');
GO

-- ============================================================
-- Traductor único de filtros cfg -> SQL (lo usan el reparto y ctl.usp_calcular_pools).
-- @ambito: POOL | UNIVERSO. @tabla: objeto cuyas columnas definen el tipo (texto o numérico).
-- Semántica: '=' e 'IN' excluyen NULL; '<>' y 'NOT IN' incluyen NULL en texto (ISNULL(col, ''))
-- y lo tratan como 0 en columnas numéricas (ISNULL(col, 0)). Literales escapados sin límite de longitud.
-- Una columna inexistente produce SQL inválido: el SP falla y el orquestador lo reporta.
-- ============================================================
CREATE OR ALTER FUNCTION [cfg].[fn_filtro_sql]
(
    @regla_id VARCHAR(3),
    @ambito VARCHAR(10),
    @tabla NVARCHAR(256),
    @alias SYSNAME
)
RETURNS NVARCHAR(MAX)
AS
BEGIN
    DECLARE @where NVARCHAR(MAX);

    WITH f AS (
        SELECT [columna], [operador], [valor] FROM [cfg].[regla_filtro_pool]
        WHERE [regla_id] = @regla_id AND @ambito = 'POOL'
        UNION ALL
        SELECT [columna], [operador], [valor] FROM [cfg].[regla_filtro_universo]
        WHERE [regla_id] = @regla_id AND @ambito = 'UNIVERSO'
    ),
    t AS (
        SELECT
            f.[columna], f.[operador], f.[valor],
            CASE WHEN @alias = N'' THEN N'' ELSE QUOTENAME(@alias) + N'.' END + QUOTENAME(f.[columna]) AS [col],
            CASE WHEN TYPE_NAME(c.[system_type_id]) IN (N'decimal', N'numeric', N'int', N'bigint', N'smallint',
                                                        N'tinyint', N'float', N'real', N'money') THEN 1 ELSE 0 END AS [es_num]
        FROM f
        LEFT JOIN sys.columns AS c ON c.[object_id] = OBJECT_ID(@tabla) AND c.[name] = f.[columna]
    ),
    l AS (
        -- 'a|b|c' se convierte en una lista de literales sustituyendo el separador.
        SELECT
            t.[columna], t.[operador], t.[col],
            q.[ini] + e.[val] + q.[fin] AS [lit],
            q.[ini] + REPLACE(e.[val], N'|', q.[fin] + N', ' + q.[ini]) + q.[fin] AS [lista],
            CASE WHEN t.[es_num] = 1 THEN N'ISNULL(' + t.[col] + N', 0)'
                 ELSE N'ISNULL(' + t.[col] + N', N'''')' END AS [col_nulo]
        FROM t
        CROSS APPLY (SELECT CONVERT(NVARCHAR(MAX), REPLACE(t.[valor], N'''', N'''''')) AS [val]) AS e
        CROSS APPLY (SELECT CASE WHEN t.[es_num] = 1 THEN N'CONVERT(DECIMAL(38,10), N''' ELSE N'N''' END AS [ini],
                            CASE WHEN t.[es_num] = 1 THEN N''')' ELSE N'''' END AS [fin]) AS q
    )
    SELECT @where = STRING_AGG(CONVERT(NVARCHAR(MAX),
        CASE [operador]
            WHEN N'=' THEN [col] + N' = ' + [lit]
            WHEN N'<>' THEN [col_nulo] + N' <> ' + [lit]
            WHEN N'IN' THEN [col] + N' IN (' + [lista] + N')'
            WHEN N'NOT IN' THEN [col_nulo] + N' NOT IN (' + [lista] + N')'
            WHEN N'IS NULL' THEN [col] + N' IS NULL'
            WHEN N'IS NOT NULL' THEN [col] + N' IS NOT NULL'
        END), N' AND ') WITHIN GROUP (ORDER BY [columna], [operador])
    FROM l;

    RETURN ISNULL(@where, N'');
END;
GO
