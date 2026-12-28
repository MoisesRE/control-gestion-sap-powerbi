/* =============================================================================
   99_eliminar_bd.sql
   Objetivo : Eliminar BSC_QoriValle para reconstruirla desde cero.
   Seguro   : Se detiene si la base existe pero no lleva la marca del proyecto.
              Solo lo ejecuta scripts/ejecutar_todo.py cuando se pide --recrear.
   ============================================================================= */
USE master;
GO
IF DB_ID(N'BSC_QoriValle') IS NOT NULL
BEGIN
    DECLARE @marca INT = 0;
    EXEC BSC_QoriValle.sys.sp_executesql
        N'SELECT @m = COUNT(*) FROM sys.extended_properties
          WHERE class = 0 AND name = N''proyecto'' AND CONVERT(NVARCHAR(200), value) = N''BSC Grupo Qori Valle (caso ficticio)''',
        N'@m INT OUTPUT', @m = @marca OUTPUT;
    IF @marca <> 1
        THROW 50001, N'BSC_QoriValle existe pero no fue creada por este proyecto: no se elimina.', 1;
    ALTER DATABASE BSC_QoriValle SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE BSC_QoriValle;
END
GO
