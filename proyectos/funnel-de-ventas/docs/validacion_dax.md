# Validación de las medidas DAX

La escribe `scripts/validar_dax.py`. **Resultado: sin diferencias en 10.250 valores comparados por modelo.**

El modelo lee los datos y las tasas de etapa de las vistas `rpt`, pero calcula en DAX el forecast, la concentración, la conversión por etapa, la cobertura y la brecha. La referencia es SQL: las cifras de control y las vistas con esos mismos cálculos, que el modelo no importa.

Modelos comparados: `FunnelVentas` y `FunnelVentas_CSV`. Tolerancia relativa: 0,000000001, menos de un céntimo en el importe mayor.

| Código | Qué compara | Valores | Diferencias en `FunnelVentas` | Diferencias en `FunnelVentas_CSV` |
| --- | --- | ---: | ---: | ---: |
| D01 | Las cifras de `docs/cifras_control.csv` | 123 | 0 | 0 |
| D02 | Forecast, concentración, estados y tasa de cierre en cada combinación de segmento, servicio y responsable, con subtotales | 5.280 | 0 | 0 |
| D03 | Llegadas, pasos y mediana de días por etapa, en cada segmento y servicio | 618 | 0 | 0 |
| D04 | Contraste de hace un año, en cada segmento y servicio | 120 | 0 | 0 |
| D05 | Cartera en cada uno de los 24 meses, por segmento | 360 | 0 | 0 |
| D06 | Brecha, cobertura, puntaje y nivel de oportunidad de cada cliente | 240 | 0 | 0 |
| D07 | Matriz de cliente por servicio: potencial y situación de cada celda | 1.200 | 0 | 0 |
| D08 | Cada una de las ventas: los cuatro pasos del forecast y su semáforo | 2.000 | 0 | 0 |
| D09 | Barras de la cascada, de la prueba sin la venta más grande y del contraste | 17 | 0 | 0 |
| D10 | Formato español de los importes, porcentajes y decimales | 12 | 0 | 0 |
| D11 | Ninguna medida escribe una probabilidad o una tasa de etapa: se leen de la tabla Etapa | 140 | 0 | 0 |
| D12 | Medidas con error | 140 | 0 | 0 |

## Cifras principales

| Cifra | Valor en SQL y en DAX |
| --- | ---: |
| Forecast declarado | S/ 10.448.040,00 |
| Estancado (más de 90 días sin mover) | −S/ 2.012.820,00 |
| Ajuste por conversión observada | −S/ 1.820.951,44 |
| Forecast creíble | S/ 6.614.268,56 |
| Faltante: declarado − creíble | S/ 3.833.771,44 |
| Concentración en el creíble | 34,0 % |
| Creíble sin esa venta | S/ 4.367.756,94 |
| Estancadas / En proceso | 37,4 % |
| Tasa de cierre | 40,4 % |
| Tasa de cierre con pausadas | 26,4 % |
| Servicios por cliente | 1,65 |
| Cobertura | 14,7 % |
| Potencial de cartera | S/ 4.803.731,09 |
| Potencial / faltante | 125,3 % |

## Alcance

- SQL guarda 5 porcentajes cortados en el sexto decimal (`pct_estancadas`, `pct_sin_valor`, `pct_sin_responsable`, `tasa_cierre`, `tasa_cierre_con_pausadas`). DAX conserva el resto: la diferencia es menor de una millonésima y no se ve en el informe.
- La conversión observada es una sola por etapa: no cambia al filtrar por segmento, servicio o responsable, porque es la tasa que usa el forecast.
- `fechas_despues_del_corte` cuenta fechas y la medida cuenta ventas. Coinciden porque cada venta afectada tiene una sola fecha posterior al corte.
- La validación revisa cifras, no el aspecto del informe. Las cuatro páginas se revisaron aparte, abiertas en Power BI Desktop.
