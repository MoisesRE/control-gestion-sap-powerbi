/* =============================================================================
   00_crear_bd.sql
   Proyecto : Planeamiento Estratégico – Grupo Andesur (caso ficticio)
   Objetivo : (Re)crear la base de datos desde cero.
   Nota     : Es destructivo a propósito: el pipeline completo es reproducible
              a partir de los CSV de data/anonimizado/, así que la base siempre
              se reconstruye de punta a punta (scripts/cargar_bd.ps1).
   ============================================================================= */
USE master;
GO

IF DB_ID(N'PlaneamientoEstrategico') IS NOT NULL
BEGIN
    -- Cierra conexiones abiertas (p. ej. Power BI o SSMS) antes de borrar
    ALTER DATABASE PlaneamientoEstrategico SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE PlaneamientoEstrategico;
END
GO

CREATE DATABASE PlaneamientoEstrategico COLLATE Modern_Spanish_CI_AS;
GO

-- Base analítica de carga completa: no necesita log de recuperación puntual
ALTER DATABASE PlaneamientoEstrategico SET RECOVERY SIMPLE;
GO

PRINT N'Base PlaneamientoEstrategico creada.';
