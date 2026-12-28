/* =============================================================================
   01_esquemas.sql
   Objetivo : Esquemas por capa y tablas de auditoría.
     stg   -> CSV tal como llegan (todo NVARCHAR)
     dim   -> dimensiones
     fact  -> hechos base, KPI mensual y cumplimiento de referencia
     rpt   -> vistas que carga Power BI
     audit -> bitácora de carga, huellas y validaciones
   ============================================================================= */
USE BSC_QoriValle;
GO
IF SCHEMA_ID(N'stg')   IS NULL EXEC (N'CREATE SCHEMA stg');
IF SCHEMA_ID(N'dim')   IS NULL EXEC (N'CREATE SCHEMA dim');
IF SCHEMA_ID(N'fact')  IS NULL EXEC (N'CREATE SCHEMA fact');
IF SCHEMA_ID(N'rpt')   IS NULL EXEC (N'CREATE SCHEMA rpt');
IF SCHEMA_ID(N'audit') IS NULL EXEC (N'CREATE SCHEMA audit');
GO
IF OBJECT_ID(N'audit.Carga') IS NULL
CREATE TABLE audit.Carga (
    id_carga  INT IDENTITY(1,1) CONSTRAINT PK_Carga PRIMARY KEY,
    inicio    DATETIME2(0)   NOT NULL CONSTRAINT DF_Carga_inicio DEFAULT SYSDATETIME(),
    fin       DATETIME2(0)   NULL,
    estado    VARCHAR(10)    NOT NULL CONSTRAINT DF_Carga_estado DEFAULT 'EN CURSO'
              CONSTRAINT CK_Carga_estado CHECK (estado IN ('EN CURSO', 'CORRECTA', 'ERROR')),
    mensaje   NVARCHAR(2000) NULL
);
IF OBJECT_ID(N'audit.Huella') IS NULL
CREATE TABLE audit.Huella (          -- filas y SHA-256 del contenido de cada tabla tras cada carga
    id_carga  INT           NOT NULL CONSTRAINT FK_Huella_Carga REFERENCES audit.Carga (id_carga),
    tabla     SYSNAME       NOT NULL,
    filas     INT           NOT NULL,
    huella    CHAR(64)      NOT NULL,
    CONSTRAINT PK_Huella PRIMARY KEY (id_carga, tabla)
);
IF OBJECT_ID(N'audit.Validacion') IS NULL
CREATE TABLE audit.Validacion (
    id_carga     INT            NOT NULL CONSTRAINT FK_Validacion_Carga REFERENCES audit.Carga (id_carga),
    codigo       VARCHAR(10)    NOT NULL,
    grupo        NVARCHAR(40)   NOT NULL,
    descripcion  NVARCHAR(300)  NOT NULL,
    esperado     NVARCHAR(100)  NOT NULL,
    obtenido     NVARCHAR(100)  NOT NULL,
    resultado    VARCHAR(5)     NOT NULL CONSTRAINT CK_Validacion_resultado CHECK (resultado IN ('OK', 'FALLA')),
    fecha        DATETIME2(0)   NOT NULL CONSTRAINT DF_Validacion_fecha DEFAULT SYSDATETIME(),
    CONSTRAINT PK_Validacion PRIMARY KEY (id_carga, codigo)
);
GO
/* Registra una validación: pasa si obtenido = esperado */
CREATE OR ALTER PROCEDURE audit.usp_RegistrarValidacion
    @id_carga INT, @codigo VARCHAR(10), @grupo NVARCHAR(40), @descripcion NVARCHAR(300),
    @esperado NVARCHAR(100), @obtenido NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    DELETE audit.Validacion WHERE id_carga = @id_carga AND codigo = @codigo;
    INSERT audit.Validacion (id_carga, codigo, grupo, descripcion, esperado, obtenido, resultado)
    VALUES (@id_carga, @codigo, @grupo, @descripcion, @esperado, ISNULL(@obtenido, N'(nulo)'),
            CASE WHEN @obtenido = @esperado THEN 'OK' ELSE 'FALLA' END);
END;
GO
