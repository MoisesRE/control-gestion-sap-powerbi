# Funnel de ventas: cuánto del forecast es creíble · SQL Server + Power BI

**¿Cuánto del forecast de ventas es creíble, dónde se traba la venta y a qué clientes actuales conviene ofrecer más servicios?** Este proyecto lo responde con una base en SQL Server, un informe de Power BI de cuatro páginas y un tablero web.

Vitarenor es una empresa ficticia que vende servicios a laboratorios y a empresas de dispositivos médicos en el Perú. **Todos los datos son simulados:** clientes, contactos, ejecutivos, montos y fechas son inventados.

**[Ver el caso con su tablero interactivo](https://moisesre.github.io/control-gestion-sap-powerbi/proyectos/funnel-de-ventas/)**

## La idea

El comité recibe un **forecast declarado**: el valor de cada venta abierta por la probabilidad de su etapa. Ese número incluye ventas que no se mueven hace meses y confía en probabilidades que nadie ha medido. El **forecast creíble** lo corrige en dos pasos, sin descontar dos veces lo mismo:

1. **Quita lo estancado:** ventas con más de 90 días sin cambiar de etapa.
2. **Cambia la probabilidad declarada por la conversión observada:** qué parte de las ventas vigentes de cada etapa se aprobó de verdad en los 12 meses siguientes, medida en 12 fotos de fin de mes.

Las reglas completas están en [supuestos.md](docs/supuestos.md).

## Cifras de control al 30 de noviembre de 2026

Son la referencia para el informe y la web. Las 123 cifras, con toda su precisión, están en [cifras_control.csv](docs/cifras_control.csv) y en la vista `audit.vw_CifraControl`. Este bloque lo escribe `scripts/ejecutar_todo.py`: no se edita a mano.

<!-- cifras -->

### Forecast

| Cifra | Total | Sin la venta más grande |
| --- | ---: | ---: |
| **Forecast declarado** | **S/ 10,448,040** | S/ 7,298,040 |
| − Estancado | S/ −2,012,820 |  |
| ± Ajuste por conversión | S/ −1,820,951 |  |
| **Forecast creíble** | **S/ 6,614,269** | S/ 4,367,757 |
| Creíble / declarado | 63.3 % | 59.8 % |
| Faltante (declarado − creíble) | S/ 3,833,771 |  |

**Concentración.** La venta OP-305 vale S/ 4,200,000 al año. Aporta S/ 3,150,000 al declarado (30.1 %) y S/ 2,246,512 al creíble (34.0 %).

### Estado de las ventas

| Cifra | Valor | Cifra | Valor |
| --- | ---: | --- | ---: |
| En proceso | 139 | Tasa de cierre | 40.4 % |
| · vigentes | 87 | Tasa de cierre con pausadas | 26.4 % |
| · estancadas | 52 (37.4 %) | Ganado, valor anual | S/ 13,090,800 |
| · sin valor | 17 (12.2 %) | Ganado en los últimos 12 meses | S/ 6,975,600 |
| · sin responsable | 14 (10.1 %) | Declarado sin responsable | S/ 1,285,260 |
| Stand-by | 90 (22.5 % del total) | Creíble sin responsable | S/ 758,753 |
| Aprobadas | 69 | Aprobadas que se quedaron en A o B | 13 (18.8 %) |
| Rechazadas | 102 | Ventas con fechas fuera de orden | 16 (4.0 %) |

### Funnel y conversión observada

| Etapa | Llegaron | Pasan a la siguiente | Mediana de días | Probabilidad declarada | Conversión observada | Casos | Ventas distintas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Exploración | 400 | 66.0 % | 33 | 10.0 % | 16.8 % | 40 de 238 | 142 |
| B · Levantamiento | 264 | 67.8 % | 34 | 20.0 % | 23.1 % | 34 de 147 | 90 |
| C · Propuesta | 179 | 73.7 % | 33 | 35.0 % | 27.8 % | 27 de 97 | 56 |
| D · En revisión | 132 | 73.5 % | 29.5 | 55.0 % | 37.3 % | 28 de 75 | 49 |
| E · Negociación | 97 | 71.1 % | 26 | 75.0 % | 53.5 % | 23 de 43 | 29 |
| F · Cierre | 69 | 76.8 % | 50 | 90.0 % | 66.7 % | 20 de 30 | 22 |
| G · Inicio de servicio | 53 | – | – | 100.0 % | – | – | – |

### Cartera de servicios

| Indicador | Total | Laboratorios | Dispositivos y diagnóstico | Meta |
| --- | ---: | ---: | ---: | ---: |
| Clientes en cartera | 60 | 38 | 22 | – |
| Clientes activos | 46 | 31 | 15 | – |
| Servicios brindados | 76 | 58 | 18 | – |
| Servicios aplicables | 518 | 342 | 176 | – |
| Brecha | 442 | 284 | 158 | – |
| Servicios por cliente | 1.65 | 1.87 | 1.20 | 2.00 |
| Cobertura | 14.7 % | 17.0 % | 10.2 % | 40.0 % |
| Multiservicio | 31.7 % | 42.1 % | 13.6 % | 55.0 % |
| Tres o más servicios | 11.7 % | 18.4 % | 0.0 % | 30.0 % |

**Potencial de la cartera.** 153 servicios por ofrecer a clientes activos valen S/ 4,803,731, el 125.3 % del faltante. Por nivel de oportunidad hay 50 clientes en alta, 9 en media y 1 en baja.

**Contraste histórico.** Al 30 de noviembre de 2025 había 93 ventas En proceso. El declarado era S/ 4,520,100 y el creíble, S/ 2,747,013. En los 12 meses siguientes se aprobaron S/ 3,128,400: el declarado quedó 44.5 % por encima y el creíble, 12.2 % por debajo. Es un control de coherencia, no una prueba independiente: las tasas salen del mismo periodo.

<!-- /cifras -->

## Cómo se construye

```mermaid
flowchart LR
    A["generar_datos.py<br/>15 CSV simulados"] --> B["SQL Server<br/>stg → dim y fact"]
    B --> C["Cálculos<br/>fotos, cartera, conversión"]
    C --> D["Vistas rpt"]
    D --> E["Cifras de control"]
    A --> F["recalcular.py<br/>segundo camino"]
    F -.->|"deben coincidir"| E
```

Requisitos: Windows, SQL Server 2022 o posterior en `localhost` con autenticación de Windows, `sqlcmd`, un controlador ODBC 17 o 18 y Python con `numpy` y `pyodbc`.

```powershell
python scripts/ejecutar_todo.py
```

| Opción | Qué hace |
| --- | --- |
| (ninguna) | Genera los CSV, vuelve a crear las tablas, carga dos veces, valida y escribe los documentos |
| `--recrear` | Lo mismo, pero antes elimina la base y la crea de nuevo |
| `--prueba` | Reconstruye todo dos veces desde cero y compara tablas y CSV |

Si la base `FunnelVentas_Portafolio` ya existe, pide escribir su nombre antes de borrar nada. Si existe una base con ese nombre que no es de este proyecto, se detiene.

| Carpeta | Contenido |
| --- | --- |
| `scripts/` | `catalogo.py` (nombres y parámetros), `generar_datos.py`, `recalcular.py`, `documentar.py` y `ejecutar_todo.py` |
| `sql/` | Diez scripts numerados y uno para eliminar la base |
| `data/` | Los CSV simulados |
| `docs/` | Supuestos, diccionario de datos, modelo, medidas, validación y cifras de control |
| `powerbi/` | Proyecto PBIP: modelo semántico e informe de cuatro páginas |
| `plantilla_csv/` | El mismo informe leyendo CSV, sin SQL Server, con su [guía de uso](plantilla_csv/COMO_USAR.md) |

## Informe de Power BI

`powerbi/FunnelVentas.pbip` tiene cuatro páginas: Forecast, Funnel, Riesgo y Cartera. Lee solo las vistas `rpt` y calcula en DAX el forecast, la concentración, el funnel y la cartera. Las tasas de cada etapa se leen de su tabla: ninguna medida las escribe.

| Documento o script | Para qué sirve |
| --- | --- |
| [modelo_datos.md](docs/modelo_datos.md) | Tablas, relaciones y decisiones del modelo |
| [medidas.md](docs/medidas.md) | Reglas y catálogo de medidas |
| [validacion_dax.md](docs/validacion_dax.md) | Contraste de las medidas con SQL; lo escribe `scripts/validar_dax.py`, que usa `consulta_dax.ps1` |
| `scripts/crear_plantilla_csv.py` | Vuelve a crear la variante que lee CSV |
| `scripts/exportar_web.py` | Genera los datos del tablero web; con `--comprobar`, los contrasta con la base |

### Sin SQL Server

`plantilla_csv/FunnelVentas_CSV.pbip` es el mismo informe, pero lee 15 CSV. Descárgalos en [funnel-de-ventas-datos.zip](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/funnel-de-ventas-v1/funnel-de-ventas-datos.zip) y descomprímelos. Los pasos están en [COMO_USAR.md](plantilla_csv/COMO_USAR.md).

## Controles

Los 10 controles de [supuestos.md](docs/supuestos.md) (§9) corren en cada ejecución; el resultado de cada uno está en [validacion.md](docs/validacion.md). Además, las cifras de control se calculan por dos caminos que no comparten código: SQL desde la base y Python desde los CSV.

## Precisiones de esta etapa

Los supuestos fijan las reglas. Estos detalles se decidieron al construir la base:

- **Historial de estados.** Además de los cuatro hechos previstos hay una tabla de cambios de estado (`fact.CambioEstado`). Sin ella no se puede saber cómo se veía el funnel en cada fin de mes.
- **«Brindado en el mes»** significa activo el último día del mes, igual que las fotos del funnel.
- **Potencial de cartera.** Tampoco cuenta un servicio ya vendido que aún no empieza: dejó de ser potencial.
- **Fechas posteriores al corte.** Los supuestos piden contarlas como error de registro, así que se crearon cuatro a propósito.
- **«Diferencias claras entre segmentos»** se mide como al menos 5 puntos de cobertura, y «por debajo de la meta», sobre los cuatro indicadores de cartera del total.
- **Contraste histórico (control 10).** Pasa si el forecast creíble queda más cerca de lo aprobado que el declarado.
- **Días en F.** De F a G se cuentan la aprobación y la espera hasta el inicio del servicio, por eso es la etapa más larga.

## Límites

- **Los datos son simulados.** La diferencia entre declarado y creíble nace de rangos elegidos para el caso: demuestra el método de medición, no un hecho del mercado.
- **El forecast creíble es un valor esperado.** Con una venta tan grande, el resultado real estará por encima o por debajo; por eso se muestra también sin ella.
- **No es facturación ni caja:** es el valor anual de los contratos que se espera aprobar en 12 meses.

## Autor

**Moisés Retuerto Espinoza** · Control de Gestión · Planeamiento Financiero · Análisis de Datos
