-- Control de medidas DAX: totales por año para comparar con el informe.
SELECT
    d.anio AS Año,
    SUM(m.venta) AS Venta,
    SUM(m.costo) AS [Costo Total],
    SUM(m.peso_venta) AS [Peso Venta (kg)]
FROM rpt.fact_costo_mensual AS m
INNER JOIN dw.dim_fecha AS d ON d.fecha_key = m.fecha_key
GROUP BY d.anio
ORDER BY d.anio;
