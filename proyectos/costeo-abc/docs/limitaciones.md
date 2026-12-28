# Limitaciones conocidas de los datos (Fase 1)

Lo que **no** se pudo reproducir exactamente a partir de `data/anon/` y cómo tratarlo en la conciliación (Fase 4).
Ninguna limitación impide construir el reparto; solo explican desviaciones esperadas contra `data/ref/`.

| # | Limitación | Afecta a | Tratamiento | Desviación esperada |
|---|---|---|---|---|
| L1 | `z2_intercompany.csv` no trae `Total_Peso` (ni `Agencia_Corregida`, `Razon_Social`, `costo_total`): en el modelo original eran columnas calculadas y no se exportaron. | R19 `Y3_Troncal_Intercompany` (TR-001 / CH-009) | Cascada de reemplazo por documento (ver abajo). | Total TR-001 + CH-009 exacto (= pool). Reparto entre códigos aproximado: **CH-009 ≈ −8 %** en el total; meses individuales hasta ~30 %. TR-001 ≈ +0,3 %. |
| L2 | Los importes de `bd_costos` y la referencia pueden diferir hasta ±5 %. En meses donde el pool **neto** es pequeño frente al **bruto** (anulaciones +X/−X) el error relativo del neto se amplifica. | Reglas de pool sobre `bd_costos`, sobre todo AL-010 (R14) | Semáforo «revisar» (no «error») cuando la desviación supere ±5 % y el pool neto sea < 40 % del bruto. | AL-010: 5 de 24 meses fuera de ±5 % (total ≈ −8 %). |
| L3 | Montos y pesos con 4 decimales: costos de `bd_age_costos` menores a 0,0001 quedaron en 0. | Estibas / Montacargas (CA-002, CA-004, CH-005, CH-013) | Comparar importes, no conteos de filas. Si la regla filtra `costo <> 0` habrá menos filas que en la referencia. | Importes: 0 %. Columna `Filas` de `ref_*`: no comparable. |
| L4 | `Filas` de `ref_*` cuenta filas vacías de R02 en el original. | AD-004 | Ignorar `Filas` en ese código. | — |
| L5 | `bd_costos.Texto de pedido`: el texto libre no se incluye; solo hay valores numéricos. | Ninguna regla (columna sin uso) | Omitir la columna en `dw`. | — |
| L6 | Período anómalo `Ejercicio = 8365, Período = 2` en `ref_*` (fecha de manifiesto mal digitada en origen). | RR-002, SD-001 (8 filas) | Excluir de `dim_fecha` y del reparto; reportarlo en `ctl.vw_calidad_datos`. | Importe pequeño; ver `diccionario_datos.md` §5 (Q1). |
| L7 | Los insumos y la referencia no son idénticos: pueden diferir hasta ±5 %. | Toda la conciliación | Tolerancia base ±5 % por mes × código. | — |

## L1 · Regla de reemplazo para `Total_Peso` (R19)

En el original: `Costo = pool × Total_Peso_fila / SUM(Total_Peso) del mes`. Sin `Total_Peso`, el peso de cada fila de
`z2_intercompany` se obtiene por documento (`prefijo_documento_equiv` + `|` + `numero_documento_equiv`):

1. `SUM(bd_ventas.Peso_Produccion)` del documento (unión por `bd_ventas.Serie` y `num_documento`);
2. si no hay, `MAX(bd_age_costos.peso_total)` del documento (`serie`, `numero`);
3. si no hay, `MAX(total_peso)` de `z2_transporte_tercero` ∪ `z2_transporte_propio`;
4. si no hay, 0.

Por qué se desvía: el peso de reemplazo no es idéntico al peso de producción que usaba el original; la diferencia pesa
más en los documentos del canal `CH Intercompany` (sin venta asociada, resueltos por los pasos 2–4). El pool del mes se conserva, así que lo que
pierde CH-009 lo gana TR-001.

En la Fase 4, marcar CH-009 como «revisar — limitación L1» en `ctl.vw_conciliacion_referencia` y conciliar además la
suma TR-001 + CH-009 por mes (debe quedar dentro de ±5 %).
