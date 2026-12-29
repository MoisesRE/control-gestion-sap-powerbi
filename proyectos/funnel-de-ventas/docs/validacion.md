# Validación de la base `FunnelVentas_Portafolio`

La escribe `scripts/ejecutar_todo.py`. **Resultado: 10 de 10 controles del caso y 10 de 10 controles de apoyo correctos.** El detalle queda en `audit.Validacion`.

## Controles del caso ([supuestos.md](supuestos.md), §9)

| Código | Qué comprueba | Esperado | Obtenido |  |
| --- | --- | --- | --- | --- |
| C01 | Dos corridas con la misma semilla dan archivos idénticos (SHA-256) | 0 archivos distintos | 0 distintos de 15 | ✅ |
| C02 | Forecast declarado − estancado ± ajuste = forecast creíble | Diferencia menor de S/ 1 | S/ 6,614,268.56 por pasos; S/ 6,614,268.56 directo; diferencia S/ 0.00 | ✅ |
| C03 | Cada venta En proceso está en un solo grupo: vigente o estancada | 0 ventas sin grupo o en dos | 87 vigentes + 52 estancadas = 139 En proceso | ✅ |
| C04 | La foto de noviembre de 2026 coincide con el estado de las oportunidades en el corte | 0 diferencias en 400 oportunidades | 0 diferencias en 400 oportunidades | ✅ |
| C05 | La base de conversión no tiene fotos posteriores al 30/11/2025 ni ventas estancadas en la fecha de la foto | 0 casos indebidos en 12 fotos | 0 casos indebidos; 12 fotos, de 31/12/2024 a 30/11/2025; 630 casos | ✅ |
| C06 | Con 90 días exactos la venta es vigente y con 91, estancada | 90: Vigente; 91: Estancada | 90: Vigente; 91: Estancada. En las fotos: 3 casos con 90 y 6 con 91 | ✅ |
| C07 | Todos los patrones de §7 quedan en su rango | 17 de 17 en su rango | 17 de 17 en su rango | ✅ |
| C08 | Servicios brindados más brecha = servicios aplicables, por cliente y en total | 0 clientes con diferencia | 0 clientes con diferencia; total: 76 + 442 = 518 | ✅ |
| C09 | Ningún servicio del potencial de cartera tiene una venta abierta o en Stand-by del mismo cliente | 0 combinaciones | 0 de 153 combinaciones | ✅ |
| C10 | Contraste histórico: los dos cálculos sobre la foto del 30/11/2025 frente a lo aprobado en los 12 meses siguientes | El creíble queda más cerca de lo aprobado que el declarado | Declarado S/ 4,520,100 (+44.5%); creíble S/ 2,747,013 (-12.2%); aprobado S/ 3,128,400 | ✅ |

C10 pasa si el forecast creíble queda más cerca de lo aprobado que el declarado.

## Patrones ([supuestos.md](supuestos.md), §7)

| Patrón | Mínimo | Máximo | Obtenido |  |
| --- | ---: | ---: | ---: | --- |
| Una venta concentra el forecast declarado | 25.0 % | 35.0 % | 30.1 % | ✅ |
| Esa venta es vigente, está en D o E y supera el valor usual de su servicio (1 = sí) | 1 | 1 | 1 | ✅ |
| En proceso estancadas | 35.0 % | 45.0 % | 37.4 % | ✅ |
| En proceso sin valor | 10.0 % | 15.0 % | 12.2 % | ✅ |
| En proceso sin responsable | 8.0 % | 12.0 % | 10.1 % | ✅ |
| Aprobadas que se quedaron en A o B | 15.0 % | 20.0 % | 18.8 % | ✅ |
| Stand-by sobre el total | 20.0 % | 25.0 % | 22.5 % | ✅ |
| Oportunidades con fechas fuera de orden | 3.0 % | 5.0 % | 4.0 % | ✅ |
| Indicadores de cartera por debajo de su meta (de 4) | 4 | 4 | 4 | ✅ |
| Diferencia de cobertura entre segmentos, en puntos (mínimo elegido: 5) | 5.0 % | – | 6.7 % | ✅ |
| Conversión observada en A | 12.0 % | 20.0 % | 16.8 % | ✅ |
| Conversión observada en B | 18.0 % | 28.0 % | 23.1 % | ✅ |
| Conversión observada en C | 25.0 % | 35.0 % | 27.8 % | ✅ |
| Conversión observada en D | 35.0 % | 45.0 % | 37.3 % | ✅ |
| Conversión observada en E | 45.0 % | 60.0 % | 53.5 % | ✅ |
| Conversión observada en F | 60.0 % | 75.0 % | 66.7 % | ✅ |
| A y B convierten igual o más que lo declarado; D, E y F, menos (etapas que cumplen, de 5) | 5 | 5 | 5 | ✅ |

## Controles de apoyo

| Código | Qué comprueba | Esperado | Obtenido |  |
| --- | --- | --- | --- | --- |
| V01 | Cifras de control calculadas por dos caminos: SQL y Python desde los CSV | 0 diferencias | 0 diferencias en 123 cifras | ✅ |
| V02 | Los CSV y la base coinciden celda por celda | 0 filas distintas | 0 distintas de 2516 filas en 15 archivos | ✅ |
| V03 | Cargar por segunda vez no cambia ninguna tabla | 0 tablas distintas | 0 distintas de 19 | ✅ |
| V04 | Volúmenes de §6: oportunidades / clientes por segmento / servicios / ejecutivos / fotos / motivos / saldo inicial / servicios iniciales | 400 / 38 + 22 / 10 / 6 / 24 / 6 / 60 / 35 | 400 / 38 + 22 / 10 / 6 / 24 / 6 / 60 / 35 | ✅ |
| V05 | Estados en el corte cerca de los volúmenes aproximados de §6 | 140; 90; 75; 95, con ±10 % | En proceso 139; Stand-by 90; Aprobado 69; Rechazado 102 | ✅ |
| V06 | Los errores de registro que detectan las reglas son los que se crearon a propósito | 0 diferencias | 0 diferencias; 36 sin valor, 25 sin responsable, 16 fuera de orden, 4 con fecha posterior al corte | ✅ |
| V07 | Cada venta aprobada activa su servicio en la fecha de G o, sin ella, el mes siguiente a la aprobación; ningún servicio se duplica | 0 y 0 | 0 contratos que no siguen la regla y 0 que se cruzan | ✅ |
| V08 | Oportunidades por un servicio que no aplica al cliente o que ya tenía | 0 | 0 | ✅ |
| V09 | Integridad: claves foráneas validadas; toda venta empieza En proceso y en la etapa A el día de su creación | 0 y 0 | 0 claves sin validar y 0 ventas sin fecha de inicio o con estados posteriores al corte | ✅ |
| V10 | Dos ejecuciones completas desde cero dan las mismas tablas y los mismos CSV | 0 distintos | 0 distintos de 19 tablas y 15 CSV | ✅ |

V10 solo aparece con `--prueba`, que reconstruye todo dos veces desde cero.
