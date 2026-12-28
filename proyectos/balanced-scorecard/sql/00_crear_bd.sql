/* =============================================================================
   00_crear_bd.sql
   Proyecto : Balanced Scorecard – Grupo Qori Valle (caso ficticio)
   Objetivo : Crear la base BSC_QoriValle si no existe. No borra nada.
   Nota     : La base se marca con una propiedad extendida. 99_eliminar_bd.sql
              solo elimina una base que lleve esa marca.
   ============================================================================= */
USE master;
GO
IF DB_ID(N'BSC_QoriValle') IS NULL
    CREATE DATABASE BSC_QoriValle COLLATE Modern_Spanish_CI_AS;
GO
ALTER DATABASE BSC_QoriValle SET RECOVERY SIMPLE;
GO
USE BSC_QoriValle;
GO
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class = 0 AND name = N'proyecto')
    EXEC sys.sp_addextendedproperty @name = N'proyecto', @value = N'BSC Grupo Qori Valle (caso ficticio)';
GO
