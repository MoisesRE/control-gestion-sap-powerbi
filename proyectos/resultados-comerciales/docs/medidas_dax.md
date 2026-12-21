# Medidas DAX

Modelo nuevo (tablas): `Fecha`, `Cliente`, `Canal de Venta`, `Agencia`, `Ejecutivo`,
`Cuenta Contable`, `Venta Contable`, `Venta Producción`, `Presupuesto Venta`,
`Pipeline Comercial`, `Parámetros`, `_Medidas`.

Reglas aplicadas (correcciones frente al original):
- Días laborables con `Fecha[es_laborable] = TRUE()` (no texto "domingo"/feriado).
- La fecha "hoy" de la proyección es `MIN(MAX(Fecha[fecha]), [Fecha Corte])`.
- Porcentajes sin presupuesto devuelven `BLANK()`.
- `DIVIDE`, variables; sin `FILTER(ALL(tabla))` cuando basta un filtro de columna.

| Nueva medida | Original | Propósito |
|---|---|---|
| Venta Contable | `1_Venta_Contable` | Venta contabilizada (S/). |
| Venta Producción | `1_Venta_Produccion` | Venta emitida (S/). |
| Venta Presupuesto | `1_Venta_Forecast` | Presupuesto de venta (S/). |
| Desvío Contable vs Presupuesto | `Dife_Venta_Acum` | Contable − Presupuesto. |
| Producción por Contabilizar | `Dife_Prod_Venta` | Producción − Contable. |
| % Cumplimiento Contable | `%_Cumplimiento_Cont` | Venta contable ÷ presupuesto. |
| % Cumplimiento Producción | `%_Cumplimiento_Prod` | Venta producción ÷ presupuesto. |
| Proyección Cierre Contable | `1_Ventas_Proye_Conta` | Real + ritmo diario × días restantes. |
| Proyección Cierre Producción | `1_Ventas_Proyec_Prod` | Ídem para producción. |
| % Cierre Proyectado Contable | `%_Cierre_Contable` | Proyección ÷ presupuesto. |
| Presupuesto a la Fecha | `1_Venta_Timing_Presup` | Presupuesto diario × días transcurridos. |
| Venta Diaria Promedio | `1_Ventas_por_dia` | Venta real ÷ días laborables transcurridos. |
| Presupuesto Diario | `1_Ventas_por_dia_pres` | Presupuesto del mes ÷ días laborables del mes. |
| % Participación Producción | `%_Produccion` | Canal ÷ total producción. |
| % Participación Contable | `%_Contable` | Canal ÷ total contable. |
| Peso Facturado (kg) | `1_Peso_Contable` | Peso contabilizado (kg). |
| Tarifa Promedio (S/kg) | `T_Tarifa_Contable` | Venta contable ÷ peso. |

## Medidas de apoyo

```dax
Fecha Corte = COALESCE(MAX('Parámetros'[fecha_corte]), DATE(2026, 11, 14))  -- lee rpt.vw_parametros

Texto Fecha Corte = "Datos al " & FORMAT([Fecha Corte], "dd/mm/yyyy")

Días Laborables Transcurridos =
VAR _corte = [Fecha Corte]
RETURN
CALCULATE(
    COUNTROWS(Fecha),
    Fecha[es_laborable] = TRUE(),
    Fecha[fecha] <= _corte
)

Días Laborables Mes =
CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE())

% Avance del Mes =
DIVIDE([Días Laborables Transcurridos], [Días Laborables Mes])
```

## Medidas principales (DAX)

```dax
Venta Contable =
COALESCE(SUM('Venta Contable'[venta_contable]), 0)

Venta Producción =
COALESCE(SUM('Venta Producción'[venta_produccion]), 0)

Venta Presupuesto =
COALESCE(SUM('Presupuesto Venta'[monto_presupuesto]), 0)

Desvío Contable vs Presupuesto =
[Venta Contable] - [Venta Presupuesto]

Producción por Contabilizar =
[Venta Producción] - [Venta Contable]

% Cumplimiento Contable =
VAR _pres = [Venta Presupuesto]
RETURN IF(_pres = 0, BLANK(), DIVIDE([Venta Contable], _pres))

% Cumplimiento Producción =
VAR _pres = [Venta Presupuesto]
RETURN IF(_pres = 0, BLANK(), DIVIDE([Venta Producción], _pres))

Venta Diaria Promedio =
VAR _inicio = MIN(Fecha[fecha])
VAR _fin = MIN(MAX(Fecha[fecha]), [Fecha Corte])
VAR _dias =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(),
        Fecha[fecha] >= _inicio, Fecha[fecha] <= _fin)
RETURN DIVIDE([Venta Contable], _dias)

Presupuesto Diario =
VAR _mes = MAX(Fecha[anio_mes])
VAR _dias = CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE())
RETURN DIVIDE([Venta Presupuesto], _dias)

Proyección Cierre Contable =
VAR _inicio = MIN(Fecha[fecha])
VAR _fin = MIN(MAX(Fecha[fecha]), [Fecha Corte])
VAR _dias_trans =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(),
        Fecha[fecha] >= _inicio, Fecha[fecha] <= _fin)
VAR _ultimo = EOMONTH(_fin, 0)
VAR _dias_rest =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(),
        Fecha[fecha] > _fin, Fecha[fecha] <= _ultimo)
VAR _real = [Venta Contable]
VAR _ritmo = DIVIDE(_real, _dias_trans)
RETURN COALESCE(_real + _ritmo * _dias_rest, 0)

Proyección Cierre Producción =
VAR _inicio = MIN(Fecha[fecha])
VAR _fin = MIN(MAX(Fecha[fecha]), [Fecha Corte])
VAR _dias_trans =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(),
        Fecha[fecha] >= _inicio, Fecha[fecha] <= _fin)
VAR _ultimo = EOMONTH(_fin, 0)
VAR _dias_rest =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(),
        Fecha[fecha] > _fin, Fecha[fecha] <= _ultimo)
VAR _real = [Venta Producción]
VAR _ritmo = DIVIDE(_real, _dias_trans)
RETURN COALESCE(_real + _ritmo * _dias_rest, 0)

% Cierre Proyectado Contable =
VAR _pres = [Venta Presupuesto]
RETURN IF(_pres = 0, BLANK(), DIVIDE([Proyección Cierre Contable], _pres))

Presupuesto a la Fecha =
VAR _corte = MIN(MAX(Fecha[fecha]), [Fecha Corte])
VAR _dias_trans =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE(), Fecha[fecha] <= _corte)
VAR _dias_mes =
    CALCULATE(COUNTROWS(Fecha), Fecha[es_laborable] = TRUE())
RETURN DIVIDE([Venta Presupuesto], _dias_mes) * _dias_trans

% Participación Producción =
DIVIDE([Venta Producción], CALCULATE([Venta Producción], ALLSELECTED('Venta Producción')))

% Participación Contable =
DIVIDE([Venta Contable], CALCULATE([Venta Contable], ALLSELECTED('Venta Contable')))

Peso Facturado (kg) =
COALESCE(SUM('Venta Contable'[peso_kg]), 0)

Tarifa Promedio (S/kg) =
VAR _peso = [Peso Facturado (kg)]
RETURN IF(_peso = 0, BLANK(), DIVIDE([Venta Contable], _peso))
```

## Medidas del rediseño financiero (diciembre 2026)

Todas viven en `_Medidas`, con carpeta, formato y descripción. Los acumulados (YTD)
se cortan en la **fecha de corte** (`[Fecha Corte]`), y el año anterior usa la misma
ventana desplazada 12 meses, para comparar periodos homogéneos.

### Inteligencia de tiempo

| Medida | Formato | Descripción |
|---|---|---|
| `Venta Contable YTD` | `\S\/\ #,0` | Venta contable acumulada del 1 de enero hasta el fin del periodo filtrado, con tope en la fecha de corte. |
| `Venta Contable YTD AA` | `\S\/\ #,0` | Venta contable acumulada del mismo periodo del año anterior (misma fecha de tope). |
| `Venta Contable AA` | `\S\/\ #,0` | Venta contable del mismo periodo del año anterior, con tope en la fecha de corte. |
| `Presupuesto YTD` | `\S\/\ #,0` | Presupuesto acumulado al cierre del periodo; el mes de corte se prorratea por días laborables transcurridos. |

### Desempeño vs presupuesto

| Medida | Formato | Descripción |
|---|---|---|
| `Desvío YTD vs Presupuesto` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | Venta contable YTD menos presupuesto YTD. |
| `% Cumplimiento YTD` | `0.0 %` | Venta contable YTD / presupuesto YTD. |
| `% Desvío YTD vs Presupuesto` | `+0.0 %;-0.0 %;0.0 %` | Desvío YTD como porcentaje del presupuesto YTD. |
| `Var YTD vs AA` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | Venta contable YTD menos la del año anterior. |
| `% Var YTD vs AA` | `+0.0 %;-0.0 %;0.0 %` | Crecimiento de la venta contable YTD frente al año anterior. |
| `% Cumplimiento a la Fecha` | `0.0 %` | Venta contable / presupuesto prorrateado a la fecha de corte. |
| `Presupuesto Anual` | `\S\/\ #,0` | Presupuesto del año de la fecha de corte (12 meses). |

### Cierre del mes

| Medida | Formato | Descripción |
|---|---|---|
| `Venta Contable Mes Corte` | `\S\/\ #,0` | Venta contable del mes de la fecha de corte. |
| `Presupuesto Mes Corte` | `\S\/\ #,0` | Presupuesto completo del mes de la fecha de corte. |
| `Proyección Cierre Mes Corte` | `\S\/\ #,0` | Proyección de cierre contable del mes de la fecha de corte. |
| `% Cierre Proyectado Mes Corte` | `0.0 %` | Proyección de cierre del mes de corte / presupuesto del mes. |
| `Desvío Proyectado Cierre` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | Proyección de cierre contable menos presupuesto del periodo. |
| `Forecast Cierre Año` | `\S\/\ #,0` | Real YTD a la fecha de corte + lo que falta proyectar del mes de corte + presupuesto de los meses restantes del año. |
| `% Forecast vs Presupuesto Anual` | `0.0 %` | Forecast de cierre de año / presupuesto anual. |

### Conciliación

| Medida | Formato | Descripción |
|---|---|---|
| `Backlog por Contabilizar` | `\S\/\ #,0` | Venta de producción emitida que aún no está contabilizada. |
| `Documentos por Contabilizar` | `#,0` | Número de documentos de producción pendientes de contabilizar. |
| `Venta Producción Contabilizada` | `\S\/\ #,0` | Venta de producción que ya fue contabilizada. |
| `Días Promedio para Contabilizar` | `0.0` | Promedio de días entre la emisión y la contabilización (documentos contabilizados). |
| `% Contabilizado en 7 Días` | `0.0 %` | Parte de la venta contabilizada que se registró en 7 días o menos. |

### Precio-volumen-mix

| Medida | Formato | Descripción |
|---|---|---|
| `Peso YTD` | `#,0` | Kilos facturados acumulados del año, con tope en la fecha de corte. |
| `Peso YTD AA` | `#,0` | Kilos facturados acumulados del mismo periodo del año anterior. |
| `Tarifa YTD` | `0.00` | Venta contable YTD / kilos YTD (S/ por kg). |
| `Tarifa YTD AA` | `0.00` | Tarifa del mismo periodo del año anterior (S/ por kg). |
| `% Var Tarifa vs AA` | `+0.0 %;-0.0 %;0.0 %` | Variación de la tarifa promedio frente al año anterior. |
| `% Var Peso vs AA` | `+0.0 %;-0.0 %;0.0 %` | Variación de los kilos facturados frente al año anterior. |
| `PVM Venta a Tarifa AA` | `\S\/\ #,0` | Kilos actuales de cada cliente valorizados a su tarifa del año anterior (tarifa media si el cliente es nuevo). Base para separar mix y precio. |
| `PVM Efecto Volumen` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | (Kilos actuales - kilos año anterior) x tarifa media del año anterior. |
| `PVM Efecto Mix` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | Efecto de la composición de clientes: kilos actuales a tarifa propia del AA menos kilos actuales a tarifa media del AA. |
| `PVM Efecto Precio` | `+\S\/\ #,0;-\S\/\ #,0;\S\/\ 0` | Efecto de la variación de tarifas por cliente: venta actual menos kilos actuales a tarifa del AA. |
| `PVM Valor` | `\S\/\ #,0` | Valor de cada barra de la cascada PVM según la tabla Componente PVM. Venta AA + volumen + mix + precio = venta YTD. |

### Pareto

| Medida | Formato | Descripción |
|---|---|---|
| `% Acumulado Pareto` | `0.0 %` | Participación acumulada de la venta YTD ordenando los clientes de mayor a menor. |
| `Clase ABC` | `texto` | A: clientes hasta el 80 % acumulado; B: hasta el 95 %; C: resto. |
| `Clientes con Venta YTD` | `#,0` | Clientes con venta contable YTD positiva. |
| `Clientes Clase A` | `#,0` | Número de clientes que explican el 80 % de la venta YTD. |
| `% Clientes Clase A` | `0.0 %` | Clientes clase A / clientes con venta YTD. |

### Pipeline

| Medida | Formato | Descripción |
|---|---|---|
| `Pipeline Bruto` | `\S\/\ #,0` | Monto mensual proyectado de los leads (sin ponderar). |
| `Pipeline Ponderado` | `\S\/\ #,0` | Monto mensual proyectado x probabilidad de avance del lead. |
| `Pipeline Abierto Ponderado` | `\S\/\ #,0` | Pipeline ponderado sin leads ganados ni perdidos. |
| `Leads Abiertos` | `#,0` | Leads que no están ganados ni perdidos. |
| `% Tasa de Cierre` | `0.0 %` | Leads ganados / (ganados + perdidos). |

### Formato

| Medida | Formato | Descripción |
|---|---|---|
| `Color % Cumplimiento YTD` | `texto` | Color del semáforo: verde >= 100 %, ámbar 95-100 %, rojo < 95 %. |
| `Color % Cierre Proyectado` | `texto` | Semáforo de la proyección de cierre vs presupuesto del mes. |
| `Color % Cierre Proyectado Mes Corte` | `texto` | Semáforo de la proyección del mes de corte. |
| `Color % Cumplimiento a la Fecha` | `texto` | Semáforo del cumplimiento contra el presupuesto prorrateado. |
| `Color % Forecast Anual` | `texto` | Semáforo del forecast de cierre de año. |
| `Color Desvío YTD` | `texto` | Verde si la variación es positiva, rojo si es negativa. |
| `Color Var YTD vs AA` | `texto` | Verde si la variación es positiva, rojo si es negativa. |
| `Color Var Tarifa` | `texto` | Verde si la variación es positiva, rojo si es negativa. |
| `Color Var Peso` | `texto` | Verde si la variación es positiva, rojo si es negativa. |
| `Color Desvío Proyectado` | `texto` | Verde si la variación es positiva, rojo si es negativa. |
| `Texto Var vs Ppto YTD` | `texto` | Texto de variación YTD frente al presupuesto. |
| `Texto Var vs AA YTD` | `texto` | Texto de variación YTD frente al año anterior. |
| `Texto Var Tarifa vs AA` | `texto` | Texto de variación de tarifa. |
| `Texto Var Peso vs AA` | `texto` | Texto de variación de kilos. |
| `Texto Proyección vs Ppto Mes` | `texto` | Texto de la proyección del mes de corte frente a su presupuesto. |
| `Texto Forecast vs Ppto Anual` | `texto` | Texto del forecast anual frente al presupuesto. |
| `Texto Proyección vs Ppto` | `texto` | Texto de la proyección de cierre frente al presupuesto del periodo. |
| `Texto Desvío YTD` | `texto` | Desvío YTD en millones de soles, con signo. |
| `Texto Cumplimiento a la Fecha` | `texto` | Texto del cumplimiento contra el presupuesto prorrateado. |
| `Texto Ritmo Diario` | `texto` | Compara la venta diaria con el presupuesto diario. |
| `Color Ritmo Diario` | `texto` | Verde si el ritmo diario supera el presupuesto diario. |
| `Texto Días Laborables` | `texto` | "x de y días laborables" del periodo. |
| `Texto Contabilizado 7 Días` | `texto` | Texto del porcentaje contabilizado en 7 días. |
| `Texto Backlog Documentos` | `texto` | Número de documentos pendientes. |
| `Texto Clientes Clase A` | `texto` | Porcentaje de la cartera que representan los clientes clase A. |
| `Texto Tasa de Cierre` | `texto` | Texto de la tasa de cierre. |
| `Texto Pipeline Ponderado` | `texto` | Peso del pipeline ponderado sobre el bruto. |
| `Texto Título Fecha` | `0` | Texto de cabecera con la fecha de corte. |

### DAX clave

```DAX
-- Presupuesto acumulado al cierre del periodo (mes de corte prorrateado)
Presupuesto YTD =
VAR _corte = [Fecha Corte]
VAR _fin = MIN(MAX(Fecha[fecha]), _corte)
VAR _ini = DATE(YEAR(_fin), 1, 1)
RETURN IF(MIN(Fecha[fecha]) > _corte, BLANK(),
    CALCULATE(SUMX(VALUES(Fecha[id_mes]), [Presupuesto a la Fecha]),
              DATESBETWEEN(Fecha[fecha], _ini, EOMONTH(_fin, 0))))

-- Precio-volumen-mix (kilos × S/ por kg), mix por cliente
PVM Venta a Tarifa AA =
VAR _t0 = [Tarifa YTD AA]
RETURN SUMX(VALUES(Cliente[cliente_key]), [Peso YTD] * COALESCE([Tarifa YTD AA], _t0))
PVM Efecto Volumen = ([Peso YTD] - [Peso YTD AA]) * [Tarifa YTD AA]
PVM Efecto Mix     = [PVM Venta a Tarifa AA] - [Peso YTD] * [Tarifa YTD AA]
PVM Efecto Precio  = [Venta Contable YTD] - [PVM Venta a Tarifa AA]
-- Venta AA + volumen + mix + precio = Venta Contable YTD

-- Pareto: participación acumulada ordenando clientes de mayor a menor
% Acumulado Pareto =
VAR _v = [Venta Contable YTD]
VAR _t = ADDCOLUMNS(ALLSELECTED(Cliente[cliente_nombre]), "@v", [Venta Contable YTD])
RETURN IF(ISBLANK(_v) || _v <= 0, BLANK(),
    DIVIDE(SUMX(FILTER(_t, [@v] >= _v), [@v]), SUMX(_t, [@v])))
```

### Objetos auxiliares del modelo

| Objeto | Tipo | Uso |
|---|---|---|
| `Fecha[es_mes_corte]` | Columna calculada | Filtro de página de **Cierre del mes** y medidas `* Mes Corte`. |
| `Venta Producción[dias_antiguedad]` | Columna calculada | Contabilizado: días emisión → registro; pendiente: días hasta la fecha de corte. |
| `Venta Producción[tramo_antiguedad]` / `[orden_tramo]` | Columnas calculadas | Tramos 0-7, 8-15, 16-30, 31-60, más de 60 días. |
| `Componente PVM` | Tabla calculada (desconectada) | Categorías de la cascada PVM. |
