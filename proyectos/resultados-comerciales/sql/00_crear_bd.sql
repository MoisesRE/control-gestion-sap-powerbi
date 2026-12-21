-- ============================================================
-- 00_crear_bd.sql
-- Crea la base de datos del entregable (idempotente).
-- ============================================================
IF DB_ID(N'RutaAndina_DW') IS NULL
BEGIN
    CREATE DATABASE RutaAndina_DW;
END
GO

USE RutaAndina_DW;
GO
