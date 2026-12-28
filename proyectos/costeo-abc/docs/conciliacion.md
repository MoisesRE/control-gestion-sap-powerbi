# Conciliación y controles (Fase 4)

Control del reparto ABC de Andes Cargo S.A.C. contra las referencias de conciliación de `data/ref/`.
Todo importe está en soles (S/) con el signo de la convención: costos negativos, ingresos positivos.

## Metodología

1. **Conservación**, calculada de forma independiente del reparto (consultas estáticas sobre `stg`):
   - *Reglas de pool* (`ctl.vw_conservacion_costo`): por mes × regla, total repartido contra `pool del mes × % personal`.
     El pool esperado sale de `ctl.vw_pool_esperado`, con los filtros escritos a mano, sin leer `cfg`. Un pool sin
     filas en el hecho aparece como desviación del 100 %.
   - *Reglas de costo directo* (`ctl.vw_conservacion_directo`): suma del hecho contra suma de la columna origen filtrada.
   - *Configuración* (`ctl.pool_mensual`): el pool según `cfg` (`pool_cfg`) debe ser igual al estático (`pool`).
2. **Conciliación por código** (`ctl.vw_conciliacion_referencia`): por mes × código, compara el hecho contra
   `ref_costos_distribuidos_codigo_mes` y asigna semáforo: `≤5 %` OK, `≤10 %` revisar, `>10 %` error.
3. **Conciliación por canal y etapa** (`ctl.vw_conciliacion_canal`, `ctl.vw_conciliacion_etapa`).
4. **Calidad** (`ctl.vw_calidad_datos`): conteo y monto de casos conocidos de `diccionario_datos.md §5`.
5. **Resumen** (`ctl.usp_resumen_controles`): pantalla única con semáforos, conservación, calidad y top desviaciones.

## Resultado

| Semáforo (mes × código) | Pares |
|---|---|
| OK | 1 194 |
| Revisar | 3 |
| Revisar (conocido) | 21 |
| Error | 0 |
| **Total** | **1 218** |

- **OK = 98,0 %** del total; excluyendo los casos conocidos, **99,7 %**.
- **Conservación, reglas de pool** (22 reglas, 495 pares mes × regla): desviación máxima **0,21 %** (regla R29); el resto de
  reglas queda por debajo de 0,01 %.
- **Conservación, costo directo** (17 reglas, 430 pares): **0 diferencias**.
- **Configuración contra especificación**: 0 pools distintos.

## Desviaciones explicadas

| Caso | Código(s) | Mes | Desv. | Explicación |
|---|---|---|---|---|
| Revisar | AL-007 (R18) | 2025-02 / 2026-10 | +8,1 % / −6,2 % | L2: insumos y referencia pueden diferir hasta ±5 %; el neto pequeño frente al bruto amplifica el error. |
| Revisar | TR-001 (R19) | 2026-03 | −7,3 % | L1: reparto intercompany aproximado; TR-001 + CH-009 conservan el pool. |
| Conocido | CH-009 (R19) | varios | hasta ~30 % | L1: `Total_Peso` reemplazado por cascada; conciliar TR-001 + CH-009 (total exacto). |
| Conocido | AL-010 (R14) | 2026 | >5 % | L2: pool neto pequeño frente al bruto. |
| Conservación | R29 | 2025-03 | 0,21 % | L3: costos < 0,0001 redondeados a 0 con pool de ≈ 41 S/. |

## Calidad de datos

| Caso | Conteo | Monto (S/) |
|---|---|---|
| Documentos sin cliente | 42 537 | −36 545,72 |
| Documentos sin canal | 0 | 0,00 |
| Documentos sin localidad | 29 088 | 921 425,88 |
| Pesos ≤ 0 | 3 530 969 | 1 875 820,24 |
| Códigos sin actividad | 0 | 0,00 |
| Documentos con número 0 | 9 | −218,95 |
| Período anómalo 8365 | 8 | 0,00 |

Los casos de calidad corresponden a `diccionario_datos.md §5` (Q1–Q9) y no alteran los totales conciliados.

## Tamaño del agregado de reporte

`rpt.fact_costo_mensual` tiene **2,72 M filas**, por encima del objetivo inicial de 2 M. Se acepta así:

- El aumento viene de añadir Origen y Destino, que usa la página de Transporte y Distribución (matriz de ruta y mapa de
  calor). Sin esas dos columnas el agregado tenía 641 mil filas, pero no habría análisis por ruta.
- El costo es bajo: el `.pbix` pesa 26,7 MB (límite propuesto: 50 MB).
- Un segundo agregado por ruta bajaría de 2 M filas, pero duplicaría medidas y relaciones, y los filtros de cliente y
  de ruta dejarían de cruzarse.

Si el volumen creciera (más años), el siguiente paso sería ese segundo agregado ruta × mes.
