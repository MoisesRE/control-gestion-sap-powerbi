-- ============================================================
-- 01_esquemas.sql
-- Esquemas: stg (crudo), dw (modelo estrella), rpt (vistas), audit (log/tests).
-- ============================================================
USE RutaAndina_DW;
GO

IF SCHEMA_ID(N'stg') IS NULL   EXEC(N'CREATE SCHEMA stg');
IF SCHEMA_ID(N'dw')  IS NULL   EXEC(N'CREATE SCHEMA dw');
IF SCHEMA_ID(N'rpt') IS NULL   EXEC(N'CREATE SCHEMA rpt');
IF SCHEMA_ID(N'audit') IS NULL EXEC(N'CREATE SCHEMA audit');
GO
