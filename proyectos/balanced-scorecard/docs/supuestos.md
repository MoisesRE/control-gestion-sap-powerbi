# Supuestos del Balanced Scorecard · Grupo Qori Valle

Caso ficticio: empresa, personas, iniciativas y valores son inventados. Este documento fija cómo se define, acumula, pondera y valora cada KPI. Las tablas las escribe `scripts/documentar.py` desde el mismo catálogo que carga la base; para cambiar un peso o una meta se edita `scripts/catalogo.py` o `scripts/generar_datos.py` y se vuelve a ejecutar el proceso.

## 1. Reglas de cálculo

1. **Definición oficial:** acumulado del año al mes de corte. Es la única cifra de cumplimiento del reporte.
2. **Cumplimiento del KPI:** real / meta si es directo (↑) y meta / real si es inverso (↓), con mínimo 0 % y máximo 120 %. Se redondea a 6 decimales antes de asignar el estado.
3. **Consolidación:** KPI → objetivo → perspectiva → total, siempre ponderada. Si falta un dato, su peso se reparte en proporción entre los demás del mismo grupo.
4. **Semáforo:** Crítico < 80 % · En riesgo de 80 % a menos de 95 % · Cumplido de 95 % a menos de 105 % · Sobresaliente ≥ 105 %. Vale para KPI, objetivos, perspectivas y total.
5. **KPI en meta:** los que están en Cumplido o Sobresaliente, es decir, que cumplen 95 % o más de su meta. El 95 % es el umbral del estado Cumplido; la meta de cada KPI sigue siendo el 100 %.

### Acumulación

Cada KPI guarda numerador y denominador, para el real y para la meta. Primero se suma entre unidades y luego se aplica la regla:

| Regla | Cálculo al corte | Ejemplo |
| --- | --- | --- |
| Suma | Suma de los meses del año | Ventas netas |
| Ratio | Suma de numeradores / suma de denominadores. No se promedian porcentajes | Margen EBITDA % |
| Último valor | Ratio del último mes medido del año | Clima laboral |
| Promedio | Promedio simple de los valores mensuales | Días de cierre contable |

**Meta acumulada.** En los ratios, la meta mensual se multiplica por el denominador real y se suma, de modo que la meta del Grupo refleja la mezcla real de unidades. En los KPI con meta de presupuesto se usan el numerador y el denominador presupuestados.

### Meta 0

Dividir entre 0 no es posible, así que hay una regla explícita:

| Sentido | Real | Cumplimiento |
| --- | --- | --- |
| Inverso | 0 o menos | 100 % |
| Inverso | mayor que 0 | 0 % |
| Directo | mayor que 0 | 120 % |
| Directo | 0 | 100 % |
| Directo | menor que 0 | 0 % |

Hoy se usa en un caso: **Frecuencia de accidentes en Corporativo**, con meta 0. En 2025 hubo un accidente (0 %) y en 2026 ninguno (100 %). Si la meta es mayor que 0 y un KPI inverso llega a 0, el cumplimiento es 120 %.

### Frecuencia y datos faltantes

- NPS y Puestos clave con sucesor se miden cada trimestre; Clima laboral, en junio y diciembre. Antes de la primera medición del año no tienen dato y su peso se reparte. Desde junio están los 45 KPI.
- 2024 solo existe como venta mensual, para medir el crecimiento de 2025. La comparación del cumplimiento contra el año anterior empieza en 2026.

## 2. Pesos

| Perspectiva | Código | Objetivo | Peso en la perspectiva | Peso en el total |
| --- | --- | --- | ---: | ---: |
| Financiera (35 %) | FIN-A | Incrementar los ingresos | 35 % | 12.25 % |
| Financiera (35 %) | FIN-B | Mejorar la rentabilidad | 40 % | 14.00 % |
| Financiera (35 %) | FIN-C | Mejorar el ciclo de conversión de efectivo | 25 % | 8.75 % |
| Cliente (20 %) | CLI-A | Satisfacción y fidelización | 30 % | 6.00 % |
| Cliente (20 %) | CLI-B | Diversificar clientes | 20 % | 4.00 % |
| Cliente (20 %) | CLI-C | Internacionalización | 20 % | 4.00 % |
| Cliente (20 %) | CLI-D | Participación de mercado | 30 % | 6.00 % |
| Procesos (30 %) | PRO-A | Mejorar los procesos internos | 35 % | 10.50 % |
| Procesos (30 %) | PRO-B | Gestionar y reducir riesgos | 20 % | 6.00 % |
| Procesos (30 %) | PRO-C | Uso eficiente de la capacidad instalada | 25 % | 7.50 % |
| Procesos (30 %) | PRO-D | Control de gestión | 20 % | 6.00 % |
| Aprendizaje (15 %) | APR-A | Fortalecer capacidades | 25 % | 3.75 % |
| Aprendizaje (15 %) | APR-B | Clima y cultura | 30 % | 4.50 % |
| Aprendizaje (15 %) | APR-C | Innovación y mejora continua | 25 % | 3.75 % |
| Aprendizaje (15 %) | APR-D | Sostenibilidad | 20 % | 3.00 % |

## 3. Ficha de los 45 KPI

«Peso» es el peso dentro del objetivo; entre paréntesis, el peso en el total. ALI = Alimentos, BEB = Bebidas, HOG = Cuidado del Hogar, COR = Corporativo.

### Financiera

| Código | KPI | Objetivo | Fórmula | Unidad | Sentido | Acumulación | Frecuencia | Unidades | Peso | Gerencia | Origen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| FIN-01 | Ventas netas ↑ | FIN-A | Ventas netas | S/ | Directo | Suma | Mensual | ALI · BEB · HOG | 50 % (6.12 %) | Comercial | Calculado |
| FIN-02 | Crecimiento frente al año anterior ↑ | FIN-A | (Ventas netas − ventas del mismo mes del año anterior) **÷** Ventas del mismo mes del año anterior | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 25 % (3.06 %) | Comercial | Calculado |
| FIN-03 | Ventas de productos nuevos ↑ | FIN-A | Ventas de productos con menos de 24 meses en el mercado | S/ | Directo | Suma | Mensual | ALI · BEB · HOG | 25 % (3.06 %) | Marketing | Calculado |
| FIN-04 | Margen bruto % ↑ | FIN-B | (Ventas netas − costo de ventas) **÷** Ventas netas | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 30 % (4.20 %) | Finanzas | Calculado |
| FIN-05 | Margen EBITDA % ↑ | FIN-B | (Ventas netas − costo de ventas − gasto operativo) **÷** Ventas netas | % | Directo | Ratio | Mensual | ALI · BEB · HOG · COR* | 50 % (7.00 %) | Finanzas | Calculado |
| FIN-06 | Gasto operativo sobre ventas ↓ | FIN-B | (Gasto de ventas + distribución + administración) **÷** Ventas netas | % | Inverso | Ratio | Mensual | ALI · BEB · HOG · COR* | 20 % (2.80 %) | Finanzas | Calculado |
| FIN-07 | Días de cobro ↓ | FIN-C | Cuentas por cobrar a fin de mes × 30 **÷** Ventas netas | días | Inverso | Ratio | Mensual | ALI · BEB · HOG | 40 % (3.50 %) | Finanzas | Calculado |
| FIN-08 | Días de inventario ↓ | FIN-C | Inventario a fin de mes × 30 **÷** Costo de ventas | días | Inverso | Ratio | Mensual | ALI · BEB · HOG | 35 % (3.06 %) | Cadena de Suministro | Calculado |
| FIN-09 | Días de pago ↑ | FIN-C | Cuentas por pagar a fin de mes × 30 **÷** Costo de ventas | días | Directo | Ratio | Mensual | ALI · BEB · HOG | 25 % (2.19 %) | Finanzas | Calculado |

### Cliente

| Código | KPI | Objetivo | Fórmula | Unidad | Sentido | Acumulación | Frecuencia | Unidades | Peso | Gerencia | Origen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| CLI-01 | NPS ↑ | CLI-A | (Promotores − detractores) × 100 **÷** Encuestas válidas | puntos | Directo | Ratio | Trimestral | ALI · BEB · HOG | 40 % (2.40 %) | Marketing | Medido |
| CLI-02 | Retención de clientes ↑ | CLI-A | Clientes de hace 12 meses que siguen comprando **÷** Clientes activos hace 12 meses | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 35 % (2.10 %) | Comercial | Medido |
| CLI-03 | Reclamos por mil pedidos ↓ | CLI-A | Reclamos × 1,000 **÷** Pedidos entregados | por mil | Inverso | Ratio | Mensual | ALI · BEB · HOG | 25 % (1.50 %) | Cadena de Suministro | Medido |
| CLI-04 | Clientes nuevos ↑ | CLI-B | Clientes con primera compra en el mes | clientes | Directo | Suma | Mensual | ALI · BEB · HOG | 30 % (1.20 %) | Comercial | Medido |
| CLI-05 | Concentración en los 10 mayores ↓ | CLI-B | Ventas a los 10 mayores clientes de cada unidad **÷** Ventas netas | % | Inverso | Ratio | Mensual | ALI · BEB · HOG | 40 % (1.60 %) | Comercial | Calculado |
| CLI-06 | Venta en canales nuevos ↑ | CLI-B | Ventas en comercio electrónico y tiendas de descuento | S/ | Directo | Suma | Mensual | ALI · BEB · HOG | 30 % (1.20 %) | Comercial | Calculado |
| CLI-07 | Venta de exportación ↑ | CLI-C | Ventas de exportación | S/ | Directo | Suma | Mensual | ALI · BEB · HOG | 50 % (2.00 %) | Exportaciones | Calculado |
| CLI-08 | Países activos ↑ | CLI-C | Países con facturación en los últimos 3 meses | países | Directo | Último valor | Mensual | COR | 20 % (0.80 %) | Exportaciones | Medido |
| CLI-09 | Margen de exportación ↑ | CLI-C | (Ventas de exportación − su costo de ventas) **÷** Ventas de exportación | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 30 % (1.20 %) | Exportaciones | Calculado |
| CLI-10 | Participación de mercado ↑ | CLI-D | Ventas nacionales **÷** Mercado nacional estimado, a precio de fabricante | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 40 % (2.40 %) | Marketing | Calculado |
| CLI-11 | Cobertura de puntos de venta ↑ | CLI-D | Puntos de venta atendidos **÷** Puntos de venta del universo objetivo | % | Directo | Último valor | Mensual | ALI · BEB · HOG | 30 % (1.80 %) | Comercial | Medido |
| CLI-12 | Quiebre de stock en anaquel ↓ | CLI-D | Revisiones con producto agotado **÷** Revisiones en punto de venta | % | Inverso | Ratio | Mensual | ALI · BEB · HOG | 30 % (1.80 %) | Cadena de Suministro | Medido |

### Procesos

| Código | KPI | Objetivo | Fórmula | Unidad | Sentido | Acumulación | Frecuencia | Unidades | Peso | Gerencia | Origen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| PRO-01 | OTIF ↑ | PRO-A | Pedidos entregados completos y a tiempo **÷** Pedidos entregados | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 40 % (4.20 %) | Cadena de Suministro | Medido |
| PRO-02 | Costo unitario de producción ↓ | PRO-A | Costo de producción **÷** Cajas producidas | S/ por caja | Inverso | Ratio | Mensual | ALI · BEB · HOG | 35 % (3.67 %) | Operaciones | Calculado |
| PRO-03 | Merma ↓ | PRO-A | Toneladas de merma **÷** Toneladas procesadas (producidas + merma) | % | Inverso | Ratio | Mensual | ALI · BEB · HOG | 25 % (2.62 %) | Operaciones | Calculado |
| PRO-04 | Frecuencia de accidentes ↓ | PRO-B | Accidentes con tiempo perdido × 1,000,000 **÷** Horas-hombre trabajadas (planta, ventas y oficinas) | por millón de horas | Inverso | Ratio | Mensual | ALI · BEB · HOG · COR | 40 % (2.40 %) | Sostenibilidad y Seguridad | Medido |
| PRO-05 | Hallazgos de auditoría cerrados ↑ | PRO-B | Hallazgos cerrados dentro del plazo **÷** Hallazgos que vencían en el mes | % | Directo | Ratio | Mensual | ALI · BEB · HOG · COR | 30 % (1.80 %) | Control de Gestión | Medido |
| PRO-06 | Cartera vencida ↓ | PRO-B | Cuentas por cobrar vencidas a fin de mes **÷** Cuentas por cobrar a fin de mes | % | Inverso | Ratio | Mensual | ALI · BEB · HOG | 30 % (1.80 %) | Finanzas | Calculado |
| PRO-07 | OEE ↑ | PRO-C | Horas estándar de la producción buena **÷** Horas planificadas de línea | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 45 % (3.38 %) | Operaciones | Calculado |
| PRO-08 | Utilización de planta ↑ | PRO-C | Cajas producidas **÷** Capacidad práctica en cajas | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 25 % (1.88 %) | Operaciones | Calculado |
| PRO-09 | Cajas por hora-hombre ↑ | PRO-C | Cajas producidas **÷** Horas-hombre de planta | cajas/HH | Directo | Ratio | Mensual | ALI · BEB · HOG | 30 % (2.25 %) | Operaciones | Calculado |
| PRO-10 | Desviación frente al presupuesto ↓ | PRO-D | (Suma mensual de |gasto operativo real − presupuestado|) **÷** Gasto operativo presupuestado | % | Inverso | Ratio | Mensual | ALI · BEB · HOG · COR | 40 % (2.40 %) | Control de Gestión | Calculado |
| PRO-11 | Precisión del forecast ↑ | PRO-D | (Ventas netas − |ventas netas − forecast del mes|) **÷** Ventas netas | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 35 % (2.10 %) | Control de Gestión | Calculado |
| PRO-12 | Días de cierre contable ↓ | PRO-D | Días hábiles hasta el cierre del mes | días | Inverso | Promedio | Mensual | COR | 25 % (1.50 %) | Finanzas | Medido |

### Aprendizaje

| Código | KPI | Objetivo | Fórmula | Unidad | Sentido | Acumulación | Frecuencia | Unidades | Peso | Gerencia | Origen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| APR-01 | Horas de capacitación ↑ | APR-A | Horas de capacitación dictadas por participante | horas | Directo | Suma | Mensual | ALI · BEB · HOG · COR | 30 % (1.12 %) | Gestión Humana | Medido |
| APR-02 | Cobertura del plan de capacitación ↑ | APR-A | Participantes que completaron su curso **÷** Participantes programados | % | Directo | Ratio | Mensual | ALI · BEB · HOG · COR | 40 % (1.50 %) | Gestión Humana | Medido |
| APR-03 | Puestos clave con sucesor ↑ | APR-A | Puestos clave con sucesor listo o en desarrollo **÷** Puestos clave | % | Directo | Último valor | Trimestral | ALI · BEB · HOG · COR | 30 % (1.12 %) | Gestión Humana | Medido |
| APR-04 | Clima laboral ↑ | APR-B | Respuestas favorables **÷** Respuestas válidas | % | Directo | Último valor | Semestral | ALI · BEB · HOG · COR | 40 % (1.80 %) | Gestión Humana | Medido |
| APR-05 | Rotación voluntaria ↓ | APR-B | Renuncias × 12 (anualizado) **÷** Colaboradores del mes | % | Inverso | Ratio | Mensual | ALI · BEB · HOG · COR | 35 % (1.57 %) | Gestión Humana | Medido |
| APR-06 | Ausentismo ↓ | APR-B | Horas de ausencia **÷** Horas programadas | % | Inverso | Ratio | Mensual | ALI · BEB · HOG · COR | 25 % (1.12 %) | Gestión Humana | Medido |
| APR-07 | Ahorro por mejora continua ↑ | APR-C | Ahorro validado por Finanzas | S/ | Directo | Suma | Mensual | ALI · BEB · HOG · COR | 45 % (1.69 %) | Operaciones | Medido |
| APR-08 | Ideas implementadas ↑ | APR-C | Ideas de mejora implementadas | ideas | Directo | Suma | Mensual | ALI · BEB · HOG · COR | 25 % (0.94 %) | Operaciones | Medido |
| APR-09 | Procesos automatizados ↑ | APR-C | Procesos administrativos automatizados en el mes | procesos | Directo | Suma | Mensual | COR | 30 % (1.12 %) | Control de Gestión | Medido |
| APR-10 | Energía por tonelada ↓ | APR-D | Energía consumida (kWh) **÷** Toneladas producidas | kWh/t | Inverso | Ratio | Mensual | ALI · BEB · HOG | 40 % (1.20 %) | Sostenibilidad y Seguridad | Calculado |
| APR-11 | Residuos reciclados ↑ | APR-D | Toneladas de residuos recicladas **÷** Toneladas de residuos generadas | % | Directo | Ratio | Mensual | ALI · BEB · HOG | 30 % (0.90 %) | Sostenibilidad y Seguridad | Calculado |
| APR-12 | Agua por tonelada ↓ | APR-D | Agua consumida (m³) **÷** Toneladas producidas | m³/t | Inverso | Ratio | Mensual | ALI · BEB · HOG | 30 % (0.90 %) | Sostenibilidad y Seguridad | Calculado |

\* Corporativo no vende, así que sus márgenes no se evalúan por separado. Su gasto sí entra en el EBITDA y en el gasto del Grupo.

**Origen.** «Calculado» sale en SQL de los hechos base (resultados, capital de trabajo, operación y apertura de ventas). «Medido» llega ya medido de otro sistema, como encuestas o gestión humana.

## 4. Metas

Las metas de Ventas netas, Crecimiento, Margen bruto %, Margen EBITDA % y Gasto operativo sobre ventas **son el presupuesto**, para que meta y presupuesto no se contradigan. Las demás se fijan por unidad y año. Las de suma se muestran como total anual: ventas nuevas, canales nuevos y exportación se reparten con la estacionalidad de la venta y el resto, en partes iguales. En Países activos se muestra la meta de diciembre, porque sube durante el año.

| Código | KPI | Origen | Alimentos (2025 → 2026) | Bebidas (2025 → 2026) | Cuidado del Hogar (2025 → 2026) | Corporativo (2025 → 2026) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| FIN-01 | Ventas netas | Presupuesto | S/ 481.2 M → S/ 504.9 M | S/ 310.8 M → S/ 332.6 M | S/ 209.6 M → S/ 218.2 M | – |
| FIN-02 | Crecimiento frente al año anterior | Presupuesto | 6.0 % → 7.0 % | 7.5 % → 8.0 % | 7.0 % → 7.5 % | – |
| FIN-03 | Ventas de productos nuevos | Meta propia | S/ 30.5 M → S/ 41.0 M | S/ 19.5 M → S/ 24.0 M | S/ 9.4 M → S/ 11.4 M | – |
| FIN-04 | Margen bruto % | Presupuesto | 32.7 % → 32.7 % | 38.6 % → 38.9 % | 35.8 % → 35.8 % | – |
| FIN-05 | Margen EBITDA % | Presupuesto | 11.6 % → 11.6 % | 14.9 % → 15.2 % | 13.9 % → 13.9 % | – |
| FIN-06 | Gasto operativo sobre ventas | Presupuesto | 21.1 % → 21.1 % | 23.7 % → 23.7 % | 21.9 % → 21.9 % | – |
| FIN-07 | Días de cobro | Meta propia | 44.0 → 42.0 | 35.0 → 34.0 | 54.0 → 52.0 | – |
| FIN-08 | Días de inventario | Meta propia | 37.0 → 35.0 | 25.0 → 24.0 | 46.0 → 45.0 | – |
| FIN-09 | Días de pago | Meta propia | 52.0 → 55.0 | 50.0 → 53.0 | 55.0 → 57.0 | – |
| CLI-01 | NPS | Meta propia | 41.0 → 45.0 | 42.0 → 45.0 | 35.0 → 38.0 | – |
| CLI-02 | Retención de clientes | Meta propia | 87.5 % → 89.0 % | 87.0 % → 88.0 % | 84.0 % → 85.0 % | – |
| CLI-03 | Reclamos por mil pedidos | Meta propia | 4.80 → 4.30 | 4.60 → 4.30 | 5.40 → 5.00 | – |
| CLI-04 | Clientes nuevos | Meta propia | 330 → 390 | 380 → 420 | 200 → 210 | – |
| CLI-05 | Concentración en los 10 mayores | Meta propia | 40.5 % → 39.0 % | 33.0 % → 32.2 % | 45.5 % → 44.0 % | – |
| CLI-06 | Venta en canales nuevos | Meta propia | S/ 30.0 M → S/ 41.5 M | S/ 18.0 M → S/ 25.0 M | S/ 13.2 M → S/ 17.0 M | – |
| CLI-07 | Venta de exportación | Meta propia | S/ 31.0 M → S/ 39.5 M | S/ 5.2 M → S/ 8.2 M | S/ 7.0 M → S/ 10.0 M | – |
| CLI-08 | Países activos | Meta propia | – | – | – | 6 → 9 |
| CLI-09 | Margen de exportación | Meta propia | 27.5 % → 28.0 % | 30.0 % → 30.5 % | 26.5 % → 27.5 % | – |
| CLI-10 | Participación de mercado | Meta propia | 17.2 % → 17.5 % | 11.8 % → 12.1 % | 13.5 % → 13.8 % | – |
| CLI-11 | Cobertura de puntos de venta | Meta propia | 62.0 % → 67.0 % | 69.0 % → 73.5 % | 51.5 % → 55.0 % | – |
| CLI-12 | Quiebre de stock en anaquel | Meta propia | 5.5 % → 4.8 % | 6.0 % → 5.5 % | 6.1 % → 5.5 % | – |
| PRO-01 | OTIF | Meta propia | 93.0 % → 94.5 % | 92.0 % → 94.0 % | 92.0 % → 93.0 % | – |
| PRO-02 | Costo unitario de producción | Meta propia | 42.40 → 43.40 | 14.90 → 15.20 | 31.10 → 31.90 | – |
| PRO-03 | Merma | Meta propia | 2.75 % → 2.55 % | 2.25 % → 2.15 % | 2.05 % → 1.95 % | – |
| PRO-04 | Frecuencia de accidentes | Meta propia | 6.00 → 4.50 | 7.00 → 5.50 | 6.00 → 5.00 | 0.00 → 0.00 |
| PRO-05 | Hallazgos de auditoría cerrados | Meta propia | 88.0 % → 92.0 % | 88.0 % → 92.0 % | 88.0 % → 92.0 % | 90.0 % → 95.0 % |
| PRO-06 | Cartera vencida | Meta propia | 8.5 % → 7.8 % | 7.0 % → 6.6 % | 12.5 % → 12.0 % | – |
| PRO-07 | OEE | Meta propia | 75.0 % → 77.0 % | 73.0 % → 76.0 % | 71.0 % → 73.0 % | – |
| PRO-08 | Utilización de planta | Meta propia | 74.0 % → 77.0 % | 72.0 % → 74.0 % | 70.0 % → 72.0 % | – |
| PRO-09 | Cajas por hora-hombre | Meta propia | 8.60 → 8.90 | 14.00 → 14.60 | 10.00 → 10.30 | – |
| PRO-10 | Desviación frente al presupuesto | Meta propia | 2.5 % → 2.2 % | 2.5 % → 2.2 % | 2.5 % → 2.2 % | 2.2 % → 2.0 % |
| PRO-11 | Precisión del forecast | Meta propia | 93.0 % → 94.5 % | 93.0 % → 94.0 % | 93.0 % → 94.0 % | – |
| PRO-12 | Días de cierre contable | Meta propia | – | – | – | 8.0 → 6.0 |
| APR-01 | Horas de capacitación | Meta propia | 18,000 → 21,600 | 16,400 → 19,700 | 9,600 → 11,500 | 4,600 → 5,400 |
| APR-02 | Cobertura del plan de capacitación | Meta propia | 90.0 % → 92.0 % | 90.0 % → 92.0 % | 90.0 % → 92.0 % | 92.0 % → 94.0 % |
| APR-03 | Puestos clave con sucesor | Meta propia | 55.0 % → 70.0 % | 50.0 % → 70.0 % | 50.0 % → 70.0 % | 60.0 % → 75.0 % |
| APR-04 | Clima laboral | Meta propia | 71.0 % → 74.0 % | 71.0 % → 74.0 % | 71.0 % → 74.0 % | 75.0 % → 78.0 % |
| APR-05 | Rotación voluntaria | Meta propia | 12.5 % → 11.5 % | 15.0 % → 14.0 % | 14.0 % → 13.0 % | 10.0 % → 9.5 % |
| APR-06 | Ausentismo | Meta propia | 3.30 % → 3.10 % | 3.70 % → 3.50 % | 3.50 % → 3.30 % | 2.10 % → 2.00 % |
| APR-07 | Ahorro por mejora continua | Meta propia | S/ 2.5 M → S/ 3.8 M | S/ 1.8 M → S/ 2.4 M | S/ 0.9 M → S/ 1.2 M | S/ 0.4 M → S/ 0.7 M |
| APR-08 | Ideas implementadas | Meta propia | 45 → 65 | 36 → 48 | 22 → 30 | 13 → 20 |
| APR-09 | Procesos automatizados | Meta propia | – | – | – | 10 → 14 |
| APR-10 | Energía por tonelada | Meta propia | 210.0 → 204.0 | 96.0 → 94.0 | 141.0 → 138.0 | – |
| APR-11 | Residuos reciclados | Meta propia | 65.0 % → 70.0 % | 68.0 % → 72.0 % | 58.0 % → 64.0 % | – |
| APR-12 | Agua por tonelada | Meta propia | 1.62 → 1.56 | 2.58 → 2.48 | 1.21 → 1.17 | – |

## 5. Impacto en S/

Solo 13 de los 45 KPI tienen un efecto económico que se puede calcular con los datos. Los demás no muestran impacto. El signo positivo es favorable. Siempre se presenta como **estimación frente a la meta**.

| Código | KPI | Efecto en | Fórmula mensual por unidad | Acumulación | ¿Suma al total? | Ya incluido en |
| --- | --- | --- | --- | --- | --- | --- |
| FIN-01 | Ventas netas | EBITDA | (ventas reales − presupuestadas) × margen bruto % presupuestado | Suma del año | **Sí** | – |
| FIN-04 | Margen bruto % | EBITDA | (margen bruto % real − presupuestado) × ventas reales | Suma del año | **Sí** | – |
| FIN-06 | Gasto operativo sobre ventas | EBITDA | gasto operativo presupuestado − real, en soles | Suma del año | **Sí** | – |
| FIN-07 | Días de cobro | Caja | (meta − días reales) × ventas del mes / 30 | Promedio de los meses | **Sí** | – |
| FIN-08 | Días de inventario | Caja | (meta − días reales) × costo de ventas del mes / 30 | Promedio de los meses | **Sí** | – |
| FIN-09 | Días de pago | Caja | (días reales − meta) × costo de ventas del mes / 30 | Promedio de los meses | **Sí** | – |
| FIN-03 | Ventas de productos nuevos | EBITDA | (venta real − meta) × margen bruto % presupuestado | Suma del año | No | FIN-01 Ventas netas |
| CLI-06 | Venta en canales nuevos | EBITDA | (venta real − meta) × margen bruto % presupuestado | Suma del año | No | FIN-01 Ventas netas |
| CLI-07 | Venta de exportación | EBITDA | (venta real − meta) × margen bruto % presupuestado | Suma del año | No | FIN-01 Ventas netas |
| PRO-02 | Costo unitario de producción | EBITDA | (meta − costo unitario real) × cajas producidas | Suma del año | No | FIN-04 Margen bruto % |
| PRO-03 | Merma | EBITDA | (meta − merma real) × toneladas procesadas × costo de producción por tonelada | Suma del año | No | PRO-02 Costo unitario de producción |
| APR-07 | Ahorro por mejora continua | EBITDA | ahorro real − meta | Suma del año | No | FIN-04 Margen bruto % |
| PRO-06 | Cartera vencida | Caja | (meta − % vencido real) × cuentas por cobrar | Promedio de los meses | No | FIN-07 Días de cobro |

### Cómo se evita el doble conteo

1. **Solo tres KPI suman al impacto en EBITDA:** Ventas netas, Margen bruto % y Gasto operativo. Son un puente exacto: volumen + margen + gasto = EBITDA real − EBITDA presupuestado, en cada mes y unidad (validación V21).
2. **Margen EBITDA % y Crecimiento no llevan impacto propio.** El primero es el resultado del puente; el segundo mide la misma venta contra otra base.
3. **Siete KPI explican parte de otro** y se muestran solo como detalle: por ejemplo, la merma ya está en el costo unitario, y este en el margen bruto. Tampoco se suman entre sí: un producto nuevo puede venderse en un canal nuevo.
4. **EBITDA y caja van separados.** Días de cobro, inventario y pago mueven capital de trabajo, no resultado. Su total es el capital inmovilizado de más o de menos en promedio, y no se suma al EBITDA.

La tabla `dim.Indicador` tiene una restricción que impide que un KPI sume al total y a la vez figure incluido en otro.

**Lectura con cuidado.** El impacto de Gasto operativo compara soles contra soles presupuestados, mientras que su KPI es un ratio sobre ventas. Si la venta se aleja mucho del presupuesto, los signos pueden no coincidir. El impacto de Costo unitario valora lo producido, no lo vendido, por eso no reproduce al céntimo el efecto en margen.

## 6. Supuestos de los hechos base

- **EBITDA** = ventas netas − costo de ventas − gastos de ventas, distribución y administración, todo sin depreciación ni amortización.
- **Inventario** = producto terminado, a costo promedio ponderado. Los insumos se compran y consumen en el mes.
- **Encadenamiento:** saldo inicial + entradas − salidas = saldo final en cobrar, inventario y pagar. Producción y ventas mueven el inventario, y el inventario determina el costo de ventas.
- **Días** calculados con mes de 30 días, sobre la venta o el costo de ventas del mes. Toda la venta es al crédito y los saldos van sin IGV.
- **Capacidad práctica:** 624 horas al mes (26 días × 24 horas) al 85 % del ritmo ideal. Bebidas gana 8 % de capacidad desde setiembre de 2026, con la nueva línea.
- **Concentración en los 10 mayores:** suma de los 10 mayores de cada unidad; no se eliminan clientes repetidos entre unidades.
- **Desviación frente al presupuesto:** suma de desviaciones absolutas por mes y unidad del gasto operativo, para que un exceso no compense un ahorro.
- **Colaboradores:** 2,410 (Alimentos 900, Bebidas 820, Cuidado del Hogar 480 y Corporativo 210), con 200 horas al mes.
- **Magnitudes:** ventas de unos S/ 1,000 millones al año y EBITDA cercano a 10 %. Son órdenes de magnitud verosímiles para una empresa mediana-grande de consumo masivo en Perú, no una referencia de mercado.

## 7. Límites conocidos

- La fórmula real / meta es poco sensible en KPI cercanos a 100 %: un OTIF de 90 % contra una meta de 95 % da 94.7 %. Por eso conviene mostrar también la brecha en puntos.
- Con pocas mediciones, un solo KPI pesa mucho. En Corporativo, la perspectiva Cliente depende solo de Países activos.
- En Corporativo no hay perspectiva Financiera evaluable; su 35 % se reparte entre las otras tres.
- Los cumplimientos de las unidades no se promedian para obtener el del Grupo: el Grupo se recalcula desde los numeradores y denominadores.
