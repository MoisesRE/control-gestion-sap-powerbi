/* =============================================================================
   04_hechos.sql
   Objetivo : Hechos registrados (vienen de los CSV) y hechos calculados.
   Grano    : Oportunidad          una fila por venta, con su estado en el corte
              MovimientoEtapa      una fila por venta y etapa registrada
              CambioEstado         una fila por cambio de estado
              Contrato             una fila por servicio contratado
              FotoMensual          venta × fin de mes, solo con lo que se sabía ese día
              ServicioClienteMes   cliente × servicio aplicable × fin de mes
              ConversionEtapa      una fila por etapa abierta
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
DROP TABLE IF EXISTS fact.ConversionEtapa, fact.FotoMensual, fact.ServicioClienteMes, fact.Contrato, fact.CambioEstado, fact.MovimientoEtapa, fact.Oportunidad;
GO
CREATE TABLE fact.Oportunidad (
    codigo          CHAR(6)       NOT NULL CONSTRAINT PK_Oportunidad PRIMARY KEY,
    cliente         CHAR(5)       NOT NULL CONSTRAINT FK_Oportunidad_Cliente REFERENCES dim.Cliente (codigo),
    servicio        CHAR(3)       NOT NULL CONSTRAINT FK_Oportunidad_Servicio REFERENCES dim.Servicio (codigo),
    ejecutivo       CHAR(5)       NOT NULL CONSTRAINT FK_Oportunidad_Ejecutivo REFERENCES dim.Ejecutivo (codigo),
    fecha_creacion  DATE          NOT NULL CONSTRAINT FK_Oportunidad_Fecha REFERENCES dim.Fecha (fecha),
    valor_mensual   DECIMAL(12,2) NULL CONSTRAINT CK_Oportunidad_valor CHECK (valor_mensual > 0),   -- nulo = sin valor registrado
    valor_anual AS (ISNULL(valor_mensual, 0) * 12) PERSISTED,                                       -- V: sin valor cuenta como 0
    estado          CHAR(3)       NOT NULL CONSTRAINT FK_Oportunidad_Estado REFERENCES dim.Estado (codigo),
    etapa           CHAR(1)       NOT NULL CONSTRAINT FK_Oportunidad_Etapa REFERENCES dim.Etapa (codigo),
    motivo_perdida  CHAR(2)       NULL CONSTRAINT FK_Oportunidad_Motivo REFERENCES dim.MotivoPerdida (codigo),
    -- Marcas técnicas: errores de registro creados a propósito. Solo las usan las validaciones
    marca_sin_valor       BIT     NOT NULL,
    marca_sin_responsable BIT     NOT NULL,
    marca_fuera_de_orden  BIT     NOT NULL,
    marca_fecha_futura    BIT     NOT NULL,
    CONSTRAINT CK_Oportunidad_motivo CHECK ((estado = 'REC' AND motivo_perdida IS NOT NULL) OR (estado <> 'REC' AND motivo_perdida IS NULL)),
    CONSTRAINT CK_Oportunidad_inicio CHECK (etapa <> 'G' OR estado = 'APR')
);
CREATE TABLE fact.MovimientoEtapa (            -- se guarda la fecha tal como se registró, aunque esté fuera de orden o después del corte
    oportunidad     CHAR(6)       NOT NULL CONSTRAINT FK_MovimientoEtapa_Oportunidad REFERENCES fact.Oportunidad (codigo),
    etapa           CHAR(1)       NOT NULL CONSTRAINT FK_MovimientoEtapa_Etapa REFERENCES dim.Etapa (codigo),
    fecha           DATE          NOT NULL CONSTRAINT FK_MovimientoEtapa_Fecha REFERENCES dim.Fecha (fecha),
    CONSTRAINT PK_MovimientoEtapa PRIMARY KEY (oportunidad, etapa)
);
CREATE TABLE fact.CambioEstado (
    oportunidad     CHAR(6)       NOT NULL CONSTRAINT FK_CambioEstado_Oportunidad REFERENCES fact.Oportunidad (codigo),
    fecha           DATE          NOT NULL CONSTRAINT FK_CambioEstado_Fecha REFERENCES dim.Fecha (fecha),
    estado          CHAR(3)       NOT NULL CONSTRAINT FK_CambioEstado_Estado REFERENCES dim.Estado (codigo),
    CONSTRAINT PK_CambioEstado PRIMARY KEY (oportunidad, fecha)
);
CREATE TABLE fact.Contrato (
    codigo          CHAR(6)       NOT NULL CONSTRAINT PK_Contrato PRIMARY KEY,
    cliente         CHAR(5)       NOT NULL CONSTRAINT FK_Contrato_Cliente REFERENCES dim.Cliente (codigo),
    servicio        CHAR(3)       NOT NULL CONSTRAINT FK_Contrato_Servicio REFERENCES dim.Servicio (codigo),
    oportunidad     CHAR(6)       NULL CONSTRAINT FK_Contrato_Oportunidad REFERENCES fact.Oportunidad (codigo),   -- nulo = cartera inicial
    fecha_inicio    DATE          NOT NULL,    -- la cartera inicial empieza antes de dim.Fecha
    fecha_fin       DATE          NULL,        -- último día de servicio, siempre fin de mes; nulo = sigue activo en el corte
    CONSTRAINT CK_Contrato_fin CHECK (fecha_fin IS NULL OR (fecha_fin > fecha_inicio AND fecha_fin = EOMONTH(fecha_fin)))
);
CREATE TABLE fact.FotoMensual (
    foto               DATE        NOT NULL CONSTRAINT FK_FotoMensual_Fecha REFERENCES dim.Fecha (fecha),
    oportunidad        CHAR(6)     NOT NULL CONSTRAINT FK_FotoMensual_Oportunidad REFERENCES fact.Oportunidad (codigo),
    estado             CHAR(3)     NOT NULL CONSTRAINT FK_FotoMensual_Estado REFERENCES dim.Estado (codigo),
    etapa              CHAR(1)     NOT NULL CONSTRAINT FK_FotoMensual_Etapa REFERENCES dim.Etapa (codigo),
    ultima_fecha_etapa DATE        NOT NULL,
    dias_sin_mover     SMALLINT    NOT NULL,
    situacion          VARCHAR(10) NULL,       -- Vigente o Estancada; nulo si no está En proceso
    aprobada_en_plazo  BIT         NULL,       -- ¿se aprobó en los 12 meses siguientes?; nulo si aún no se cumplen
    en_base_conversion BIT         NOT NULL,   -- entra en la medición de la conversión observada
    CONSTRAINT PK_FotoMensual PRIMARY KEY (foto, oportunidad)
);
CREATE TABLE fact.ServicioClienteMes (         -- solo combinaciones aplicables: «No aplica» no tiene fila
    fin_mes         DATE          NOT NULL CONSTRAINT FK_ServicioClienteMes_Fecha REFERENCES dim.Fecha (fecha),
    cliente         CHAR(5)       NOT NULL CONSTRAINT FK_ServicioClienteMes_Cliente REFERENCES dim.Cliente (codigo),
    servicio        CHAR(3)       NOT NULL CONSTRAINT FK_ServicioClienteMes_Servicio REFERENCES dim.Servicio (codigo),
    brindado        BIT           NOT NULL,
    CONSTRAINT PK_ServicioClienteMes PRIMARY KEY (fin_mes, cliente, servicio)
);
CREATE TABLE fact.ConversionEtapa (
    etapa              CHAR(1)     NOT NULL CONSTRAINT PK_ConversionEtapa PRIMARY KEY CONSTRAINT FK_ConversionEtapa_Etapa REFERENCES dim.Etapa (codigo),
    ventas_distintas   INT         NOT NULL,
    casos              INT         NOT NULL,   -- venta × foto
    convertidos        INT         NOT NULL,
    grupo_desde        CHAR(1)     NOT NULL,   -- si la muestra no alcanza, la etapa se une a la anterior
    grupo_hasta        CHAR(1)     NOT NULL,
    grupo_ventas       INT         NOT NULL,
    grupo_casos        INT         NOT NULL,
    grupo_convertidos  INT         NOT NULL,
    tasa AS (CONVERT(FLOAT, grupo_convertidos) / NULLIF(grupo_casos, 0))      -- c: la tasa que usa el forecast creíble
);
GO
