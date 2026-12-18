-- ===========================================================================
-- 02_esquemas.sql -- Tres esquemas, por permisos y por contrato:
--
--   core  El esquema en estrella: cuatro dimensiones y dos hechos.
--   pl    Vistas que reconstruyen la cuenta de resultados. Es la superficie
--         que consume un informe.
--   qa    El P&L oficial de Control de Gestion y los controles de la carga.
--         Aparte de pl para que una vista de diagnostico no acabe en el
--         selector de tablas de Power BI junto a las de negocio.
--
-- Los nombres de objeto son los mismos que tenia la version PostgreSQL, de
-- modo que las consultas de las particiones del modelo funcionan sin cambios
-- y solo hay que cambiar el conector.
--
-- CREATE SCHEMA tiene que ser la unica sentencia de su lote: de ahi el EXEC.
-- ===========================================================================

IF SCHEMA_ID(N'core') IS NULL EXEC (N'CREATE SCHEMA core AUTHORIZATION dbo');
IF SCHEMA_ID(N'pl')   IS NULL EXEC (N'CREATE SCHEMA pl AUTHORIZATION dbo');
IF SCHEMA_ID(N'qa')   IS NULL EXEC (N'CREATE SCHEMA qa AUTHORIZATION dbo');
GO
