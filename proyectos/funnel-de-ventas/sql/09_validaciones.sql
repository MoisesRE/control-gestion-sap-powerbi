/* =============================================================================
   09_validaciones.sql
   Objetivo : Huellas, los controles de docs/supuestos.md §9 (C01 a C10), controles
              de apoyo (V01 en adelante) y el procedimiento maestro de carga.
   C01, V01, V02 y V03 los registra scripts/ejecutar_todo.py, porque comparan la
   base con algo externo: otra corrida, los CSV y el recálculo en Python.
   ============================================================================= */
USE FunnelVentas_Portafolio;
GO
/* Filas y SHA-256 del contenido completo de cada tabla de dim y fact, en orden de clave */
CREATE OR ALTER PROCEDURE audit.usp_RegistrarHuella @id_carga INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sql NVARCHAR(MAX) = N'';
    SELECT @sql += N'INSERT audit.Huella (id_carga, tabla, filas, huella)
SELECT @id, N''' + s.name + N'.' + t.name + N''', (SELECT COUNT(*) FROM ' + QUOTENAME(s.name) + N'.' + QUOTENAME(t.name) + N'),
       CONVERT(CHAR(64), HASHBYTES(''SHA2_256'', (SELECT * FROM ' + QUOTENAME(s.name) + N'.' + QUOTENAME(t.name) + N' ORDER BY ' + pk.cols + N' FOR JSON PATH, INCLUDE_NULL_VALUES)), 2);
'
    FROM sys.tables AS t
    JOIN sys.schemas AS s ON s.schema_id = t.schema_id AND s.name IN (N'dim', N'fact')
    CROSS APPLY (SELECT STRING_AGG(QUOTENAME(c.name), N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS cols
                 FROM sys.indexes AS ix
                 JOIN sys.index_columns AS ic ON ic.object_id = ix.object_id AND ic.index_id = ix.index_id
                 JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                 WHERE ix.object_id = t.object_id AND ix.is_primary_key = 1) AS pk;
    EXEC sys.sp_executesql @sql, N'@id INT', @id = @id_carga;
END;
GO
CREATE OR ALTER PROCEDURE audit.usp_Validar @id_carga INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @n INT, @m INT, @t NVARCHAR(400), @ok BIT, @corte DATE, @umbral INT, @plazo INT, @x FLOAT, @y FLOAT, @z FLOAT;
    SELECT @corte = fecha_corte, @umbral = umbral_dias, @plazo = plazo_meses FROM dim.Parametro;

    /* C02. La cascada cierra. El creíble se calcula aparte, desde la foto del corte y la tabla de conversión */
    SELECT @x = SUM(IIF(orden < 4, importe, 0)) FROM rpt.ForecastCascada;
    SELECT @y = SUM(CONVERT(FLOAT, o.valor_anual) * k.tasa)
    FROM fact.FotoMensual AS f JOIN fact.Oportunidad AS o ON o.codigo = f.oportunidad JOIN fact.ConversionEtapa AS k ON k.etapa = f.etapa
    WHERE f.foto = @corte AND f.situacion = 'Vigente';
    SELECT @z = importe FROM rpt.ForecastCascada WHERE orden = 4;
    SET @t = CONCAT(N'S/ ', FORMAT(@x, 'N2', 'en-US'), N' por pasos; S/ ', FORMAT(@y, 'N2', 'en-US'), N' directo; diferencia S/ ', FORMAT(ABS(@x - @y), 'N2', 'en-US'));
    SET @ok = IIF(ABS(@x - @y) < 1 AND ABS(@z - @y) < 1, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C02', N'Forecast declarado − estancado ± ajuste = forecast creíble', N'Diferencia menor de S/ 1', @t, @ok;

    /* C03. Un solo grupo por venta En proceso, y ninguno para las demás */
    SELECT @n = SUM(IIF(o.estado = 'PRO' AND ISNULL(r.situacion, '') NOT IN ('Vigente', 'Estancada'), 1, 0)) + SUM(IIF(o.estado <> 'PRO' AND r.situacion IS NOT NULL, 1, 0)),
           @t = CONCAT(SUM(IIF(r.situacion = 'Vigente', 1, 0)), N' vigentes + ', SUM(IIF(r.situacion = 'Estancada', 1, 0)), N' estancadas = ', SUM(IIF(o.estado = 'PRO', 1, 0)), N' En proceso'),
           @m = SUM(IIF(r.situacion IS NOT NULL, 1, 0)) - SUM(IIF(o.estado = 'PRO', 1, 0))
    FROM fact.Oportunidad AS o LEFT JOIN rpt.Oportunidad AS r ON r.oportunidad = o.codigo;
    SET @ok = IIF(@n = 0 AND @m = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C03', N'Cada venta En proceso está en un solo grupo: vigente o estancada', N'0 ventas sin grupo o en dos', @t, @ok;

    /* C04. La foto del corte contra el registro (estado y etapa del CSV) y contra la lectura directa de los movimientos */
    SELECT @m = COUNT(f.oportunidad), @n = SUM(IIF(f.oportunidad IS NULL OR f.estado <> o.estado OR f.etapa <> o.etapa OR f.estado <> r.estado OR f.etapa <> r.etapa
                         OR f.dias_sin_mover <> r.dias_sin_mover OR ISNULL(f.situacion, '') <> ISNULL(r.situacion, ''), 1, 0))
    FROM fact.Oportunidad AS o JOIN rpt.Oportunidad AS r ON r.oportunidad = o.codigo
    LEFT JOIN fact.FotoMensual AS f ON f.oportunidad = o.codigo AND f.foto = @corte;
    SET @t = CONCAT(@n, N' diferencias en ', @m, N' oportunidades');
    SET @ok = IIF(@n = 0 AND @m = (SELECT COUNT(*) FROM stg.oportunidades), 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C04', N'La foto de noviembre de 2026 coincide con el estado de las oportunidades en el corte', N'0 diferencias en 400 oportunidades', @t, @ok;

    /* C05. Base de conversión: la antigüedad se vuelve a medir desde los movimientos, no desde la foto */
    SELECT @n = SUM(IIF(f.foto > EOMONTH(@corte, -@plazo) OR e.estado <> 'PRO' OR DATEDIFF(DAY, m.ultima, f.foto) > @umbral, 1, 0)), @m = COUNT(DISTINCT f.foto),
           @t = CONCAT(COUNT(DISTINCT f.foto), N' fotos, de ', CONVERT(CHAR(10), MIN(f.foto), 103), N' a ', CONVERT(CHAR(10), MAX(f.foto), 103), N'; ', COUNT(*), N' casos')
    FROM fact.FotoMensual AS f
    CROSS APPLY (SELECT MAX(x.fecha) AS ultima FROM fact.MovimientoEtapa AS x WHERE x.oportunidad = f.oportunidad AND x.fecha <= f.foto) AS m
    CROSS APPLY (SELECT TOP (1) c.estado FROM fact.CambioEstado AS c WHERE c.oportunidad = f.oportunidad AND c.fecha <= f.foto ORDER BY c.fecha DESC) AS e
    WHERE f.en_base_conversion = 1;
    SET @t = CONCAT(@n, N' casos indebidos; ', @t);
    SET @ok = IIF(@n = 0 AND @m = @plazo, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C05', N'La base de conversión no tiene fotos posteriores al 30/11/2025 ni ventas estancadas en la fecha de la foto', N'0 casos indebidos en 12 fotos', @t, @ok;

    /* C06. El borde: la regla, y las filas reales que cayeron justo en 90 y 91 días */
    SELECT @n = SUM(IIF(dias_sin_mover = @umbral AND situacion = 'Vigente', 1, 0)), @m = SUM(IIF(dias_sin_mover = @umbral + 1 AND situacion = 'Estancada', 1, 0)),
           @x = SUM(IIF((dias_sin_mover = @umbral AND situacion <> 'Vigente') OR (dias_sin_mover = @umbral + 1 AND situacion <> 'Estancada'), 1, 0))
    FROM fact.FotoMensual WHERE estado = 'PRO';
    SET @t = CONCAT(N'90: ', dim.fn_Situacion(90, @umbral), N'; 91: ', dim.fn_Situacion(91, @umbral), N'. En las fotos: ', @n, N' casos con 90 y ', @m, N' con 91');
    SET @ok = IIF(dim.fn_Situacion(90, @umbral) = 'Vigente' AND dim.fn_Situacion(91, @umbral) = 'Estancada' AND @x = 0 AND @n > 0 AND @m > 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C06', N'Con 90 días exactos la venta es vigente y con 91, estancada', N'90: Vigente; 91: Estancada', @t, @ok;

    /* C07. Patrones */
    SELECT @n = COUNT(*), @m = SUM(CONVERT(INT, cumple)) FROM audit.vw_Patron;
    SET @t = CONCAT(@m, N' de ', @n, N' en su rango');
    SET @ok = IIF(@n = 17 AND @m = @n, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C07', N'Todos los patrones de §7 quedan en su rango', N'17 de 17 en su rango', @t, @ok;

    /* C08. Brindados desde los contratos y aplicables desde el catálogo, por cliente y en total */
    WITH c AS (
        SELECT c.codigo, (SELECT COUNT(*) FROM dim.ServicioSegmento AS a WHERE a.segmento = c.segmento AND a.aplica = 1) AS aplicables,
               (SELECT COUNT(DISTINCT k.servicio) FROM fact.Contrato AS k WHERE k.cliente = c.codigo AND k.fecha_inicio <= @corte AND (k.fecha_fin IS NULL OR k.fecha_fin >= @corte)) AS brindados
        FROM dim.Cliente AS c
    )
    SELECT @n = SUM(IIF(r.cliente IS NULL OR c.brindados <> r.brindados OR c.brindados + r.brecha <> c.aplicables, 1, 0)),
           @m = SUM(c.brindados) + SUM(r.brecha) - SUM(c.aplicables),
           @t = CONCAT(SUM(c.brindados), N' + ', SUM(r.brecha), N' = ', SUM(c.aplicables))
    FROM c LEFT JOIN rpt.CarteraCliente AS r ON r.cliente = c.codigo;
    SET @t = CONCAT(@n, N' clientes con diferencia; total: ', @t);
    SET @ok = IIF(@n = 0 AND @m = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C08', N'Servicios brindados más brecha = servicios aplicables, por cliente y en total', N'0 clientes con diferencia', @t, @ok;

    /* C09. Potencial sin duplicar, contrastado con el estado que trae el CSV */
    SELECT @n = COUNT(*) FROM rpt.PotencialCartera AS q WHERE EXISTS (SELECT 1 FROM stg.oportunidades AS o WHERE o.cliente = q.cliente AND o.servicio = q.servicio AND o.estado IN (N'PRO', N'STB'));
    SELECT @m = COUNT(*) FROM rpt.PotencialCartera;
    SET @t = CONCAT(@n, N' de ', @m, N' combinaciones');
    SET @ok = IIF(@n = 0 AND @m > 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C09', N'Ningún servicio del potencial de cartera tiene una venta abierta o en Stand-by del mismo cliente', N'0 combinaciones', @t, @ok;

    /* C10. Contraste histórico: coherencia, no una prueba independiente */
    SELECT @x = MAX(IIF(codigo = 'historico_declarado', valor, NULL)), @y = MAX(IIF(codigo = 'historico_creible', valor, NULL)), @z = MAX(IIF(codigo = 'historico_aprobado', valor, NULL))
    FROM audit.vw_CifraControl WHERE codigo LIKE 'historico%';
    SET @t = CONCAT(N'Declarado S/ ', FORMAT(@x, 'N0', 'en-US'), N' (', FORMAT(@x / @z - 1, '+0.0%;-0.0%', 'en-US'), N'); creíble S/ ', FORMAT(@y, 'N0', 'en-US'), N' (', FORMAT(@y / @z - 1, '+0.0%;-0.0%', 'en-US'),
                    N'); aprobado S/ ', FORMAT(@z, 'N0', 'en-US'));
    SET @ok = IIF(ABS(@y - @z) < ABS(@x - @z), 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'C10', N'Contraste histórico: los dos cálculos sobre la foto del 30/11/2025 frente a lo aprobado en los 12 meses siguientes', N'El creíble queda más cerca de lo aprobado que el declarado', @t, @ok;

    /* ---------- Controles de apoyo ---------- */
    SET @t = CONCAT((SELECT COUNT(*) FROM fact.Oportunidad), N' / ', (SELECT COUNT(*) FROM dim.Cliente WHERE segmento = 'LAB'), N' + ', (SELECT COUNT(*) FROM dim.Cliente WHERE segmento = 'DIS'), N' / ',
                    (SELECT COUNT(*) FROM dim.Servicio), N' / ', (SELECT COUNT(*) FROM dim.Ejecutivo WHERE asignado = 1), N' / ', (SELECT COUNT(DISTINCT foto) FROM fact.FotoMensual), N' / ',
                    (SELECT COUNT(*) FROM dim.MotivoPerdida), N' / ', (SELECT COUNT(*) FROM fact.Oportunidad AS o CROSS JOIN dim.Parametro AS p WHERE o.fecha_creacion < p.inicio_periodo), N' / ',
                    (SELECT COUNT(*) FROM fact.Contrato WHERE oportunidad IS NULL));
    SET @ok = IIF(@t = N'400 / 38 + 22 / 10 / 6 / 24 / 6 / 60 / 35', 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V04', N'Volúmenes de §6: oportunidades / clientes por segmento / servicios / ejecutivos / fotos / motivos / saldo inicial / servicios iniciales',
         N'400 / 38 + 22 / 10 / 6 / 24 / 6 / 60 / 35', @t, @ok;

    SELECT @n = COUNT(*), @t = STRING_AGG(CONCAT(e.nombre, N' ', x.n), N'; ') WITHIN GROUP (ORDER BY e.orden), @m = SUM(IIF(ABS(x.n - v.esperado) <= 0.1 * v.esperado, 1, 0))
    FROM (VALUES ('PRO', 140), ('STB', 90), ('APR', 75), ('REC', 95)) AS v (estado, esperado)
    JOIN dim.Estado AS e ON e.codigo = v.estado CROSS APPLY (SELECT COUNT(*) AS n FROM fact.Oportunidad AS o WHERE o.estado = v.estado) AS x;
    SET @ok = IIF(@m = 4, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V05', N'Estados en el corte cerca de los volúmenes aproximados de §6', N'140; 90; 75; 95, con ±10 %', @t, @ok;

    SELECT @n = SUM(IIF(o.marca_sin_valor <> r.sin_valor OR o.marca_sin_responsable <> r.sin_responsable OR o.marca_fuera_de_orden <> r.fuera_de_orden OR o.marca_fecha_futura <> r.fecha_despues_del_corte, 1, 0)),
           @t = CONCAT(SUM(CONVERT(INT, r.sin_valor)), N' sin valor, ', SUM(CONVERT(INT, r.sin_responsable)), N' sin responsable, ', SUM(CONVERT(INT, r.fuera_de_orden)), N' fuera de orden, ',
                       SUM(CONVERT(INT, r.fecha_despues_del_corte)), N' con fecha posterior al corte')
    FROM fact.Oportunidad AS o JOIN rpt.Oportunidad AS r ON r.oportunidad = o.codigo;
    SET @t = CONCAT(@n, N' diferencias; ', @t); SET @ok = IIF(@n = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V06', N'Los errores de registro que detectan las reglas son los que se crearon a propósito', N'0 diferencias', @t, @ok;

    /* Contratos: cada venta aprobada activa su servicio en la fecha de G o, sin ella, el mes siguiente; sin duplicados */
    SELECT @n = COUNT(*) FROM fact.Oportunidad AS o
    OUTER APPLY (SELECT MAX(m.fecha) AS g FROM fact.MovimientoEtapa AS m WHERE m.oportunidad = o.codigo AND m.etapa = 'G') AS m
    OUTER APPLY (SELECT MAX(c.fecha) AS aprobada FROM fact.CambioEstado AS c WHERE c.oportunidad = o.codigo AND c.estado = 'APR') AS a
    LEFT JOIN fact.Contrato AS k ON k.oportunidad = o.codigo
    WHERE (o.estado <> 'APR' AND k.codigo IS NOT NULL)
       OR (o.estado = 'APR' AND k.codigo IS NOT NULL AND (k.cliente <> o.cliente OR k.servicio <> o.servicio OR k.fecha_inicio <> ISNULL(m.g, DATEADD(DAY, 1, EOMONTH(a.aprobada)))))
       OR (o.estado = 'APR' AND k.codigo IS NULL AND o.etapa <> 'F' AND ISNULL(m.g, DATEADD(DAY, 1, EOMONTH(a.aprobada))) <= @corte);
    SELECT @m = COUNT(*) FROM fact.Contrato AS a JOIN fact.Contrato AS b ON b.cliente = a.cliente AND b.servicio = a.servicio AND b.codigo > a.codigo
         AND a.fecha_inicio <= ISNULL(b.fecha_fin, '99991231') AND b.fecha_inicio <= ISNULL(a.fecha_fin, '99991231');
    SET @t = CONCAT(@n, N' contratos que no siguen la regla y ', @m, N' que se cruzan'); SET @ok = IIF(@n = 0 AND @m = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V07', N'Cada venta aprobada activa su servicio en la fecha de G o, sin ella, el mes siguiente a la aprobación; ningún servicio se duplica', N'0 y 0', @t, @ok;

    SELECT @n = COUNT(*) FROM fact.Oportunidad AS o JOIN dim.Cliente AS c ON c.codigo = o.cliente JOIN dim.ServicioSegmento AS a ON a.servicio = o.servicio AND a.segmento = c.segmento
    WHERE a.aplica = 0 OR EXISTS (SELECT 1 FROM fact.Contrato AS k WHERE k.cliente = o.cliente AND k.servicio = o.servicio AND k.fecha_inicio <= o.fecha_creacion AND ISNULL(k.fecha_fin, '99991231') >= o.fecha_creacion);
    SET @ok = IIF(@n = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V08', N'Oportunidades por un servicio que no aplica al cliente o que ya tenía', N'0', @n, @ok;

    SELECT @n = COUNT(*) FROM sys.foreign_keys WHERE is_disabled = 1 OR is_not_trusted = 1;
    SELECT @m = (SELECT COUNT(*) FROM fact.Oportunidad AS o WHERE NOT EXISTS (SELECT 1 FROM fact.MovimientoEtapa AS m WHERE m.oportunidad = o.codigo AND m.etapa = 'A' AND m.fecha = o.fecha_creacion))
              + (SELECT COUNT(*) FROM fact.Oportunidad AS o WHERE NOT EXISTS (SELECT 1 FROM fact.CambioEstado AS c WHERE c.oportunidad = o.codigo AND c.fecha = o.fecha_creacion AND c.estado = 'PRO'))
              + (SELECT COUNT(*) FROM fact.CambioEstado WHERE fecha > @corte);
    SET @t = CONCAT(@n, N' claves sin validar y ', @m, N' ventas sin fecha de inicio o con estados posteriores al corte'); SET @ok = IIF(@n = 0 AND @m = 0, 1, 0);
    EXEC audit.usp_RegistrarValidacion @id_carga, 'V09', N'Integridad: claves foráneas validadas; toda venta empieza En proceso y en la etapa A el día de su creación', N'0 y 0', @t, @ok;
END;
GO
/* Procedimiento maestro. Vacía y vuelve a cargar dentro de una transacción; después mide huellas y valida */
CREATE OR ALTER PROCEDURE audit.usp_EjecutarCarga @id_carga INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    INSERT audit.Carga DEFAULT VALUES;
    SET @id_carga = SCOPE_IDENTITY();
    BEGIN TRY
        BEGIN TRANSACTION;
        DELETE fact.ConversionEtapa; DELETE fact.FotoMensual; DELETE fact.ServicioClienteMes; DELETE fact.Contrato;
        DELETE fact.CambioEstado; DELETE fact.MovimientoEtapa; DELETE fact.Oportunidad;
        DELETE dim.Cliente; DELETE dim.ServicioSegmento; DELETE dim.Servicio; DELETE dim.Segmento; DELETE dim.Prioridad; DELETE dim.Ejecutivo;
        DELETE dim.MotivoPerdida; DELETE dim.MetaCartera; DELETE dim.Estado; DELETE dim.Etapa; DELETE dim.Fecha; DELETE dim.Parametro;
        EXEC dim.usp_CargarDimensiones;
        EXEC fact.usp_CargarHechos;
        EXEC fact.usp_CalcularFotos;
        EXEC fact.usp_CalcularCartera;
        EXEC fact.usp_CalcularConversion;
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        UPDATE audit.Carga SET fin = SYSDATETIME(), estado = 'ERROR', mensaje = ERROR_MESSAGE() WHERE id_carga = @id_carga;
        THROW;
    END CATCH;
    UPDATE audit.Carga SET fin = SYSDATETIME(), estado = 'CORRECTA' WHERE id_carga = @id_carga;
    EXEC audit.usp_RegistrarHuella @id_carga;
    EXEC audit.usp_Validar @id_carga;
END;
GO
