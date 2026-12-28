# Base de datos `BSC_QoriValle`

Se construye con un solo comando, desde la carpeta del proyecto:

```powershell
python scripts/ejecutar_todo.py --prueba
```

| Opción | Qué hace |
|---|---|
| (ninguna) | Genera los CSV, recrea las tablas, carga dos veces, valida y escribe los documentos |
| `--recrear` | Lo mismo, pero antes elimina `BSC_QoriValle` y la crea de nuevo |
| `--prueba` | Reconstruye todo dos veces desde cero y compara tablas y CSV |

| Script | Contenido |
|---|---|
| `00_crear_bd.sql` | Crea la base si falta y la marca como propia del proyecto |
| `01_esquemas.sql` | Esquemas y tablas de auditoría |
| `02_staging.sql` | Una tabla de paso por CSV |
| `03_dimensiones.sql` | Dimensiones, claves y restricciones |
| `04_hechos.sql` | Hechos base, KPI mensual y cumplimiento de referencia |
| `05_carga.sql` | Procedimientos de carga a `dim` y `fact` |
| `06_indicadores.sql` | Cálculo de los 45 KPI, metas e impacto en S/ |
| `07_cumplimiento.sql` | Consolidación KPI → objetivo → perspectiva → total |
| `08_vistas_rpt.sql` | Vistas para Power BI y vista de referencia |
| `09_validaciones.sql` | Procedimiento maestro, huellas y validaciones |
| `99_eliminar_bd.sql` | Elimina la base, solo si lleva la marca del proyecto |

Power BI carga las ocho vistas del esquema `rpt`: `Fecha`, `Unidad`, `Estado`, `Indicador`, `IndicadorMensual`, `Iniciativa`, `IniciativaIndicador` y `AvanceIniciativa`.

Las columnas de cada vista están en el [diccionario de datos](../docs/diccionario_datos.md), que se regenera con `python scripts/diccionario.py`. Los resultados de las 29 validaciones están en [validacion_sql.md](../docs/validacion_sql.md).
