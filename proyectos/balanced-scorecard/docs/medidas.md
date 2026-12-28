# Medidas DAX

Hay 105 medidas en la tabla `_Medidas`: 90 visibles y 15 auxiliares. Todas responden a año, mes de corte, unidad, gerencia y estado, salvo las excepciones de la sección 4. El contraste con SQL está en [validacion_dax.md](validacion_dax.md).

## 1. Cómo se calcula el cumplimiento

1. **Mes evaluado.** Es el corte elegido o, dentro de un gráfico mensual, el mes del eje, sin pasar del corte.
2. **Real y meta.** Acumulan enero–mes evaluado según la regla del KPI. Primero se suman las unidades y luego se aplica la regla.
3. **Cumplimiento del KPI.** Real / meta o meta / real según el sentido, entre 0 % y 120 %, con la regla de meta 0 y redondeo a 6 decimales.
4. **Consolidación.** KPI → objetivo → perspectiva → total, ponderada. El peso de lo que no tiene dato se reparte entre los demás del mismo grupo.
5. **Semáforo.** Se busca el tramo de la tabla `Estado` que contiene el cumplimiento. No hay ninguna columna fija de estado.

La medida `Cumplimiento` sirve en cualquier nivel. `Real`, `Meta`, `Proyección de cierre` e `Impacto en S/` solo tienen valor por KPI, porque no se pueden sumar soles con días o porcentajes.

## 2. Proyección de cierre

Usa solo datos reales hasta el corte. En diciembre es igual al real.

| Acumulación | Proyección a diciembre |
| --- | --- |
| Suma | Real a la fecha × (año anterior completo / año anterior a la misma fecha) |
| Ratio, promedio y último valor | Real a la fecha + (cierre del año anterior − año anterior a la misma fecha) |

- **Por qué dos fórmulas.** En una suma, lo que falta depende de cuánto pesan los meses restantes. Un porcentaje, un promedio o un último valor no crece por acumular meses: se le añade el movimiento que tuvo hasta el cierre del año anterior. Se suma y no se multiplica porque el crecimiento y el NPS pueden ser cero o negativos.
- **Límites.** Un KPI inverso no baja de 0 y un KPI directo en % no pasa de 100 %. Si el año anterior no tiene valor a la fecha, se usa el perfil de la meta y, si tampoco lo hay, un ritmo lineal.
- **Meta de cierre.** En sumas y presupuestos es la del año completo. En ratios con meta propia es la meta a la fecha, porque la tasa de cada unidad no cambia en el año y ponderarla con la actividad futura usaría datos posteriores al corte. En último valor, la tasa de diciembre se pondera con la última medición.
- **Solo en 2026.** Con un corte de 2025, todas las medidas de la carpeta 8 y `Texto de la proyección` quedan vacías. 2024 solo existe como venta mensual, así que no hay estacionalidad que aplicar. Proyectar con el perfil de la meta daba casi el mismo cumplimiento actual y no aportaba información.
- **Qué supone en 2026.** Que la segunda mitad del año se mueve como la de 2025. No conoce las iniciativas en marcha, y por eso quedó por debajo del cierre real del Grupo.
- **Elección del método.** Antes de fijarlo se comparó, en los cortes de 2026, con multiplicar en vez de sumar y con mantener el valor a la fecha. Sumar dio un error medio igual o menor que multiplicar en las tres reglas. Es una comprobación con el mismo año que mide el error, no una prueba independiente.

## 3. Impacto y brechas

- **EBITDA y caja van separados** y no hay una medida que los sume. `Impacto en EBITDA` toma solo ventas, margen bruto y gasto operativo, y es exactamente la diferencia entre EBITDA real y presupuestado.
- **`Impacto en S/`** se ve KPI por KPI. `Nota del impacto` avisa cuándo ya está incluido en otro.
- **`Puntos que resta al total`** = peso efectivo × (100 % − cumplimiento), solo si el KPI está por debajo de 100 %. Para las N mayores brechas, usar el filtro Top N del visual con esta medida.
- **`Brecha neta`** incluye también los KPI que superan su meta, por lo que suma 100 % menos el cumplimiento total.

## 4. Excepciones y límites

- **Estado de un KPI al corte.** También dentro de una serie mensual. Los conteos `KPI críticos`, `KPI en riesgo`, etc. sí se recalculan en cada mes del eje.
- **Peso efectivo y brechas** se miden contra el total de la gerencia elegida, o de todas, sin importar el filtro de estado. Así, filtrar «Crítico» no cambia cuántos puntos resta un KPI.
- **Cobertura y KPI aplicables** no consideran el filtro de estado: un KPI sin dato no tiene estado.
- **`Ventas netas` y `EBITDA`** quedan vacíos si la gerencia o el estado elegidos no incluyen su KPI (Ventas netas y Margen EBITDA %).
- **Impacto en Corporativo.** Su gasto operativo suma al impacto en EBITDA aunque el KPI no se evalúe en esa unidad, para que las unidades sumen el Grupo.
- **Iniciativas.** Avance, presupuesto y ejecutado consideran las ya iniciadas al corte. «Con retraso» significa más de 5 puntos por debajo del plan; «Vencida», que el corte (fin de mes) es posterior a su fecha de fin y no está terminada. Si termina el mismo día del corte, aún no está vencida y se aplica la regla de retraso.
- **Meta y umbral.** La meta de cada KPI es el 100 %. El umbral de 95 % es el mínimo del estado «Cumplido»; «KPI en meta» cuenta los que lo alcanzan.
- **`Cierre real` y `Cumplimiento de cierre real`** usan datos posteriores al corte. Sirven para evaluar la proyección, no para mostrarla.

## 5. Catálogo

### 1 Real y meta

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Real | Valor real acumulado del año al corte, según la regla de cada KPI. Solo tiene sentido por KPI: en objetivos y totales queda vacío. | dinámico |
| Meta | Meta acumulada del año al corte, con la misma regla que el real. Solo por KPI. | dinámico |
| Real del mes | Valor del KPI solo en el mes, sin acumular. Para el gráfico mensual de valor contra meta; vacío en meses sin medición. | dinámico |
| Meta del mes | Meta del KPI solo en el mes, sin acumular. | dinámico |
| Cumplimiento del mes | Cumplimiento del KPI solo en el mes. No es la cifra oficial, que es la acumulada. | fijo |

### 1 Real y meta › Cifras en soles

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Ventas netas | Ventas netas acumuladas del año al corte, en S/. | fijo |
| Ventas netas presupuestadas | Ventas netas del presupuesto, acumuladas al corte, en S/. | fijo |
| EBITDA | Resultado antes de intereses, impuestos, depreciación y amortización, acumulado al corte, en S/. | fijo |
| EBITDA presupuestado | EBITDA del presupuesto, acumulado al corte, en S/. | fijo |

### 2 Cumplimiento

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Cumplimiento | Cifra oficial de cumplimiento, acumulada del año al corte. Pondera KPI, objetivo, perspectiva y total, y reparte el peso de lo que no tiene dato. Sirve en cualquier nivel. | fijo |
| Cumplimiento del año anterior | Cumplimiento al mismo mes del año anterior. Vacío en 2025, porque no hay datos de 2024. | fijo |
| Variación del cumplimiento | Diferencia de cumplimiento contra el mismo mes del año anterior, en puntos porcentuales. | fijo |
| Variación frente al mes anterior | Diferencia del cumplimiento acumulado contra el del mes previo, en puntos porcentuales. Vacío en enero. | fijo |

### 3 Semáforo

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Estado del semáforo | Estado según el cumplimiento al corte: Crítico, En riesgo, Cumplido o Sobresaliente. Vale para KPI, objetivo, perspectiva y total. | texto |
| Color del semáforo | Color hexadecimal del estado, para formato condicional por valor de campo. | texto |

### 4 Conteos y cobertura

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| KPI evaluados | KPI con dato al corte. Con Estado en un eje, cuenta los KPI de cada estado. | fijo |
| KPI críticos | KPI con cumplimiento de menos de 80 %. | fijo |
| KPI en riesgo | KPI con cumplimiento de 80 % a menos de 95 %. | fijo |
| KPI cumplidos | KPI con cumplimiento de 95 % a menos de 105 %. | fijo |
| KPI sobresalientes | KPI con cumplimiento de 105 % o más. | fijo |
| KPI en meta | KPI en Cumplido o Sobresaliente, es decir, que cumplen 95 % o más de su meta. | fijo |
| KPI aplicables | KPI que se miden en la unidad elegida, tengan o no dato al corte. No considera el filtro de estado. | fijo |
| Cobertura (%) | KPI con dato al corte entre los KPI aplicables. No considera el filtro de estado, porque un KPI sin dato no tiene estado. | fijo |

### 5 Año anterior

| Medida | Qué muestra | Formato |
| --- | --- | --- |

### 6 Impacto en soles

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Impacto en S/ | Impacto estimado del KPI frente a su meta; positivo es favorable. Solo por KPI: no se suma, porque unos KPI contienen a otros. | fijo |
| Impacto en EBITDA | Impacto estimado en EBITDA frente al presupuesto: ventas, margen bruto y gasto operativo. Es la diferencia exacta de EBITDA, sin doble conteo. | fijo |
| Impacto en capital de trabajo | Capital de trabajo inmovilizado de menos (+) o de más (-) frente a la meta, en promedio del año: cobro, inventario y pago. No se suma al EBITDA. | fijo |
| Nota del impacto | Indica si el impacto del KPI suma al EBITDA, al capital de trabajo o ya está incluido en otro KPI. | texto |

### 7 Brechas

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Peso efectivo | Peso en el total después de repartir el de los KPI sin dato. Con filtro de gerencia, el total es el de esa gerencia. | fijo |
| Puntos que resta al total | Puntos porcentuales que el KPI le quita al cumplimiento total por no llegar a 100 %. No compensa con los KPI que superan su meta. | fijo |
| Brecha neta | Puntos que faltan para 100 %, descontando los KPI que superan su meta (negativos). Sin filtro de estado, la suma es 100 % menos el cumplimiento total. | fijo |
| Mayor brecha | Nombre del KPI que más puntos resta al cumplimiento total. | texto |

### 8 Proyección de cierre

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Proyección de cierre | Valor estimado del KPI a diciembre, solo con datos hasta el corte. En diciembre es igual al real. Solo por KPI; vacío en 2025. | dinámico |
| Meta de cierre | Meta del KPI a diciembre. En ratios con meta propia usa la mezcla de unidades a la fecha. Vacío en 2025. | dinámico |
| Cumplimiento proyectado | Cumplimiento estimado a diciembre, con la misma ponderación que el cumplimiento oficial. Sirve en cualquier nivel; vacío en 2025. | fijo |

### 8 Proyección de cierre › Contraste con el cierre real

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Cierre real | Valor real de diciembre del año elegido. Usa datos posteriores al corte: solo sirve para evaluar la proyección. | dinámico |
| Cumplimiento de cierre real | Cumplimiento real de diciembre del año elegido. Usa datos posteriores al corte: solo sirve para evaluar la proyección. | fijo |

### 9 Iniciativas

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Iniciativas | Iniciativas ya iniciadas al corte que apoyan a los KPI elegidos. | fijo |
| Iniciativas sin iniciar | Iniciativas cuyo inicio es posterior al corte. No entran en avance ni en presupuesto. | fijo |
| Presupuesto de iniciativas | Presupuesto total de las iniciativas ya iniciadas, en S/. | fijo |
| Ejecutado de iniciativas | Gasto acumulado al corte de las iniciativas ya iniciadas, en S/. | fijo |
| Avance real | Avance real al corte. En un grupo de iniciativas, ponderado por presupuesto. | fijo |
| Avance planificado | Avance que debía haber al corte. En un grupo de iniciativas, ponderado por presupuesto. | fijo |
| Estado de plazo | Situación de la iniciativa al corte (fin de mes). Vencida: el corte es posterior a su fecha de fin y no está terminada. Con retraso: más de 5 puntos por debajo del plan. | texto |
| Iniciativas terminadas | Iniciativas con 100 % de avance al corte. | fijo |
| Iniciativas atrasadas | Iniciativas vencidas o con más de 5 puntos de retraso al corte. | fijo |

### 10 Presentación

Medidas que solo dan forma a lo que se ve en las páginas; no calculan cifras nuevas. Los textos usan el formato numérico peruano (punto decimal), igual que los números del reporte en un equipo con región Perú.

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Estado con icono | Estado del semáforo con un símbolo, para que no dependa solo del color. | texto |
| Color de texto del estado | Color del estado oscurecido lo necesario para leerse como texto pequeño sobre blanco. | color |
| Variación mostrada | Variación del cumplimiento con flecha. En 2025 dice «Sin año anterior» en vez de quedar vacía. | texto |
| Color de la variación mostrada | Verde si el cumplimiento sube, rojo si baja y gris si no hay comparación. | color |
| Contexto del cumplimiento | Línea de apoyo de la tarjeta de cumplimiento total: estado y proyección. | texto |
| Contexto de la variación | Línea de apoyo de la tarjeta de variación: con qué se compara. | texto |
| KPI en meta mostrado | Conteo como «32 de 45». | texto |
| Contexto de KPI en meta | Línea de apoyo de la tarjeta de KPI en meta: cuántos quedan fuera. | texto |
| Impacto en EBITDA mostrado | Impacto en EBITDA en millones con un decimal; «No aplica» si los filtros excluyen sus KPI. | texto |
| Contexto del impacto en EBITDA | Línea de apoyo: EBITDA real y presupuestado. Si los filtros dejan solo una parte del impacto, dice qué componentes incluye y el impacto total. | texto |
| Capital de trabajo mostrado | Capital de trabajo inmovilizado de más o de menos, en millones y sin signo; el sentido va en el contexto. | texto |
| Contexto del capital de trabajo | Indica si el capital de trabajo está sobre la meta (▲, desfavorable) o por debajo (▼, favorable). | texto |
| Color del impacto en EBITDA | Verde si es favorable, rojo si es desfavorable y gris si no aplica. | color |
| Color del capital de trabajo | Verde si es favorable, rojo si es desfavorable y gris si no aplica. | color |
| Subtítulo de página | Periodo, alcance y filtros en una línea, bajo el título. | texto |
| Titular del resumen | Conclusión en una frase. Con todo el Grupo compara la mejor y la peor unidad; con una unidad elegida, señala su mayor brecha. | texto |
| Subtítulo de la tendencia | Aclara qué se compara y avisa cuando no hay año anterior. | texto |
| Subtítulo de brechas | Explica las barras de mayores brechas y avisa cuando ningún KPI resta. | texto |
| Subtítulo de la matriz | Avisa si la proyección y el año anterior aplican al corte elegido. | texto |
| Subtítulo de iniciativas | Cuántas iniciativas apoyan a los KPI elegidos y cuántas van atrasadas. | texto |
| Variación en matriz | Variación del cumplimiento para la matriz; «n. a.» en 2025. | texto |
| Proyección en matriz | Proyección del KPI con su formato; «n. a.» en 2025. Vacía en objetivos y perspectivas, donde no se puede sumar. | texto |
| Cumplimiento proyectado en matriz | Cumplimiento estimado a diciembre, en cualquier nivel; «n. a.» en 2025. En diciembre es el cumplimiento real. | texto |
| Estado de plazo con icono | Estado de plazo de la iniciativa con un símbolo. | texto |
| Color de texto del plazo | Color del estado de plazo, legible como texto. | color |
| Real del mes del KPI elegido | Valor del mes, sin acumular, del KPI del gráfico. | dinámico |
| Meta del mes del KPI elegido | Meta del mes, sin acumular, del KPI del gráfico. | dinámico |
| Cumplimiento del mes del KPI elegido | Cumplimiento del mes, sin acumular, del KPI del gráfico. | fijo |
| Tope del eje del KPI elegido | Máximo del eje del gráfico mensual, para que la línea de meta nunca quede cortada. | fijo |
| Título del KPI elegido | Nombre y unidad del KPI del gráfico mensual. | texto |
| Subtítulo del KPI elegido | Explica por qué se muestra ese KPI, su sentido y cómo cambiarlo. | texto |
| Ficha: fórmula | Fórmula del KPI, para la ficha emergente. | texto |
| Ficha: medición | Sentido, acumulación y frecuencia del KPI. | texto |
| Ficha: responsable | Persona y gerencia a cargo del KPI (nombres ficticios). | texto |
| Ficha: impacto | Impacto estimado del KPI y si suma al total. | texto |
| Ficha: peso | Peso en el total y puntos que resta. | texto |
| Mapa: objetivo | Tarjeta del objetivo para el mapa estratégico (imagen SVG): nombre, cumplimiento, variación, estado y KPI en meta. | imagen SVG |
| Mapa: perspectiva | Encabezado de la perspectiva para el mapa estratégico (imagen SVG): peso, cumplimiento y estado. | imagen SVG |
| Tarjeta de perspectiva | Tarjeta de la perspectiva para la página BSC (imagen SVG). | imagen SVG |
| Tendencia en matriz | Minigráfico SVG del cumplimiento acumulado de enero al corte. Cada fila usa su propia escala, con un rango mínimo de 6 puntos. | imagen SVG |

### Textos

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Texto del corte | Periodo que se muestra, como «Acumulado de enero a diciembre de 2026». | texto |
| Texto del alcance | Unidad o unidades elegidas; sin filtro, Grupo Qori Valle. | texto |
| Texto de los filtros | Gerencias y estados elegidos, para el subtítulo de la página. | texto |
| Texto de KPI en meta | Frase como «32 de 45 KPI en meta». | texto |
| Texto de la proyección | Frase con el cumplimiento proyectado; en diciembre indica que el año está cerrado. | texto |

### Técnicas (ocultas)

| Medida | Qué muestra | Formato |
| --- | --- | --- |
| Mes evaluado | Último mes del acumulado. Es el corte elegido o, en un eje de Fecha, el mes del eje, sin pasar del corte. Con meses sin año, solo los del año del corte. | fijo |
| Real base | Real acumulado del año de un solo KPI, sin considerar el filtro de estado. | fijo |
| Meta base | Meta acumulada del año de un solo KPI, sin considerar el filtro de estado. | fijo |
| Cumplimiento base | Cumplimiento de un solo KPI, de 0 % a 120 %, con la regla de meta 0 y redondeo a 6 decimales. No considera el filtro de estado. | fijo |
| KPI visible | Vale 1 si el KPI pasa el filtro de estado. El estado se mide en el mes de corte, también dentro de una serie mensual. | fijo |
| Impacto base | Impacto acumulado de un solo KPI: suma del año en EBITDA y promedio de los meses en caja. | fijo |
| Primer mes con datos | Primer mes de los hechos; indica si existe el año anterior. | fijo |
| Meta de cierre base | Meta de diciembre de un solo KPI. Usa el plan, que se conoce de antemano, y pondera las unidades con datos hasta el corte. Vacío en 2025, igual que la proyección. | fijo |
| Proyección base | Proyección de diciembre de un solo KPI con datos hasta el corte. Suma: ritmo a la fecha y estacionalidad del año anterior. Los demás: real a la fecha más el cambio que hubo hasta el cierre del año anterior. Vacío en 2025, porque no hay un año anterior completo. | fijo |
| Cumplimiento proyectado base | Cumplimiento proyectado a diciembre de un solo KPI. | fijo |
| Iniciativa visible | Vale 1 si la iniciativa apoya al menos a un KPI que pasa el filtro de estado. | fijo |
| Avance real base | Avance real de una iniciativa en el mes de corte; vacío si aún no empieza. | fijo |
| Avance plan base | Avance planificado de una iniciativa en el mes de corte. | fijo |
| Hay año anterior | Verdadero si el corte tiene un año anterior con datos; falso en 2025. | fijo |
| Código del KPI del gráfico | KPI que muestra el gráfico mensual: el elegido en la matriz o, si hay más de uno, el que más resta al total. Si ninguno resta, el de mayor peso. | texto |

El formato dinámico depende del KPI: %, S/ (en millones desde un millón), días, puntos o cantidades, con sus decimales.
