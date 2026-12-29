/* =============================================================================
   03_dimensiones.sql
   Objetivo : Dimensiones, parámetros y la regla de vigente o estancada.
   Nota     : Se usan los códigos de negocio como clave (A…G, S01, CL-01): son
              cortos, estables y hacen legible cualquier consulta.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
-- Los hechos dependen de las dimensiones: se quitan primero para poder repetir el script
DROP TABLE IF EXISTS fact.ConversionEtapa, fact.FotoMensual, fact.ServicioClienteMes, fact.Contrato, fact.CambioEstado, fact.MovimientoEtapa, fact.Oportunidad;
DROP TABLE IF EXISTS dim.Cliente, dim.ServicioSegmento, dim.Servicio, dim.Segmento, dim.Prioridad, dim.Ejecutivo, dim.MotivoPerdida,
                     dim.MetaCartera, dim.Estado, dim.Etapa, dim.Fecha, dim.Parametro;
GO
CREATE TABLE dim.Parametro (                   -- una sola fila: los parámetros fijos de docs/supuestos.md
    id                TINYINT      NOT NULL CONSTRAINT PK_Parametro PRIMARY KEY CONSTRAINT CK_Parametro_unico CHECK (id = 1),
    empresa           NVARCHAR(40) NOT NULL,
    fecha_corte       DATE         NOT NULL CONSTRAINT CK_Parametro_corte CHECK (fecha_corte = EOMONTH(fecha_corte)),
    inicio_periodo    DATE         NOT NULL,
    inicio_saldo      DATE         NOT NULL,   -- primera creación posible del saldo inicial
    umbral_dias       SMALLINT     NOT NULL,   -- hasta este número de días sin mover, la venta es vigente
    plazo_meses       TINYINT      NOT NULL,   -- plazo del forecast creíble y de la conversión observada
    muestra_minima    SMALLINT     NOT NULL,   -- ventas distintas por etapa para usar su propia tasa
    minimo_aprobadas  SMALLINT     NOT NULL,   -- aprobadas de un servicio para usar su propia mediana
    cobertura_alta    DECIMAL(5,4) NOT NULL,   -- por debajo: oportunidad alta
    cobertura_baja    DECIMAL(5,4) NOT NULL,   -- por encima: oportunidad baja
    CONSTRAINT CK_Parametro_orden CHECK (inicio_saldo < inicio_periodo AND inicio_periodo < fecha_corte AND cobertura_alta < cobertura_baja)
);
CREATE TABLE dim.Fecha (                       -- diaria y continua, para marcarla como tabla de fechas
    fecha         DATE         NOT NULL CONSTRAINT PK_Fecha PRIMARY KEY,
    anio          SMALLINT     NOT NULL,
    mes           TINYINT      NOT NULL,
    mes_nombre    NVARCHAR(12) NOT NULL,
    mes_corto     NCHAR(3)     NOT NULL,
    trimestre     TINYINT      NOT NULL,
    inicio_mes    DATE         NOT NULL,
    fin_mes       DATE         NOT NULL,
    anio_mes      INT          NOT NULL,
    en_periodo    BIT          NOT NULL        -- 1 = dentro de los 24 meses del informe
);
CREATE TABLE dim.Etapa (                       -- ÚNICO lugar con las probabilidades: nada más las escribe
    codigo        CHAR(1)      NOT NULL CONSTRAINT PK_Etapa PRIMARY KEY,
    nombre        NVARCHAR(30) NOT NULL CONSTRAINT UQ_Etapa_nombre UNIQUE,
    probabilidad  DECIMAL(5,4) NOT NULL CONSTRAINT CK_Etapa_probabilidad CHECK (probabilidad > 0 AND probabilidad <= 1),
    orden         TINYINT      NOT NULL CONSTRAINT UQ_Etapa_orden UNIQUE,
    abierta AS CONVERT(BIT, IIF(codigo = 'G', 0, 1)) PERSISTED      -- una venta En proceso solo puede estar en A a F
);
CREATE TABLE dim.Estado (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Estado PRIMARY KEY,
    nombre        NVARCHAR(20) NOT NULL CONSTRAINT UQ_Estado_nombre UNIQUE,
    peso          DECIMAL(5,4) NULL,           -- nulo = pesa la probabilidad de su etapa (En proceso)
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Segmento (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Segmento PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL CONSTRAINT UQ_Segmento_nombre UNIQUE,
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Servicio (
    codigo        CHAR(3)       NOT NULL CONSTRAINT PK_Servicio PRIMARY KEY,
    nombre        NVARCHAR(40)  NOT NULL CONSTRAINT UQ_Servicio_nombre UNIQUE,
    valor_minimo  DECIMAL(12,2) NOT NULL,      -- valor mensual usual en S/
    valor_maximo  DECIMAL(12,2) NOT NULL,
    orden         TINYINT       NOT NULL,
    CONSTRAINT CK_Servicio_valor CHECK (0 < valor_minimo AND valor_minimo < valor_maximo)
);
CREATE TABLE dim.ServicioSegmento (            -- qué servicio aplica a qué segmento
    servicio      CHAR(3)      NOT NULL CONSTRAINT FK_ServicioSegmento_Servicio REFERENCES dim.Servicio (codigo),
    segmento      CHAR(3)      NOT NULL CONSTRAINT FK_ServicioSegmento_Segmento REFERENCES dim.Segmento (codigo),
    aplica        BIT          NOT NULL,
    CONSTRAINT PK_ServicioSegmento PRIMARY KEY (servicio, segmento)
);
CREATE TABLE dim.Prioridad (
    codigo        CHAR(3)      NOT NULL CONSTRAINT PK_Prioridad PRIMARY KEY,
    nombre        NVARCHAR(10) NOT NULL CONSTRAINT UQ_Prioridad_nombre UNIQUE,
    peso          TINYINT      NOT NULL,       -- multiplica la brecha en el puntaje
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.MotivoPerdida (
    codigo        CHAR(2)      NOT NULL CONSTRAINT PK_MotivoPerdida PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL CONSTRAINT UQ_MotivoPerdida_nombre UNIQUE,
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.MetaCartera (
    codigo        VARCHAR(30)  NOT NULL CONSTRAINT PK_MetaCartera PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL,
    meta          DECIMAL(5,2) NOT NULL,
    orden         TINYINT      NOT NULL
);
CREATE TABLE dim.Ejecutivo (
    codigo        CHAR(5)      NOT NULL CONSTRAINT PK_Ejecutivo PRIMARY KEY,
    nombre        NVARCHAR(40) NOT NULL CONSTRAINT UQ_Ejecutivo_nombre UNIQUE,
    asignado AS CONVERT(BIT, IIF(codigo = 'EJ-00', 0, 1)) PERSISTED
);
CREATE TABLE dim.Cliente (
    codigo         CHAR(5)      NOT NULL CONSTRAINT PK_Cliente PRIMARY KEY,
    nombre         NVARCHAR(60) NOT NULL CONSTRAINT UQ_Cliente_nombre UNIQUE,
    segmento       CHAR(3)      NOT NULL CONSTRAINT FK_Cliente_Segmento REFERENCES dim.Segmento (codigo),
    prioridad      CHAR(3)      NOT NULL CONSTRAINT FK_Cliente_Prioridad REFERENCES dim.Prioridad (codigo),
    contacto       NVARCHAR(60) NOT NULL,
    contacto_cargo NVARCHAR(40) NOT NULL
);
GO
/* Regla única de vigente o estancada: con el umbral exacto todavía es vigente */
CREATE OR ALTER FUNCTION dim.fn_Situacion (@dias_sin_mover INT, @umbral INT)
RETURNS VARCHAR(10)
AS
BEGIN
    RETURN CASE WHEN @dias_sin_mover <= @umbral THEN 'Vigente' WHEN @dias_sin_mover > @umbral THEN 'Estancada' END;
END;
GO
