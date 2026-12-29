/* =============================================================================
   05_carga.sql
   Objetivo : Procedimientos de carga stg -> dim y fact.
   Idempotencia: recarga completa dentro de una transacción (vaciar y volver a
              insertar). Cargar dos veces deja las mismas filas; si algo falla,
              se deshace todo y la base queda como estaba. Ver 09_validaciones.sql.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
CREATE OR ALTER PROCEDURE dim.usp_CargarDimensiones
AS
BEGIN
    SET NOCOUNT ON;
    INSERT dim.Parametro (id, empresa, fecha_corte, inicio_periodo, inicio_saldo, umbral_dias, plazo_meses, muestra_minima, minimo_aprobadas, cobertura_alta, cobertura_baja)
    SELECT 1, empresa, CONVERT(DATE, fecha_corte, 23), CONVERT(DATE, inicio_periodo, 23), CONVERT(DATE, inicio_saldo, 23), umbral_dias, plazo_meses,
           muestra_minima, minimo_aprobadas, cobertura_alta, cobertura_baja
    FROM stg.parametros;

    -- Años completos: desde el año del saldo inicial hasta el del plazo del forecast
    INSERT dim.Fecha (fecha, anio, mes, mes_nombre, mes_corto, trimestre, inicio_mes, fin_mes, anio_mes, en_periodo)
    SELECT f.fecha, YEAR(f.fecha), MONTH(f.fecha), n.nombre, LEFT(n.nombre, 3), DATEPART(QUARTER, f.fecha), DATEFROMPARTS(YEAR(f.fecha), MONTH(f.fecha), 1),
           EOMONTH(f.fecha), YEAR(f.fecha) * 100 + MONTH(f.fecha), IIF(f.fecha BETWEEN p.inicio_periodo AND p.fecha_corte, 1, 0)
    FROM dim.Parametro AS p
    CROSS APPLY (SELECT DATEFROMPARTS(YEAR(p.inicio_saldo), 1, 1) AS a, DATEFROMPARTS(YEAR(DATEADD(MONTH, p.plazo_meses, p.fecha_corte)), 12, 31) AS b) AS r
    CROSS APPLY GENERATE_SERIES(0, DATEDIFF(DAY, r.a, r.b)) AS s
    CROSS APPLY (SELECT DATEADD(DAY, s.value, r.a) AS fecha) AS f
    JOIN (VALUES (1, N'Enero'), (2, N'Febrero'), (3, N'Marzo'), (4, N'Abril'), (5, N'Mayo'), (6, N'Junio'), (7, N'Julio'),
                 (8, N'Agosto'), (9, N'Setiembre'), (10, N'Octubre'), (11, N'Noviembre'), (12, N'Diciembre')) AS n (mes, nombre)
      ON n.mes = MONTH(f.fecha);

    INSERT dim.Etapa (codigo, nombre, probabilidad, orden) SELECT codigo, nombre, probabilidad, orden FROM stg.etapas;
    INSERT dim.Estado (codigo, nombre, peso, orden) SELECT codigo, nombre, peso, orden FROM stg.estados;
    INSERT dim.Segmento (codigo, nombre, orden) SELECT codigo, nombre, orden FROM stg.segmentos;
    INSERT dim.Servicio (codigo, nombre, valor_minimo, valor_maximo, orden) SELECT codigo, nombre, valor_minimo, valor_maximo, orden FROM stg.servicios;
    INSERT dim.ServicioSegmento (servicio, segmento, aplica) SELECT servicio, segmento, aplica FROM stg.servicio_segmento;
    INSERT dim.Prioridad (codigo, nombre, peso, orden) SELECT codigo, nombre, peso, orden FROM stg.prioridades;
    INSERT dim.MotivoPerdida (codigo, nombre, orden) SELECT codigo, nombre, orden FROM stg.motivos_perdida;
    INSERT dim.MetaCartera (codigo, nombre, meta, orden) SELECT codigo, nombre, meta, orden FROM stg.metas_cartera;
    INSERT dim.Ejecutivo (codigo, nombre) SELECT codigo, nombre FROM stg.ejecutivos;
    INSERT dim.Cliente (codigo, nombre, segmento, prioridad, contacto, contacto_cargo) SELECT codigo, nombre, segmento, prioridad, contacto, contacto_cargo FROM stg.clientes;
END;
GO
CREATE OR ALTER PROCEDURE fact.usp_CargarHechos
AS
BEGIN
    SET NOCOUNT ON;
    INSERT fact.Oportunidad (codigo, cliente, servicio, ejecutivo, fecha_creacion, valor_mensual, estado, etapa, motivo_perdida,
                             marca_sin_valor, marca_sin_responsable, marca_fuera_de_orden, marca_fecha_futura)
    SELECT codigo, cliente, servicio, ISNULL(ejecutivo, 'EJ-00'), CONVERT(DATE, fecha_creacion, 23), CONVERT(DECIMAL(12,2), valor_mensual), estado, etapa, motivo_perdida,
           marca_sin_valor, marca_sin_responsable, marca_fuera_de_orden, marca_fecha_futura
    FROM stg.oportunidades;
    INSERT fact.MovimientoEtapa (oportunidad, etapa, fecha) SELECT oportunidad, etapa, CONVERT(DATE, fecha, 23) FROM stg.movimientos_etapa;
    INSERT fact.CambioEstado (oportunidad, fecha, estado) SELECT oportunidad, CONVERT(DATE, fecha, 23), estado FROM stg.cambios_estado;
    INSERT fact.Contrato (codigo, cliente, servicio, oportunidad, fecha_inicio, fecha_fin)
    SELECT codigo, cliente, servicio, oportunidad, CONVERT(DATE, fecha_inicio, 23), CONVERT(DATE, fecha_fin, 23) FROM stg.contratos;
END;
GO
