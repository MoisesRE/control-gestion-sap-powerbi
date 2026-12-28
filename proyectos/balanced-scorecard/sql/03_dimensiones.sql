/* =============================================================================
   03_dimensiones.sql
   Objetivo : Tablas de dimensión con claves y restricciones.
   Nota     : Se usan los códigos de negocio como clave (ALI, FIN-01…): son
              cortos, estables y hacen legible cualquier consulta.
   ============================================================================= */
USE BSC_QoriValle;
GO
-- Los hechos dependen de las dimensiones: se quitan primero para poder repetir el script
DROP TABLE IF EXISTS fact.Cumplimiento, fact.IndicadorMensual, fact.IndicadorMedido, fact.Meta, fact.AvanceIniciativa,
                     fact.Resultado, fact.VentaApertura, fact.VentaHistorica, fact.CapitalTrabajo, fact.Operacion;
DROP TABLE IF EXISTS dim.IniciativaIndicador, dim.Iniciativa, dim.IndicadorUnidad, dim.Indicador, dim.Responsable,
                     dim.Objetivo, dim.Perspectiva, dim.Estado, dim.Unidad, dim.Fecha;
GO
CREATE TABLE dim.Fecha (                       -- diaria y continua, para marcarla como tabla de fechas
    fecha         DATE         NOT NULL CONSTRAINT PK_Fecha PRIMARY KEY,
    anio          SMALLINT     NOT NULL,
    mes           TINYINT      NOT NULL,
    mes_nombre    NVARCHAR(12) NOT NULL,
    mes_corto     NCHAR(3)     NOT NULL,
    trimestre     TINYINT      NOT NULL,
    inicio_mes    DATE         NOT NULL,
    anio_mes      INT          NOT NULL,
    en_reporte    BIT          NOT NULL        -- 0 = 2024, solo base de comparación de ventas
);
CREATE TABLE dim.Unidad (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Unidad PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL CONSTRAINT UQ_Unidad_nombre UNIQUE,
    tipo          NVARCHAR(20) NOT NULL,
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Estado (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Estado PRIMARY KEY,
    nombre        NVARCHAR(20) NOT NULL CONSTRAINT UQ_Estado_nombre UNIQUE,
    desde         DECIMAL(5,2) NOT NULL,
    hasta         DECIMAL(5,2) NOT NULL,
    color         CHAR(7)      NOT NULL,
    orden         TINYINT      NOT NULL,
    CONSTRAINT CK_Estado_rango CHECK (desde < hasta)
);
CREATE TABLE dim.Perspectiva (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Perspectiva PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL CONSTRAINT UQ_Perspectiva_nombre UNIQUE,
    peso          DECIMAL(5,4) NOT NULL CONSTRAINT CK_Perspectiva_peso CHECK (peso > 0 AND peso <= 1),
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Objetivo (
    codigo        CHAR(5)      NOT NULL CONSTRAINT PK_Objetivo PRIMARY KEY,
    perspectiva   CHAR(3)      NOT NULL CONSTRAINT FK_Objetivo_Perspectiva REFERENCES dim.Perspectiva (codigo),
    nombre        NVARCHAR(80) NOT NULL CONSTRAINT UQ_Objetivo_nombre UNIQUE,
    peso          DECIMAL(5,4) NOT NULL CONSTRAINT CK_Objetivo_peso CHECK (peso > 0 AND peso <= 1),
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Responsable (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Responsable PRIMARY KEY,
    nombre        NVARCHAR(80) NOT NULL CONSTRAINT UQ_Responsable_nombre UNIQUE,
    cargo         NVARCHAR(80) NOT NULL,
    gerencia      NVARCHAR(40) NOT NULL,
    unidad        CHAR(3)      NOT NULL CONSTRAINT FK_Responsable_Unidad REFERENCES dim.Unidad (codigo)
);
CREATE TABLE dim.Indicador (
    codigo               CHAR(6)       NOT NULL CONSTRAINT PK_Indicador PRIMARY KEY,
    objetivo             CHAR(5)       NOT NULL CONSTRAINT FK_Indicador_Objetivo REFERENCES dim.Objetivo (codigo),
    nombre               NVARCHAR(80)  NOT NULL CONSTRAINT UQ_Indicador_nombre UNIQUE,
    numerador            NVARCHAR(120) NOT NULL,
    denominador          NVARCHAR(120) NULL,
    unidad_medida        NVARCHAR(30)  NOT NULL,
    decimales            TINYINT       NOT NULL,
    sentido              VARCHAR(8)    NOT NULL CONSTRAINT CK_Indicador_sentido CHECK (sentido IN ('Directo', 'Inverso')),
    regla                VARCHAR(8)    NOT NULL CONSTRAINT CK_Indicador_regla CHECK (regla IN ('SUMA', 'PROMEDIO', 'ULTIMO', 'RATIO')),
    frecuencia           VARCHAR(10)   NOT NULL CONSTRAINT CK_Indicador_frecuencia CHECK (frecuencia IN ('Mensual', 'Trimestral', 'Semestral')),
    peso                 DECIMAL(5,4)  NOT NULL CONSTRAINT CK_Indicador_peso CHECK (peso > 0 AND peso <= 1),
    responsable          CHAR(3)       NOT NULL CONSTRAINT FK_Indicador_Responsable REFERENCES dim.Responsable (codigo),
    origen_valor         VARCHAR(10)   NOT NULL CONSTRAINT CK_Indicador_origen_valor CHECK (origen_valor IN ('Calculado', 'Medido')),
    origen_meta          VARCHAR(11)   NOT NULL CONSTRAINT CK_Indicador_origen_meta CHECK (origen_meta IN ('Presupuesto', 'Meta')),
    impacto_tipo         VARCHAR(6)    NULL CONSTRAINT CK_Indicador_impacto_tipo CHECK (impacto_tipo IN ('EBITDA', 'Caja')),
    impacto_regla        VARCHAR(8)    NULL CONSTRAINT CK_Indicador_impacto_regla CHECK (impacto_regla IN ('SUMA', 'PROMEDIO')),
    impacto_en_total     BIT           NOT NULL,
    impacto_contenido_en CHAR(6)       NULL CONSTRAINT FK_Indicador_contenido REFERENCES dim.Indicador (codigo),
    orden                TINYINT       NOT NULL,
    -- un impacto o entra al total o está contenido en otro KPI, nunca ambas cosas
    CONSTRAINT CK_Indicador_doble_conteo CHECK (impacto_en_total = 0 OR (impacto_tipo IS NOT NULL AND impacto_contenido_en IS NULL)),
    CONSTRAINT CK_Indicador_contenido CHECK (impacto_tipo IS NULL OR impacto_en_total = 1 OR impacto_contenido_en IS NOT NULL)
);
CREATE TABLE dim.IndicadorUnidad (
    indicador     CHAR(6)      NOT NULL CONSTRAINT FK_IndUni_Indicador REFERENCES dim.Indicador (codigo),
    unidad        CHAR(3)      NOT NULL CONSTRAINT FK_IndUni_Unidad REFERENCES dim.Unidad (codigo),
    se_evalua     BIT          NOT NULL,       -- 0 = solo aporta al resultado del Grupo
    CONSTRAINT PK_IndicadorUnidad PRIMARY KEY (indicador, unidad)
);
CREATE TABLE dim.Iniciativa (
    codigo        CHAR(6)       NOT NULL CONSTRAINT PK_Iniciativa PRIMARY KEY,
    nombre        NVARCHAR(120) NOT NULL CONSTRAINT UQ_Iniciativa_nombre UNIQUE,
    unidad        CHAR(3)       NOT NULL CONSTRAINT FK_Iniciativa_Unidad REFERENCES dim.Unidad (codigo),
    responsable   CHAR(3)       NOT NULL CONSTRAINT FK_Iniciativa_Responsable REFERENCES dim.Responsable (codigo),
    sponsor       CHAR(3)       NOT NULL CONSTRAINT FK_Iniciativa_Sponsor REFERENCES dim.Responsable (codigo),
    fecha_inicio  DATE          NOT NULL,
    fecha_fin     DATE          NOT NULL,
    presupuesto   DECIMAL(19,2) NOT NULL CONSTRAINT CK_Iniciativa_presupuesto CHECK (presupuesto > 0),
    CONSTRAINT CK_Iniciativa_plazo CHECK (fecha_inicio < fecha_fin),
    CONSTRAINT CK_Iniciativa_sponsor CHECK (responsable <> sponsor)
);
CREATE TABLE dim.IniciativaIndicador (
    iniciativa    CHAR(6)      NOT NULL CONSTRAINT FK_IniInd_Iniciativa REFERENCES dim.Iniciativa (codigo),
    indicador     CHAR(6)      NOT NULL CONSTRAINT FK_IniInd_Indicador REFERENCES dim.Indicador (codigo),
    es_principal  BIT          NOT NULL,
    CONSTRAINT PK_IniciativaIndicador PRIMARY KEY (iniciativa, indicador)
);
CREATE INDEX IX_IniciativaIndicador_indicador ON dim.IniciativaIndicador (indicador) INCLUDE (es_principal);
CREATE UNIQUE INDEX UX_IniciativaIndicador_principal ON dim.IniciativaIndicador (iniciativa) WHERE es_principal = 1;
CREATE INDEX IX_Indicador_objetivo ON dim.Indicador (objetivo) INCLUDE (peso);
GO
