# Modelo de datos · Funnel de ventas de Vitarenor

Proyecto: `powerbi/FunnelVentas.pbip`. Modelo en modo Import que lee solo vistas `rpt` de la base `FunnelVentas_Portafolio`. Son 18 tablas, 14 relaciones y 140 medidas (121 visibles), documentadas en [medidas.md](medidas.md). El significado de cada columna de origen está en [diccionario_datos.md](diccionario_datos.md).

## Diagrama

```mermaid
erDiagram
    Cliente ||--o{ Oportunidad : "Código de cliente"
    Servicio ||--o{ Oportunidad : "Código de servicio"
    Responsable ||--o{ Oportunidad : "Código de responsable"
    Etapa ||--o{ Oportunidad : "Código de etapa"
    Estado ||--o{ Oportunidad : "Código de estado"
    Motivo_de_perdida ||--o{ Oportunidad : "Código de motivo"
    Oportunidad ||--o{ Movimiento_de_etapa : "Venta"
    Oportunidad ||--o{ Foto_mensual : "Venta"
    Fecha ||--o{ Foto_mensual : "Fecha de foto"
    Fecha ||--o{ Servicio_por_mes : "Cierre de mes"
    Cliente ||--o{ Servicio_por_mes : "Código de cliente"
    Servicio ||--o{ Servicio_por_mes : "Código de servicio"
    Cliente ||--o{ Servicio_por_ofrecer : "Código de cliente"
    Servicio ||--o{ Servicio_por_ofrecer : "Código de servicio"
```

Todas las relaciones son de uno a varios y filtran en un solo sentido.

## Tablas

| Tabla | Origen | Filas | Papel |
| --- | --- | ---: | --- |
| Fecha | `rpt.Fecha` | 1.461 | Única tabla de fechas, marcada como tal |
| Cliente | `rpt.Cliente` | 60 | Dimensión: segmento y prioridad |
| Servicio | `rpt.Servicio` | 10 | Dimensión |
| Responsable | `rpt.Ejecutivo` | 7 | Dimensión: seis ejecutivos y «Sin asignar» |
| Etapa | `rpt.Etapa` y `rpt.FunnelEtapa` | 7 | Dimensión con la probabilidad declarada y la conversión observada |
| Estado | `rpt.Estado` | 4 | Dimensión |
| Motivo de pérdida | `rpt.MotivoPerdida` | 6 | Dimensión |
| Oportunidad | `rpt.Oportunidad` | 400 | Hechos: cada venta, leída en el corte |
| Movimiento de etapa | `rpt.MovimientoEtapa` | 1.194 | Hechos: venta × etapa |
| Foto mensual | `rpt.FotoMensual` | 5.317 | Hechos: venta × fin de mes |
| Servicio por mes | `rpt.ServicioClienteMes` | 12.432 | Hechos: cliente × servicio aplicable × mes |
| Servicio por ofrecer | `rpt.PotencialCartera` | 153 | Hechos: cliente × servicio que se le puede ofrecer |
| Meta de cartera | `rpt.MetaCartera` | 4 | Metas; sin relaciones |
| Parámetro | `rpt.Parametro` | 1 | Corte, umbral, plazo y límites; sin relaciones |
| Paso del forecast | `rpt.ForecastCascada` | 4 | Eje de la cascada, sin su importe |
| Escenario y Contraste | Power Query | 2 y 3 | Ejes de dos gráficos; solo rótulos |
| _Medidas | – | 1 | Contiene todas las medidas |

## Las cuatro páginas

| Página | Pregunta | Qué muestra |
| --- | --- | --- |
| Forecast | ¿Cuánto del forecast de ventas es creíble? | Cascada del declarado al creíble, ventas de las que depende, prueba sin la más grande y contraste con lo aprobado después |
| Funnel | ¿Dónde se traban y se pierden las ventas? | Conversión y días por etapa, probabilidad declarada frente a observada, motivos de rechazo y tasa de cierre con y sin pausadas |
| Riesgo | ¿Qué ventas ponen en riesgo el forecast? | Tabla con semáforo, días sin mover y ventas estancadas por responsable |
| Cartera | ¿Cuánto falta ofrecer a los clientes actuales? | Matriz de cliente por servicio, brecha en soles por servicio y evolución de servicios por cliente |

El filtro de segmento se mantiene en las cuatro páginas; los de servicio y responsable, en las tres primeras. Cartera tiene además prioridad y cliente. «Limpiar filtros» los quita todos.

## Decisiones

1. **Los importes se calculan en DAX.** Las vistas ya traen declarado, creíble, conversión por etapa, puntaje y potencial. El modelo no los importa: los calcula y los compara con SQL en [validacion_dax.md](validacion_dax.md). La excepción es `Foto mensual`, que guarda los importes de cada foto porque dependen de lo que se sabía ese día.
2. **Las tasas viven en `Etapa`.** Es el único lugar del modelo con probabilidades. Si la base las cambia, basta con actualizar.
3. **`Movimiento de etapa` no se relaciona con `Etapa`.** `Etapa` ya filtra `Oportunidad` por la etapa actual; una segunda ruta sería ambigua. Las medidas del funnel cruzan la etapa registrada con `TREATAS`.
4. **El semáforo es una columna.** Depende solo de la venta y del corte, no de los filtros. «✕ Estancada»: más de 90 días sin mover. «◆ Incompleta»: vigente, sin valor o sin responsable. «✓ Al día»: vigente y completa.
5. **No hay segmentador de fecha.** El funnel se lee en un solo corte, 30/11/2026. Elegir otra fecha exigiría volver a medir las tasas.
6. **Números de punto flotante en los importes.** Las tasas tienen muchos decimales y el tipo decimal fijo de Power BI guarda cuatro.
7. **Parámetros.** `Servidor` (`localhost`) y `BaseDatos` (`FunnelVentas_Portafolio`) se cambian en Transformar datos → Editar parámetros. La variante de [plantilla_csv](../plantilla_csv/COMO_USAR.md) los reemplaza por `CarpetaDatos`.
8. **Higiene.** Fecha automática desactivada, medidas implícitas desaconsejadas, claves y columnas técnicas ocultas, orden definido en los textos que lo necesitan y descripción en cada tabla, columna y medida. Cultura `es-ES`.

## Actualizar y validar

1. Abrir `powerbi/FunnelVentas.pbip` y pulsar **Actualizar**. La base debe existir en el servidor indicado.
2. Con el proyecto abierto, ejecutar `python scripts/validar_dax.py`. El resultado queda en [validacion_dax.md](validacion_dax.md).
3. Si cambian el modelo, el informe o los datos, ejecutar `python scripts/crear_plantilla_csv.py` para volver a crear la variante CSV.
