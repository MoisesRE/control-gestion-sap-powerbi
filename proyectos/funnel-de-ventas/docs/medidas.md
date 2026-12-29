# Medidas DAX

Hay 140 medidas en la tabla `_Medidas`: 121 visibles y 19 auxiliares ocultas. Las reglas de negocio están en [supuestos.md](supuestos.md), el modelo en [modelo_datos.md](modelo_datos.md) y el contraste con SQL en [validacion_dax.md](validacion_dax.md).

## 1. Del declarado al creíble

| Paso | Medida | Cálculo por venta | Ventas que entran |
| --- | --- | --- | --- |
| 1 | `Forecast declarado` | Valor anual × probabilidad declarada | Todas las En proceso |
| 2 | `Estancado` | − lo que aportaron al declarado | En proceso, con más de 90 días sin mover |
| 3 | `Ajuste por conversión` | Valor anual × (conversión observada − probabilidad declarada) | En proceso, vigentes |
| 4 | `Forecast creíble` | Valor anual × conversión observada | En proceso, vigentes |

- **Paso 4 = paso 1 + paso 2 + paso 3** con cualquier filtro. La validación lo comprueba venta por venta.
- **Ninguna medida escribe una tasa.** La probabilidad declarada y la conversión observada se leen de la tabla `Etapa`. El umbral de 90 días, el plazo de 12 meses y los límites de cobertura vienen de `Parámetro`; las metas, de `Meta de cartera`.
- **El ajuste puede sumar.** En Exploración y Levantamiento la conversión observada supera a la declarada. La cascada dibuja en verde un ajuste positivo y en rojo uno negativo.
- **Sin valor registrado, el importe es 0.** La venta sigue contando en los conteos y sale como «Incompleta» en el semáforo.

## 2. Concentración y prueba sin la venta más grande

`Venta más grande` es la que más aporta al **forecast creíble** con los filtros elegidos. No es la de mayor valor sin ponderar ni la mayor del declarado. Si dos empatan, se toma el código menor. Al quitarla no cambian las tasas de conversión: se mide cuánto depende el resultado de una sola decisión, no se vuelve a estimar.

## 3. Funnel y tasa de cierre

- **`Llegaron a la etapa` y `Pasaron de la etapa`** cuentan fechas registradas hasta el corte, no la etapa actual. Por eso el funnel incluye ventas ya cerradas.
- **`Mediana de días en la etapa`** mide hasta la siguiente etapa registrada. Las fechas fuera de orden no entran.
- **`Conversión observada`** es otra cosa: qué parte de los casos vigentes de esa etapa se aprobó en los 12 meses siguientes. Es la que usa el forecast.
- **`Tasa de cierre`** = aprobadas / (aprobadas + rechazadas). **`Tasa de cierre con pausadas`** añade las ventas en Stand-by al denominador.

## 4. Cartera

- **Mes que se mide.** El último del contexto: el corte en las tarjetas y cada mes en la línea de evolución.
- **`Cobertura`** divide suma entre suma. No promedia los porcentajes de los clientes.
- **`Potencial de cartera`** es la brecha en soles: valor anual típico del servicio × conversión observada de Exploración. Solo cuenta clientes activos y servicios que no están ya en el funnel.
- **`Potencial sobre faltante`** puede pasar de 100 %: compara tamaños, no promete que se venda.
- **Situación en la matriz:** ✓ ya lo tiene; número, potencial en miles de soles; «En curso», venta abierta, en pausa o ganada por iniciar; –, no aplica al segmento; vacío, cliente inactivo.

## 5. Qué cambia y qué no con los filtros

| Medida | Al filtrar por segmento, servicio o responsable |
| --- | --- |
| Forecast, concentración, riesgo, funnel y tasa de cierre | Se recalculan |
| `Conversión observada`, `Ventas medidas` y `Casos medidos` | No cambian: hay una sola tasa por etapa. Medirla por segmento dejaría etapas con muy pocas ventas |
| Contraste de hace un año | Se recalcula, con las mismas tasas |
| Cartera | Responde a segmento, cliente y servicio. El responsable no la filtra: es un dato de la venta, no del cliente |

El contraste de hace un año es una **referencia, no una prueba independiente**: las tasas se midieron en ese mismo periodo.

## 6. Formato

Power BI muestra los números según el idioma del equipo. Para que todos vean «S/ 10,45 M» y «63,3 %», las medidas usan una cadena de formato dinámica: el valor sigue siendo numérico y solo cambia cómo se lee. Lo hacen estas 6 funciones del modelo:

| Función | Qué hace |
| --- | --- |
| `TextoSoles` | Importe abreviado con coma decimal, en cualquier equipo: S/ 10,45 M, S/ 759 mil o S/ 120. |
| `TextoSolesCompleto` | Importe con todos sus dígitos y punto de miles: S/ 2.246.512. |
| `TextoPorcentaje` | Porcentaje con un decimal y coma: 63,3 %. |
| `TextoNumero` | Número con los decimales que se pidan y coma decimal: 1,65 o 5.317. |
| `TextoCantidad` | Cantidad con su sustantivo en singular o plural: 1 venta, 139 ventas. |
| `FormatoFijo` | Convierte un texto en cadena de formato, para que el número conserve su valor y se lea siempre igual. Las tres secciones evitan que Power BI añada otro signo. |

Los títulos y subtítulos que cambian con los filtros son medidas de texto (carpeta 7). El color nunca es la única señal: el semáforo lleva símbolo y palabra, y las tarjetas de cartera, ▲ o ▼.

## 7. Catálogo

### 1 Forecast

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Forecast declarado` | Paso 1. Valor anual de cada venta En proceso por la probabilidad declarada de su etapa, leída de la tabla Etapa. | S/, abreviado; completo por venta |
| `Estancado` | Paso 2, con signo negativo. Parte del declarado que viene de ventas con más de 90 días sin mover. | S/, abreviado; completo por venta |
| `Ajuste por conversión` | Paso 3. Cambio de probabilidad en las ventas vigentes: conversión observada menos probabilidad declarada. Puede sumar o restar. | S/, abreviado; completo por venta |
| `Forecast creíble` | Paso 4. Valor anual de las ventas vigentes por la conversión observada de su etapa. Es igual a declarado + estancado + ajuste. | S/, abreviado; completo por venta |
| `Faltante` | Forecast declarado menos forecast creíble: lo que el comité espera y el método no respalda. | S/, abreviado; completo por venta |
| `Creíble sobre declarado` | Qué parte del forecast declarado es creíble. | %, 1 decimal |
| `Valor anual` | Valor mensual × 12 de las ventas, sin ponderar. Una venta sin valor registrado vale 0. | S/, abreviado; completo por venta |

### 2 Concentración

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Venta más grande` | Código de la venta que más aporta al forecast creíble con los filtros elegidos. | texto |
| `Valor de la venta más grande` | Valor anual, sin ponderar, de la venta que más aporta al forecast creíble. | S/, abreviado; completo por venta |
| `Aporte de la más grande al declarado` | Cuánto pone en el declarado la venta que más aporta al creíble. | S/, abreviado; completo por venta |
| `Aporte de la más grande al creíble` | Cuánto pone en el creíble la venta más grande. | S/, abreviado; completo por venta |
| `Concentración en el declarado` | Parte del declarado que depende de una sola venta. Es también lo que cae si esa venta no entra. | %, 1 decimal |
| `Concentración en el creíble` | Parte del creíble que depende de una sola venta. Es también lo que cae si esa venta no entra. | %, 1 decimal |
| `Declarado sin la más grande` | Prueba de estrés: forecast declarado sin la venta más grande. | S/, abreviado; completo por venta |
| `Creíble sin la más grande` | Prueba de estrés: forecast creíble sin la venta más grande. Las tasas de conversión no cambian. | S/, abreviado; completo por venta |

### 3 Contraste histórico

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Fecha del contraste` | Foto con la que se contrasta el método: 12 meses antes del corte. | fecha |
| `Ventas del contraste` | Ventas que estaban En proceso en la foto del contraste. | entero |
| `Declarado del contraste` | Forecast declarado en la foto del contraste. | S/, abreviado; completo por venta |
| `Creíble del contraste` | Forecast creíble en la foto del contraste, con las tasas medidas en el corte. No es una prueba independiente: las tasas salen del mismo periodo. | S/, abreviado; completo por venta |
| `Aprobado del contraste` | Valor anual de lo que se aprobó, en los 12 meses siguientes, entre las ventas de esa foto. | S/, abreviado; completo por venta |
| `Desvío del declarado` | Cuánto quedó el declarado por encima (+) o por debajo (−) de lo aprobado. | %, 1 decimal |
| `Desvío del creíble` | Cuánto quedó el creíble por encima (+) o por debajo (−) de lo aprobado. | %, 1 decimal |

### 4 Funnel

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Ventas` | Número de ventas del registro, en cualquier estado. | entero |
| `Llegaron a la etapa` | Ventas con fecha registrada en la etapa hasta el corte, sin importar dónde estén hoy. Se lee etapa por etapa. | entero |
| `Pasaron de la etapa` | De las que llegaron, las que tienen registrada una etapa posterior. | entero |
| `Conversión a la etapa siguiente` | Pasaron / llegaron. Vacía en G, que es la última etapa. | %, 1 decimal |
| `Mediana de días en la etapa` | Mediana de días hasta la siguiente etapa registrada. No entran los pares con fechas fuera de orden. | 1 decimal |
| `Probabilidad de la etapa` | Probabilidad declarada (p) de la etapa elegida. Se lee de la tabla Etapa. | %, 1 decimal |
| `Conversión observada` | Conversión observada (c) de la etapa: aprobadas dentro de 12 meses, medida con ventas vigentes en 12 fotos. No cambia con los filtros de cliente, servicio o responsable, porque es la tasa que usa el forecast. | %, 1 decimal |
| `Ventas medidas` | Ventas distintas con las que se midió la conversión observada de la etapa. El mínimo es 20. | entero |
| `Casos medidos` | Casos (venta × foto) con los que se midió la conversión observada. | entero |
| `Casos convertidos` | Casos aprobados dentro de los 12 meses siguientes a la foto. | entero |

### 4 Funnel · Cierre

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Ventas aprobadas` | Ventas ganadas. | entero |
| `Ventas rechazadas` | Ventas perdidas. | entero |
| `Ventas en Stand-by` | Ventas en pausa. Pesan 0 en el forecast y la tasa de cierre no las cuenta. | entero |
| `Stand-by sobre el total` | Parte de las ventas que está en pausa. | %, 1 decimal |
| `Tasa de cierre` | Aprobadas / (aprobadas + rechazadas). | %, 1 decimal |
| `Tasa de cierre con pausadas` | Aprobadas / (aprobadas + rechazadas + Stand-by). Muestra lo que la tasa habitual no cuenta. | %, 1 decimal |
| `Ganado` | Valor anual de las ventas aprobadas. Se muestra aparte: ya no es forecast. | S/, abreviado; completo por venta |
| `Ganado en 12 meses` | Valor anual de lo aprobado en los 12 meses anteriores al corte. | S/, abreviado; completo por venta |

### 5 Riesgo

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Ventas En proceso` | Ventas abiertas: la base del forecast. | entero |
| `Ventas vigentes` | Ventas En proceso con 90 días o menos sin mover. | entero |
| `Ventas estancadas` | Ventas En proceso con más de 90 días sin cambiar de etapa. | entero |
| `Declarado estancado` | Importe declarado que viene de ventas con más de 90 días sin mover, en positivo. | S/, abreviado; completo por venta |
| `Estancadas sobre En proceso` | Parte de las ventas En proceso que está estancada. | %, 1 decimal |
| `Ventas sin valor` | Ventas En proceso sin valor registrado. Aportan 0 al forecast. | entero |
| `Sin valor sobre En proceso` | Parte de las ventas En proceso sin valor registrado. | %, 1 decimal |
| `Ventas sin responsable` | Ventas En proceso sin ejecutivo asignado. | entero |
| `Sin responsable sobre En proceso` | Parte de las ventas En proceso sin ejecutivo. | %, 1 decimal |
| `Declarado sin responsable` | Parte del forecast declarado que nadie tiene a cargo. | S/, abreviado; completo por venta |
| `Creíble sin responsable` | Parte del forecast creíble que nadie tiene a cargo. | S/, abreviado; completo por venta |
| `Mayor tiempo sin mover` | Días sin mover de la venta En proceso más antigua. | entero |

### 5 Riesgo · Calidad del registro

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Ventas con fechas fuera de orden` | Ventas en las que una etapa tiene fecha anterior a la de la etapa previa. | entero |
| `Pares de etapas fuera de orden` | Pares de etapas seguidas con las fechas cruzadas. No entran en la mediana de días. | entero |
| `Fuera de orden sobre el total` | Parte de las ventas con fechas de etapa cruzadas. | %, 1 decimal |
| `Ventas con fecha posterior al corte` | Ventas con una fecha de etapa posterior al corte. Esa fecha no se usa. | entero |
| `Aprobadas sin avance` | Ventas ganadas que en el registro se quedaron en Exploración o Levantamiento. | entero |
| `Sin avance sobre aprobadas` | Parte de las aprobadas que nunca avanzó de etapa en el registro. | %, 1 decimal |

### 6 Cartera

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Clientes en cartera` | Todos los clientes del catálogo, con o sin servicios. | entero |
| `Clientes activos` | Clientes con al menos un servicio activo al cierre del último mes del contexto. | entero |
| `Servicios brindados` | Servicios activos al cierre del último mes del contexto; en un eje de meses, los de cada mes. | entero |
| `Servicios aplicables` | Servicios que aplican al segmento de cada cliente. «No aplica» no cuenta. | entero |
| `Brecha de servicios` | Servicios aplicables que el cliente todavía no tiene. | entero |
| `Servicios por cliente` | Servicios brindados / clientes activos. | 2 decimales |
| `Cobertura` | Servicios brindados / servicios aplicables. En un grupo divide suma entre suma; no promedia porcentajes. | %, 1 decimal |
| `Multiservicio` | Clientes con 2 o más servicios activos / clientes en cartera. | %, 1 decimal |
| `Tres o más servicios` | Clientes con 3 o más servicios activos / clientes en cartera. | %, 1 decimal |

### 6 Cartera · Oportunidad

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Nivel de oportunidad` | Alta, Media o Baja según la cobertura: a menor cobertura, más por ofrecer. Los límites se leen de Parámetro. | texto |
| `Clientes con oportunidad alta` | Clientes en cartera con nivel de oportunidad alta. | entero |
| `Clientes con oportunidad media` | Clientes en cartera con nivel de oportunidad media. | entero |
| `Clientes con oportunidad baja` | Clientes en cartera con nivel de oportunidad baja. | entero |
| `Puntaje` | Brecha × peso de la prioridad del cliente. Ordena a quién ofrecer primero. | entero |

### 6 Cartera · Brecha en soles

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Servicios por ofrecer` | Servicios aplicables que un cliente activo no tiene y que no están ya en el funnel. | entero |
| `Potencial de cartera` | Brecha en soles: valor anual típico de cada servicio por ofrecer × conversión observada de Exploración. | S/, abreviado; completo por venta |
| `Potencial sobre faltante` | Qué parte del faltante podría cubrir la cartera actual. No se limita a 100 %. | %, 1 decimal |

### 6 Cartera · Metas

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Meta de servicios por cliente` | Meta leída de la tabla Meta de cartera. | 2 decimales |
| `Meta de cobertura` | Meta leída de la tabla Meta de cartera. | %, 1 decimal |
| `Meta de multiservicio` | Meta leída de la tabla Meta de cartera. | %, 1 decimal |
| `Meta de tres o más servicios` | Meta leída de la tabla Meta de cartera. | %, 1 decimal |

### 7 Textos · Forecast

| Medida | Qué muestra |
| --- | --- |
| `Titular del forecast` | Conclusión de la página Forecast con los filtros elegidos. |
| `Detalle del declarado` | Subtítulo de la tarjeta del forecast declarado. |
| `Detalle del creíble` | Subtítulo de la tarjeta del forecast creíble. |
| `Detalle del faltante` | Subtítulo de la tarjeta del faltante. |
| `Detalle de la concentración` | Subtítulo de la tarjeta de concentración. |
| `Detalle del estrés` | Subtítulo de la tarjeta del creíble sin la venta más grande. |
| `Título de la cascada` | Título de la cascada, con los importes del contexto. |
| `Subtítulo de la cascada` | Subtítulo de la cascada. El umbral se lee de Parámetro. |
| `Subtítulo de las mayores` | Subtítulo del gráfico de las ventas que más aportan. |
| `Subtítulo del estrés` | Subtítulo de la prueba sin la venta más grande. |
| `Subtítulo del contraste` | Subtítulo del contraste histórico. |

### 7 Textos · Funnel

| Medida | Qué muestra |
| --- | --- |
| `Etapa donde más se pierde` | Etapa con la conversión más baja hacia la siguiente. |
| `Se queda en esa etapa` | Parte de las ventas que no pasa de la etapa donde más se pierde. |
| `Etapa más lenta` | Etapa con la mediana de días más alta. |
| `Días en la etapa más lenta` | Mediana de días de la etapa más lenta. |
| `Titular del funnel` | Conclusión de la página Funnel con los filtros elegidos. |
| `Detalle de la tasa` | Subtítulo de la tarjeta de tasa de cierre. |
| `Detalle de la tasa con pausadas` | Subtítulo de la tarjeta de tasa de cierre con pausadas. |
| `Detalle de Stand-by` | Subtítulo de la tarjeta de ventas en pausa. |
| `Detalle de la pérdida` | Subtítulo de la tarjeta de la etapa donde más se pierde. |
| `Detalle de la lentitud` | Subtítulo de la tarjeta de la etapa más lenta. |
| `Subtítulo del funnel` | Subtítulo del gráfico de funnel. |
| `Subtítulo de motivos` | Subtítulo del gráfico de motivos de pérdida. |

### 7 Textos · Riesgo

| Medida | Qué muestra |
| --- | --- |
| `Titular del riesgo` | Conclusión de la página Riesgo con los filtros elegidos. |
| `Detalle de estancadas` | Subtítulo de la tarjeta de estancadas. |
| `Detalle del declarado estancado` | Subtítulo de la tarjeta del declarado estancado. |
| `Detalle de sin valor` | Subtítulo de la tarjeta de ventas sin valor. |
| `Detalle de sin responsable` | Subtítulo de la tarjeta de ventas sin responsable. |
| `Detalle del registro` | Subtítulo de la tarjeta de errores de registro. |
| `Subtítulo de la tabla` | Subtítulo y leyenda de la tabla con semáforo. |
| `Subtítulo de los tramos` | Subtítulo del gráfico de días sin mover. |

### 7 Textos · Cartera

| Medida | Qué muestra |
| --- | --- |
| `Titular de la cartera` | Conclusión de la página Cartera con los filtros elegidos. |
| `Detalle de servicios por cliente` | Subtítulo de la tarjeta: servicios por cliente frente a su meta y a 12 meses antes. |
| `Detalle de cobertura` | Subtítulo de la tarjeta: cobertura frente a su meta y a 12 meses antes. |
| `Detalle de multiservicio` | Subtítulo de la tarjeta: multiservicio frente a su meta y a 12 meses antes. |
| `Detalle de tres o más` | Subtítulo de la tarjeta: tres o más servicios frente a su meta y a 12 meses antes. |
| `Detalle del potencial` | Subtítulo de la tarjeta de brecha en soles. |
| `Subtítulo del potencial` | Subtítulo del gráfico de brecha en soles por servicio. |
| `Subtítulo de la evolución` | Subtítulo del gráfico de evolución. |
| `Subtítulo de la matriz` | Subtítulo de la matriz de cliente por servicio. |

### 7 Textos

| Medida | Qué muestra |
| --- | --- |
| `Pie de datos` | Aviso de datos simulados y fecha de corte, visible en las cuatro páginas. |

### 8 Presentación · Cascada (ocultas)

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Cascada: base` | Tramo invisible que levanta las barras de la cascada. | S/, abreviado |
| `Cascada: declarado` | Barra del forecast declarado. | S/, abreviado |
| `Cascada: baja` | Barra de los pasos que restan. El rótulo lleva el signo menos. | S/, abreviado |
| `Cascada: alza` | Barra del ajuste cuando suma. | S/, abreviado |
| `Cascada: creíble` | Barra del forecast creíble. | S/, abreviado |

### 8 Presentación · Ejes (ocultas)

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Escenario: declarado` | Forecast declarado del escenario del eje. | S/, abreviado |
| `Escenario: creíble` | Forecast creíble del escenario del eje. | S/, abreviado |
| `Contraste: importe` | Importe de la cifra contrastada del eje. | S/, abreviado |
| `Funnel: rótulo` | Ventas que llegaron, con la conversión a la etapa siguiente en el rótulo. | %, 1 decimal |
| `Cierre: rótulo` | Tasa de cierre, con la tasa que cuenta las pausadas en el rótulo. | %, 1 decimal |
| `Evolución: rótulo` | Servicios por cliente en el primer mes, hace un año y en el corte: los puntos que llevan rótulo. | 2 decimales |

### 8 Presentación · Matriz

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Situación del servicio` | Situación de un servicio en un cliente: Brindado, Por ofrecer, En curso (venta abierta, en pausa o ganada por iniciar), Cliente inactivo o No aplica. | texto |
| `Matriz: potencial` | Valor de la matriz de cliente por servicio. La celda muestra el potencial en miles de soles o la situación del servicio. | S/, abreviado |
| `Matriz: fondo` | Color de fondo de la celda de la matriz. | texto |
| `Matriz: letra` | Color de letra de la celda de la matriz. | texto |

### 8 Presentación · Colores (ocultas)

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| `Color del semáforo` | Color hexadecimal del semáforo, para el formato condicional. | texto |
| `Color de la más grande` | Resalta la venta que más aporta. | texto |
| `Color del tramo` | Rojo para los tramos de ventas estancadas. | texto |
| `Color de la lentitud` | Resalta la etapa más lenta. | texto |
| `Color del contraste` | Color de cada cifra del contraste. | texto |
