# Diccionario de datos

Qué contiene cada archivo, tabla y vista del caso. Lo escribe `scripts/ejecutar_todo.py` desde la base y los CSV; no se edita a mano.

- **Todo es simulado:** clientes, contactos, ejecutivos, montos y fechas son inventados. Las reglas están en [supuestos.md](supuestos.md).
- **Convenciones.** Los porcentajes se guardan como fracción (0.35 = 35 %) y los importes, en soles sin IGV. Las fechas mensuales son el último día del mes.
- **Para el informe y la web** se usan solo las vistas `rpt`. Las cifras de referencia están en [cifras_control.csv](cifras_control.csv).

## 1. Vistas `rpt`

### `rpt.Parametro`

Parámetros del caso. Grano: una fila. Filas: 1.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `empresa` | nvarchar(40) | Nombre de la empresa ficticia. |
| `fecha_corte` | date | Fecha en que se lee el funnel. |
| `inicio_periodo` | date | Primer día de los 24 meses del informe. |
| `umbral_dias` | smallint | Días sin mover hasta los que una venta es vigente. |
| `plazo_meses` | tinyint | Plazo del forecast creíble y de la conversión observada. |
| `muestra_minima` | smallint | Ventas distintas que necesita una etapa para usar su propia tasa. |
| `minimo_aprobadas` | smallint | Aprobadas que necesita un servicio para usar su propia mediana. |
| `cobertura_alta` | float | Cobertura por debajo de la cual la oportunidad es alta. |
| `cobertura_baja` | float | Cobertura por encima de la cual la oportunidad es baja. |

### `rpt.Fecha`

Calendario diario y continuo, de enero de 2024 a diciembre de 2027. Grano: un día. Filas: 1,461.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `fecha` | date | Día. |
| `anio` | smallint | Año. |
| `mes` | tinyint | Mes, 1 a 12. |
| `mes_nombre` | nvarchar(12) | Nombre del mes. |
| `mes_corto` | nchar(3) | Tres letras del mes. |
| `trimestre` | tinyint | Trimestre, 1 a 4. |
| `inicio_mes` | date | Primer día del mes. |
| `fin_mes` | date | Último día del mes: la fecha de cada foto. |
| `anio_mes` | int | Año y mes como número: 202611. |
| `en_periodo` | bit | 1 = dentro de los 24 meses del informe. |

### `rpt.Cliente`

Clientes con su segmento y prioridad. Grano: un cliente. Filas: 60.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `cliente` | char(5) | Código del cliente. |
| `cliente_nombre` | nvarchar(60) | Nombre inventado. |
| `segmento` | char(3) | Código del segmento. |
| `segmento_nombre` | nvarchar(40) | Nombre del segmento. |
| `segmento_orden` | tinyint | Orden del segmento. |
| `prioridad` | nvarchar(10) | Alta, Media o Baja. |
| `prioridad_orden` | tinyint | Orden de la prioridad. |
| `prioridad_peso` | tinyint | Peso en el puntaje. |
| `contacto` | nvarchar(60) | Nombre inventado. |
| `contacto_cargo` | nvarchar(40) | Área del contacto. |

### `rpt.Servicio`

Catálogo de servicios. Grano: un servicio. Filas: 10.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `servicio` | char(3) | Código del servicio. |
| `servicio_nombre` | nvarchar(40) | Nombre del servicio. |
| `valor_minimo` | float | Valor mensual usual más bajo, en S/. |
| `valor_maximo` | float | Valor mensual usual más alto, en S/. |
| `orden` | tinyint | Orden de lectura. |

### `rpt.Ejecutivo`

Responsables de las ventas. Grano: un ejecutivo. Filas: 7.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `ejecutivo` | char(5) | Código; EJ-00 = Sin asignar. |
| `ejecutivo_nombre` | nvarchar(40) | Nombre inventado. |
| `asignado` | bit | 0 = Sin asignar. |

### `rpt.Etapa`

Etapas con su probabilidad declarada. Grano: una etapa. Filas: 7.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `etapa` | char(1) | Código de la etapa. |
| `etapa_nombre` | nvarchar(30) | Nombre de la etapa. |
| `probabilidad` | float | Probabilidad declarada (p). |
| `orden` | tinyint | Orden de lectura. |
| `abierta` | bit | 1 = una venta En proceso puede estar en ella (A a F). |

### `rpt.Estado`

Estados de una venta. Grano: un estado. Filas: 4.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `estado` | char(3) | Código del estado. |
| `estado_nombre` | nvarchar(20) | Nombre del estado. |
| `orden` | tinyint | Orden de lectura. |

### `rpt.MotivoPerdida`

Motivos de rechazo. Grano: un motivo. Filas: 6.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `motivo_perdida` | char(2) | Código del motivo. |
| `motivo_nombre` | nvarchar(40) | Nombre del motivo. |
| `orden` | tinyint | Orden de lectura. |

### `rpt.MetaCartera`

Metas de cartera. Grano: un indicador. Filas: 4.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `codigo` | varchar(30) | Código del indicador. |
| `nombre` | nvarchar(40) | Nombre del indicador. |
| `meta` | float | Meta; los porcentajes, como fracción. |
| `orden` | tinyint | Orden de lectura. |

### `rpt.Oportunidad`

Cada venta leída en la fecha de corte, con los cuatro pasos del forecast. **Es la tabla principal.** Grano: una venta. Filas: 400.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `oportunidad` | char(6) | Código de la venta. |
| `cliente` | char(5) | Código del cliente. |
| `servicio` | char(3) | Código del servicio. |
| `ejecutivo` | char(5) | Código del responsable. |
| `fecha_creacion` | date | Día en que entró al funnel. |
| `estado` | char(3) | Código del estado. |
| `fecha_estado` | date | Fecha del último cambio de estado. |
| `etapa` | char(1) | Código de la etapa. |
| `ultima_fecha_etapa` | date | La más reciente de sus fechas de etapa hasta el corte. |
| `dias_sin_mover` | int | Corte − última fecha de etapa. |
| `situacion` | varchar(10) | Vigente o Estancada; vacío si no está En proceso. |
| `valor_mensual` | float | Valor mensual en S/; vacío = sin valor. |
| `valor_anual` | float | V: valor mensual × 12; 0 si no tiene valor. |
| `probabilidad` | float | p: probabilidad declarada; solo En proceso. |
| `conversion_observada` | float | c: conversión observada de su etapa; solo vigentes. |
| `declarado` | float | Paso 1: V × p de las ventas En proceso. |
| `estancado` | float | Paso 2: −V × p de las estancadas. |
| `ajuste` | float | Paso 3: V × (c − p) de las vigentes. |
| `creible` | float | Paso 4: V × c de las vigentes. |
| `ganado` | float | V de las aprobadas; se muestra aparte. |
| `tipo_venta` | nvarchar(13) | Cliente nuevo si no tenía servicios al crearse la venta; si no, Venta cruzada. |
| `motivo_perdida` | char(2) | Código del motivo; solo rechazadas. |
| `sin_valor` | bit | 1 = sin valor registrado. |
| `sin_responsable` | bit | 1 = sin ejecutivo. |
| `fuera_de_orden` | bit | 1 = alguna etapa tiene una fecha anterior a la de la etapa previa. |
| `fecha_despues_del_corte` | bit | 1 = tiene una fecha de etapa posterior al corte, que no se usa. |
| `aprobada_sin_avance` | bit | 1 = aprobada que se quedó en A o B en el registro. |

### `rpt.MovimientoEtapa`

Fechas de etapa hasta el corte, con la etapa siguiente. Grano: venta × etapa. Filas: 1,194.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `oportunidad` | char(6) | Código de la venta. |
| `etapa` | char(1) | Código de la etapa. |
| `fecha` | date | Fecha de la etapa. |
| `etapa_siguiente` | char(1) | Siguiente etapa registrada; vacío en la última. |
| `fecha_siguiente` | date | Fecha de esa etapa. |
| `dias_en_etapa` | int | Días entre las dos fechas; vacío si están fuera de orden. |
| `par_fuera_de_orden` | bit | 1 = la siguiente tiene una fecha anterior. |

### `rpt.CambioEstado`

Historial de estados. Grano: venta × fecha. Filas: 693.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `oportunidad` | char(6) | Código de la venta. |
| `fecha` | date | Fecha del cambio. |
| `estado` | char(3) | Código del estado. |

### `rpt.FotoMensual`

El funnel a cada fin de mes, solo con lo que se sabía ese día. Grano: fin de mes × venta. Filas: 5,317.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `foto` | date | Último día del mes. |
| `oportunidad` | char(6) | Código de la venta. |
| `estado` | char(3) | Código del estado. |
| `etapa` | char(1) | Código de la etapa. |
| `dias_sin_mover` | smallint | Días sin mover en esa fecha. |
| `situacion` | varchar(10) | Vigente o Estancada en esa fecha. |
| `aprobada_en_plazo` | bit | 1 = se aprobó en los 12 meses siguientes; vacío si aún no se cumplen. |
| `en_base_conversion` | bit | 1 = entra en la medición de la conversión observada. |
| `valor_anual` | float | V, con el valor vigente en el corte. |
| `declarado` | float | V × p en esa fecha. |
| `creible` | float | V × c en esa fecha, con las tasas medidas en el corte. En fotos antiguas sirve solo como contraste. |

### `rpt.FunnelEtapa`

El funnel por etapa: llegadas, paso, días y conversión observada. Grano: una etapa. Filas: 7.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `etapa` | char(1) | Código de la etapa. |
| `etapa_nombre` | nvarchar(30) | Nombre de la etapa. |
| `orden` | tinyint | Orden de lectura. |
| `probabilidad` | float | Probabilidad declarada (p). |
| `llegaron` | int | Ventas que llegaron a la etapa. |
| `pasaron` | int | De ellas, las que llegaron a una posterior. |
| `conversion_etapa` | float | Pasaron / llegaron. |
| `dias_mediana` | float | Mediana de días hasta la siguiente etapa. |
| `pares_fuera_de_orden` | int | Pares que no entran en la mediana. |
| `observada_ventas` | int | Ventas distintas en la base de conversión. |
| `observada_casos` | int | Casos: venta × foto. |
| `observada_convertidos` | int | Casos aprobados dentro de 12 meses. |
| `observada_tasa` | float | c: la tasa que usa el forecast creíble. |
| `observada_grupo` | varchar(3) | Etapas que comparten la tasa; una sola letra = tasa propia. |

### `rpt.ForecastCascada`

Los cuatro pasos de la cascada, en orden fijo. Grano: un paso. Filas: 4.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `orden` | int | 1 a 4. |
| `concepto` | nvarchar(21) | Nombre del paso. |
| `tipo` | nvarchar(9) | Total o Variación. |
| `importe` | float | Importe en S/, con su signo. |

### `rpt.ServicioClienteMes`

Servicios brindados. «No aplica» no tiene fila. Grano: fin de mes × cliente × servicio aplicable. Filas: 12,432.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `fin_mes` | date | Último día del mes. |
| `cliente` | char(5) | Código del cliente. |
| `servicio` | char(3) | Código del servicio. |
| `brindado` | int | 1 = el servicio estaba activo ese día. |
| `aplicable` | int | Siempre 1; se suma para el denominador. |

### `rpt.CarteraCliente`

La cartera de cada cliente en el corte. Grano: un cliente. Filas: 60.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `cliente` | char(5) | Código del cliente. |
| `aplicables` | int | Servicios que aplican a su segmento. |
| `brindados` | int | Servicios activos. |
| `brecha` | int | Aplicables − brindados. |
| `cobertura` | float | Brindados / aplicables. |
| `oportunidad_nivel` | varchar(5) | Alta, Media o Baja, según la cobertura. |
| `puntaje` | int | Brecha × peso de la prioridad. |

### `rpt.ValorTipico`

Valor anual típico de cada servicio. Grano: un servicio. Filas: 10.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `servicio` | char(3) | Código del servicio. |
| `aprobadas` | int | Ventas aprobadas del servicio. |
| `base` | nvarchar(15) | Con qué ventas se tomó la mediana. |
| `valor_tipico` | float | Mediana del valor anual, en S/. |

### `rpt.PotencialCartera`

Servicios por ofrecer a clientes activos, sin los que ya están en el funnel. Grano: cliente × servicio. Filas: 153.

| Columna | Tipo | Descripción |
| --- | --- | --- |
| `cliente` | char(5) | Código del cliente. |
| `servicio` | char(3) | Código del servicio. |
| `valor_tipico` | float | Valor anual típico del servicio. |
| `conversion_observada` | float | Conversión observada de la etapa A. |
| `potencial` | float | Valor típico × conversión. |

## 2. Tablas

Cada CSV carga una tabla con las mismas columnas. La única conversión es que una venta sin ejecutivo entra como «EJ-00 Sin asignar».

| Tabla | Filas | De dónde sale |
| --- | ---: | --- |
| `dim.Cliente` | 60 | `data/clientes.csv` |
| `dim.Ejecutivo` | 7 | `data/ejecutivos.csv` |
| `dim.Estado` | 4 | `data/estados.csv` |
| `dim.Etapa` | 7 | `data/etapas.csv` |
| `dim.Fecha` | 1,461 | calendario generado en `dim.usp_CargarDimensiones` |
| `dim.MetaCartera` | 4 | `data/metas_cartera.csv` |
| `dim.MotivoPerdida` | 6 | `data/motivos_perdida.csv` |
| `dim.Parametro` | 1 | `data/parametros.csv` |
| `dim.Prioridad` | 3 | `data/prioridades.csv` |
| `dim.Segmento` | 2 | `data/segmentos.csv` |
| `dim.Servicio` | 10 | `data/servicios.csv` |
| `dim.ServicioSegmento` | 20 | `data/servicio_segmento.csv` |
| `fact.CambioEstado` | 693 | `data/cambios_estado.csv` |
| `fact.Contrato` | 101 | `data/contratos.csv` |
| `fact.ConversionEtapa` | 6 | `fact.usp_CalcularConversion`, desde las fotos |
| `fact.FotoMensual` | 5,317 | `fact.usp_CalcularFotos`, desde movimientos y cambios de estado |
| `fact.MovimientoEtapa` | 1,198 | `data/movimientos_etapa.csv` |
| `fact.Oportunidad` | 400 | `data/oportunidades.csv` |
| `fact.ServicioClienteMes` | 12,432 | `fact.usp_CalcularCartera`, desde contratos |

Además, `stg` guarda los CSV tal como llegan y `audit`, la bitácora de cargas, las huellas, los controles y las vistas `audit.vw_CifraControl` y `audit.vw_Patron`.

## 3. Archivos CSV

UTF-8 con BOM, con la coma como separador y fechas AAAA-MM-DD.

### `parametros.csv`

Parámetros fijos del caso. Una sola fila. Filas: 1.

| Columna | Descripción |
| --- | --- |
| `empresa` | Nombre de la empresa ficticia. |
| `fecha_corte` | Fecha en que se lee el funnel. |
| `inicio_periodo` | Primer día de los 24 meses del informe. |
| `inicio_saldo` | Primera creación posible de las ventas del saldo inicial. |
| `umbral_dias` | Días sin mover hasta los que una venta es vigente. |
| `plazo_meses` | Plazo del forecast creíble y de la conversión observada. |
| `muestra_minima` | Ventas distintas que necesita una etapa para usar su propia tasa. |
| `minimo_aprobadas` | Aprobadas que necesita un servicio para usar su propia mediana. |
| `cobertura_alta` | Cobertura por debajo de la cual la oportunidad es alta. |
| `cobertura_baja` | Cobertura por encima de la cual la oportunidad es baja. |

### `etapas.csv`

Las siete etapas. **Único lugar con las probabilidades.** Filas: 7.

| Columna | Descripción |
| --- | --- |
| `codigo` | A a G, en orden. |
| `nombre` | Nombre de la etapa. |
| `probabilidad` | Probabilidad declarada, como fracción. |
| `orden` | Posición en el funnel. |

### `estados.csv`

Los cuatro estados. Filas: 4.

| Columna | Descripción |
| --- | --- |
| `codigo` | PRO, STB, APR o REC. |
| `nombre` | Nombre del estado. |
| `peso` | Peso fijo en el forecast; vacío = usa la probabilidad de la etapa. |
| `orden` | Orden de lectura. |

### `segmentos.csv`

Los dos segmentos de clientes. Filas: 2.

| Columna | Descripción |
| --- | --- |
| `codigo` | LAB o DIS. |
| `nombre` | Nombre del segmento. |
| `orden` | Orden de lectura. |

### `servicios.csv`

Catálogo de servicios. Filas: 10.

| Columna | Descripción |
| --- | --- |
| `codigo` | S01 a S10. |
| `nombre` | Nombre general del servicio. |
| `valor_minimo` | Valor mensual usual más bajo, en S/. |
| `valor_maximo` | Valor mensual usual más alto, en S/. |
| `orden` | Orden de lectura. |

### `servicio_segmento.csv`

Qué servicio aplica a qué segmento. Filas: 20.

| Columna | Descripción |
| --- | --- |
| `servicio` | Código del servicio. |
| `segmento` | Código del segmento. |
| `aplica` | 1 = aplica; 0 = «No aplica». |

### `prioridades.csv`

Prioridad del cliente y su peso en el puntaje. Filas: 3.

| Columna | Descripción |
| --- | --- |
| `codigo` | ALT, MED o BAJ. |
| `nombre` | Alta, Media o Baja. |
| `peso` | Multiplica la brecha: 5, 2 o 1. |
| `orden` | Orden de lectura. |

### `motivos_perdida.csv`

Motivos de rechazo. Filas: 6.

| Columna | Descripción |
| --- | --- |
| `codigo` | M1 a M6. |
| `nombre` | Nombre del motivo. |
| `orden` | Orden de lectura. |

### `metas_cartera.csv`

Metas de los indicadores de cartera. Filas: 4.

| Columna | Descripción |
| --- | --- |
| `codigo` | Código del indicador; es el mismo de las cifras de control. |
| `nombre` | Nombre del indicador. |
| `meta` | Valor de la meta; los porcentajes, como fracción. |
| `orden` | Orden de lectura. |

### `ejecutivos.csv`

Ejecutivos inventados, más «Sin asignar». Filas: 7.

| Columna | Descripción |
| --- | --- |
| `codigo` | EJ-01 a EJ-06; EJ-00 = Sin asignar. |
| `nombre` | Nombre inventado. |

### `clientes.csv`

Clientes y contactos inventados. Filas: 60.

| Columna | Descripción |
| --- | --- |
| `codigo` | CL-01 a CL-60. |
| `nombre` | Nombre inventado. |
| `segmento` | Código del segmento. |
| `prioridad` | Valor del cliente para la empresa. No es lo mismo que «oportunidad». |
| `contacto` | Nombre inventado. |
| `contacto_cargo` | Área del contacto. |

### `oportunidades.csv`

Una fila por venta, con su registro en la fecha de corte. Filas: 400.

| Columna | Descripción |
| --- | --- |
| `codigo` | OP-001 a OP-400, en orden de creación. |
| `cliente` | Código del cliente. |
| `servicio` | Servicio ofrecido. |
| `ejecutivo` | Responsable; vacío = sin asignar. |
| `fecha_creacion` | Día en que entra al funnel; es también la fecha de la etapa A. |
| `valor_mensual` | Valor mensual en S/; vacío = sin valor. |
| `estado` | Estado en el corte. |
| `etapa` | Etapa más avanzada en el corte. |
| `motivo_perdida` | Solo en rechazadas. |
| `marca_sin_valor` | Marca técnica: el valor se quitó a propósito. |
| `marca_sin_responsable` | Marca técnica: el ejecutivo se quitó a propósito. |
| `marca_fuera_de_orden` | Marca técnica: se cruzaron las fechas de dos etapas seguidas. |
| `marca_fecha_futura` | Marca técnica: hay una fecha de etapa posterior al corte. |

### `movimientos_etapa.csv`

Una fila por venta y etapa registrada. Filas: 1,198.

| Columna | Descripción |
| --- | --- |
| `oportunidad` | Código de la venta. |
| `etapa` | Etapa a la que llegó. |
| `fecha` | Fecha registrada, aunque sea errónea. |

### `cambios_estado.csv`

Una fila por cambio de estado; la primera es la creación. Filas: 693.

| Columna | Descripción |
| --- | --- |
| `oportunidad` | Código de la venta. |
| `fecha` | Fecha del cambio. |
| `estado` | Estado nuevo. |

### `contratos.csv`

Una fila por servicio contratado. Filas: 101.

| Columna | Descripción |
| --- | --- |
| `codigo` | CT-001 en adelante. |
| `cliente` | Código del cliente. |
| `servicio` | Servicio contratado. |
| `oportunidad` | Venta que lo originó; vacío = cartera inicial. |
| `fecha_inicio` | Primer día de servicio. |
| `fecha_fin` | Último día de servicio, siempre fin de mes; vacío = activo en el corte. |
