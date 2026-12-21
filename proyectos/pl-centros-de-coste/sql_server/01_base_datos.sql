-- ===========================================================================
-- 01_base_datos.sql -- Base de datos del modelo. Se ejecuta contra master.
--
--   sqlcmd -S localhost -E -C -v BaseDatos=finanzas_pl -i sql_server\01_base_datos.sql
--
-- El nombre llega como variable de sqlcmd y no escrito a fuego para que las
-- pruebas puedan levantar una base desechable (finanzas_pl_pruebas) con el
-- mismo DDL que la de verdad. La carga de Python sustituye $(BaseDatos) con
-- un nombre ya validado como identificador.
--
-- Idempotente: si la base existe no se toca. Los ficheros 02 en adelante se
-- ejecutan conectados a ella y tampoco destruyen nada que ya exista.
-- ===========================================================================

IF DB_ID(N'$(BaseDatos)') IS NULL
    CREATE DATABASE [$(BaseDatos)];
GO

-- Recuperacion simple: la base se reconstruye entera desde el Excel en cada
-- carga, de modo que el registro de transacciones no tiene nada que proteger
-- y en modo completo solo creceria.
ALTER DATABASE [$(BaseDatos)] SET RECOVERY SIMPLE;
GO
