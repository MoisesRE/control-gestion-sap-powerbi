# Supuestos del caso «Funnel de ventas: cuánto del forecast es creíble»

Caso ficticio con datos **100 % simulados**: empresa, clientes, contactos, ejecutivos, servicios, montos y fechas son inventados. Este documento fija las reglas antes de generar los datos. Si una regla cambia, se cambia primero aquí.

Los rangos de §7 y §8 se eligieron para el caso; no son mediciones de ninguna empresa.

## 1. Parámetros fijos

| Parámetro | Valor |
|---|---|
| Empresa ficticia | **Vitarenor** |
| Actividad | Servicios B2B para laboratorios y empresas de dispositivos médicos en el Perú |
| Fecha de corte | 30 de noviembre de 2026 |
| Periodo del informe | 24 meses: de diciembre de 2024 a noviembre de 2026 |
| Saldo inicial | Oportunidades creadas entre el 1 de julio y el 30 de noviembre de 2024, para que la primera foto no salga vacía |
| Semilla | `20261130`, un solo generador aleatorio y orden de cálculo fijo |
| Moneda | Soles, sin IGV y sin inflación |
| Umbral de estancamiento | Más de 90 días calendario sin cambiar de etapa |
| Plazo del forecast creíble | 12 meses después del corte |

## 2. Etapas y estados

| Código | Etapa | Probabilidad declarada |
|---|---|---:|
| A | Exploración | 10 % |
| B | Levantamiento | 20 % |
| C | Propuesta | 35 % |
| D | En revisión | 55 % |
| E | Negociación | 75 % |
| F | Cierre | 90 % |
| G | Inicio de servicio | 100 % |

| Estado | Peso en el forecast | Significado |
|---|---|---|
| En proceso | Probabilidad de su etapa | Venta abierta; solo puede estar entre A y F |
| Stand-by | 0 % | Pausada por el cliente o por la empresa; puede volver a En proceso |
| Aprobado | 100 % | Ganada; es el único estado que llega a G |
| Rechazado | 0 % | Perdida, con motivo |

**Reglas de lectura**

1. **Etapa actual:** la más avanzada que tiene fecha en el corte o antes.
2. **Última fecha de etapa:** la más reciente de todas las fechas de etapa en el corte o antes, aunque estén fuera de orden.
3. Una fecha posterior al corte no se usa y se cuenta como error de registro.
4. Cambiar de estado no cambia la última fecha de etapa: pausar y reactivar una venta no la rejuvenece.
5. Las probabilidades viven en una sola tabla. Ninguna consulta, medida ni celda las escribe a mano.

## 3. Fórmulas

### Funnel

| Indicador | Fórmula |
|---|---|
| Valor anual | Valor mensual × 12 |
| Días sin mover | Fecha de corte − última fecha de etapa |
| Vigente / estancada | Hasta 90 días / más de 90 días. Con 90 días exactos es vigente. Solo aplica a ventas En proceso |
| Días por etapa | Fecha de la siguiente etapa registrada − fecha de la etapa; se informa la mediana. Los pares fuera de orden no entran y se cuentan aparte |
| Conversión entre etapas | Oportunidades que llegaron a la etapa siguiente o a una posterior / oportunidades que llegaron a la etapa |
| Tasa de cierre | Aprobadas / (aprobadas + rechazadas) |
| Tasa de cierre con pausadas | Aprobadas / (aprobadas + rechazadas + Stand-by) |
| Concentración | Aporte de la venta más grande / forecast total |

Las ventas aprobadas que nunca avanzaron en el registro cuentan como ganadas en la tasa de cierre, pero no como llegadas a las etapas que no registraron. Se muestran aparte.

### Cartera de servicios

| Indicador | Fórmula | Meta |
|---|---|---:|
| Clientes en cartera | Todos los clientes del catálogo | — |
| Clientes activos | Clientes con al menos un servicio en el mes | — |
| Servicios por cliente | Servicios brindados / clientes activos | 2,0 |
| Cobertura | Servicios brindados / servicios aplicables. En un grupo se divide suma entre suma, no se promedian porcentajes | 40 % |
| Multiservicio | Clientes con 2 o más servicios / clientes en cartera | 55 % |
| Tres o más servicios | Clientes con 3 o más servicios / clientes en cartera | 30 % |
| Brecha | Servicios aplicables − servicios brindados | — |
| Oportunidad | Alta: cobertura menor de 25 % · Media: de 25 % a 50 % · Baja: mayor de 50 % | — |
| Puntaje | Brecha × peso de la prioridad del cliente: alta 5, media 2, baja 1 | — |

- «No aplica» sale del denominador de la cobertura y de la brecha.
- **Prioridad** es un atributo del cliente (su valor para la empresa) y se guarda en su ficha. No es lo mismo que **Oportunidad**, que sale de la cobertura.

## 4. Forecast creíble

### Definiciones

- **Población:** ventas En proceso en la fecha de corte. Lo aprobado se muestra aparte, como ganado: ya no es forecast.
- **V:** valor anual de la venta. Sin valor registrado, V = 0 y la venta se cuenta en «sin valor».
- **p:** probabilidad declarada de su etapa (§2).
- **c:** conversión observada de su etapa, medida solo con ventas vigentes.

### Cálculo

| Paso | Qué es | Fórmula |
|---|---|---|
| 1 | **Forecast declarado** | Suma de V × p de todas las ventas En proceso |
| 2 | Menos lo estancado | − Suma de V × p de las ventas con más de 90 días sin mover |
| 3 | Más o menos el ajuste por conversión | + Suma de V × (c − p) de las ventas vigentes |
| 4 | **Forecast creíble** | Suma de V × c de las ventas vigentes |

El paso 4 es igual a 1 + 2 + 3. El orden de los pasos es fijo, porque de él depende cuánto muestra cada barra de la cascada.

### Cómo se mide la conversión observada

1. **Base:** las 12 fotos de fin de mes que ya tienen 12 meses completos de historia posterior, del 31 de diciembre de 2024 al 30 de noviembre de 2025.
2. **Unidad:** cada venta en cada foto, si en esa fecha estaba En proceso y llevaba 90 días o menos sin mover. La foto se arma solo con lo que se sabía ese día.
3. **Resultado:** convertida, si pasó a Aprobado dentro de los 12 meses siguientes a la foto. Todo lo demás es no convertida: rechazada, pausada o todavía abierta.
4. **Tasa de la etapa:** casos convertidos / casos de la etapa. Se mide por número de ventas, no por monto, para que una venta grande no defina la tasa.
5. **Muestra mínima:** 20 ventas distintas por etapa. Si no llega, la etapa se une a la anterior, las dos usan la tasa conjunta y la página lo dice.
6. La tasa no se fuerza: puede quedar por encima de la probabilidad declarada, y entonces el ajuste suma.

### Por qué no se descuenta dos veces lo mismo

- **Lo estancado sale entero en el paso 2** y no recibe conversión en el paso 3.
- **La conversión se mide solo con ventas vigentes.** Si incluyera las estancadas, su mal resultado bajaría la tasa de las vigentes, y lo estancado se descontaría en los pasos 2 y 3.
- Una venta que era vigente en la foto y se estancó después sí cuenta como no convertida. Es el riesgo futuro de las vigentes de hoy, no el de las estancadas de hoy.
- **Stand-by** ya pesa 0 en el declarado: no se resta otra vez.
- **Sin valor** ya aporta 0: se informa cuántas son, sin descuento.
- **Sin responsable** no se descuenta: se informa qué parte del declarado y del creíble depende de ellas.

### Ejemplo con cifras ilustrativas

| Venta | Etapa | Valor anual (S/) | Días sin mover | p | c | Declarado (S/) | Creíble (S/) |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | E | 240 000 | 30 | 75 % | 50 % | 180 000 | 120 000 |
| 2 | D | 120 000 | 140 | 55 % | — | 66 000 | 0 |
| 3 | B | 60 000 | 45 | 20 % | 25 % | 12 000 | 15 000 |
| 4 | C | Sin valor | 20 | 35 % | 30 % | 0 | 0 |
| **Total** | | | | | | **258 000** | **135 000** |

Cascada: 258 000 − 66 000 (estancado) − 57 000 (conversión: −60 000 de la venta 1 y +3 000 de la venta 3) = 135 000.

### Prueba de estrés

Se quita la venta que más aporta al forecast creíble y se recalculan el declarado y el creíble sin ella. Las tasas de conversión no cambian. Se informa cuánto cae cada uno.

### Qué parte del faltante puede cubrir la cartera actual

- **Faltante** = forecast declarado − forecast creíble.
- **Potencial de cartera** = suma, para cada servicio aplicable que un cliente activo no tiene, de: valor anual típico del servicio × conversión observada de la etapa A.
- **Valor anual típico:** mediana de las ventas aprobadas de ese servicio. Con menos de 5 aprobadas, mediana de todas las que tienen valor.
- **Sin duplicar:** no entra un servicio si ese cliente ya tiene una venta En proceso o en Stand-by por él. Ya está en el funnel.
- Resultado: potencial / faltante. No se limita a 100 %.

### Qué no dice

- Es el valor anual de los contratos que se espera aprobar en 12 meses. No es facturación ni caja: un contrato aprobado en el mes 10 factura dos meses dentro del plazo.
- Supone que los próximos 12 meses se parecen a los que se midieron.
- Es un valor esperado. Con una venta muy grande, el resultado real estará por encima o por debajo, casi nunca justo ahí: por eso existe la prueba de estrés.

## 5. Catálogo de servicios

| Código | Servicio | Laboratorios | Dispositivos y diagnóstico | Valor mensual usual (S/) |
|---|---|:---:|:---:|---:|
| S01 | Estudios de mercado | Sí | Sí | 8 000 – 30 000 |
| S02 | Formación técnica | Sí | Sí | 4 000 – 15 000 |
| S03 | Eventos y congresos | Sí | Sí | 10 000 – 45 000 |
| S04 | Contenido educativo | Sí | Sí | 3 000 – 12 000 |
| S05 | Almacenamiento y despacho | Sí | Sí | 15 000 – 60 000 |
| S06 | Asuntos regulatorios | Sí | Sí | 5 000 – 18 000 |
| S07 | Farmacovigilancia | Sí | No aplica | 6 000 – 25 000 |
| S08 | Ensayos de estabilidad | Sí | No aplica | 12 000 – 50 000 |
| S09 | Mantenimiento de equipos | No aplica | Sí | 8 000 – 35 000 |
| S10 | Analítica de datos | Sí | Sí | 5 000 – 20 000 |

Son aplicables 9 servicios en Laboratorios y 8 en Dispositivos y diagnóstico. Ningún servicio lleva marca, medicamento ni nombre de cliente.

## 6. Volúmenes

| Elemento | Cantidad | Detalle |
|---|---:|---|
| Oportunidades | 400 | Unas 60 son del saldo inicial |
| Clientes | 60 | 38 de Laboratorios y 22 de Dispositivos y diagnóstico |
| Servicios | 10 | §5 |
| Ejecutivos | 6 | Códigos `EJ-01` a `EJ-06`, más «Sin asignar» |
| Fotos mensuales | 24 | Fin de mes, de diciembre de 2024 a noviembre de 2026 |
| Motivos de pérdida | 6 | Precio, competidor, presupuesto del cliente, sin respuesta, alcance no cubierto y otro |

| Estado en el corte | Oportunidades aproximadas |
|---|---:|
| En proceso | 140 |
| Stand-by | 90 |
| Aprobado | 75 |
| Rechazado | 95 |

**Coherencia entre hechos**

- Tipo de venta: «Cliente nuevo» si el cliente no tenía servicios al crear la oportunidad; si no, «Venta cruzada». Se calcula, no se escribe.
- No se crea una oportunidad por un servicio que no aplica al cliente o que ya tiene.
- Una venta aprobada activa su servicio desde la fecha de G. Sin esa fecha, desde el mes siguiente a la aprobación.
- La cartera parte con unos 35 servicios y algunos terminan durante el periodo.
- Prioridad del cliente: 20 % alta, 35 % media y 45 % baja.
- Cada cambio de estado tiene fecha. Sin ella no se pueden armar las fotos.
- El valor mensual es el vigente en el corte: no hay historial de cambios de precio.

## 7. Patrones a reproducir

| Patrón | Rango que debe dar el generador |
|---|---|
| Una sola venta concentra el forecast declarado | 25 % a 35 % del total. Es vigente, está en D o E y supera a propósito el valor usual de su servicio |
| Ventas En proceso estancadas | 35 % a 45 % |
| Ventas En proceso sin valor | 10 % a 15 % |
| Ventas En proceso sin responsable | 8 % a 12 % |
| Aprobadas que se quedaron en A o B en el registro | 15 % a 20 % de las aprobadas |
| Stand-by sobre el total | 20 % a 25 % |
| Oportunidades con fechas de etapa fuera de orden | 3 % a 5 % |
| Cobertura y servicios por cliente | Por debajo de la meta, con diferencias claras entre segmentos |

**Conversión observada esperada:** A 12–20 %, B 18–28 %, C 25–35 %, D 35–45 %, E 45–60 % y F 60–75 %. Las etapas finales convierten menos de lo declarado y las primeras, igual o algo más.

La diferencia entre declarado y creíble nace de estos rangos, que son una decisión del caso. La página lo dice: el caso demuestra el método de medición, no un hecho del mercado. Las cifras que se publican salen siempre del cálculo.

## 8. Datos simulados y confidencialidad

- Ninguna fila, nombre, monto ni fecha viene de un archivo real.
- Los nombres de clientes, contactos y ejecutivos se inventan y se revisan antes de cargarlos.
- Los errores de registro (fechas fuera de orden, sin valor, sin responsable) se crean a propósito y con una marca técnica, para comprobar que los controles los encuentran.

## 9. Controles

1. Dos corridas con la misma semilla dan archivos idénticos.
2. Forecast declarado − estancado ± ajuste = forecast creíble, con diferencia menor de S/ 1.
3. Cada venta En proceso está en un solo grupo: vigente o estancada.
4. La foto de noviembre de 2026 coincide con el estado de las oportunidades en el corte.
5. La base de conversión no tiene fotos posteriores al 30 de noviembre de 2025 ni ventas estancadas en la fecha de la foto.
6. Con 90 días exactos la venta es vigente y con 91, estancada.
7. Todos los patrones de §7 quedan en su rango.
8. Servicios brindados más brecha = servicios aplicables, por cliente y en total.
9. Ningún servicio del potencial de cartera tiene una venta abierta o en Stand-by del mismo cliente.
10. **Contraste histórico:** los dos cálculos aplicados a la foto del 30 de noviembre de 2025, frente a lo aprobado en los 12 meses siguientes entre esas mismas ventas. Es un control de coherencia, no una prueba independiente: las tasas salen del mismo periodo.
