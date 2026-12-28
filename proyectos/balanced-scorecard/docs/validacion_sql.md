# Validación de la base `BSC_QoriValle`

Generado por `scripts/ejecutar_todo.py` el 27/12/2026 20:05. SQL Server 17.0.1165.4 · Express Edition (64-bit).

**Resultado: 29 de 29 validaciones correctas.** Ninguna falla. El detalle queda en `audit.Validacion`, y la bitácora en `audit.Carga`.

| Código | Grupo | Qué comprueba | Esperado | Obtenido | Resultado |
| --- | --- | --- | --- | --- | --- |
| V01 | Pesos | Los pesos de las 4 perspectivas suman 100 % | 1.0000 | 1.0000 | OK |
| V02 | Pesos | Perspectivas cuyos objetivos no suman 100 % | 0 | 0 | OK |
| V03 | Pesos | Objetivos cuyos KPI no suman 100 % | 0 | 0 | OK |
| V04 | Estructura | Perspectivas / objetivos / KPI / objetivos con exactamente 3 KPI | 4 / 15 / 45 / 15 | 4 / 15 / 45 / 15 | OK |
| V05 | Integridad | Huérfanos: claves foráneas sin validar, KPI sin unidad, iniciativas sin KPI principal o sin avance, metas sin valor real | 0 | 0 | OK |
| V06 | Integridad | Claves duplicadas en los CSV o en el KPI mensual | 0 | 0 | OK |
| V07 | Cobertura | Combinaciones KPI × unidad × mes que faltan o sobran según la frecuencia | 0 | 0 | OK |
| V08 | Cobertura | KPI del Grupo con real, meta y cumplimiento a diciembre de 2025 / 2026 | 45 / 45 | 45 / 45 | OK |
| V09 | Cuadre | Ventas − costos − gastos (desde el CSV) menos EBITDA del KPI, en S/ | 0.00 | 0.00 | OK |
| V10 | Cuadre | Meses-unidad donde ventas, margen bruto, gasto y EBITDA no encadenan, real y presupuesto | 0 | 0 | OK |
| V11 | Cuadre | Saldos que no cuadran: inicial + entradas − salidas = final (cobrar, inventario, pagar) | 0 | 0 | OK |
| V12 | Cuadre | Saldos iniciales distintos del saldo final del mes anterior | 0 | 0 | OK |
| V13 | Cuadre | Diferencias entre resultados, capital de trabajo y operación | 0 | 0 | OK |
| V14 | Coherencia | Valores imposibles: aperturas mayores que la venta, más de 720 horas de línea al mes o más horas de planta que las totales | 0 | 0 | OK |
| V15 | Cumplimiento | Resultados fuera de 0 %–120 %, en todos los cortes, alcances y niveles | 0 | 0 | OK |
| V16 | Cumplimiento | Casos de prueba fallidos de la fórmula (directo, inverso, tope, negativo y meta 0), de 10 | 0 | 0 | OK |
| V17 | Cumplimiento | Cortes y alcances donde el peso efectivo no suma 100 % | 0 | 0 | OK |
| V18 | Cumplimiento | Cortes donde la suma ponderada de KPI, objetivos o perspectivas no da el total | 0 | 0 | OK |
| V19 | Cumplimiento | Estados del semáforo presentes en los KPI del Grupo a diciembre de 2026 | 4 | 4 | OK |
| V20 | Impacto | KPI que suman a EBITDA / que suman a caja / contenidos en otro KPI | 3 / 3 / 7 | 3 / 3 / 7 | OK |
| V21 | Impacto | Meses-unidad donde ventas + margen + gasto no explican el EBITDA real − presupuestado (tolerancia S/ 0.02) | 0 | 0 | OK |
| V22 | Impacto | Filas con impacto en un KPI sin supuesto documentado, o sin impacto teniéndolo | 0 | 0 | OK |
| V23 | Iniciativas | Avances que retroceden o ejecutado acumulado que no es la suma de los meses | 0 | 0 | OK |
| V24 | Iniciativas | Objetivos sin ninguna iniciativa vinculada | 0 | 0 | OK |
| V25 | Vistas | Filas de más o de menos en rpt: KPI mensual / KPI / fechas / iniciativas | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | OK |
| V26 | CSV = base | Filas distintas entre los CSV y la base, celda por celda (5339 filas en 17 archivos) | 0 | 0 | OK |
| V27 | Cumplimiento | Diferencias entre la consolidación de SQL y un recálculo independiente en Python (6514 resultados) | 0 | 0 | OK |
| V28 | Idempotencia | Tablas que cambian de filas o de contenido al cargar por segunda vez, de 20 | 0 | 0 | OK |
| V29 | Repetibilidad | Tablas (20) y CSV (17) distintos entre dos ejecuciones completas desde cero | 0 | 0 | OK |

V26, V27 y V28 las calcula Python porque comparan la base con algo externo: los CSV, un recálculo de la consolidación hecho con pandas desde las vistas `rpt`, y la segunda carga. V29 solo aparece con `--prueba`, que reconstruye todo dos veces desde cero.

## Cifras de control a diciembre (acumulado del año)

| S/ millones | 2025 real | 2025 ppto. | 2026 real | 2026 ppto. | Var. real 2026/2025 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ventas netas | 982.8 | 1,001.6 | 1,047.1 | 1,055.7 | 6.5 % |
| Margen bruto | 342.1 | 352.4 | 370.0 | 372.6 | 8.2 % |
| Gasto operativo | 249.7 | 245.7 | 262.7 | 259.0 | 5.2 % |
| EBITDA | 92.4 | 106.7 | 107.3 | 113.7 | 16.1 % |

## Cumplimiento de referencia a diciembre

Estas son las cifras que deben reproducir las medidas DAX. El contraste está en [validacion_dax.md](validacion_dax.md).

|  | Grupo 2025 | Grupo 2026 | Alimentos 2025 | Alimentos 2026 | Bebidas 2025 | Bebidas 2026 | Cuidado del Hogar 2025 | Cuidado del Hogar 2026 | Corporativo 2025 | Corporativo 2026 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Total** | 95.4 % | 97.1 % | 95.9 % | 103.6 % | 97.2 % | 93.3 % | 94.1 % | 91.3 % | 84.9 % | 95.9 % |
| Financiera | 93.2 % | 97.0 % | 90.6 % | 102.8 % | 99.2 % | 96.1 % | 91.8 % | 87.9 % | – | – |
| Cliente | 97.3 % | 94.5 % | 98.6 % | 101.3 % | 96.7 % | 90.4 % | 95.1 % | 90.2 % | 100.0 % | 77.8 % |
| Procesos | 98.1 % | 97.3 % | 98.5 % | 104.2 % | 99.4 % | 92.7 % | 97.1 % | 94.6 % | 69.1 % | 101.6 % |
| Aprendizaje | 92.8 % | 100.8 % | 99.2 % | 107.5 % | 88.6 % | 91.6 % | 92.0 % | 94.4 % | 96.4 % | 108.8 % |

### KPI del Grupo por estado

| Año | Crítico | En riesgo | Cumplido | Sobresaliente | En meta |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | 2 | 13 | 29 | 1 | 30 |
| 2026 | 1 | 12 | 28 | 4 | 32 |

### Los 45 KPI del Grupo

| Código | KPI | Real 2025 | Cumpl. 2025 | Real 2026 | Meta 2026 | Cumpl. 2026 | Estado 2026 | Impacto 2026, S/ M |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| FIN-01 | Ventas netas | S/ 982.8 M | 98.1 % | S/ 1,047.1 M | S/ 1,055.7 M | 99.2 % | Cumplido | −3.64 |
| FIN-02 | Crecimiento frente al año anterior | 4.7 % | 70.0 % | 6.5 % | 7.4 % | 88.2 % | En riesgo | – |
| FIN-03 | Ventas de productos nuevos | S/ 56.4 M | 94.9 % | S/ 81.1 M | S/ 76.4 M | 106.1 % | Sobresaliente | 1.42 (incluido) |
| FIN-04 | Margen bruto % | 34.8 % | 98.9 % | 35.3 % | 35.3 % | 100.1 % | Cumplido | 1.02 |
| FIN-05 | Margen EBITDA % | 9.4 % | 88.3 % | 10.2 % | 10.8 % | 95.1 % | Cumplido | – |
| FIN-06 | Gasto operativo sobre ventas | 25.4 % | 96.6 % | 25.1 % | 24.5 % | 97.8 % | Cumplido | −3.78 |
| FIN-07 | Días de cobro | 44.6 | 96.9 % | 44.3 | 41.5 | 93.7 % | En riesgo | −8.15 |
| FIN-08 | Días de inventario | 36.5 | 96.7 % | 36.1 | 33.8 | 93.7 % | En riesgo | −4.25 |
| FIN-09 | Días de pago | 51.9 | 99.7 % | 54.5 | 54.8 | 99.3 % | Cumplido | −0.67 |
| CLI-01 | NPS | 37.9 | 95.4 % | 40.1 | 43.1 | 93.1 % | En riesgo | – |
| CLI-02 | Retención de clientes | 85.0 % | 98.2 % | 85.2 % | 87.7 % | 97.2 % | Cumplido | – |
| CLI-03 | Reclamos por mil pedidos | 5.04 | 95.8 % | 4.88 | 4.44 | 90.9 % | En riesgo | – |
| CLI-04 | Clientes nuevos | 857 | 94.2 % | 995 | 1,020 | 97.5 % | Cumplido | – |
| CLI-05 | Concentración en los 10 mayores | 39.6 % | 98.8 % | 38.6 % | 37.9 % | 98.3 % | Cumplido | – |
| CLI-06 | Venta en canales nuevos | S/ 61.0 M | 99.7 % | S/ 86.3 M | S/ 83.5 M | 103.3 % | Cumplido | 0.91 (incluido) |
| CLI-07 | Venta de exportación | S/ 41.6 M | 96.2 % | S/ 50.4 M | S/ 57.7 M | 87.4 % | En riesgo | −2.57 (incluido) |
| CLI-08 | Países activos | 6 | 100.0 % | 7 | 9 | 77.8 % | Crítico | – |
| CLI-09 | Margen de exportación | 27.3 % | 98.7 % | 28.2 % | 28.3 % | 99.9 % | Cumplido | – |
| CLI-10 | Participación de mercado | 14.1 % | 99.2 % | 14.2 % | 14.5 % | 97.5 % | Cumplido | – |
| CLI-11 | Cobertura de puntos de venta | 61.8 % | 99.9 % | 65.6 % | 66.4 % | 98.9 % | Cumplido | – |
| CLI-12 | Quiebre de stock en anaquel | 6.2 % | 93.4 % | 5.9 % | 5.2 % | 88.5 % | En riesgo | – |
| PRO-01 | OTIF | 90.5 % | 97.9 % | 91.3 % | 94.0 % | 97.2 % | Cumplido | – |
| PRO-02 | Costo unitario de producción | 26.63 | 99.1 % | 26.82 | 26.78 | 99.9 % | Cumplido | −0.94 (incluido) |
| PRO-03 | Merma | 2.45 % | 97.1 % | 2.37 % | 2.25 % | 94.8 % | En riesgo | −0.31 (incluido) |
| PRO-04 | Frecuencia de accidentes | 6.60 | 88.3 % | 4.52 | 4.55 | 100.5 % | Cumplido | – |
| PRO-05 | Hallazgos de auditoría cerrados | 79.7 % | 90.0 % | 89.7 % | 93.0 % | 96.5 % | Cumplido | – |
| PRO-06 | Cartera vencida | 9.8 % | 93.4 % | 10.1 % | 8.7 % | 86.6 % | En riesgo | −1.74 (incluido) |
| PRO-07 | OEE | 71.7 % | 98.1 % | 73.1 % | 75.4 % | 96.9 % | Cumplido | – |
| PRO-08 | Utilización de planta | 66.2 % | 91.7 % | 68.8 % | 74.5 % | 92.4 % | En riesgo | – |
| PRO-09 | Cajas por hora-hombre | 10.87 | 98.3 % | 11.31 | 11.56 | 97.8 % | Cumplido | – |
| PRO-10 | Desviación frente al presupuesto | 2.0 % | 120.0 % | 2.2 % | 2.2 % | 98.4 % | Cumplido | – |
| PRO-11 | Precisión del forecast | 93.8 % | 100.8 % | 95.0 % | 94.2 % | 100.8 % | Cumplido | – |
| PRO-12 | Días de cierre contable | 8.2 | 97.0 % | 5.8 | 6.0 | 102.9 % | Cumplido | – |
| APR-01 | Horas de capacitación | 45,900 | 94.4 % | 58,900 | 58,200 | 101.2 % | Cumplido | – |
| APR-02 | Cobertura del plan de capacitación | 83.6 % | 92.7 % | 89.5 % | 92.2 % | 97.1 % | Cumplido | – |
| APR-03 | Puestos clave con sucesor | 52.9 % | 97.1 % | 66.7 % | 71.6 % | 93.2 % | En riesgo | – |
| APR-04 | Clima laboral | 69.0 % | 96.7 % | 72.1 % | 74.3 % | 97.0 % | Cumplido | – |
| APR-05 | Rotación voluntaria | 14.7 % | 91.4 % | 15.2 % | 12.5 % | 82.1 % | En riesgo | – |
| APR-06 | Ausentismo | 3.53 % | 95.4 % | 3.33 % | 3.18 % | 95.3 % | Cumplido | – |
| APR-07 | Ahorro por mejora continua | S/ 5.0 M | 90.2 % | S/ 9.1 M | S/ 8.1 M | 112.3 % | Sobresaliente | 1.00 (incluido) |
| APR-08 | Ideas implementadas | 100 | 86.2 % | 186 | 163 | 114.1 % | Sobresaliente | – |
| APR-09 | Procesos automatizados | 7 | 70.0 % | 17 | 14 | 120.0 % | Sobresaliente | – |
| APR-10 | Energía por tonelada | 139.2 | 100.3 % | 133.2 | 135.6 | 101.8 % | Cumplido | – |
| APR-11 | Residuos reciclados | 65.6 % | 100.0 % | 71.5 % | 70.3 % | 101.7 % | Cumplido | – |
| APR-12 | Agua por tonelada | 2.06 | 99.9 % | 1.97 | 2.00 | 101.1 % | Cumplido | – |

Impacto total en EBITDA frente al presupuesto: S/ −14.3 M en 2025 y S/ −6.4 M en 2026. Capital de trabajo promedio frente a la meta: S/ −6.2 M y S/ −13.1 M. Negativo es desfavorable.

### Cumplimiento total del Grupo, acumulado a cada mes

| Año | Ene | Feb | Mar | Abr | May | Jun | Jul | Ago | Set | Oct | Nov | Dic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 | 93.0 | 92.8 | 93.1 | 93.5 | 93.6 | 93.6 | 94.1 | 93.9 | 94.4 | 94.5 | 95.0 | 95.4 |
| 2026 | 89.3 | 89.2 | 89.6 | 90.2 | 91.4 | 92.7 | 93.2 | 94.0 | 95.0 | 95.4 | 96.3 | 97.1 |

## Filas y huella de cada tabla

La huella es el SHA-256 del contenido completo; aquí se muestran 16 caracteres.

| Tabla | Filas | Huella |
| --- | ---: | --- |
| dim.Estado | 4 | `5D30BC0519D06712` |
| dim.Fecha | 1,096 | `A6EA4E917DA465DB` |
| dim.Indicador | 45 | `02D7AA3FCF5D151D` |
| dim.IndicadorUnidad | 142 | `1A2F1A45802A5243` |
| dim.Iniciativa | 26 | `1BD922BF6833D564` |
| dim.IniciativaIndicador | 46 | `7EA03F03641CA9BA` |
| dim.Objetivo | 15 | `337C78CC744064E2` |
| dim.Perspectiva | 4 | `672A6DC88EDB2C00` |
| dim.Responsable | 20 | `57CA3657C0506B60` |
| dim.Unidad | 4 | `F7F6D2B0DC04CF1C` |
| fact.AvanceIniciativa | 437 | `999D46C9F077439C` |
| fact.CapitalTrabajo | 72 | `BB4307CAF7A90619` |
| fact.Cumplimiento | 6,514 | `BBB3409A192553F3` |
| fact.IndicadorMedido | 1,344 | `B397A02880EB9C84` |
| fact.IndicadorMensual | 3,216 | `810687605ED94750` |
| fact.Meta | 2,808 | `4D5ECA4518D7F2A1` |
| fact.Operacion | 72 | `B02E08153A06D43A` |
| fact.Resultado | 192 | `DDE86D921FE5F59A` |
| fact.VentaApertura | 72 | `641A7C88B9592DD0` |
| fact.VentaHistorica | 36 | `B68D98D63DA87B80` |

## Cómo consultar la referencia

```sql
SELECT nivel, codigo, nombre, valor_real, valor_meta, cumplimiento, estado, peso_efectivo, impacto_soles
FROM   audit.vw_ReferenciaCumplimiento
WHERE  corte = '20261201' AND alcance = 'GRUPO'      -- o ALI, BEB, HOG, COR; cualquier primer día de mes
ORDER BY orden_nivel, codigo;
```

Para repetir todo: `python scripts/ejecutar_todo.py --prueba`.
