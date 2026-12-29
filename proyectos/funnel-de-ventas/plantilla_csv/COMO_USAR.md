# Cómo usar la plantilla: Funnel de ventas

Es el mismo informe de Power BI, pero lee archivos CSV: no necesita SQL Server. **Todos los datos son simulados** y Vitarenor es una empresa ficticia.

## Requisitos

- Windows 10 u 11.
- [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop), gratuito y actualizado. El modelo usa funciones de DAX que las versiones antiguas no abren.

## Pasos

1. **Copia los CSV** (carpeta `datos`) en `C:\Datos\funnel-de-ventas\`. Los archivos van directamente ahí, sin otra carpeta dentro.
2. **Abre** la plantilla `.pbit` o el proyecto `FunnelVentas_CSV.pbip`.
3. Si pide **`CarpetaDatos`**, escribe la ruta completa de esa carpeta y pulsa **Cargar**. Si no la pide, pulsa **Inicio → Actualizar**.
4. **Comprueba** cuatro cifras, sin filtros:

| Página | Cifra | Valor |
| --- | --- | ---: |
| Forecast | Forecast declarado | S/ 10,45 M |
| Forecast | Forecast creíble | S/ 6,61 M |
| Funnel | Tasa de cierre | 40,4 % |
| Cartera | Brecha de cartera en soles | S/ 4,80 M |

## Usar otra carpeta

En **Transformar datos → Editar parámetros**, cambia `CarpetaDatos` por la ruta nueva, acepta y pulsa **Actualizar**. Funciona con o sin la barra final.

## Usar tus propios datos

Reemplaza las filas de los CSV y conserva los nombres de los archivos y de las columnas. El significado de cada columna está en `docs/diccionario_datos.md`, en el repositorio del proyecto.

- UTF-8, columnas separadas con `,`, punto decimal y fechas `AAAA-MM-DD`.
- El informe calcula los importes, pero **no vuelve a medir la conversión observada, la situación de cada venta ni las fotos mensuales**: llegan calculadas en `Etapa.csv`, `Oportunidad.csv` y `Foto mensual.csv`. Con datos propios hay que recalcularlas; las reglas están en `docs/supuestos.md`.

## Problemas comunes

- **«No se pudo encontrar el archivo …csv»:** `CarpetaDatos` no apunta a la carpeta que contiene los CSV.
- **Las páginas salen vacías:** falta pulsar **Actualizar**.
- **Un número sale mal o da error de tipo:** Excel suele cambiar el punto decimal y las fechas al guardar un CSV. Vuelve a copiar el original.
