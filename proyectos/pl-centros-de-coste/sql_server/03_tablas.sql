-- ===========================================================================
-- 03_tablas.sql -- Esquema en estrella y P&L oficial.
--
-- Decisiones de modelado
-- ----------------------
-- Claves naturales. Las dimensiones se identifican por su codigo ('CC-1043',
-- '6032010101') y no por un entero autoincremental: no hay historico que
-- versionar, y una clave sustituta solo anadiria un join para leer cualquier
-- cosa. La excepcion es dim_tiempo, cuya clave es el entero ejercicio*100 +
-- periodo: ordenable, legible y verificable con un CHECK.
--
-- decimal(18, 2) y no float. La suma en coma flotante no es asociativa: el
-- total de una columna dependeria del orden en que el motor agregue las
-- filas, y el mismo SELECT podria devolver dos centimos distintos.
--
-- Restricciones que son reglas de negocio. Algunos CHECK no validan tipos sino
-- afirmaciones del modelo: que la clave de tiempo se derive de ejercicio y
-- periodo, que clase_pcge sea el primer digito de la cuenta, que es_ingreso
-- coincida con los grupos de ingreso. Una carga que las rompa no entra.
--
-- Los patrones de codigo comparan con COLLATE Latin1_General_BIN porque la
-- intercalacion del servidor (Modern_Spanish_CI_AS) no distingue mayusculas:
-- sin ella, 'r2025' pasaria el CHECK de '[RP]....'.
--
-- Idempotencia: cada tabla se crea solo si no existe. La carga vacia y
-- rellena las tablas en una transaccion; no las destruye. Si se cambia la
-- definicion de una tabla ya creada, hay que borrar la base y volver a
-- cargar (python -m finanzas_etl.carga_sqlserver --recrear).
-- ===========================================================================

-- --- Dimensiones -----------------------------------------------------------

IF OBJECT_ID(N'core.dim_tiempo', N'U') IS NULL
CREATE TABLE core.dim_tiempo (
    fecha_clave        int          NOT NULL,
    ejercicio          smallint     NOT NULL,
    periodo            smallint     NOT NULL,
    mes_nombre         nvarchar(20) NOT NULL,
    mes_abrev          nvarchar(3)  NOT NULL,
    trimestre          smallint     NOT NULL,
    etiqueta_trimestre nvarchar(10) NOT NULL,
    etiqueta_mes       nvarchar(10) NOT NULL,
    mes_inicio         date         NOT NULL,
    mes_fin            date         NOT NULL,
    CONSTRAINT dim_tiempo_pk PRIMARY KEY (fecha_clave),
    CONSTRAINT dim_tiempo_periodo_en_rango   CHECK (periodo BETWEEN 1 AND 12),
    CONSTRAINT dim_tiempo_trimestre_en_rango CHECK (trimestre BETWEEN 1 AND 4),
    CONSTRAINT dim_tiempo_clave_derivada     CHECK (fecha_clave = ejercicio * 100 + periodo),
    CONSTRAINT dim_tiempo_trimestre_derivado CHECK (trimestre = (periodo - 1) / 3 + 1),
    CONSTRAINT dim_tiempo_mes_ordenado       CHECK (mes_fin > mes_inicio)
);
GO

IF OBJECT_ID(N'core.dim_escenario', N'U') IS NULL
CREATE TABLE core.dim_escenario (
    escenario_clave    nvarchar(5)  NOT NULL,
    escenario          nvarchar(40) NOT NULL,
    tipo_escenario     nvarchar(15) NOT NULL,
    ejercicio          smallint     NOT NULL,
    periodos_cubiertos smallint     NOT NULL,
    orden_escenario    smallint     NOT NULL,
    CONSTRAINT dim_escenario_pk PRIMARY KEY (escenario_clave),
    CONSTRAINT dim_escenario_clave_formato CHECK (
        escenario_clave COLLATE Latin1_General_BIN LIKE N'[RP][0-9][0-9][0-9][0-9]'
    ),
    CONSTRAINT dim_escenario_tipo_valido    CHECK (tipo_escenario IN (N'Real', N'Presupuesto')),
    CONSTRAINT dim_escenario_periodos_rango CHECK (periodos_cubiertos BETWEEN 1 AND 12),
    CONSTRAINT dim_escenario_clave_coherente CHECK (
        escenario_clave = LEFT(tipo_escenario, 1) + CAST(ejercicio AS nvarchar(4))
    )
);
GO

IF OBJECT_ID(N'core.dim_centro', N'U') IS NULL
CREATE TABLE core.dim_centro (
    ceco_codigo    nvarchar(10)  NOT NULL,
    ceco_nombre    nvarchar(100) NOT NULL,
    -- Opcionales: la taxonomia no cubre todos los centros (cuatro carecen de
    -- estructura y de unidad de negocio).
    ambito         nvarchar(50),
    estructura     nvarchar(50),
    unidad_negocio nvarchar(50),
    CONSTRAINT dim_centro_pk PRIMARY KEY (ceco_codigo),
    CONSTRAINT dim_centro_codigo_formato CHECK (
        ceco_codigo COLLATE Latin1_General_BIN LIKE N'CC-[0-9]%'
        AND SUBSTRING(ceco_codigo, 4, 10) COLLATE Latin1_General_BIN NOT LIKE N'%[^0-9]%'
    )
);
GO

IF OBJECT_ID(N'core.dim_cuenta', N'U') IS NULL
CREATE TABLE core.dim_cuenta (
    cuenta_codigo     nvarchar(20)  NOT NULL,
    cuenta_nombre     nvarchar(100) NOT NULL,
    grupo             nvarchar(50)  NOT NULL,
    clase_costo_gasto nvarchar(5),  -- doce cuentas llegan sin clasificar
    clase_pcge        nchar(1)      NOT NULL,
    es_ingreso        bit           NOT NULL,
    linea_pl          nvarchar(50)  NOT NULL,
    orden_pl          smallint      NOT NULL,
    CONSTRAINT dim_cuenta_pk PRIMARY KEY (cuenta_codigo),
    CONSTRAINT dim_cuenta_clase_pcge_derivada CHECK (clase_pcge = LEFT(cuenta_codigo, 1)),
    CONSTRAINT dim_cuenta_clase_valida        CHECK (clase_costo_gasto IN (N'COSTO', N'GASTO')),
    -- 999 es el centinela de "linea sin orden asignado": caeria al pie.
    CONSTRAINT dim_cuenta_orden_pl_rango      CHECK (orden_pl BETWEEN 10 AND 999),
    CONSTRAINT dim_cuenta_es_ingreso_coherente CHECK (
        (es_ingreso = 1 AND grupo IN (N'Ingresos', N'Ingresos Diversos'))
        OR (es_ingreso = 0 AND grupo NOT IN (N'Ingresos', N'Ingresos Diversos'))
    )
);
GO


-- --- Hechos ----------------------------------------------------------------

-- Hecho comparativo al grano escenario x periodo x centro x cuenta. La clave
-- primaria es el grano declarado como restriccion: una carga que duplicase
-- una combinacion se rechaza en vez de inflar el resultado en silencio.
-- Importes con el signo de SAP (ingreso +, coste -): el resultado es la suma
-- directa de la columna.
IF OBJECT_ID(N'core.fact_escenario', N'U') IS NULL
CREATE TABLE core.fact_escenario (
    escenario_clave nvarchar(5)    NOT NULL,
    fecha_clave     int            NOT NULL,
    ejercicio       smallint       NOT NULL,
    periodo         smallint       NOT NULL,
    ceco_codigo     nvarchar(10)   NOT NULL,
    cuenta_codigo   nvarchar(20)   NOT NULL,
    importe         decimal(18, 2) NOT NULL,
    CONSTRAINT fact_escenario_pk PRIMARY KEY (escenario_clave, fecha_clave, ceco_codigo, cuenta_codigo),
    CONSTRAINT fact_escenario_escenario_fk FOREIGN KEY (escenario_clave) REFERENCES core.dim_escenario (escenario_clave),
    CONSTRAINT fact_escenario_tiempo_fk    FOREIGN KEY (fecha_clave)     REFERENCES core.dim_tiempo (fecha_clave),
    CONSTRAINT fact_escenario_centro_fk    FOREIGN KEY (ceco_codigo)     REFERENCES core.dim_centro (ceco_codigo),
    CONSTRAINT fact_escenario_cuenta_fk    FOREIGN KEY (cuenta_codigo)   REFERENCES core.dim_cuenta (cuenta_codigo),
    CONSTRAINT fact_escenario_clave_derivada CHECK (fecha_clave = ejercicio * 100 + periodo)
);
GO

-- Detalle de apuntes del real. Va aparte de fact_escenario porque el real
-- tiene grano de apunte y el presupuesto de centro x cuenta x mes; el real
-- aparece en las dos tablas y qa.v_control_cuadre_hechos comprueba que suman
-- lo mismo. apunte_id viene del Excel (no es IDENTITY) para que el mismo
-- apunte conserve su identificador entre cargas.
IF OBJECT_ID(N'core.fact_resultado', N'U') IS NULL
CREATE TABLE core.fact_resultado (
    apunte_id            bigint         NOT NULL,
    documento_id         bigint,
    escenario_clave      nvarchar(5)    NOT NULL,
    fecha_clave          int            NOT NULL,
    ejercicio            smallint       NOT NULL,
    periodo              smallint       NOT NULL,
    ceco_codigo          nvarchar(10)   NOT NULL,
    cuenta_codigo        nvarchar(20)   NOT NULL,
    importe              decimal(18, 2) NOT NULL,
    fecha_contable       date,
    fecha_documento      date,
    origen_tipo          nvarchar(30)   NOT NULL,
    origen_detalle       nvarchar(60)   NOT NULL,
    transaccion_sap      nvarchar(20),
    tipo_contrapartida   nvarchar(30),
    -- Informativa: NO se filtra. El P&L oficial se reproduce sumando todo.
    marca_reverso        bit            NOT NULL,
    -- Centro y cuenta crudos de SAP, antes de la reasignacion de Control de
    -- Gestion. Atributos y no claves foraneas: tienen mas valores que las
    -- dimensiones porque la reasignacion consolida.
    ceco_origen_codigo   nvarchar(10)   NOT NULL,
    cuenta_origen_codigo nvarchar(20)   NOT NULL,
    CONSTRAINT fact_resultado_pk PRIMARY KEY (apunte_id),
    CONSTRAINT fact_resultado_escenario_fk FOREIGN KEY (escenario_clave) REFERENCES core.dim_escenario (escenario_clave),
    CONSTRAINT fact_resultado_tiempo_fk    FOREIGN KEY (fecha_clave)     REFERENCES core.dim_tiempo (fecha_clave),
    CONSTRAINT fact_resultado_centro_fk    FOREIGN KEY (ceco_codigo)     REFERENCES core.dim_centro (ceco_codigo),
    CONSTRAINT fact_resultado_cuenta_fk    FOREIGN KEY (cuenta_codigo)   REFERENCES core.dim_cuenta (cuenta_codigo),
    CONSTRAINT fact_resultado_clave_derivada CHECK (fecha_clave = ejercicio * 100 + periodo),
    CONSTRAINT fact_resultado_origen_formato CHECK (
        ceco_origen_codigo COLLATE Latin1_General_BIN LIKE N'CO-[0-9]%'
    )
);
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'fact_resultado_escenario_fecha_ix'
      AND object_id = OBJECT_ID(N'core.fact_resultado')
)
CREATE INDEX fact_resultado_escenario_fecha_ix
    ON core.fact_resultado (escenario_clave, fecha_clave) INCLUDE (importe);
GO


-- --- P&L oficial -----------------------------------------------------------

-- Lo que publicaria Control de Gestion: siete lineas por escenario y mes. Es
-- el patron contra el que se reconcilia el modelo (D4 del plan). En la
-- version PostgreSQL solo se guardaba la linea de ingresos en una tabla
-- qa.control_reconciliacion; aqui se guarda el P&L entero y esa tabla pasa a
-- ser una vista sobre el (04_vistas.sql), con el mismo nombre y columnas.
IF OBJECT_ID(N'qa.pl_oficial', N'U') IS NULL
CREATE TABLE qa.pl_oficial (
    escenario_clave nvarchar(5)    NOT NULL,
    ejercicio       smallint       NOT NULL,
    periodo         smallint       NOT NULL,
    fecha_clave     int            NOT NULL,
    orden_linea     smallint       NOT NULL,
    linea           nvarchar(30)   NOT NULL,
    importe         decimal(18, 2) NOT NULL,
    CONSTRAINT pl_oficial_pk PRIMARY KEY (escenario_clave, fecha_clave, orden_linea),
    CONSTRAINT pl_oficial_linea_uq UNIQUE (escenario_clave, fecha_clave, linea),
    CONSTRAINT pl_oficial_escenario_fk FOREIGN KEY (escenario_clave) REFERENCES core.dim_escenario (escenario_clave),
    CONSTRAINT pl_oficial_tiempo_fk    FOREIGN KEY (fecha_clave)     REFERENCES core.dim_tiempo (fecha_clave),
    CONSTRAINT pl_oficial_clave_derivada CHECK (fecha_clave = ejercicio * 100 + periodo),
    CONSTRAINT pl_oficial_orden_rango    CHECK (orden_linea BETWEEN 1 AND 7)
);
GO
