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

> **Limitación: los datos de origen no están en el repositorio.** Los 10 CSV que carga
> `sql/run_all.ps1` (`data/anonimizado/`, 378 MB) no se publican, por su tamaño y porque
> no han pasado la revisión de confidencialidad de este repositorio. Sin ellos **no se puede reconstruir la
> base desde un clon**: el script lo detecta y se detiene antes de tocarla.
>
> Lo que sí se puede hacer es leer el SQL y el modelo, y abrir el informe sin SQL Server
> con la plantilla y el ZIP de datos de
> [Releases](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases)
> (instrucciones en `COMO_USAR.md`, dentro del ZIP).

Con los CSV de origen disponibles, los pasos son estos.

Requisitos: SQL Server local (instancia por defecto, autenticación de Windows),
`sqlcmd`, *ODBC Driver 17 for SQL Server*, Python 3 con los paquetes de
`etl/requirements.txt`, PowerShell 7 y Power BI Desktop (con soporte de proyectos `.pbip`).

1. Ejecutar `sql/run_all.ps1` (crea la BD `RutaAndina_DW`, carga datos y corre las 7 pruebas).
2. Abrir `powerbi/Reporte_Resultados_Comercial.pbip` en Power BI Desktop.
3. Si pide credenciales: **Windows**, servidor `localhost`. Si avisa de que la
   conexión no está cifrada, acepta continuar (es una base local).
4. Clic en **Actualizar**.

## Aviso

Todos los montos, clientes, ejecutivos y agencias son **ficticios**. Los datos se
generaron anonimizando un reporte real (patrones conservados, identificadores
reemplazados); ver [`docs/metodologia_anonimizacion.md`](docs/metodologia_anonimizacion.md).
