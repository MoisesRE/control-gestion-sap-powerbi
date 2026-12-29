/* =============================================================================
   00_crear_bd.sql
   Proyecto : Funnel de ventas – Vitarenor (caso ficticio, datos simulados)
   Objetivo : Crear la base FunnelVentas_Portafolio si no existe. No borra nada.
   Seguro   : Si ya hay una base con ese nombre que no es de este proyecto, se detiene.
   ============================================================================= */
USE master;
GO
IF DB_ID(N'FunnelVentas_Portafolio') IS NULL
BEGIN
    CREATE DATABASE FunnelVentas_Portafolio COLLATE Modern_Spanish_CI_AS;
    ALTER DATABASE FunnelVentas_Portafolio SET RECOVERY SIMPLE;
    EXEC FunnelVentas_Portafolio.sys.sp_addextendedproperty @name = N'proyecto', @value = N'Funnel de ventas Vitarenor (caso ficticio)';
END;
GO
USE FunnelVentas_Portafolio;
GO
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class = 0 AND name = N'proyecto'
               AND CONVERT(NVARCHAR(200), value) = N'Funnel de ventas Vitarenor (caso ficticio)')
    THROW 50001, N'FunnelVentas_Portafolio existe pero no fue creada por este proyecto: no se toca.', 1;
GO
