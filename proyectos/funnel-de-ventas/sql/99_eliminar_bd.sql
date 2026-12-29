/* =============================================================================
   99_eliminar_bd.sql
   Objetivo : Eliminar FunnelVentas_Portafolio para reconstruirla desde cero.
   Seguro   : Se detiene si la base existe pero no lleva la marca del proyecto.
              Solo lo ejecuta scripts/ejecutar_todo.py, después de pedir el nombre.
   ============================================================================= */
USE master;
GO
IF DB_ID(N'FunnelVentas_Portafolio') IS NOT NULL
BEGIN
    DECLARE @marca INT = 0;
    EXEC FunnelVentas_Portafolio.sys.sp_executesql
        N'SELECT @m = COUNT(*) FROM sys.extended_properties
          WHERE class = 0 AND name = N''proyecto'' AND CONVERT(NVARCHAR(200), value) = N''Funnel de ventas Vitarenor (caso ficticio)''',
        N'@m INT OUTPUT', @m = @marca OUTPUT;
    IF @marca <> 1
        THROW 50001, N'FunnelVentas_Portafolio existe pero no fue creada por este proyecto: no se elimina.', 1;
    ALTER DATABASE FunnelVentas_Portafolio SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE FunnelVentas_Portafolio;
END
GO
