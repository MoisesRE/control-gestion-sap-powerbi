# Balanced Scorecard de Grupo Qori Valle · SQL Server + Power BI

**¿La empresa está cumpliendo su estrategia, dónde se desvía y cuánto cuesta esa desviación?** Este tablero lo responde en dos páginas: 45 KPI, 15 objetivos y 4 perspectivas, con el efecto en soles sobre el EBITDA y el capital de trabajo.

Grupo Qori Valle es una empresa ficticia de consumo masivo con cuatro unidades: Alimentos, Bebidas, Cuidado del Hogar y Corporativo. Todos los datos son sintéticos.

![Página Resumen: cumplimiento total, mapa estratégico, tendencia y mayores brechas](docs/img/01_resumen.png)

## Qué dice el tablero a diciembre de 2026

| Hallazgo | Cifras | Recomendación |
| --- | --- | --- |
| **El promedio oculta una unidad en problemas** | El Grupo cumple 97.1 % de sus metas (95.4 % en 2025). Alimentos llega a 103.6 %, pero Cuidado del Hogar se queda en 91.3 % y baja 2.7 pp en el año | Revisar los resultados por unidad y no solo el total. Pedir un plan de recuperación a Cuidado del Hogar |
| **El EBITDA queda S/ 6.4 M bajo el presupuesto** | S/ 107.3 M contra S/ 113.7 M. Restan la menor venta (S/ 3.6 M) y el mayor gasto operativo (S/ 3.8 M); el margen bruto compensa S/ 1.0 M. Cuidado del Hogar explica S/ 3.7 M | Ajustar el gasto operativo al nivel real de ventas antes de aprobar el próximo presupuesto |
| **Hay S/ 13.1 M de más en capital de trabajo** | Se cobra en 44.3 días (meta 41.5) y el inventario rota en 36.1 días (meta 33.8). Cuidado del Hogar concentra S/ 12.2 M | Empezar por la cobranza y el inventario de esa unidad: ahí está el 93 % del exceso |
| **La salida al exterior no despega** | Internacionalización cumple 89.2 %, 8.5 pp menos que en 2025. Su iniciativa «Entrada a cuatro mercados de la región» cierra el año con 89.9 % de avance | Fijar una nueva fecha de cierre y revisar la meta de exportación por país |

El impacto en EBITDA y el capital de trabajo no se suman: uno es resultado y el otro es caja inmovilizada en promedio durante el año.

![Página BSC: matriz de indicadores, real contra meta por mes e iniciativas vinculadas](docs/img/02_bsc.png)

## Qué demuestra este proyecto

- **Control de gestión:** pesos por KPI, objetivo y perspectiva; metas directas e inversas; tope de 120 % para que un KPI no esconda a otro; puente exacto entre EBITDA real y presupuestado; vínculo entre indicadores e iniciativas.
- **SQL:** carga con staging, dimensiones y hechos con restricciones, 25 KPI calculados desde los datos base, vistas para el reporte y 29 validaciones automáticas.
- **Modelado:** esquema en estrella con 10 tablas y 8 relaciones. El mes de corte va en una tabla aparte para que la tendencia no se recorte al filtrar.
- **DAX:** 105 medidas documentadas para consolidación ponderada, acumulados según la regla de cada KPI, proyección de cierre, brechas y textos que cambian con el filtro.
- **Diseño:** semáforo con color, icono y texto, cinco filtros sincronizados y fichas de detalle al pasar el cursor.

## Arquitectura

```mermaid
flowchart LR
    A["Python<br/>17 CSV sintéticos"] --> B["SQL Server<br/>stg → dim y fact"]
    B --> C["Vistas rpt"]
    C --> D["Modelo Power BI<br/>10 tablas · 105 medidas"]
    D --> E["Reporte<br/>Resumen y BSC"]
    B -.-> F["29 validaciones SQL"]
    D -.-> G["34 controles DAX contra SQL"]
```

## Cómo ejecutarlo

Requisitos: Windows, SQL Server en `localhost` con autenticación de Windows, `sqlcmd`, un controlador ODBC 17 o 18, Python con `pandas`, `numpy` y `pyodbc`, y Power BI Desktop. Para el último paso también hace falta PowerShell 7.

1. Crear los datos y la base, y validarlos:

   ```powershell
   python scripts/ejecutar_todo.py
   ```

2. Abrir `powerbi/BSC_QoriValle.pbip` y pulsar **Actualizar**. Si el servidor no es `localhost`, se cambia en *Transformar datos → Editar parámetros*. En ese caso hay que cambiar también `SERVIDOR` en `scripts/ejecutar_todo.py`.

3. Con el reporte abierto, contrastar las medidas con SQL:

   ```powershell
   python scripts/validar_dax.py --actualizar
   ```

### Sin SQL Server

`plantilla_csv/BSC_QoriValle_CSV.pbip` es el mismo informe, pero lee nueve CSV. Descárgalos en [balanced-scorecard-datos.zip](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/balanced-scorecard-v1/balanced-scorecard-datos.zip) y descomprímelos. Al abrir el proyecto, cambia el parámetro `CarpetaDatos` por la ruta completa de la carpeta `datos` y pulsa **Actualizar**. Los pasos están en [COMO_USAR.md](plantilla_csv/COMO_USAR.md).

Con la base cargada, `python scripts/crear_plantilla_csv.py` vuelve a crear esa copia y `python scripts/exportar_web.py` genera los datos del tablero web. Ninguno de los dos escribe en la base.

## Controles

| Control | Resultado |
| --- | --- |
| [Validaciones en SQL](docs/validacion_sql.md) | 29 de 29 correctas |
| [Medidas DAX contra SQL](docs/validacion_dax.md), en 24 meses, el Grupo y 4 unidades | 34 de 34 controles correctos, 39,233 comparaciones |
| Reconstrucción desde cero, dos veces | Tablas y CSV idénticos |
| Tablero web contra SQL (`scripts/exportar_web.py --comprobar`) | 17 cifras de control |

## Límites

- **Los datos son sintéticos.** Los hallazgos muestran cómo se lee el tablero; no describen a ninguna empresa ni sirven como referencia del sector.
- **La proyección no tiene una prueba independiente.** El método se eligió y se midió con el mismo año, 2026. Con el corte de junio proyectaba 94.6 % y el cierre fue 97.1 %. No se calcula para 2025, porque falta un año anterior completo.
- **El impacto en soles es una estimación frente a la meta.** Solo 13 de los 45 KPI tienen un efecto económico calculable, y apenas tres suman al EBITDA para no contar dos veces lo mismo.
- **La matriz de la página BSC tarda** unos 3 segundos al cambiar un filtro y unos 6 al filtrar por estado.

## Documentación

[Supuestos y metas](docs/supuestos.md) · [Modelo de datos](docs/modelo_datos.md) · [Diccionario de datos](docs/diccionario_datos.md) · [Medidas DAX](docs/medidas.md) · [Base de datos](sql/README.md)

## Autor

**Moisés Retuerto Espinoza** · Control de Gestión · Planeamiento Financiero · Análisis de Datos
