# Validación de las medidas DAX

Generado por `scripts/validar_dax.py` el 27/12/2026 20:36, contra el modelo abierto en Power BI Desktop (105 medidas, 90 visibles).

**Resultado: 34 de 34 controles correctos**, con 39,233 comparaciones. No hay diferencias.

Cubre los 24 cortes, el Grupo y las 4 unidades. Tolerancias: 0.0000015 en cumplimiento (redondeado a 6 decimales), una cienmillonésima relativa en real y meta, y S/ 0.01 en impacto, salvo donde se indica.

| Código | Grupo | Qué comprueba | Comparados | Diferencias | Resultado |
| --- | --- | --- | ---: | ---: | --- |
| D01 | Modelo | Medidas con error de sintaxis o de referencia | 105 | 0 | OK |
| D02 | KPI | Cumplimiento por KPI, incluidas filas de más o de menos | 4,354 | 0 | OK |
| D03 | KPI | Estado del semáforo por KPI | 4,354 | 0 | OK |
| D04 | KPI | Peso efectivo en el total, por KPI | 4,354 | 0 | OK |
| D05 | Objetivo | Cumplimiento por objetivo, incluidas filas de más o de menos | 1,584 | 0 | OK |
| D06 | Objetivo | Estado del semáforo por objetivo | 1,584 | 0 | OK |
| D07 | Objetivo | Peso efectivo en el total, por objetivo | 1,584 | 0 | OK |
| D08 | Perspectiva | Cumplimiento por perspectiva, incluidas filas de más o de menos | 456 | 0 | OK |
| D09 | Perspectiva | Estado del semáforo por perspectiva | 456 | 0 | OK |
| D10 | Perspectiva | Peso efectivo en el total, por perspectiva | 456 | 0 | OK |
| D11 | Total | Cumplimiento por total, incluidas filas de más o de menos | 120 | 0 | OK |
| D12 | Total | Estado del semáforo por total | 120 | 0 | OK |
| D13 | Total | Número de KPI evaluados | 120 | 0 | OK |
| D14 | KPI | Real por KPI | 4,354 | 0 | OK |
| D15 | KPI | Meta por KPI | 4,354 | 0 | OK |
| D16 | KPI | Impacto en S/ por KPI | 4,354 | 0 | OK |
| D17 | Conteos | KPI por estado y KPI en meta | 120 | 0 | OK |
| D18 | Soles | Ventas netas y EBITDA, real y presupuesto, contra fact.Resultado (en Corporativo, que no vende, vacío equivale a 0) | 120 | 0 | OK |
| D19 | Soles | Impacto en EBITDA = EBITDA real − presupuestado (tolerancia S/ 0.50 por redondeo del acumulado) | 120 | 0 | OK |
| D20 | Soles | Impacto en capital de trabajo = cobro + inventario + pago (tolerancia S/ 0.015: SQL guarda cada uno redondeado a céntimos) | 120 | 0 | OK |
| D21 | Brechas | La suma de las brechas netas es 100 % menos el cumplimiento total | 120 | 0 | OK |
| D22 | Tiempo | Cumplimiento del año anterior; vacío en 2025 | 120 | 0 | OK |
| D23 | Tiempo | Sin selección, el corte es diciembre de 2026 | 1 | 0 | OK |
| D24 | Tiempo | Con corte en setiembre de 2026, la serie muestra enero–setiembre y nada después (eje de meses y eje de 24 meses) | 36 | 0 | OK |
| D25 | Tiempo | Con filtro «En riesgo», la serie sigue a los mismos 16 KPI que tienen ese estado al corte | 24 | 0 | OK |
| D26 | Tiempo | Real y meta del mes, sin acumular, contra los hechos | 2,056 | 0 | OK |
| D27 | Filtros | Gerencia: cumplimiento y número de KPI, en 4 cortes y 5 alcances | 188 | 0 | OK |
| D28 | Filtros | Estado, solo y combinado con gerencia: cumplimiento y número de KPI | 800 | 0 | OK |
| D29 | Filtros | Con filtro de gerencia, las brechas netas suman 100 % menos el cumplimiento de esa gerencia | 188 | 0 | OK |
| D30 | Proyección | Proyección, meta y cumplimiento de cierre por KPI, contra un recálculo en Python que no recibe datos reales posteriores al corte | 2,177 | 0 | OK |
| D31 | Proyección | Cumplimiento total proyectado, contra el mismo recálculo | 60 | 0 | OK |
| D32 | Proyección | En diciembre la proyección es igual al real, por KPI y total | 190 | 0 | OK |
| D34 | Proyección | La proyección y su contraste están vacíos en los cortes de 2025, por KPI y total | 60 | 0 | OK |
| D33 | Iniciativas | Cantidad, presupuesto, ejecutado, avance, terminadas y atrasadas por corte | 24 | 0 | OK |

**Diferencia de alcance conocida.** En Corporativo, «Gasto operativo sobre ventas» no se evalúa porque la unidad no vende, así que SQL no guarda esa fila. DAX deja en blanco su real, meta y cumplimiento, pero sí muestra su impacto en S/ (24 cortes), porque ese gasto forma parte del EBITDA del Grupo. Sin él, la suma de las unidades no daría el impacto del Grupo.

## Precisión de la proyección de cierre en 2026

Se compara lo que el modelo habría proyectado en cada corte con el cierre real de diciembre. «Sin proyectar» es el error de tomar el cumplimiento del corte como si fuera el cierre.

### Cumplimiento total

| Alcance | Cierre real | Proyección a junio | Error | Sin proyectar | Proyección a setiembre | Error | Sin proyectar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Grupo | 97.1 % | 94.6 % | −2.5 pp | −4.5 pp | 96.1 % | −1.0 pp | −2.2 pp |
| Alimentos | 103.6 % | 102.4 % | −1.3 pp | −3.6 pp | 103.5 % | −0.1 pp | −1.3 pp |
| Bebidas | 93.3 % | 88.9 % | −4.4 pp | −5.9 pp | 90.3 % | −3.0 pp | −3.5 pp |
| Cuidado del Hogar | 91.3 % | 92.1 % | +0.7 pp | −0.8 pp | 91.3 % | −0.1 pp | −1.0 pp |
| Corporativo | 95.9 % | 96.2 % | +0.3 pp | −2.2 pp | 98.7 % | +2.7 pp | −1.8 pp |

### Por regla de acumulación, KPI del Grupo

Error absoluto del valor (en % del cierre real) y del cumplimiento (en puntos).

| Regla | KPI | Valor, junio: media | Mediana | Cumpl., junio: media | Valor, set.: media | Mediana | Cumpl., set.: media |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Suma | 9 | 2.3 % | 2.2 % | 2.3 pp | 1.1 % | 1.1 % | 1.0 pp |
| Ratio | 31 | 4.6 % | 1.9 % | 3.6 pp | 1.3 % | 0.8 % | 1.1 pp |
| Último valor | 4 | 2.5 % | 0.6 % | 2.4 pp | 1.8 % | 0.6 % | 1.7 pp |
| Promedio | 1 | 4.3 % | 4.3 % | 4.2 pp | 1.4 % | 1.4 % | 1.4 pp |
| **Todos** | 45 | 4.0 % | 1.9 % | 3.3 pp | 1.3 % | 1.0 % | 1.2 pp |

### KPI con mayor error de cumplimiento a junio

| KPI | Cumpl. proyectado | Cierre real | Error a junio | Error a setiembre |
| --- | ---: | ---: | ---: | ---: |
| Frecuencia de accidentes | 120.0 % | 100.5 % | +19.5 pp | −4.1 pp |
| Margen EBITDA % | 80.8 % | 95.1 % | −14.3 pp | −5.2 pp |
| Desviación frente al presupuesto | 84.3 % | 98.4 % | −14.1 pp | −2.0 pp |
| Reclamos por mil pedidos | 81.0 % | 90.9 % | −9.9 pp | −3.2 pp |
| Puestos clave con sucesor | 101.4 % | 93.2 % | +8.2 pp | +5.5 pp |
| Quiebre de stock en anaquel | 80.4 % | 88.5 % | −8.1 pp | −3.4 pp |

El método se explica en [medidas.md](medidas.md). El error se mide con un solo año, así que orienta sobre el método, pero no garantiza la misma precisión en otro año.

## Cómo repetirlo

Con `powerbi/BSC_QoriValle.pbip` abierto en Power BI Desktop:

```powershell
python scripts/validar_dax.py --actualizar
```

La consulta más lenta tardó 2.6 s.
