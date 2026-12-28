# Modelo de datos · Balanced Scorecard de Grupo Qori Valle

Proyecto: `powerbi/BSC_QoriValle.pbip`. Modelo en modo Import sobre las ocho vistas `rpt` de la base `BSC_QoriValle`. Son 10 tablas, 8 relaciones y 105 medidas (90 visibles), documentadas en [medidas.md](medidas.md). El significado de cada columna está en [diccionario_datos.md](diccionario_datos.md).

## Diagrama

```mermaid
erDiagram
    Fecha ||--o{ Indicador_mensual : "Mes"
    Indicador ||--o{ Indicador_mensual : "Código de KPI"
    Unidad ||--o{ Indicador_mensual : "Código de unidad"
    Indicador ||--o{ Iniciativa_por_indicador : "Código de KPI"
    Iniciativa ||--o{ Iniciativa_por_indicador : "filtra en ambos sentidos"
    Unidad ||--o{ Iniciativa : "Código de unidad"
    Iniciativa ||--o{ Avance_de_iniciativa : "Código de iniciativa"
    Fecha ||--o{ Avance_de_iniciativa : "Mes"
    Corte {
        fecha Fecha_de_corte "sin relación"
    }
    Estado {
        texto Estado "sin relación"
    }
```

## Tablas

| Tabla | Vista | Filas | Papel |
| --- | --- | ---: | --- |
| Fecha | `rpt.Fecha` | 730 | Única tabla de fechas, marcada como tal. Ejes de tendencia |
| Corte | `rpt.Fecha` (primer día de cada mes) | 24 | Año y mes que se eligen en los segmentadores |
| Unidad | `rpt.Unidad` | 4 | Dimensión |
| Indicador | `rpt.Indicador` | 45 | Dimensión: KPI, objetivo, perspectiva, pesos, reglas y gerencia |
| Estado | `rpt.Estado` | 4 | Tramos y colores del semáforo |
| Iniciativa | `rpt.Iniciativa` | 26 | Dimensión |
| Indicador mensual | `rpt.IndicadorMensual` | 3,216 | Hechos: KPI × unidad × mes |
| Avance de iniciativa | `rpt.AvanceIniciativa` | 437 | Hechos: iniciativa × mes |
| Iniciativa por indicador | `rpt.IniciativaIndicador` | 46 | Puente |
| _Medidas | – | 1 | Contiene todas las medidas |

## Qué campo usar en la página

| Necesidad | Campo |
| --- | --- |
| Segmentador de año y de mes de corte | `Corte[Año de corte]` y `Corte[Mes de corte]` |
| Segmentadores de unidad, gerencia y estado | `Unidad[Unidad de negocio]`, `Indicador[Gerencia]`, `Estado[Estado]` |
| Eje de tendencia, este año contra el anterior | `Fecha[Mes corto]` con `Cumplimiento` y `Cumplimiento del año anterior` |
| Matriz | Jerarquía `Indicador[Mapa estratégico]` |

`Fecha` no debe usarse como segmentador: recorta la serie. Para eso está `Corte`.

## Decisiones

1. **Mes de corte en una tabla sin relación.** Si el segmentador filtrara `Fecha`, un gráfico mensual mostraría solo ese mes. Con `Corte` aparte, las medidas leen el corte y la serie conserva todos los meses hasta él. No es una segunda tabla de fechas: tiene 24 filas y no filtra hechos. Sin selección vale el último mes con datos.
2. **Estado sin relación.** El estado depende del corte, la unidad y el año, así que no puede ser una columna. Las medidas calculan el cumplimiento de cada KPI y lo comparan con los tramos elegidos.
3. **El estado se mide siempre al corte.** Al filtrar «En riesgo», la tendencia y el año anterior siguen a los mismos KPI. Si se midiera mes a mes, la línea mezclaría KPI distintos.
4. **Relaciones de dirección única, salvo una.** `Iniciativa por indicador` → `Iniciativa` filtra en ambos sentidos: sin eso, elegir un KPI no llegaría a sus iniciativas. No crea rutas ambiguas, porque el puente no filtra a `Indicador` y ninguna tabla llega a otra por dos caminos.
5. **Gerencia del KPI, no de la iniciativa.** El filtro muestra las iniciativas que apoyan a los KPI de esa gerencia, aunque las lidere otra. La gerencia que lidera está en la vista `rpt.Iniciativa`; el modelo no la importa.
6. **Unidad de la iniciativa.** Al elegir una unidad se ven solo sus iniciativas. Las transversales pertenecen a Corporativo y aparecen en el Grupo o en Corporativo.
7. **Números de punto flotante en los hechos.** Las metas tienen hasta 8 decimales y el tipo decimal fijo de Power BI guarda 4. El cumplimiento se redondea a 6 decimales antes de asignar el estado, igual que en SQL.
8. **Parámetros.** `Servidor` (`localhost`) y `BaseDatos` (`BSC_QoriValle`) se cambian en Transformar datos → Editar parámetros. No hay rutas de archivos.
9. **Higiene.** Fecha automática desactivada, medidas implícitas desaconsejadas, claves y columnas técnicas ocultas, columnas de orden en todo texto que lo necesita y descripción en cada tabla, columna y medida. Cultura `es-ES`, como los demás reportes del portafolio.
10. **Todas las medidas en `_Medidas`.** Facilita ubicarlas y revisarlas. Las 15 auxiliares están ocultas en la carpeta Técnicas.

## Dos columnas que conviene conocer

- **`Indicador[Posición en el mapa]`**, de 1 a 4. Power Query la obtiene de la letra final del código de objetivo y ordena los 15 objetivos en las columnas del mapa estratégico.
- **`Indicador[Origen de la meta]`** (`origen_meta` en la vista). La proyección la necesita para distinguir la meta de presupuesto, que se conoce para todo el año, de la meta propia, que en un ratio se pondera con la actividad real.

## Actualizar y validar

1. Abrir `powerbi/BSC_QoriValle.pbip` y pulsar **Actualizar**. La base debe existir en el servidor indicado.
2. Con el proyecto abierto, ejecutar `python scripts/validar_dax.py --actualizar`. El resultado queda en [validacion_dax.md](validacion_dax.md).
