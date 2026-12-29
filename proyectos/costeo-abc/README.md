# Andes Cargo S.A.C. — ¿Por qué una empresa que vende S/ 69 M pierde dinero?

Costeo por actividades (ABC) en **SQL Server** y **Power BI** que lleva el gasto contable hasta cada guía, cliente, canal,
ruta y agencia, para saber **dónde se gana, dónde se pierde y qué decidir**.

**Portafolio de Planeamiento Financiero · Costos · Control de Gestión.** La empresa es ficticia y los datos están anonimizados.

![Resumen del informe: venta, costo, utilidad y margen de 2025 y 2026](img/01_resumen.png)

## En un minuto

En 2025 y 2026 la empresa vendió **S/ 69.0 M**, costó **S/ 73.8 M** y perdió **S/ 4.8 M** (margen **−7.0 %**).

| Lo que muestran los datos | Cifra | Qué haría primero |
|---|---|---|
| La operación no cubre sus costos fijos | Contribución S/ 23.3 M frente a S/ 26.2 M de costo fijo | Fijar como meta el punto de equilibrio: S/ 77.4 M |
| La pérdida está en un canal | Transporte y Distribución: −S/ 3.9 M | Revisar tarifas por ruta, no de forma general |
| Un solo cliente pierde más que toda la empresa | Cliente 2777: −S/ 4.9 M | Renegociar su tarifa o su nivel de servicio |
| Nueve rutas grandes concentran la pérdida del canal | −S/ 7.4 M | Empezar por Malora → Malora y Yazeho → Malora |
| Hay costo que no genera venta | S/ 2.0 M de costo hundido | Asignarle un responsable y una meta |

Las cifras salen de [`docs/hallazgos.sql`](docs/hallazgos.sql) y cubren 2025 y 2026, igual que el informe.

## Hallazgos y recomendaciones

Cada hallazgo separa **lo que muestran los datos** de **lo que interpreto**. El modelo dice dónde está la pérdida; no prueba
por qué ocurre.

### 1. El margen negativo viene de la operación, no solo del costo hundido

| De la venta a la utilidad, 2025 + 2026 | S/ M | % de la venta |
|---|---:|---:|
| Venta | 69.0 | 100.0 % |
| − Costo variable | 45.7 | 66.2 % |
| **= Margen de contribución** | **23.3** | **33.8 %** |
| − Costo fijo | 26.2 | 37.9 % |
| **= Utilidad antes de costo hundido** | **−2.8** | **−4.1 %** |
| − Costo hundido | 2.0 | 2.8 % |
| **= Utilidad** | **−4.8** | **−7.0 %** |

- **Datos:** cada sol vendido deja 34 céntimos para cubrir costos fijos, y no alcanza. El punto de equilibrio es de
  **S/ 77.4 M**: faltan **S/ 8.4 M** de venta (**+12.2 %**). Sumando el costo hundido, sube a S/ 83.2 M.
- **Implicancia:** aun con costo hundido cero, la empresa perdería S/ 2.8 M.
- **Recomendación:** seguir cada mes la contribución y la distancia al equilibrio, no solo la venta.
- **Supuesto:** el costo mixto (transporte propio y operación de agencias) se reparte **40 % fijo y 60 % variable**. Es un
  criterio de gestión, no un dato. Con 20 % o 60 % fijo, la venta faltante sería 14.3 % o 10.6 %; la utilidad no cambia.

### 2. Transporte y Distribución genera el 80 % de la pérdida; Televentas gana

| Canal | Venta (S/ M) | Utilidad (S/ M) | Margen | Contribución |
|---|---:|---:|---:|---:|
| Transporte y Distribución | 43.6 | −3.9 | −8.8 % | 25.8 % |
| Agencias | 17.5 | −0.5 | −2.8 % | 47.8 % |
| Televentas | 7.7 | +1.4 | 18.2 % | 46.2 % |
| Costo hundido (sin venta) | — | −2.0 | — | — |

*Plataformas, Digital y Almacenaje suman S/ 0.2 M de venta: son demasiado chicos para sacar conclusiones.*

- **Datos:** Transporte y Distribución cobra S/ 0.828 por kg y cuesta S/ 0.902. Dos etapas suman el **55 % del costo** de
  la empresa: Troncales (32.6 %) y Recojo y Reparto (22.8 %).
- **Interpretación:** es un canal de mucho volumen y tarifa baja. Su contribución es positiva, así que cerrarlo empeoraría
  el resultado: sus costos fijos pasarían a los demás canales.
- **Recomendación:** corregir tarifas y costo de transporte dentro del canal, cliente por cliente y ruta por ruta.

### 3. Un cliente pierde S/ 4.9 M y ni siquiera cubre su costo variable

- **Datos:** el **Cliente 2777** aporta S/ 3.5 M de venta en Transporte y Distribución (8.1 % del canal) y cuesta S/ 8.4 M.
  Paga S/ 0.223 por kg y cuesta S/ 0.533. Su contribución es de **−S/ 2.6 M**, y su pérdida creció en 2026.
- **Implicancia:** con el supuesto 40/60 y en promedio, más carga en estas condiciones aumenta la pérdida.
- **Recomendación:** renegociar su tarifa o su nivel de servicio antes de aceptar más volumen.
- **Impacto estimado:** subir su tarifa **74 %** cubriría su costo variable (S/ 6.14 M ÷ S/ 3.53 M − 1) y mejoraría la utilidad en
  **S/ 2.6 M**: de −S/ 4.8 M a −S/ 2.2 M. Supone el mismo volumen, algo poco probable con un alza así; sirve para medir la
  brecha, no como pronóstico.
- **Cuidado:** dejar al cliente no ahorraría S/ 4.9 M. S/ 2.3 M son costos fijos que seguirían existiendo.

### 4. Nueve rutas grandes pierden S/ 7.4 M

![Página Rutas: resultado por cliente y costo por kg entre origen y destino](img/05_rutas.png)

| Ruta | Venta (S/ M) | Utilidad (S/ M) | Margen | Contribución (S/ M) |
|---|---:|---:|---:|---:|
| Malora → Malora (local) | 2.80 | −2.70 | −96.6 % | −1.22 |
| Yazeho → Malora | 1.65 | −1.95 | −118.2 % | −0.68 |
| Malora → Kavel | 1.76 | −0.82 | −46.5 % | −0.40 |
| Malora → Nuyacor | 3.82 | −0.70 | −18.3 % | +0.24 |
| Malora → Vabel | 1.28 | −0.61 | −47.3 % | −0.03 |

- **Datos:** de las 18 rutas del canal con venta de S/ 500 mil o más, 9 ganan S/ 3.8 M y 9 pierden S/ 7.4 M. Este hallazgo
  se cruza con el anterior: el Cliente 2777 explica S/ 1.8 M de los S/ 2.7 M que pierde Malora → Malora.
- **Interpretación:** las rutas con contribución negativa necesitan otra tarifa o menos costo variable. Malora → Nuyacor sí
  contribuye: ahí ayuda más llenar la capacidad.
- **Recomendación:** fijar una tarifa mínima por ruta, con el punto de equilibrio por kg que ya calcula el informe.
- **Cuidado:** otras 688 rutas venden menos de S/ 50 mil cada una. Sus márgenes extremos no se usan para concluir.

### 5. En Agencias, la ganancia de 12 locales se pierde en otros

- **Datos:** de las 24 agencias con venta de S/ 200 mil o más, 12 ganan S/ 3.0 M y 12 pierden S/ 2.6 M. Las de mayor pérdida son
  **Agencia Malora 16** (−S/ 0.79 M, margen −39.0 %) y **Agencia Nalipe** (−S/ 0.66 M; vende S/ 0.21 M y cuesta S/ 0.87 M).
- **Interpretación:** no son el mismo caso. Malora 16 deja contribución positiva (S/ 0.22 M) y no cubre su costo fijo; Nalipe
  tiene contribución negativa (−S/ 0.37 M).
- **Recomendación:** en Malora 16, revisar el costo fijo o subir la venta. En Nalipe, evaluar si se atiende de otra forma.
- **Cuidado:** otras 61 agencias chicas pierden S/ 1.1 M en conjunto. Conviene verlas como grupo, no una por una.

### 6. En 2026 se movió más carga por casi la misma venta

- **Datos:** los kilos facturados subieron **16.4 %** y la venta solo **0.3 %**. La tarifa promedio bajó 13.8 % (de S/ 1.102 a
  S/ 0.949 por kg) y el costo por kg, 12.7 %. El margen pasó de −6.3 % a −7.6 %.
- **Interpretación:** crecer en volumen no acercó al equilibrio. El promedio mezcla canales, clientes y rutas, así que la caída no
  prueba una rebaja de precios.
- **Recomendación:** separar el efecto precio, volumen y mezcla antes de fijar metas comerciales por kilos.

### Costo hundido: S/ 2.0 M

Es el 2.7 % del costo y equivale al 41 % de la pérdida. CH Troncal pesa 39.2 % y Equipos Inactivos, 16.0 %; este último subió de
S/ 125 mil a S/ 189 mil. Recomiendo informarlo aparte y asignarle un responsable, sin cargarlo a la tarifa de los clientes.

## El informe

| Página | Pregunta que responde |
|---|---|
| [Resumen](img/01_resumen.png) | ¿Cómo evolucionan venta, costo y margen? |
| [Canal Venta](img/02_canal_venta.png) | ¿Qué canal gana y cuál pierde? |
| [Costo por Kilo](img/03_costo_kilo.png) | ¿La tarifa cubre el costo de cada kilo? |
| [Transporte y Distribución](img/04_transporte.png) | ¿Qué clientes y etapas explican el resultado del canal? |
| [Rutas](img/05_rutas.png) | ¿Qué rutas pierden dinero? |
| [Agencias](img/06_agencias.png) | ¿Qué agencias son rentables? |
| [Procesos](img/07_procesos.png) | ¿Qué etapas y procesos concentran el costo? |
| [Metodología ABC](img/08_metodologia.png) | ¿Cómo se reparte el costo y qué tan confiable es? |

<details>
<summary><b>Ver las capturas</b></summary>

![Canal Venta](img/02_canal_venta.png)
![Costo por Kilo](img/03_costo_kilo.png)
![Transporte y Distribución](img/04_transporte.png)
![Agencias](img/06_agencias.png)
![Procesos](img/07_procesos.png)
![Metodología ABC](img/08_metodologia.png)

</details>

## ¿Se puede confiar en las cifras?

El resultado se compara, por mes y código de actividad, con una referencia independiente del motor de reparto:

| Resultado (mes × código) | Pares |
|---|---:|
| OK (diferencia de hasta 5 %) | 1 194 |
| Por revisar | 3 |
| Por revisar, causa conocida | 21 |
| Error (más de 10 % sin explicación) | 0 |
| **Total** | **1 218** |

- **98.0 % OK**; 99.7 % sin contar los casos de causa conocida.
- **El costo se conserva:** lo repartido es igual al gasto de origen. La mayor diferencia es 0.21 %, por redondeo, en una sola
  regla (R29).

**Limitaciones conocidas**

- El reparto entre TR-001 (troncal) y CH-009 (intercompany) es aproximado; la suma de ambos es exacta.
- Algunos meses con gasto neto pequeño, sobre todo en AL-010, se apartan más de 5 % de la referencia.
- Parte de los registros no tiene cliente o localidad. Se conservan como «No asignado».
- Enero de 2027 tiene venta y todavía no tiene costo. Queda fuera del análisis.

Detalle en [conciliación](docs/conciliacion.md) y [limitaciones](docs/limitaciones.md).

## Cómo funciona

```mermaid
flowchart LR
  A["Gasto contable y operación (CSV)"] --> B["Pool mensual por regla"]
  B --> C["Actividad ABC"]
  C --> D["Documento (serie-número)"]
  D --> E["Cliente, canal, agencia y ruta"]
  E --> F["Vistas rpt y Power BI"]
```

1. El gasto por centro de costo se agrupa en **pools** mensuales.
2. Cada pool se reparte con un **driver**: peso, venta, dedicación del personal o costo directo de la guía. Son
   [40 reglas](docs/reglas_reparto.md): una de ingresos y 39 de costos.
3. El costo llega a cada documento y, desde ahí, a cliente, canal, agencia y ruta.

| Capa SQL | Contenido |
|---|---|
| `stg` | Copia de los CSV |
| `cfg` | Reglas de reparto, configurables sin tocar el código |
| `dw` | Modelo estrella y procedimientos: 40 millones de filas a nivel de documento |
| `rpt` | Vistas para Power BI: 2.7 millones de filas mensuales |
| `ctl` | Controles de conservación, conciliación y calidad |

| Medida clave | Definición |
|---|---|
| Margen de contribución | Venta − costo variable |
| Costo fijo | Actividades fijas + 40 % del costo mixto |
| Punto de equilibrio | Costo fijo ÷ (contribución ÷ venta); no incluye el costo hundido |
| Costo por kg | Costo total ÷ kilos facturados |

Columnas y tablas de origen: [diccionario de datos](docs/diccionario_datos.md).

## Cómo reproducirlo

### Solo el informe, sin SQL Server

1. Descomprime `costeo-abc-datos.zip`: trae las tablas mensuales del modelo en CSV.
2. Abre la plantilla `.pbit`, escribe la carpeta de los CSV en `CarpetaDatos` y pulsa **Cargar**.

La variante que lee CSV está en `plantilla_csv/` y se genera con `scripts/crear_plantilla_csv.py`. El tablero web sale de
`scripts/exportar_web.py`. Los dos scripts solo leen la base y solo exportan agregados mensuales.

### La base completa

> **Los CSV de entrada (`data/`) no se publican en el portafolio web**, porque tienen detalle por documento. Sin ellos, el
> código SQL sirve para leer el método, pero no se puede reconstruir la base.

**Requisitos:** Windows, SQL Server local (`localhost`, autenticación de Windows), `sqlcmd` y Power BI Desktop. Probado con SQL
Server 2025 y Power BI Desktop de octubre de 2026.

1. Reconstruye la base desde cero. Tarda **unos 11 minutos**, de los que el reparto toma cerca de 8.

   > Este comando **borra** la base `CostosABC_Portafolio` si ya existe. Antes pide escribir su nombre;
   > `-SinPreguntar` omite la pregunta.

   ```powershell
   powershell -ExecutionPolicy Bypass -File sql/run_all.ps1 -DesdeCero
   ```

2. Abre [`powerbi/CostosABC.pbip`](powerbi/CostosABC.pbip) en Power BI Desktop y pulsa **Actualizar**.
3. Comprueba las cifras de este README (menos de un minuto):

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File tools/q.ps1 -Archivo docs/hallazgos.sql -MaxFilas 200
   ```

En el proyecto original, los datos vienen comprimidos en `data/anon_zip/` y [`sql/run_all.ps1`](sql/run_all.ps1) los extrae solo.

## Sobre los datos

Andes Cargo S.A.C. es una empresa ficticia. Los datos están anonimizados y se usan solo con fines demostrativos: los montos no
describen a ninguna empresa real.
