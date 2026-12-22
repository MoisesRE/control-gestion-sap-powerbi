# Reporte de Resultados Comerciales — Grupo Comercial Andes S.A.C.

> Proyecto de portafolio para roles de **Planeamiento Financiero, Costos,
> Productividad y Control de Gestión**. Datos **anonimizados** con fines demostrativos.

## Contexto de negocio

Reporte de seguimiento comercial y financiero de una empresa ficticia
(**"Grupo Comercial Andes S.A.C."**, Perú, moneda S/) que vende por múltiples canales
(B2B y B2C) y sucursales en todo el país. El enfoque sirve para cualquier sector con
venta, presupuesto y facturación (retail, consumo masivo, distribución, servicios):
consolida la **venta contable**, la **venta operativa** (documentos emitidos) y el
**presupuesto**; proyecta el cierre del mes y del año, explica la variación con un
análisis **precio-volumen-mix** (volumen en kg) y mide la concentración de clientes.

## Preguntas de negocio por vista

| Vista | Pregunta que responde |
|---|---|
| **Resumen ejecutivo** | ¿Cómo va la venta YTD frente al presupuesto y al año anterior, cuál será el cierre del mes y del año, y qué canales están en rojo? |
| **Real vs ppto** | ¿Dónde se origina el desvío? Venta mensual real, presupuesto y año anterior; acumulado YTD; cascada del desvío por canal y matriz por sucursal. |
| **Cierre del mes** | Si se mantiene el ritmo diario, ¿con cuánto cerramos el mes de corte, por canal, frente al presupuesto? |
| **Conciliación** | ¿Cuánta producción emitida falta contabilizar, qué antigüedad tiene el backlog y cuántos días tarda el área contable en registrar? |
| **Precio y PVM** | ¿La variación de la venta frente al año anterior se explica por volumen (kg), mix de clientes o precio medio (S/ por kg)? |
| **Clientes y pipeline** | ¿Qué tan concentrada está la cartera (Pareto 80/20) y cuánto aporta el pipeline ponderado por probabilidad? |

Diseño: estilo formal y sobrio (marino `#1F3A5F`, grafito `#4B5563`, acento latón
`#C29B3E`; verde/rojo solo para variaciones), solo visuales nativos y tema propio
`powerbi/tema/tema_financiero_sobrio.json`. Detalle en [`docs/guia_diseno.md`](docs/guia_diseno.md).

## Arquitectura

```mermaid
flowchart LR
    A[CSV anonimizados] --> B[(stg)]
    B --> C[(dw - modelo estrella)]
    C --> D[(rpt - vistas)]
    D --> E[Power BI]
    subgraph SQL Server: RutaAndina_DW
    B; C; D
    end
```

## Modelo estrella

```mermaid
erDiagram
    dim_fecha ||--o{ fact_venta_contable : fecha_contabilizacion
    dim_fecha ||--o{ fact_venta_produccion : fecha_emision
    dim_fecha ||--o{ fact_presupuesto_venta : fecha
    dim_cliente ||--o{ fact_venta_contable : cliente
    dim_cliente ||--o{ fact_venta_produccion : cliente
    dim_canal_venta ||--o{ fact_venta_contable : canal
    dim_canal_venta ||--o{ fact_presupuesto_venta : canal
    dim_cliente ||--o{ fact_presupuesto_venta : cliente
    dim_canal_venta ||--o{ fact_venta_produccion : canal
    dim_agencia ||--o{ fact_venta_contable : agencia
    dim_agencia ||--o{ fact_venta_produccion : agencia
    dim_agencia ||--o{ fact_presupuesto_venta : agencia
    dim_ejecutivo ||--o{ fact_venta_contable : ejecutivo
    dim_ejecutivo ||--o{ fact_venta_produccion : ejecutivo
    dim_ejecutivo ||--o{ fact_pipeline_comercial : ejecutivo
    dim_cuenta_contable ||--o{ fact_venta_contable : cuenta
```

## Medidas DAX destacadas

- **Proyección Cierre Contable**: venta real + (venta diaria promedio × días
  laborables restantes), calculada solo hasta la fecha de corte.
- **Presupuesto a la Fecha**: presupuesto diario × días laborables transcurridos,
  respetando el filtro de canal.
- **% Cumplimiento Contable / Producción**: venta ÷ presupuesto; devuelve `BLANK()`
  cuando no hay presupuesto (corrección documentada frente al modelo original).

- **Presupuesto YTD / Venta Contable YTD AA**: acumulados con tope en la fecha de
  corte, para comparar periodos homogéneos.
- **PVM Efecto Volumen / Mix / Precio**: puente de la venta frente al año anterior;
  el mix se calcula por cliente y los tres efectos cuadran con la venta YTD.
- **% Acumulado Pareto / Clientes Clase A**: concentración 80/20 de la cartera.
- **Forecast Cierre Año**: real YTD + proyección del mes de corte + presupuesto restante.
- **Pipeline Ponderado**: monto de cada lead × probabilidad de avance.

El detalle completo está en [`docs/medidas_dax.md`](docs/medidas_dax.md).

## Optimizaciones frente al reporte original

| # | Optimización |
|---|---|
| 1 | Fecha/hora automática desactivada: se eliminaron 25+ tablas `LocalDateTable_*` y 1 `DateTableTemplate`. |
| 2 | Columnas calculadas con `FILTER` sobre tablas completas → resueltas en SQL (staging → DW). |
| 3 | Relación de clientes por texto → clave sustituta (`cliente_key`). |
| 4 | Documentos relacionados solo por número → columnas degeneradas `serie` + `numero_documento`. |
| 5 | Feriados a mano y día comparado como texto → `dim_fecha[es_laborable]` + tabla de feriados. |
| 6 | `%` sin presupuesto devolvía 100 % → ahora `BLANK()`. |
| 7 | Nombres técnicos (`1_Venta_Forecast`) → nombres de negocio, organizados en carpetas. |

## Cómo reproducirlo

### Abrir el informe (sin SQL Server)

Solo necesitas Windows y Power BI Desktop.

- **Con los datos ya cargados:** descarga y abre [`ResultadosComerciales_Demo.pbix`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/resultados-comerciales-v1/ResultadosComerciales_Demo.pbix).
- **Cargando los datos tú:** descarga la plantilla [`ResultadosComerciales_Plantilla.pbit`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/resultados-comerciales-v1/ResultadosComerciales_Plantilla.pbit)
  y [`resultados-comerciales-datos.zip`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/resultados-comerciales-v1/resultados-comerciales-datos.zip). Descomprime el ZIP, abre la
  plantilla e indica en `CarpetaDatos` la ruta de su carpeta `datos`, por ejemplo
  `C:\Datos\resultados-comerciales\datos\`. Más detalle en
  [`plantilla_csv/COMO_USAR.md`](plantilla_csv/COMO_USAR.md).

Los `.csv.gz` del ZIP se dejan comprimidos: el informe los lee así.

### Reconstruir la base en SQL Server

Este camino no se puede ejecutar solo con este repositorio: los CSV de origen
(`data/anonimizado/`) no se publican, y `sql/run_all.ps1` y `etl/05_cargar_sql.py` usan las
rutas de la carpeta de trabajo original (`portafolio_bi`). El ZIP de datos no los sustituye,
porque trae las tablas del modelo ya procesadas. Los pasos quedan como referencia.

Requisitos: SQL Server local (instancia por defecto, autenticación de Windows),
`sqlcmd`, PowerShell y Power BI Desktop (con soporte de proyectos `.pbip`).

1. Ejecutar `sql/run_all.ps1` (crea la BD `RutaAndina_DW`, carga datos y corre las 7 pruebas).
2. Abrir `powerbi/Reporte_Resultados_Comercial.pbip` en Power BI Desktop.
3. Si pide credenciales: **Windows**, servidor `localhost`. Si avisa de que la
   conexión no está cifrada, acepta continuar (es una base local).
4. Clic en **Actualizar**.

## Aviso

Todos los montos, clientes, ejecutivos y agencias son **ficticios**. Los datos se
generaron anonimizando un reporte real (patrones conservados, identificadores
reemplazados); ver [`docs/metodologia_anonimizacion.md`](docs/metodologia_anonimizacion.md).
