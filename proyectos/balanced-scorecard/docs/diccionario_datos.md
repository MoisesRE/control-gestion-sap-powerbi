# Diccionario de datos

Qué contiene cada columna, en tres capas: las vistas `rpt` de SQL Server con su tabla en el modelo de Power BI, las medidas y los CSV de origen. Lo escribe `scripts/diccionario.py` desde el modelo, la base y los CSV.

- **Convenciones.** Los porcentajes se guardan como fracción (0.52 = 52 %) y los importes, en soles. Todo mes se guarda como su primer día.
- **Visible.** «No» marca claves y columnas técnicas, que solo se usan a través de medidas.
- **Más detalle.** Relaciones en [modelo_datos.md](modelo_datos.md), medidas en [medidas.md](medidas.md), y fórmula, peso y meta de cada KPI en [supuestos.md](supuestos.md).

## 1. Vistas `rpt` y tablas del modelo

Cada tabla del modelo importa una vista. Las columnas marcadas «Power Query» se calculan al importar.

### Indicador mensual · `rpt.IndicadorMensual`

Hechos: una fila por KPI, unidad y mes, con numerador y denominador del real y de la meta. Se consulta solo con medidas.

Grano: KPI × unidad × mes medido. Filas: 3,216.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Mes | `mes` | date | Fecha | No | Primer día del mes medido. |
| Código de KPI | `indicador` | char(6) | Texto | No | Clave hacia Indicador. |
| Código de unidad | `unidad` | char(3) | Texto | No | Clave hacia Unidad. |
| Numerador real | `numerador` | float | Decimal | No | Numerador del valor real. |
| Denominador real | `denominador` | float | Decimal | No | Denominador del valor real; vacío en KPI de suma. |
| Numerador meta | `meta_numerador` | float | Decimal | No | Numerador de la meta. |
| Denominador meta | `meta_denominador` | float | Decimal | No | Denominador de la meta; vacío en KPI de suma. |
| Impacto mensual | `impacto_soles` | float | Decimal | No | Impacto estimado del mes en S/; positivo es favorable. |

### Avance de iniciativa · `rpt.AvanceIniciativa`

Hechos: avance y gasto de cada iniciativa por mes. Se consulta solo con medidas.

Grano: iniciativa × mes, desde su inicio. Filas: 437.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Mes | `mes` | date | Fecha | No | Primer día del mes. |
| Código de iniciativa | `iniciativa` | char(6) | Texto | No | Clave hacia Iniciativa. |
| Avance plan | `avance_plan` | float | Decimal | No | Avance acumulado planificado. |
| Avance real | `avance_real` | float | Decimal | No | Avance acumulado real. |
| Ejecutado acumulado | `ejecutado_acumulado` | float | Decimal | No | Gasto acumulado en S/. |

La vista tiene además `ejecutado_mes`, que esta tabla no importa.

### Indicador · `rpt.Indicador`

Una fila por KPI, con su objetivo, perspectiva, pesos y reglas de cálculo.

Grano: un KPI. Filas: 45.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Código de KPI | `indicador` | char(6) | Texto | No | Clave del KPI, como FIN-01. |
| KPI | `indicador_nombre` | nvarchar(80) | Texto | Sí | Nombre del indicador. |
| Orden de KPI | `indicador_orden` | tinyint | Entero | No | Orden del KPI en el mapa. |
| Peso del KPI | `indicador_peso` | float | Decimal | No | Peso dentro del objetivo. |
| Código de objetivo | `objetivo` | char(5) | Texto | No | Clave del objetivo. |
| Objetivo | `objetivo_nombre` | nvarchar(80) | Texto | Sí | Objetivo estratégico al que pertenece el KPI. |
| Orden de objetivo | `objetivo_orden` | tinyint | Entero | No | Orden del objetivo en el mapa. |
| Peso del objetivo | `objetivo_peso` | float | Decimal | No | Peso dentro de la perspectiva. |
| Código de perspectiva | `perspectiva` | char(3) | Texto | No | Clave de la perspectiva. |
| Perspectiva | `perspectiva_nombre` | nvarchar(40) | Texto | Sí | Financiera, Cliente, Procesos o Aprendizaje. |
| Orden de perspectiva | `perspectiva_orden` | tinyint | Entero | No | Orden de la perspectiva en el mapa. |
| Peso de la perspectiva | `perspectiva_peso` | float | Decimal | No | Peso dentro del total. |
| Unidad de medida | `unidad_medida` | nvarchar(30) | Texto | Sí | Unidad en la que se lee el KPI: %, S/, días, puntos, etc. |
| Decimales | `decimales` | tinyint | Entero | No | Decimales con los que se muestra el KPI. |
| Sentido | `sentido` | varchar(8) | Texto | Sí | Directo: más es mejor. Inverso: menos es mejor. |
| Acumulación | `regla` | varchar(8) | Texto | Sí | Regla del acumulado: Suma, Ratio, Último valor o Promedio. |
| Frecuencia | `frecuencia` | varchar(10) | Texto | Sí | Cada cuánto se mide el KPI. |
| Gerencia | `gerencia` | nvarchar(40) | Texto | Sí | Gerencia responsable del KPI. Segmentador de gerencia. |
| Responsable del KPI | `responsable` | nvarchar(80) | Texto | Sí | Persona responsable del KPI (nombre ficticio). |
| Numerador | `numerador` | nvarchar(120) | Texto | Sí | Qué mide el numerador de la fórmula. |
| Denominador | `denominador` | nvarchar(120) | Texto | Sí | Qué mide el denominador; vacío si el KPI no es una división. |
| Tipo de impacto | `impacto_tipo` | varchar(6) | Texto | Sí | EBITDA o Caja (capital de trabajo). Vacío si no hay efecto económico calculable. |
| Regla de impacto | `impacto_regla` | varchar(8) | Texto | No | SUMA o PROMEDIO de los meses del año. |
| Suma al impacto total | `impacto_en_total` | bit | Sí/No | No | Verdadero en los seis KPI que se suman al total sin doble conteo. |
| Impacto incluido en | `impacto_contenido_en` | nvarchar(80) | Texto | Sí | KPI que ya contiene este impacto; por eso no se suma al total. |
| Origen de la meta | `origen_meta` | varchar(11) | Texto | Sí | Presupuesto o Meta (propia del KPI). |
| Posición en el mapa | Power Query | – | Entero | Sí | Lugar del objetivo dentro de su perspectiva, de 1 a 4. Columnas del mapa estratégico. |

### Iniciativa · `rpt.Iniciativa`

Una fila por iniciativa estratégica, con su responsable, plazo y presupuesto.

Grano: una iniciativa. Filas: 26.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Código de iniciativa | `iniciativa` | char(6) | Texto | No | Clave de la iniciativa. |
| Iniciativa | `iniciativa_nombre` | nvarchar(120) | Texto | Sí | Nombre de la iniciativa. |
| Código de unidad | `unidad` | char(3) | Texto | No | Clave hacia Unidad. |
| Responsable de la iniciativa | `responsable` | nvarchar(80) | Texto | Sí | Persona a cargo (nombre ficticio). |
| Fecha de fin | `fecha_fin` | date | Fecha | Sí | Fin planificado. |
| Presupuesto aprobado | `presupuesto` | float | Decimal | No | Presupuesto total en S/. |

La vista tiene además `gerencia`, `responsable_cargo`, `sponsor`, `fecha_inicio`, que esta tabla no importa.

### Iniciativa por indicador · `rpt.IniciativaIndicador`

Tabla puente: qué iniciativas apoyan a cada KPI. Una iniciativa puede apoyar a más de un KPI.

Grano: iniciativa × KPI al que apoya. Filas: 46.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Código de iniciativa | `iniciativa` | char(6) | Texto | No | Clave hacia Iniciativa. |
| Código de KPI | `indicador` | char(6) | Texto | No | Clave hacia Indicador. |

La vista tiene además `es_principal`, que esta tabla no importa.

### Unidad · `rpt.Unidad`

Unidades de negocio del Grupo Qori Valle. Sin filtro, las medidas muestran el Grupo.

Grano: una unidad de negocio. Filas: 4.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Código de unidad | `unidad` | char(3) | Texto | No | Clave de la unidad: ALI, BEB, HOG o COR. |
| Unidad de negocio | `unidad_nombre` | nvarchar(40) | Texto | Sí | Nombre de la unidad de negocio. |
| Orden de unidad | `orden` | tinyint | Entero | No | Orden de presentación. |

La vista tiene además `tipo`, que esta tabla no importa.

### Estado · `rpt.Estado`

Tramos y colores del semáforo. Sin relaciones: el estado se calcula al corte y esta tabla lo filtra a través de las medidas.

Grano: un estado del semáforo. Filas: 4.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Código de estado | `estado` | char(3) | Texto | No | Clave del estado. |
| Estado | `estado_nombre` | nvarchar(20) | Texto | Sí | Crítico, En riesgo, Cumplido o Sobresaliente. Segmentador y eje de conteos. |
| Desde | `desde` | float | Decimal | No | Límite inferior del tramo, incluido. |
| Hasta | `hasta` | float | Decimal | No | Límite superior del tramo, excluido. |
| Color | `color` | char(7) | Texto | No | Color hexadecimal del estado. |
| Orden de estado | `orden` | tinyint | Entero | No | Orden de presentación, de peor a mejor. |

### Fecha · `rpt.Fecha`

Calendario diario de 2025 y 2026. Única tabla de fechas del modelo; se usa en los ejes de tendencia. El corte se elige en la tabla Corte.

Grano: un día de 2025 o 2026. Filas: 730.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Fecha | `fecha` | date | Fecha | Sí | Día del calendario. Clave de la tabla de fechas. |
| Año | `anio` | smallint | Entero | Sí | Año calendario. |
| Número de mes | `mes` | tinyint | Entero | No | Mes de 1 a 12; ordena los nombres de mes. |
| Mes | `mes_nombre` | nvarchar(12) | Texto | Sí | Nombre del mes. En un eje sin año muestra el año del corte. |
| Mes corto | `mes_corto` | nchar | Texto | Sí | Abreviatura del mes, para ejes con poco espacio. |
| Trimestre | `trimestre` | tinyint | Entero | Sí | Trimestre del año, de T1 a T4. |
| Inicio de mes | `inicio_mes` | date | Fecha | No | Primer día del mes; grano de los hechos. |
| Año y mes número | `anio_mes` | int | Entero | No | Año y mes como AAAAMM; ordena la etiqueta de mes y año. |

### Corte · `rpt.Fecha`

Meses que se pueden elegir como corte. Sin relaciones a propósito: así el corte no recorta la serie de tendencia. Sin selección se usa el último mes con datos.

Grano: un mes de 2025 o 2026. Filas: 24.

| Columna en el modelo | Columna en la vista | Tipo SQL | Tipo en el modelo | Visible | Descripción |
| --- | --- | --- | --- | --- | --- |
| Fecha de corte | `fecha` | date | Fecha | No | Primer día del mes de corte. |
| Año de corte | `anio` | smallint | Entero | Sí | Año que se analiza. Segmentador de año. |
| Número de mes de corte | `mes` | tinyint | Entero | No | Ordena el mes de corte. |
| Mes de corte | `mes_nombre` | nvarchar(12) | Texto | Sí | Último mes del acumulado. Segmentador de mes. |
| Orden de corte | `anio_mes` | int | Entero | No | Ordena la etiqueta de corte. |
| Corte | Power Query | – | Texto | Sí | Mes y año de corte en una sola etiqueta, como «Dic 2026». |

La vista tiene además `mes_corto`, `trimestre`, `inicio_mes`, que esta tabla no importa.

### _Medidas

Tabla sin datos que reúne las 105 medidas, ordenadas en carpetas. El catálogo completo está en [medidas.md](medidas.md).

## 2. CSV de `data/`

Son 17 archivos en UTF-8, separados por coma y con punto decimal. `scripts/generar_datos.py` los crea con semilla fija. SQL los carga primero como texto en `stg` y los convierte al pasarlos a la tabla final, que es la que indica el tipo.

### `unidades.csv`

Unidades de negocio. Filas: 4. Tabla final: `dim.Unidad`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(3) | ALI, BEB, HOG o COR. |
| `nombre` | nvarchar(40) | Nombre de la unidad. |
| `tipo` | nvarchar(20) | Negocio (vende) o Soporte. |
| `orden` | tinyint | Orden de presentación. |

### `estados.csv`

Tramos del semáforo. Filas: 4. Tabla final: `dim.Estado`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(3) | CRI, RIE, CUM o SOB. |
| `nombre` | nvarchar(20) | Nombre del estado. |
| `desde` | decimal(5,2) | Límite inferior, incluido (0.95 = 95 %). |
| `hasta` | decimal(5,2) | Límite superior, excluido. |
| `color` | char(7) | Color hexadecimal. |
| `orden` | tinyint | De peor a mejor. |

### `perspectivas.csv`

Perspectivas del BSC. Filas: 4. Tabla final: `dim.Perspectiva`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(3) | FIN, CLI, PRO o APR. |
| `nombre` | nvarchar(40) | Nombre de la perspectiva. |
| `peso` | decimal(5,4) | Peso en el total. |
| `orden` | tinyint | Orden en el mapa. |

### `objetivos.csv`

Objetivos estratégicos. Filas: 15. Tabla final: `dim.Objetivo`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(5) | Código, como FIN-A. |
| `perspectiva` | char(3) | Perspectiva a la que pertenece. |
| `nombre` | nvarchar(80) | Nombre del objetivo. |
| `peso` | decimal(5,4) | Peso en la perspectiva. |
| `orden` | tinyint | Orden en el mapa. |

### `responsables.csv`

Personas a cargo, inventadas. Filas: 20. Tabla final: `dim.Responsable`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(3) | R01 a R20. |
| `nombre` | nvarchar(80) | Nombre ficticio. |
| `cargo` | nvarchar(80) | Cargo. |
| `gerencia` | nvarchar(40) | Gerencia a la que pertenece. |
| `unidad` | char(3) | Código de la unidad de negocio. |

### `indicadores.csv`

Ficha de los 45 KPI. Filas: 45. Tabla final: `dim.Indicador`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(6) | Código del KPI. |
| `objetivo` | char(5) | Objetivo al que pertenece. |
| `nombre` | nvarchar(80) | Nombre del KPI. |
| `numerador` | nvarchar(120) | Qué mide el numerador. |
| `denominador` | nvarchar(120) | Qué mide el denominador; vacío si no es una división. |
| `unidad_medida` | nvarchar(30) | %, S/, días, puntos, etc. |
| `decimales` | tinyint | Decimales con los que se muestra. |
| `sentido` | varchar(8) | Directo (más es mejor) o Inverso (menos es mejor). |
| `regla` | varchar(8) | SUMA, RATIO, ULTIMO o PROMEDIO. |
| `frecuencia` | varchar(10) | Mensual, Trimestral o Semestral. |
| `peso` | decimal(5,4) | Peso en el objetivo. |
| `responsable` | char(3) | Código de la persona a cargo. |
| `origen_valor` | varchar(10) | Calculado en SQL o Medido en otro sistema. |
| `origen_meta` | varchar(11) | Presupuesto o Meta propia. |
| `impacto_tipo` | varchar(6) | EBITDA o Caja; vacío si no hay efecto calculable. |
| `impacto_regla` | varchar(8) | SUMA o PROMEDIO de los meses. |
| `impacto_en_total` | bit | 1 si suma al impacto total. |
| `impacto_contenido_en` | char(6) | KPI que ya incluye este impacto. |
| `orden` | tinyint | Orden en el mapa. |

### `indicador_unidad.csv`

Qué KPI aplica a cada unidad. Filas: 142. Tabla final: `dim.IndicadorUnidad`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `indicador` | char(6) | Código del KPI. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `se_evalua` | bit | 0 si aporta al Grupo, pero no se evalúa en la unidad. |

### `indicadores_medidos.csv`

Valores de los 20 KPI que llegan medidos. Filas: 1,344. Tabla final: `fact.IndicadorMedido`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `indicador` | char(6) | Código del KPI. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `numerador` | decimal(19,4) | Numerador del mes. |
| `denominador` | decimal(19,4) | Denominador del mes; vacío si no es una división. |

### `metas.csv`

Metas propias, por mes y unidad. Filas: 2,808. Tabla final: `fact.Meta`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `indicador` | char(6) | Código del KPI. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `meta` | decimal(19,4) | Meta del mes, en la unidad del KPI (los % como fracción). |

### `resultados.csv`

Estado de resultados, real y presupuesto, en S/. Filas: 192. Tabla final: `fact.Resultado`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `escenario` | char(4) | REAL o PPTO. |
| `ventas_netas` | decimal(19,2) | Ventas netas. |
| `costo_ventas` | decimal(19,2) | Costo de ventas, sin depreciación. |
| `gasto_ventas` | decimal(19,2) | Gasto de ventas. |
| `gasto_distribucion` | decimal(19,2) | Gasto de distribución. |
| `gasto_administrativo` | decimal(19,2) | Gasto de administración, sin depreciación ni amortización. |

### `ventas_apertura.csv`

Cortes de la venta real, en S/. Se solapan: no se suman entre sí. Filas: 72. Tabla final: `fact.VentaApertura`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `ventas_productos_nuevos` | decimal(19,2) | Productos con menos de 24 meses en el mercado. |
| `ventas_canales_nuevos` | decimal(19,2) | Comercio electrónico y tiendas de descuento. |
| `ventas_exportacion` | decimal(19,2) | Venta de exportación. |
| `costo_exportacion` | decimal(19,2) | Costo de ventas de lo exportado. |
| `ventas_top10` | decimal(19,2) | Venta a los 10 mayores clientes. |
| `forecast_ventas` | decimal(19,2) | Venta prevista para el mes. |
| `mercado_nacional` | decimal(19,2) | Mercado nacional estimado, a precio de fabricante. |

### `ventas_historicas.csv`

Venta de 2024, para medir el crecimiento de 2025. Filas: 36. Tabla final: `fact.VentaHistorica`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `ventas_netas` | decimal(19,2) | Ventas netas, en S/. |

### `capital_trabajo.csv`

Saldos y movimientos de cobrar, inventario y pagar, en S/. Filas: 72. Tabla final: `fact.CapitalTrabajo`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `cxc_inicial` | decimal(19,2) | Cuentas por cobrar al inicio. |
| `ventas_credito` | decimal(19,2) | Venta al crédito. |
| `cobranzas` | decimal(19,2) | Cobros. |
| `cxc_final` | decimal(19,2) | Cuentas por cobrar al cierre. |
| `cxc_vencida` | decimal(19,2) | Parte vencida del saldo final. |
| `inventario_inicial` | decimal(19,2) | Inventario al inicio. |
| `costo_produccion` | decimal(19,2) | Costo de lo producido. |
| `costo_ventas` | decimal(19,2) | Costo de lo vendido. |
| `inventario_final` | decimal(19,2) | Inventario al cierre. |
| `cxp_inicial` | decimal(19,2) | Cuentas por pagar al inicio. |
| `compras` | decimal(19,2) | Compras. |
| `pagos` | decimal(19,2) | Pagos a proveedores. |
| `cxp_final` | decimal(19,2) | Cuentas por pagar al cierre. |

### `operacion.csv`

Producción, planta y recursos. Filas: 72. Tabla final: `fact.Operacion`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `inventario_inicial_cajas` | int | Cajas al inicio. |
| `produccion_cajas` | int | Cajas producidas. |
| `ventas_cajas` | int | Cajas vendidas. |
| `inventario_final_cajas` | int | Cajas al cierre. |
| `capacidad_cajas` | int | Capacidad práctica, en cajas. |
| `produccion_ton` | decimal(19,2) | Toneladas producidas. |
| `merma_ton` | decimal(19,2) | Toneladas de merma. |
| `horas_hombre` | decimal(19,2) | Horas-hombre de planta. |
| `horas_estandar` | decimal(19,2) | Horas estándar de la producción buena. |
| `horas_planificadas` | decimal(19,2) | Horas planificadas de línea. |
| `costo_materiales` | decimal(19,2) | Materiales, en S/. |
| `costo_mano_obra` | decimal(19,2) | Mano de obra, en S/. |
| `costo_energia` | decimal(19,2) | Energía, en S/. |
| `costo_indirecto` | decimal(19,2) | Otros costos indirectos, en S/. |
| `energia_kwh` | decimal(19,2) | Energía consumida, en kWh. |
| `agua_m3` | decimal(19,2) | Agua consumida, en m³. |
| `residuos_ton` | decimal(19,2) | Toneladas de residuos generadas. |
| `residuos_reciclados_ton` | decimal(19,2) | Toneladas de residuos recicladas. |

### `iniciativas.csv`

Iniciativas estratégicas, inventadas. Filas: 26. Tabla final: `dim.Iniciativa`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | char(6) | Código de la iniciativa. |
| `nombre` | nvarchar(120) | Nombre de la iniciativa. |
| `unidad` | char(3) | Código de la unidad de negocio. |
| `responsable` | char(3) | Código de la persona a cargo. |
| `sponsor` | char(3) | Código de la persona que la patrocina. |
| `fecha_inicio` | date | Inicio planificado. |
| `fecha_fin` | date | Fin planificado. |
| `presupuesto` | decimal(19,2) | Presupuesto total, en S/. |

### `iniciativa_indicador.csv`

Qué KPI apoya cada iniciativa. Filas: 46. Tabla final: `dim.IniciativaIndicador`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `iniciativa` | char(6) | Código de la iniciativa. |
| `indicador` | char(6) | Código del KPI. |
| `es_principal` | bit | 1 en el KPI principal. |

### `avance_iniciativas.csv`

Avance y gasto por mes. Filas: 437. Tabla final: `fact.AvanceIniciativa`.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `mes` | date | Primer día del mes. |
| `iniciativa` | char(6) | Código de la iniciativa. |
| `avance_plan` | decimal(5,4) | Avance acumulado planificado, de 0 a 1. |
| `avance_real` | decimal(5,4) | Avance acumulado real, de 0 a 1. |
| `ejecutado_mes` | decimal(19,2) | Gasto del mes, en S/. |
| `ejecutado_acumulado` | decimal(19,2) | Gasto acumulado, en S/. |
