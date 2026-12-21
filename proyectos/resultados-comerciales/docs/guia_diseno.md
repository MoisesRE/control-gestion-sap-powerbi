# Guía de diseño del reporte (rediseño financiero, diciembre 2026)

El reporte se rediseñó con un estilo **formal, sobrio y financiero**, pensado para
lectores de FP&A, costos y control de gestión, y **sin parecido** con el layout ni
los colores del reporte de origen (azul rey `#294BB0`, amarillo `#FFC94A`, naranja
`#FF5733`, verdes y rojos saturados, panel lateral de segmentadores y decenas de
tarjetas sueltas).

Todas las páginas se generan por script (PBIR) y usan **solo visuales nativos**.

## 0. Abrir y actualizar

1. Abrir `portafolio_bi/powerbi/Reporte_Resultados_Comercial.pbip`.
2. Credenciales: **Windows**, servidor `localhost`, base `RutaAndina_DW`.
3. **Actualizar** (crea también las columnas y la tabla calculadas nuevas).

## 1. Tema

- Archivo: `powerbi/tema/tema_financiero_sobrio.json`; ya está registrado en el
  reporte (`StaticResources/RegisteredResources/tema_financiero_sobrio_v2.json`).
- Si se edita el tema, volver a importarlo con **Vista → Temas → Examinar temas**.

| Rol | Color | Uso |
|---|---|---|
| Marino | `#1F3A5F` | Cabecera, serie "Real", valores de KPI, totales. |
| Grafito | `#4B5563` | Títulos de visual, textos secundarios, año anterior. |
| Gris presupuesto | `#B3BCC9` | Serie "Presupuesto" (siempre gris, a lo IBCS). |
| Acento latón | `#C29B3E` | Único acento: proyecciones, forecast, YTD, pestaña activa. |
| Verde variación | `#2E9466` | Solo variaciones favorables y semáforo ≥ 100 %. |
| Ámbar sobrio | `#B98A2E` | Semáforo 95–100 %. |
| Rojo variación | `#CC4B45` | Solo variaciones desfavorables y semáforo < 95 %. |
| Bordes / fondo | `#D6DCE4` / `#F4F6F9` | Bordes de 1 px y fondo de página. |

**Tipografía:** Segoe UI Semibold para títulos (9–10 pt, grafito, en versalitas en
los KPI) y valores (20–22 pt, marino); Segoe UI para etiquetas (8–9 pt).

## 2. Retícula (lienzo 1400 × 720)

| Zona | Posición | Contenido |
|---|---|---|
| Cabecera | y 0–56, fondo marino | "GRUPO COMERCIAL ANDES · REPORTE DE GESTIÓN COMERCIAL", título de la página y, a la derecha, "Datos al dd/mm/aaaa · cifras en S/ · datos ficticios". |
| Franja de navegación | y 56–108, blanca | Navegador de páginas nativo (pestaña activa con barra latón) y segmentadores desplegables con etiqueta a la izquierda. |
| Fila de KPI | y 116–212 | 5 tarjetas: fondo blanco, borde de 1 px, filete superior de 3 px (marino; latón si es proyección), valor y línea de variación coloreada por medida. |
| Contenido | y 220–704 | Gráficos y matrices; márgenes de 16 px y separación de 8 px. |

**Segmentadores** (sincronizados entre páginas): Año (selección única, por defecto
**2026**), Mes, Canal y Sucursal (campo `Agencia`). En *Cierre del mes* solo Canal y Agencia (la página
filtra el mes de corte); en *Clientes y pipeline*, Ejecutivo en lugar de Agencia.

## 3. Mapa de vistas

| # | Página | Contenido | Sustituye a |
|---|---|---|---|
| 1 | Resumen ejecutivo | KPIs: venta YTD (vs AA), presupuesto YTD (desvío), % cumplimiento (semáforo), proyección del mes y forecast del año. Combo mensual real vs presupuesto con líneas YTD. Matriz por canal con semáforo. | PORTADA |
| 2 | Real vs ppto | Combo mensual real / presupuesto / año anterior, cascada del desvío YTD por canal, líneas del acumulado YTD y matriz por agencia. | VENTAS (82 visuales) |
| 3 | Cierre del mes | KPIs del mes de corte, **una matriz por canal con formato condicional** (real, ppto a la fecha, proyección, % cierre proyectado) y barras proyección vs presupuesto. | PROYECCIÓN (144 visuales) |
| 4 | Conciliación | Producción vs contable por mes, backlog por antigüedad, timing de contabilización y matriz por agencia. | TIMING (70 visuales) |
| 5 | Precio y PVM | Cascada **precio-volumen-mix** vs año anterior, kilos y tarifa por mes, tabla de tarifas por cliente. | TARIFAS |
| 6 | Clientes y pipeline | Pareto 80/20 de clientes, pipeline bruto vs ponderado por etapa y tabla de leads. | nueva |

Pasa de **~320 visuales** (con 2 visuales personalizados y marcadores) a **189
visuales nativos**, de los que unos 90 son marcos y textos de cabecera y KPI.

## 4. Formato condicional

- Semáforo de cumplimiento (medidas `Color % …`): `≥ 100 %` verde, `95–100 %` ámbar,
  `< 95 %` rojo. Se aplica al color de fuente en matrices y KPI.
- Desvíos y variaciones (medidas `Color Desvío …`, `Color Var …`): verde si es
  favorable, rojo si no.

## 5. Comprobación de cifras

Con el filtro en **noviembre de 2026**, *Cierre del mes* debe mostrar venta contable
real **791.163,47** y proyección de cierre **1.648.257,23**, y la venta diaria
promedio **65.930,29** (`docs/INFORME_EJECUCION.md` §8.1–8.2). En *Precio y PVM*, la
barra total de la cascada debe ser igual a la venta contable YTD.

## 6. Regenerar o validar

```powershell
python portafolio_bi/scripts/validar_pbir.py
python portafolio_bi/scripts/verificar_confidencialidad.py
```

## 7. Capturas

Exportar cada página como imagen y guardarla en `docs/capturas/` para el README.
