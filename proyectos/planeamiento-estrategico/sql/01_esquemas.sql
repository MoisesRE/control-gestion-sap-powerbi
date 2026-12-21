/* =============================================================================
   01_esquemas.sql
   Objetivo : Crear los esquemas por capa y las funciones de cálculo reutilizables.

   Capas:
     stg   -> carga cruda de los CSV (todo NVARCHAR) + vistas de limpieza
     dim   -> dimensiones del esquema estrella
     fact  -> tablas de hechos
     rpt   -> vistas que consume Power BI (contrato estable, ver sql/README.md)
     audit -> resultados de las validaciones de calidad
     util  -> funciones de negocio (viernes de corte, días hábiles, % plan)
   ============================================================================= */
USE PlaneamientoEstrategico;
GO

IF SCHEMA_ID(N'stg')   IS NULL EXEC (N'CREATE SCHEMA stg');
IF SCHEMA_ID(N'dim')   IS NULL EXEC (N'CREATE SCHEMA dim');
IF SCHEMA_ID(N'fact')  IS NULL EXEC (N'CREATE SCHEMA fact');
IF SCHEMA_ID(N'rpt')   IS NULL EXEC (N'CREATE SCHEMA rpt');
IF SCHEMA_ID(N'audit') IS NULL EXEC (N'CREATE SCHEMA audit');
IF SCHEMA_ID(N'util')  IS NULL EXEC (N'CREATE SCHEMA util');
GO

-- fn_PctPlan depende (con SCHEMABINDING) de fn_DiasHabiles: para poder
-- re-ejecutar el script se borra primero la dependiente.
DROP FUNCTION IF EXISTS util.fn_PctPlan;
GO

/* -----------------------------------------------------------------------------
   util.fn_ViernesCorte
   Lleva cualquier fecha al viernes de su semana (semana lunes-domingo):
       viernes = fecha - díaSemana(lun=1) + 5
   Se calcula con aritmética sobre 1900-01-01 (que fue lunes) para no depender
   de SET DATEFIRST ni del idioma de la sesión. Sábado y domingo van al viernes
   anterior (misma semana).
   ----------------------------------------------------------------------------- */
CREATE OR ALTER FUNCTION util.fn_ViernesCorte (@fecha DATE)
RETURNS DATE
WITH SCHEMABINDING
AS
BEGIN
    RETURN DATEADD(DAY, 4 - DATEDIFF(DAY, CONVERT(DATE, '19000101', 112), @fecha) % 7, @fecha);
END;
GO

/* -----------------------------------------------------------------------------
   util.fn_DiasHabiles
   Días lunes a viernes entre dos fechas, ambas inclusive (equivale a
   NETWORKDAYS de Excel/DAX sin feriados). Si fin < inicio devuelve 0.
   Fórmula cerrada, sin recorrer el calendario:
       hábiles[inicio, fin] = F(fin + 1) - F(inicio)
       F(x) = días hábiles en [1900-01-01, x) = (n / 7) * 5 + min(n % 7, 5)
   ----------------------------------------------------------------------------- */
CREATE OR ALTER FUNCTION util.fn_DiasHabiles (@inicio DATE, @fin DATE)
RETURNS INT
WITH SCHEMABINDING
AS
BEGIN
    IF @inicio IS NULL OR @fin IS NULL RETURN NULL;
    IF @fin < @inicio RETURN 0;

    DECLARE @n1 INT = DATEDIFF(DAY, CONVERT(DATE, '19000101', 112), DATEADD(DAY, 1, @fin));
    DECLARE @n0 INT = DATEDIFF(DAY, CONVERT(DATE, '19000101', 112), @inicio);

    RETURN ((@n1 / 7) * 5 + IIF(@n1 % 7 > 5, 5, @n1 % 7))
         - ((@n0 / 7) * 5 + IIF(@n0 % 7 > 5, 5, @n0 % 7));
END;
GO

/* -----------------------------------------------------------------------------
   util.fn_PctPlan
   % planificado de una tarea a una fecha de corte (regla del reporte original):
       0                                   si corte < inicio
       1                                   si corte > fin
       hábiles(inicio, corte) / duración   en otro caso
   Si la duración hábil es 0 (tarea de fin de semana o fechas invertidas) se
   considera 100 % planificada desde su inicio.
   ----------------------------------------------------------------------------- */
CREATE OR ALTER FUNCTION util.fn_PctPlan (@inicio DATE, @fin DATE, @corte DATE)
RETURNS DECIMAL(9,6)
WITH SCHEMABINDING
AS
BEGIN
    IF @inicio IS NULL OR @fin IS NULL OR @corte IS NULL RETURN NULL;
    IF @corte < @inicio RETURN 0;
    IF @corte > @fin    RETURN 1;

    DECLARE @duracion INT = util.fn_DiasHabiles(@inicio, @fin);
    IF @duracion = 0 RETURN 1;

    RETURN CAST(util.fn_DiasHabiles(@inicio, @corte) AS DECIMAL(18,6)) / @duracion;
END;
GO

PRINT N'Esquemas y funciones creados.';
