-- ============================================================
-- 03_dimensiones.sql
-- Dimensiones del modelo estrella (esquema dw). Idempotente.
-- Todas llevan miembro -1 'No asignado' para claves huérfanas.
-- ============================================================
USE RutaAndina_DW;
GO
SET DATEFIRST 1;  -- lunes = 1
GO

-- ------------------------------------------------------------
-- dim_feriado  (feriados nacionales de Perú; lista a validar)
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.dim_feriado', N'U') IS NOT NULL DROP TABLE dw.dim_feriado;
CREATE TABLE dw.dim_feriado (
    feriado_key   INT IDENTITY(1,1) NOT NULL,
    fecha         DATE NOT NULL,
    nombre_feriado VARCHAR(80) NULL,
    CONSTRAINT PK_dim_feriado PRIMARY KEY (feriado_key)
);
GO

INSERT INTO dw.dim_feriado (fecha, nombre_feriado) VALUES
 ('2025-01-01','Año Nuevo'),
 ('2025-04-17','Jueves Santo'),
 ('2025-04-18','Viernes Santo'),
 ('2025-05-01','Día del Trabajo'),
 ('2025-06-07','Batalla de Arica y Día de la Bandera'),
 ('2025-06-29','San Pedro y San Pablo'),
 ('2025-07-23','Día de la Fuerza Aérea del Perú'),
 ('2025-07-28','Fiestas Patrias'),
 ('2025-07-29','Fiestas Patrias'),
 ('2025-08-06','Batalla de Junín'),
 ('2025-08-30','Santa Rosa de Lima'),
 ('2025-10-08','Combate de Angamos'),
 ('2025-11-01','Todos los Santos'),
 ('2025-12-08','Inmaculada Concepción'),
 ('2025-12-25','Navidad'),
 ('2026-01-01','Año Nuevo'),
 ('2026-04-02','Jueves Santo'),
 ('2026-04-03','Viernes Santo'),
 ('2026-05-01','Día del Trabajo'),
 ('2026-06-07','Batalla de Arica y Día de la Bandera'),
 ('2026-06-29','San Pedro y San Pablo'),
 ('2026-07-23','Día de la Fuerza Aérea del Perú'),
 ('2026-07-28','Fiestas Patrias'),
 ('2026-07-29','Fiestas Patrias'),
 ('2026-08-06','Batalla de Junín'),
 ('2026-08-30','Santa Rosa de Lima'),
 ('2026-10-08','Combate de Angamos'),
 ('2026-11-01','Todos los Santos'),
 ('2026-12-08','Inmaculada Concepción'),
 ('2026-12-25','Navidad');
GO

-- ------------------------------------------------------------
-- dim_fecha  2025-01-01 .. 2026-12-31
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.dim_fecha', N'U') IS NOT NULL DROP TABLE dw.dim_fecha;
CREATE TABLE dw.dim_fecha (
    fecha_key               INT NOT NULL,
    fecha                   DATE NOT NULL,
    anio                    SMALLINT NOT NULL,
    trimestre               TINYINT NOT NULL,
    mes                     TINYINT NOT NULL,
    nombre_mes              VARCHAR(20) NOT NULL,
    anio_mes                CHAR(7) NOT NULL,
    id_mes                  INT NOT NULL,
    dia_semana_num          TINYINT NOT NULL,
    dia_semana_nombre       VARCHAR(15) NOT NULL,
    es_domingo              BIT NOT NULL,
    es_feriado              BIT NOT NULL,
    nombre_feriado          VARCHAR(80) NULL,
    es_laborable            BIT NOT NULL,
    dia_laborable_del_mes   INT NULL,
    dias_laborables_mes     INT NOT NULL,
    es_fecha_corte_o_anterior BIT NOT NULL,
    CONSTRAINT PK_dim_fecha PRIMARY KEY (fecha_key)
);
GO

;WITH fechas AS (
    SELECT CAST('2025-01-01' AS DATE) AS fecha
    UNION ALL
    SELECT DATEADD(DAY, 1, fecha) FROM fechas WHERE fecha < '2026-12-31'
),
base AS (
    SELECT
        CAST(CONVERT(CHAR(8), c.fecha, 112) AS INT) AS fecha_key,
        c.fecha,
        YEAR(c.fecha) AS anio,
        DATEPART(QUARTER, c.fecha) AS trimestre,
        MONTH(c.fecha) AS mes,
        CASE MONTH(c.fecha)
            WHEN 1 THEN '01 - ene' WHEN 2 THEN '02 - feb' WHEN 3 THEN '03 - mar'
            WHEN 4 THEN '04 - abr' WHEN 5 THEN '05 - may' WHEN 6 THEN '06 - jun'
            WHEN 7 THEN '07 - jul' WHEN 8 THEN '08 - ago' WHEN 9 THEN '09 - sep'
            WHEN 10 THEN '10 - oct' WHEN 11 THEN '11 - nov' WHEN 12 THEN '12 - dic'
        END AS nombre_mes,
        CONVERT(CHAR(7), c.fecha, 120) AS anio_mes,
        DATEPART(WEEKDAY, c.fecha) AS dia_semana_num,
        CASE DATEPART(WEEKDAY, c.fecha)
            WHEN 1 THEN 'lunes' WHEN 2 THEN 'martes' WHEN 3 THEN 'miércoles'
            WHEN 4 THEN 'jueves' WHEN 5 THEN 'viernes' WHEN 6 THEN 'sábado'
            WHEN 7 THEN 'domingo'
        END AS dia_semana_nombre,
        CASE WHEN DATEPART(WEEKDAY, c.fecha) = 7 THEN 1 ELSE 0 END AS es_domingo,
        CASE WHEN f.fecha IS NOT NULL THEN 1 ELSE 0 END AS es_feriado,
        f.nombre_feriado,
        CASE WHEN f.fecha IS NULL AND DATEPART(WEEKDAY, c.fecha) <> 7 THEN 1 ELSE 0 END AS es_laborable
    FROM fechas c
    LEFT JOIN dw.dim_feriado f ON f.fecha = c.fecha
)
INSERT INTO dw.dim_fecha (fecha_key, fecha, anio, trimestre, mes, nombre_mes, anio_mes, id_mes,
                          dia_semana_num, dia_semana_nombre, es_domingo, es_feriado,
                          nombre_feriado, es_laborable, dia_laborable_del_mes,
                          dias_laborables_mes, es_fecha_corte_o_anterior)
SELECT
    fecha_key, fecha, anio, trimestre, mes, nombre_mes, anio_mes,
    DENSE_RANK() OVER (ORDER BY anio, mes) AS id_mes,
    dia_semana_num, dia_semana_nombre, es_domingo, es_feriado,
    nombre_feriado, es_laborable,
    CASE WHEN es_laborable = 1
         THEN ROW_NUMBER() OVER (PARTITION BY anio, mes ORDER BY fecha)
         ELSE NULL END AS dia_laborable_del_mes,
    SUM(CASE WHEN es_laborable = 1 THEN 1 ELSE 0 END) OVER (PARTITION BY anio, mes) AS dias_laborables_mes,
    CASE WHEN fecha <= '2026-11-14' THEN 1 ELSE 0 END AS es_fecha_corte_o_anterior
FROM base
OPTION (MAXRECURSION 1000);
GO

-- ------------------------------------------------------------
-- dimensiones con miembro -1
-- ------------------------------------------------------------
IF OBJECT_ID(N'dw.dim_cliente', N'U') IS NOT NULL DROP TABLE dw.dim_cliente;
CREATE TABLE dw.dim_cliente (
    cliente_key     INT IDENTITY(1,1) NOT NULL,
    cliente_id      INT NULL,
    cliente_codigo  VARCHAR(20) NULL,
    cliente_nombre  VARCHAR(150) NOT NULL,
    segmento        VARCHAR(10) NULL,
    rubro           VARCHAR(60) NULL,
    CONSTRAINT PK_dim_cliente PRIMARY KEY (cliente_key)
);
GO
INSERT INTO dw.dim_cliente (cliente_id, cliente_codigo, cliente_nombre, segmento, rubro)
VALUES (-1, 'CLI-00000', 'No asignado', NULL, NULL);
GO

IF OBJECT_ID(N'dw.dim_canal_venta', N'U') IS NOT NULL DROP TABLE dw.dim_canal_venta;
CREATE TABLE dw.dim_canal_venta (
    canal_key    INT IDENTITY(1,1) NOT NULL,
    canal_venta  VARCHAR(60) NOT NULL,
    tipo         VARCHAR(10) NULL,
    orden        INT NULL,
    CONSTRAINT PK_dim_canal_venta PRIMARY KEY (canal_key)
);
GO
INSERT INTO dw.dim_canal_venta (canal_venta, tipo, orden) VALUES ('No asignado', NULL, 99);
GO

IF OBJECT_ID(N'dw.dim_agencia', N'U') IS NOT NULL DROP TABLE dw.dim_agencia;
CREATE TABLE dw.dim_agencia (
    agencia_key  INT IDENTITY(1,1) NOT NULL,
    serie        VARCHAR(10) NULL,
    agencia      VARCHAR(60) NOT NULL,
    zona         VARCHAR(60) NULL,
    CONSTRAINT PK_dim_agencia PRIMARY KEY (agencia_key)
);
GO
INSERT INTO dw.dim_agencia (serie, agencia, zona) VALUES (NULL, 'No asignada', NULL);
GO

IF OBJECT_ID(N'dw.dim_ejecutivo', N'U') IS NOT NULL DROP TABLE dw.dim_ejecutivo;
CREATE TABLE dw.dim_ejecutivo (
    ejecutivo_key     INT IDENTITY(1,1) NOT NULL,
    ejecutivo_id      INT NULL,
    ejecutivo_nombre  VARCHAR(100) NOT NULL,
    CONSTRAINT PK_dim_ejecutivo PRIMARY KEY (ejecutivo_key)
);
GO
INSERT INTO dw.dim_ejecutivo (ejecutivo_id, ejecutivo_nombre) VALUES (-1, 'No asignado');
GO

IF OBJECT_ID(N'dw.dim_cuenta_contable', N'U') IS NOT NULL DROP TABLE dw.dim_cuenta_contable;
CREATE TABLE dw.dim_cuenta_contable (
    cuenta_key           INT IDENTITY(1,1) NOT NULL,
    cuenta_codigo        VARCHAR(20) NOT NULL,
    cuenta_descripcion   VARCHAR(100) NULL,
    CONSTRAINT PK_dim_cuenta_contable PRIMARY KEY (cuenta_key)
);
GO
INSERT INTO dw.dim_cuenta_contable (cuenta_codigo, cuenta_descripcion) VALUES ('0000000', 'No asignada');
GO
