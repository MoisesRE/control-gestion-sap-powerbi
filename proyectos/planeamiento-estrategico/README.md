# Seguimiento del Portafolio de Iniciativas Estratégicas · SQL Server + Power BI

Tablero de control de gestión para seguir 42 iniciativas estratégicas de un holding con cuatro unidades de negocio: avance real frente a plan, cumplimiento del cronograma (SPI), tareas atrasadas y KPI frente a meta.
Lo construí de punta a punta: limpieza de datos y esquema estrella en SQL Server, modelo semántico con 48 medidas DAX y reporte en Power BI de cuatro páginas.
Es un caso ficticio («Grupo Andesur») que reconstruye, con datos anonimizados, un tablero real de seguimiento estratégico.

![Vista principal](docs/img/01_vista_principal.png)

## Contexto y problema de negocio

En un holding, el plan estratégico se baja a iniciativas (proyectos de mejora, eficiencia, crecimiento o transformación). Cada iniciativa tiene un responsable, un cronograma de actividades y tareas, y uno o más KPI con meta. El área de planeamiento y control de gestión debe responder cada semana tres preguntas:

1. **Gobierno del portafolio:** ¿cuántas iniciativas están en curso, en espera, cerradas o canceladas, y en qué unidad, gerencia o pilar estratégico se concentra el atraso?
2. **Control del cronograma:** ¿avanzamos al ritmo planificado? ¿Qué tareas están atrasadas y por cuántos días?
3. **Resultados:** ¿los KPI de cada iniciativa cumplen su meta mensual y anual?

En el origen, esa información estaba repartida en hojas de seguimiento con problemas típicos: el Gantt solo se actualizaba en parte cada semana (en promedio, ~40 % de las tareas de una iniciativa por corte), había fechas guardadas como texto o como seriales de Excel, estados escritos de distintas formas, duplicados por semana y KPI sin meta o sin regla de agregación anual.

## Solución

| Capa | Qué hace |
|---|---|
| **Datos** | 5 CSV anonimizados: maestro de iniciativas, reporte semanal de estado, Gantt de tareas (10 265 filas), catálogo de KPI y metas mensuales. |
| **SQL Server** | Staging en texto → 12 reglas de limpieza en vistas → dimensiones y hechos con grano explícito → 9 vistas `rpt.*` para Power BI. Se reconstruye entera con un script en unos 30 s. |
| **Validación** | 42 pruebas de control en SQL y 24 comparaciones independientes con pandas desde los CSV; todas cuadran. |
| **Modelo semántico** | Modo Import, 9 tablas, 9 relaciones uno a muchos y 48 medidas documentadas, todas evaluadas en un viernes de corte. Ningún cálculo usa la fecha del sistema (`TODAY()`/`NOW()`): el reporte se lee siempre "al corte", aunque se abra meses después. |
| **Reporte** | Portada y tres vistas (Principal, Por Actividad e Indicadores), con tema corporativo propio, navegación por botones y filtros sincronizados. |

### Lo que muestra el caso (último corte, 07/08/2026)

- **42 iniciativas:** 31 en proceso, 8 en espera, 1 ejecutada y 2 canceladas.
- **Avance real de 53,8 % frente a un plan de 79,4 %:** brecha de −25,6 puntos y SPI de 0,68, en semáforo rojo («Atrasado»).
- **Por unidad de negocio**, el atraso relativo es mayor en Corporativo (39,8 % real frente a 77,3 % plan) y Retail (41,5 % frente a 85,4 %). Industrial va casi en línea (76,4 % frente a 87,6 %).
- **Por pilar estratégico**, ninguno de los 8 pilares con tareas en seguimiento llega a SPI 1. El más rezagado está en 0,19; el mejor, en 0,85.
- **217 de 1 196 tareas están atrasadas**, con 69 días de atraso en promedio.
- **99 KPI** con serie mensual de ene-2025 a dic-2026. El ejemplo de la vista de indicadores, «Costo por entrega», cumple al 88,7 % (KPI inverso: menos es mejor).

## Capturas

| Portada | Vista Principal |
|---|---|
| ![Portada](docs/img/00_portada.png) | ![Vista principal](docs/img/01_vista_principal.png) |
| **Vista por Actividad** | **Indicadores** |
| ![Vista por actividad](docs/img/02_vista_actividad.png) | ![Indicadores](docs/img/03_indicadores.png) |

- **Vista Principal:** estado de las iniciativas al corte, curva S real frente a plan, tendencia semanal del SPI, avance por unidad, SPI por pilar con semáforo y tabla de iniciativas.
- **Vista por Actividad:** ficha de la iniciativa, 8 KPI de tareas, cronograma Gantt de actividades y tareas, avance real frente a plan y tareas por estado de cumplimiento.
- **Indicadores:** tablero de KPI con meta, real del periodo, cierre 2025 y 2026, % de cumplimiento y semáforo; histórico mensual y gráfico real frente a meta del KPI elegido.

## Arquitectura

```mermaid
flowchart LR
    A[CSV anonimizados<br/>data/anonimizado] -->|BULK INSERT| B[stg.*<br/>texto crudo]
    B --> C[stg.v_*<br/>reglas de limpieza R1–R12]
    C --> D[dim.*<br/>Fecha · UnidadNegocio · Iniciativa · Tarea · Indicador]
    C --> E[fact.*<br/>AvanceIniciativa · TareaSeguimiento · IndicadorMensual]
    D --> F[rpt.*<br/>9 vistas para Power BI]
    E --> F
    F -->|Import| G[Modelo semántico<br/>9 tablas · 48 medidas DAX]
    G --> H[Reporte PBIR<br/>Portada + 3 vistas]
    C -.-> V[audit.*<br/>42 pruebas de control]
```

Modelo de datos con el grano de cada tabla: [`docs/modelo_datos.md`](docs/modelo_datos.md). Diccionario de columnas y medidas: [`docs/diccionario_datos.md`](docs/diccionario_datos.md).

## KPI clave

| KPI | Cómo se calcula | Por qué importa |
|---|---|---|
| **Avance real ponderado por duración** | Σ (% avance de la tarea × días hábiles de la tarea) ÷ Σ días hábiles. | Una tarea de 60 días pesa más que una de 3, así que el avance refleja el esfuerzo y no el conteo de tareas. Es la cifra de control: 51,8 % al último corte. |
| **% plan a la fecha** | Para cada tarea: 0 antes de su inicio, 100 % después de su fin y, en medio, días hábiles transcurridos ÷ duración. Se pondera igual que el real. | Dice cuánto avance debería haber hoy según el cronograma vigente. Se calcula para cada viernes, lo que permite dibujar la curva S. |
| **SPI (índice de desempeño del cronograma)** | Avance real ÷ avance plan. | Por encima de 1 se va adelantado y por debajo, atrasado. Semáforo: verde ≥ 1,00, ámbar de 0,90 a 1,00, rojo < 0,90. |
| **Lectura de gestión** | Promedio de promedios unidad → gerencia → iniciativa (cada iniciativa pesa igual dentro de su gerencia). | Replica cómo reportaba la gerencia. Da 53,8 % y SPI 0,68, frente a 51,8 % y 0,62 en la lectura ponderada por duración; ambas están documentadas y conciliadas. |
| **Días de atraso** | Promedio de días fuera de plazo de las tareas no ejecutadas que ya superaron su fecha fin. | Mide la profundidad del atraso, no solo cuántas tareas hay atrasadas. |
| **% cumplimiento directo / inverso** | KPI directo (más es mejor, p. ej. ventas): real ÷ meta. KPI inverso (menos es mejor, p. ej. costo por entrega): meta ÷ real. | Con una sola escala, ≥ 100 % siempre significa que se cumple, para cualquier tipo de KPI. Semáforo: ≥ 100 % cumple, 90–100 % en riesgo, < 90 % no cumple. El cierre anual usa el totalizador del KPI (suma, promedio o máximo). |

### Una decisión metodológica: el escalón final de la curva S

En los dos últimos cortes, la curva S cae de 63,6 % a 51,8 % (real) y de 96,3 % a 82,9 % (plan). Lo investigué en SQL y no es un error de cálculo: en esos cortes entran al seguimiento 332 tareas de iniciativas que ya estaban en curso (31 % de la duración total), con menos avance que el resto. Muchas tenían inicio planificado meses atrás, lo que indica que se registraron tarde. No reconstruí avances pasados ni recorté el eje, porque habría sido maquillar el dato. El visual lo explica en su subtítulo, el tooltip muestra cuántas tareas hay en seguimiento en cada corte y se remite al SPI como lectura comparable, ya que solo pasa de 0,66 a 0,62. Detalle en [`docs/validacion_sql.md`](docs/validacion_sql.md#curva-s-escalón-de-los-dos-últimos-cortes-fase-7).

## Habilidades demostradas

- **SQL (T-SQL):** carga masiva, vistas de limpieza, funciones de días hábiles independientes de la configuración regional, deduplicación con `ROW_NUMBER`, serie semanal completa con arrastre de la última foto (`CROSS APPLY`) y pruebas de control automatizadas.
- **Modelado dimensional:** esquema estrella sin copo de nieve, granos explícitos, claves sustitutas, tabla de fechas y tabla de cortes semanales, relaciones de dirección única sin caminos ambiguos.
- **Limpieza y calidad de datos:** 12 reglas documentadas (fechas texto y seriales de Excel, estados inconsistentes, duplicados, huérfanos) y 460 filas descartadas con su motivo y trazabilidad.
- **DAX:** medidas de foto evaluadas en un corte, agregación ponderada frente a promedio de promedios, inteligencia semanal (variación del SPI), cumplimiento directo e inverso, agregación anual por totalizador, títulos dinámicos y formato condicional por medida.
- **Diseño de reportes:** jerarquía visual, paleta validada por contraste, semáforos con colores reservados, navegación entre páginas y reemplazo de visuales poco legibles (radar y tacómetro) por barras e indicadores.
- **Control de gestión:** gobierno del portafolio, control del cronograma con SPI, conciliación entre la lectura técnica y la de gestión, y KPI con metas mensuales y cierre anual.

## Cómo reproducirlo

### Abrir el informe (sin SQL Server)

Solo necesitas Windows y Power BI Desktop (con conexión a internet la primera vez, para
descargar el visual del Gantt).

- **Con los datos ya cargados:** descarga y abre [`PlaneamientoEstrategico_Demo.pbix`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/planeamiento-estrategico-v1/PlaneamientoEstrategico_Demo.pbix).
- **Cargando los datos tú:** descarga la plantilla [`PlaneamientoEstrategico_Plantilla.pbit`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/planeamiento-estrategico-v1/PlaneamientoEstrategico_Plantilla.pbit)
  y [`planeamiento-estrategico-datos.zip`](https://github.com/MoisesRE/control-gestion-sap-powerbi/releases/download/planeamiento-estrategico-v1/planeamiento-estrategico-datos.zip). Descomprime el ZIP, abre la
  plantilla e indica en `CarpetaDatos` la ruta de su carpeta `datos`, por ejemplo
  `C:\Datos\planeamiento-estrategico\datos\`. Más detalle en
  [`plantilla_csv/COMO_USAR.md`](plantilla_csv/COMO_USAR.md).

### Reconstruir la base en SQL Server

Este camino necesita los 5 CSV de origen (`data/anonimizado/`), que no se publican en este
repositorio. El ZIP de datos no los sustituye: trae las tablas del modelo, ya limpias. Los
scripts quedan como referencia de la limpieza y del modelado.

**Requisitos:** Windows, SQL Server 2022 o superior (Express sirve) con autenticación Windows, la utilidad `sqlcmd` y Power BI Desktop. Python con pandas es opcional, para el contraste independiente.

1. Crear y cargar la base (unos 30 s, se puede repetir sin problemas):

   ```powershell
   .\scripts\cargar_bd.ps1
   ```

   Opciones: `-Servidor "localhost\SQLEXPRESS"` si la instancia tiene nombre, `-RutaDatos` si los CSV están en otra carpeta y `-SinContraste` para omitir la validación con pandas. Si `BULK INSERT` no puede leer los CSV, revisa la nota de permisos en [`sql/README.md`](sql/README.md).
2. Abrir `powerbi/PlaneamientoEstrategico.pbip` en Power BI Desktop. Si el servidor no es `localhost`, cambiarlo en *Transformar datos → Editar parámetros* (`Servidor`, `Base de Datos`).
3. Pulsar **Actualizar**. El modelo es Import y no se publica con datos en caché.
4. El cronograma usa el visual *Gantt Chart by MAQ Software* de AppSource: Desktop lo descarga al abrir el reporte, así que necesita conexión a internet.

El diseño del reporte se genera por código: `node scripts/generar_reporte.js` reescribe las páginas, el tema y el logo del PBIR (Node.js 18 o superior).

## Estructura de carpetas

```
planeamiento-estrategico/
├── sql/                     00–07: base, esquemas, staging, limpieza, dimensiones, hechos, vistas rpt y validaciones
│   └── README.md            arquitectura, reglas de limpieza y contrato de las vistas rpt.*
├── scripts/
│   ├── cargar_bd.ps1        reconstruye la base y ejecuta las validaciones
│   ├── validar_contra_csv.py  contraste independiente con pandas
│   ├── generar_reporte.js   genera el reporte PBIR (páginas, tema y logo)
│   ├── exportar_web.py      exporta los datos del tablero de la web
│   └── crear_plantilla_csv.py  genera la versión que lee CSV
├── powerbi/
│   ├── PlaneamientoEstrategico.pbip
│   ├── PlaneamientoEstrategico.SemanticModel/   modelo en TMDL
│   └── PlaneamientoEstrategico.Report/          reporte en PBIR
├── plantilla_csv/           el mismo proyecto, leyendo CSV en vez de SQL Server
├── animacion/               guion y capturas del vídeo de la web
└── docs/
    ├── modelo_datos.md      diagramas entidad-relación y grano de cada tabla
    ├── diccionario_datos.md columnas y medidas en lenguaje de negocio
    ├── medidas.md           catálogo de medidas y relaciones del modelo
    ├── validacion_sql.md    pruebas, conciliaciones y cifras de control
    └── img/                 capturas y logo ficticio
```

## Confidencialidad

Caso ficticio. El holding, las unidades, las gerencias, las personas, las iniciativas, las tareas y los KPI son inventados o se reescribieron a partir de un caso real. Los datos están anonimizados y los montos y conteos de los KPI, escalados. Se conservaron a propósito la estructura y los problemas de calidad del origen para resolverlos en SQL. Cualquier parecido con empresas o personas reales es coincidencia.

## Autor

**Moisés Retuerto Espinoza** · Control de Gestión · Planeamiento Financiero · Análisis de Datos
[linkedin.com/in/moises-retuerto-b5882747](https://www.linkedin.com/in/moises-retuerto-b5882747/)
