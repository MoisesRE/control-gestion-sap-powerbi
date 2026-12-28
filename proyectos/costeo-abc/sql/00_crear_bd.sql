-- Crea la base, sus esquemas y el registro de ejecuciones.
-- Idempotente: se puede ejecutar nuevamente sin borrar objetos ni datos.
-- El borrado previo de la BD (reconstrucción desde cero) lo hace run_all.ps1 -DesdeCero, no este script.

USE [master];
GO

IF DB_ID(N'CostosABC_Portafolio') IS NULL
BEGIN
    CREATE DATABASE [CostosABC_Portafolio];
END;
GO

ALTER DATABASE [CostosABC_Portafolio] SET RECOVERY SIMPLE;
GO

-- Estadísticas asíncronas: evita esperas de recompilación durante el reparto masivo (antes se activaba a mano en S3.6).
ALTER DATABASE [CostosABC_Portafolio] SET AUTO_UPDATE_STATISTICS_ASYNC ON;
GO

USE [CostosABC_Portafolio];
GO

IF SCHEMA_ID(N'stg') IS NULL
    EXEC(N'CREATE SCHEMA [stg] AUTHORIZATION [dbo];');
IF SCHEMA_ID(N'cfg') IS NULL
    EXEC(N'CREATE SCHEMA [cfg] AUTHORIZATION [dbo];');
IF SCHEMA_ID(N'dw') IS NULL
    EXEC(N'CREATE SCHEMA [dw] AUTHORIZATION [dbo];');
IF SCHEMA_ID(N'rpt') IS NULL
    EXEC(N'CREATE SCHEMA [rpt] AUTHORIZATION [dbo];');
IF SCHEMA_ID(N'ctl') IS NULL
    EXEC(N'CREATE SCHEMA [ctl] AUTHORIZATION [dbo];');
GO

IF OBJECT_ID(N'ctl.log_ejecucion', N'U') IS NULL
BEGIN
    CREATE TABLE [ctl].[log_ejecucion] (
        [id] BIGINT IDENTITY(1,1) NOT NULL,
        [script] NVARCHAR(255) NOT NULL,
        [inicio] DATETIME2(3) NOT NULL
            CONSTRAINT [df_ctl_log_ejecucion_inicio] DEFAULT (SYSDATETIME()),
        [fin] DATETIME2(3) NULL,
        [filas] BIGINT NULL,
        [estado] NVARCHAR(20) NOT NULL
            CONSTRAINT [df_ctl_log_ejecucion_estado] DEFAULT (N'EN_CURSO'),
        [mensaje] NVARCHAR(MAX) NULL,
        CONSTRAINT [pk_ctl_log_ejecucion] PRIMARY KEY CLUSTERED ([id])
    );
END;
GO
