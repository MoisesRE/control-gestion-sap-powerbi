# Reglas de reparto ABC — especificación (fuente: DAX del modelo original, traducido a datos anonimizados)

Este documento describe, regla por regla, cómo se construye la tabla de hechos **`00_Costos_Distribuidos`** del reporte
original, para reimplementarla en SQL Server (Fase 3: `cfg.regla_reparto`, `dw.usp_reparto_*`).
Todos los literales (CeCos, cuentas, códigos, agencias, clientes, canales) ya están **traducidos a los valores de
`data/anon/`**. Los nombres de columna son los de los CSV.

> **Cuántas piezas son.** El plan habla de 41 tablas; el `UNION` real tiene **40**: `BD_Ingresos` + 39 tablas `Y*`.
> (`Y6_Agencia_noasignados` existe en el modelo pero **no** entra en el `UNION`: no se implementa.)

---

## 1. Estructura común del hecho

Cada pieza devuelve exactamente estas 15 columnas, en este orden, y el hecho es el `UNION ALL` de las 40 piezas:

| # | Columna | Tipo | Contenido |
|---|---|---|---|
| 1 | `Ejercicio` | int | Año contable (2024–2027 en los datos anonimizados) |
| 2 | `Período contable` | int | Mes 1–12 |
| 3 | `Fe_contabilización` | date | Fecha del documento de venta; en las piezas que salen de tablas de drivers = `DATEFROMPARTS(Ejercicio, Periodo, 1)` |
| 4 | `fuente_venta` | varchar | `Comun` / `Institucional` / `COMP` / `''` |
| 5 | `RUC_DNI` | varchar | RUC/DNI del cliente (texto); `''` si no se encuentra |
| 6 | `Canal_Venta` | varchar | Canal de venta (ver `id_canal_venta.csv`) |
| 7 | `agencia` | varchar | Agencia del documento |
| 8 | `razon_social` | varchar | Cliente |
| 9 | `Serie` | varchar | Serie del documento (4 caracteres) |
| 10 | `num_documento` | varchar | Número del documento |
| 11 | `origen` | varchar | Pool de costo: CeCo(s) de origen, `'Ventas'`, `'CECO-AGEN'`, `'APOYO DIRECTO'` o código de equipo |
| 12 | `Codigo` | varchar | Código de actividad (FK a `id_actividades.CODIGO`) |
| 13 | `Actividad` | varchar | Nombre de actividad escrito por la regla (texto; ver §6.3) |
| 14 | `Costo` | decimal | Importe en S/ con signo |
| 15 | `Peso` | decimal | kg del documento (se **repite** en cada actividad del documento) |

`Serie|num_documento` identifica el documento en todas las piezas (es la clave para localidades e intercompany).

### Convención de signos
- **Ingresos positivos** (`Codigo = 'VE-001'`, `Costo = Venta_contable`).
- **Costos negativos**: `bd_costos.[Valor/Moneda objeto]` ya está con signo negativo para gastos, y las columnas de costo
  de las tablas de drivers (`z2_*`, `z3_*`, `bd_age_costos`, `bd_hub_sur_costos`, `costos_equipos_propios`) también.
  **Ninguna regla cambia el signo**: el importe pasa tal cual.
- Excepción esperable: `TC-001` (tipo de cambio) suele ser **positivo** (ganancia por diferencia de cambio).
- Las medidas del reporte invierten el signo: `Costo Total = −SUM(Costo)` para `TIPO IN ('Costo','Costo Hundido')`;
  `Venta = SUM(Costo)` para `TIPO = 'Ingreso'`; `Peso Venta = SUM(Peso)` para `TIPO = 'Ingreso'`.

### Columnas calculadas del hecho (resolver en SQL, no en DAX)

```sql
-- clave del documento de cada fila del hecho
Clave = f.Serie + '|' + f.num_documento          -- p. ej. '0908|57177066'

localidad_origen  = COALESCE(rp.localidad_origen,  'Sin Origen')
localidad_destino = COALESCE(rp.localidad_destino, 'Sin Destino')
-- LEFT JOIN id_resumen_produccion rp ON rp.Clave_Compuesta = f.Serie + '|' + f.num_documento
-- (id_resumen_produccion tiene una fila por Clave_Compuesta)

Ruta = CASE WHEN localidad_origen <= localidad_destino            -- par NO dirigido, orden alfabético
            THEN localidad_origen + '-' + localidad_destino
            ELSE localidad_destino + '-' + localidad_origen END   -- comparación sin distinguir mayúsculas (collation CI)

Intercompany = CASE WHEN EXISTS (SELECT 1 FROM z2_intercompany z
                                 WHERE z.Clave_Compuesta = f.Serie + '|' + f.num_documento)
                    THEN 'Si' ELSE 'No' END
```
- La serie que entra en la clave es la columna `Serie` **de la fila del hecho**: `bd_ventas.Serie` (4 caracteres, con
  ceros a la izquierda) en las piezas basadas en ventas; `prefijo_documento_equiv` en las de `z2_*`/`z3_*`; `serie` en
  las de `bd_age_costos`/`bd_hub_sur_costos`. Las tres comparten formato.
- `Y10` (equipos inactivos) tiene `Serie = num_documento = ''` → clave `'|'` → `Sin Origen` / `Sin Destino` / `No`.

---

## 2. Patrones de cálculo (pseudo-SQL)

Notación: `E, P` = Ejercicio y Período de la fila del universo. Todas las agregaciones son **por `Ejercicio` y
`Período`** (en `bd_costos`: `Ejercicio`, `[Período]`; en `bd_ventas`: `Ejercicio`, `[Período contable]`; en
`bd_personal`: `[Año]`, `Periodo`).

```sql
-- Pool de costo mensual (solo reglas que leen bd_costos)
pool(E,P) = SELECT SUM([Valor/Moneda objeto]) FROM bd_costos
            WHERE Ejercicio = E AND [Período] = P AND <filtros del pool>

-- % de dedicación de personal (solo PESO_X_PCT_PERSONAL y VENTA_X_PCT_PERSONAL)
pct(E,P) = COALESCE((SELECT Porcentaje FROM bd_personal
                     WHERE [Año] = E AND Periodo = P AND Codigo = <código destino>), 0)

-- Denominadores sobre el UNIVERSO de documentos de la regla (mismo mes)
PesoMes(E,P)  = SUM(Peso_Produccion) del universo en (E,P)
VentaMes(E,P) = SUM(Venta_contable)  del universo en (E,P)
```

| Tipo de driver | Fórmula por documento `d` del universo | Caso especial |
|---|---|---|
| `PESO` | `Costo = pool × Peso_d / PesoMes` | `PesoMes = 0` → 0 |
| `PESO_X_PCT_PERSONAL` | `Costo = pool × pct × Peso_d / PesoMes` | `PesoMes = 0` **o** `pct = 0` → 0 |
| `OTRO (VENTA)` | `Costo = pool × Venta_d / VentaMes` | `VentaMes = 0` → 0 |
| `OTRO (VENTA_X_PCT_PERSONAL)` | `Costo = pool × pct × Venta_d / VentaMes` | `VentaMes = 0` o `pct = 0` → 0 |
| `COSTO_DIRECTO_GUIA` | `Costo = <columna de costo>` de la fila de `z2_*` / `z3_*` (costo ya asignado a la guía) | filtro por `tipo_manifiesto` |
| `COSTO_AGENCIA` | `Costo = <columna de costo>` de la fila de `bd_age_costos` / `bd_hub_sur_costos` | filtro `<> 0` / no vacío según regla |
| `OTRO (EQUIPO)` | `Costo = Costo_Total` del equipo-mes, sin documento | — |

Notas comunes:
- **Sin pool en el mes** (no hay filas en `bd_costos`): en DAX el costo queda `BLANK` pero la fila existe. En SQL usar
  `COALESCE(pool,0)` → filas con `Costo = 0` (o no insertarlas: no cambia ningún total). Ocurre en 2027-01: los ventas
  llegan hasta 2027-01 pero `bd_costos` solo cubre 2025–2026.
- **Conservación**: cuando el denominador ≠ 0, `Σ Costo` del mes = `pool × pct` exacto (base del control
  `ctl.vw_conservacion_costo`).
- **Comparaciones con NULL** (semántica DAX que hay que replicar):
  - `col <> 'X'` en DAX **incluye** los vacíos → en SQL `ISNULL(col,'') <> 'X'`.
  - `NOT (col IN {...})` **incluye** los vacíos → `(col IS NULL OR col NOT IN (...))`.
  - `costo <> 0` en DAX **excluye** los vacíos (BLANK = 0) → `ISNULL(costo,0) <> 0`.
- **`fuente_venta` y `RUC_DNI` en las piezas de drivers**: el original los busca en `bd_ventas` con
  `Serie_original = <serie de la fila> AND num_documento = <número>` y toma el primero no vacío
  (`FIRSTNONBLANK` ≈ `MIN`; en `Y3_Troncal_Intercompany`, `MAX`); si no hay, `''`. Como `Serie_original` no tiene los
  ceros a la izquierda, el original **pierde** las series numéricas (≈ 84 % de coincidencia vs ≈ 95 % usando `Serie`).
  **Implementación recomendada**: buscar por `bd_ventas.Serie` (no afecta ningún importe). `RUC_DNI` como texto.
- `Fe_contabilización`: piezas basadas en `bd_ventas`/`bd_ventas_trazabilidad` → la del documento; resto → día 1 del mes.

### Universo «SEDE_CENTRAL» (lo usan 9 reglas)
```sql
FROM bd_ventas v
WHERE v.agencia IN ('Oficina Central', 'O.P. Sede Costa', 'Televentas')
   OR (v.agencia = 'Oficina In-House 04' AND v.razon_social = 'Cliente 1397')
   OR (v.agencia = 'Oficina In-House 01' AND v.razon_social = 'Cliente 2777')
```
(documentos de la oficina central, su sede de la costa, televentas y dos oficinas in-house solo con su cliente anfitrión).

### Columnas de salida «STD»
Cuando una regla dice **salida STD de `<tabla>`**: `Ejercicio, [Período contable], Fe_contabilización, fuente_venta,
RUC_DNI, Canal_Venta, agencia, razon_social, Serie, num_documento` se copian de la fila del universo (`bd_ventas` o
`bd_ventas_trazabilidad`), `Peso = Peso_Produccion`, y `origen/Codigo/Actividad/Costo` según la regla.

### Salida «DRV» (piezas de tablas de drivers)
`Ejercicio = Ejercicio`, `[Período contable] = Periodo`, `Fe_contabilización = DATEFROMPARTS(Ejercicio,Periodo,1)`,
`fuente_venta`/`RUC_DNI` por búsqueda en `bd_ventas` (ver arriba), `Serie`/`num_documento` = serie y número de la fila
(`prefijo_documento_equiv`/`numero_documento_equiv` o `serie`/`numero`), y `Canal_Venta`, `agencia`, `razon_social`,
`Costo`, `Peso` según la regla.

---

## 3. Tabla resumen de las 40 piezas

`CeCos 058/111` = `('CC-058','CC-111')`. `Etapa` según `id_actividades.csv`.

| ID | Tabla origen (nombre neutral) | Código → actividad | Etapa | Pool / costo | Driver | Universo |
|---|---|---|---|---|---|---|
| R00 | `BD_Ingresos` | VE-001 Ingresos | 0-Ventas | `Venta_contable` | — (ingreso) | `bd_ventas` (todo) |
| R01 | `Y1_Administracion_Gestion_Est` | AD-001 | 1-Administración | CC-144, `Costo y Gasto` ≠ Ventas Cargo | OTRO (VENTA) | `bd_ventas` |
| R02 | `Y1_Administracion_Institucional` | AD-004 | 1-Administración | CC-038 | OTRO (VENTA) | `bd_ventas` (solo Institucional recibe costo) |
| R03 | `Y1_Administracion_Comun` | AD-004 | 1-Administración | CC-032 | OTRO (VENTA) | `bd_ventas` con `fuente_venta='Comun'` |
| R04 | `Y1_Administracion_Seguros` | AD-003 | 1-Administración | CeCos 058/111, SEGD, VIG. Y SEGUR, Grupo Seguros | OTRO (VENTA) | `bd_ventas` |
| R05 | `Y1_Administracion_Otros` | AD-002 | 1-Administración | CeCos 058/111, OTROS, Grupo ∉ 4 grupos | PESO | `bd_ventas` |
| R06 | `Y2_Almacen_Distribucion` | AL-008 | 2-Almacen Central | CC-015 | PESO_X_PCT_PERSONAL | `bd_ventas_trazabilidad` |
| R07 | `Y2_Almacen_Almacen` | AL-012 | 2-Almacen Central | CC-015 | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R08 | `Y2_Almacen_Innovacion` | AL-005 | 2-Almacen Central | CC-015 | OTRO (VENTA_X_PCT_PERSONAL) | SEDE_CENTRAL |
| R09 | `Y2_Almacen_Fulfillment` | AL-013 | 2-Almacen Central | CC-015 | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R10 | `Y2_Almacen_Supervision_2` | AL-006 | 2-Almacen Central | CC-015 | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R11 | `Y2_Almacen_Supervision_3` | AL-009 | 2-Almacen Central | CeCos 058/111, MANO DE OBRA, 2 grupos | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R12 | `Y2_Almacen_Crossdocking` | AL-011 | 2-Almacen Central | ídem R11 | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R13 | `Y2_Almacen_Montacarga` | AL-001 | 2-Almacen Central | ídem R11 | PESO_X_PCT_PERSONAL | SEDE_CENTRAL |
| R14 | `Y2_Almacen_Otros_Cargo` | AL-010 | 2-Almacen Central | 7 CeCos, cuenta ≠ CTA-0183 | PESO | `bd_ventas` |
| R15 | `Y2_Almacen_Alquiler` | AL-003 | 2-Almacen Central | CeCos 058/111, ALQUILERES | OTRO (VENTA) | `bd_ventas` |
| R16 | `Y2_Almacen_Mantenimiento` | AL-004 | 2-Almacen Central | CeCos 058/111, MANTENIMIENTO, Mantenimiento Diversos | OTRO (VENTA) | `bd_ventas` |
| R17 | `Y2_Almacen_Seguridad` | AL-002 | 2-Almacen Central | CeCos 058/111, SEGD, VIG. Y SEGUR, Grupo Seguridad | OTRO (VENTA) | `bd_ventas` |
| R18 | `Y2_Almacen_Act_Complem` | AL-007 | 2-Almacen Central | CeCos 058/111, OTROS, Grupo ∈ 4 grupos | PESO | `bd_ventas` |
| R19 | `Y3_Troncal_Intercompany` | TR-001 / CH-009 | 3-Troncales / 10-Costos Hundidos | CC-058/101/111 × agrupadores troncal propio e intercompany | PESO (sobre `z2_intercompany`) | `z2_intercompany` |
| R20 | `Y3_Troncal_Propios` | TR-002 / CH-007 | 3-Troncales / 10 | `z2_transporte_propio.Costo_total_propio` | COSTO_DIRECTO_GUIA | troncal |
| R21 | `Y3_Troncal_Aereo` | TR-003 / CH-012 | 3-Troncales / 10 | `z2_transporte_aereo.costo_aereo` | COSTO_DIRECTO_GUIA | todo |
| R22 | `Y3_Troncal_Terceros` | TR-004 / CH-003 | 3-Troncales / 10 | `z2_transporte_tercero.Costo_total_tercero` | COSTO_DIRECTO_GUIA | troncal |
| R23 | `Y4_Reparto_Propios` | RR-003 / CH-011 | 4-Recojo y Reparto / 10 | `z2_transporte_propio.costo_equipo_propio` | COSTO_DIRECTO_GUIA | reparto |
| R24 | `Y4_Reparto_Terceros` | RR-001 / CH-010 | 4-Recojo y Reparto / 10 | `z2_transporte_tercero.Costo_total_tercero` | COSTO_DIRECTO_GUIA | reparto |
| R25 | `Y4_Transferencia_Propios` | RR-002 / CH-004 | 4-Recojo y Reparto / 10 | `z2_transporte_propio.costo_equipo_propio` | COSTO_DIRECTO_GUIA | transferencia |
| R26 | `Y4_Transferencia_Terceros` | RR-004 / CH-006 | 4-Recojo y Reparto / 10 | `z2_transporte_tercero.Costo_total_tercero` | COSTO_DIRECTO_GUIA | transferencia |
| R27 | `Y5_Estibas_Estibas` | CA-004 / CH-005 | 5-Estibas / 10 | `bd_age_costos.costo_estibas` | COSTO_AGENCIA | `costo_estibas <> 0` |
| R28 | `Y5_Estibas_Montacargas` | CA-002 / CH-013 | 5-Estibas / 10 | `bd_age_costos.costo_montacarga` | COSTO_AGENCIA | `costo_montacarga <> 0` |
| R29 | `Y5_Estibas_Alquiler_Mont` | CA-005 | 5-Estibas | CeCos 058/111, ALQUILERES PROVINCIAS | PESO | SEDE_CENTRAL |
| R30 | `Y6_Agencia_Operacion` | CA-003 / CH-002 | 6-Agencia \| Cedis / 10 | `bd_age_costos.costo_agencia_total` | COSTO_AGENCIA | `Ceco_Agencia` no vacío |
| R31 | `Y7_HubSur_Operaciones` | HS-002 / CH-008 | 7-Hub Sur / 10 | `bd_hub_sur_costos.CF_Super_Ope` | COSTO_AGENCIA | todo |
| R32 | `Y7_HubSur_Crossdocking` | HS-001 / CH-008 | 7-Hub Sur / 10 | `bd_hub_sur_costos.CF_Opera_Cro` | COSTO_AGENCIA | todo |
| R33 | `Y7_HubSur_TransLocal` | HS-004 / CH-008 | 7-Hub Sur / 10 | `bd_hub_sur_costos.CF_Local_Pro` | COSTO_AGENCIA | todo |
| R34 | `Y7_HubSur_Fijos` | HS-003 / CH-008 | 7-Hub Sur / 10 | `bd_hub_sur_costos.CF_Fijos_Otro` | COSTO_AGENCIA | todo |
| R35 | `Y8_Tipo_de_Cambio` | TC-001 | 8-Tipo de Cambio | CC-049, cuenta = CTA-0183 | OTRO (VENTA) | `bd_ventas` |
| R36 | `Y9_Soporte_Agencia` | SD-003 | 9-Apoyo Directo | `bd_age_costos.costo_soporte_total` | COSTO_AGENCIA | `Canal_Venta <> 'CH Agencias'` |
| R37 | `Y9_Soporte_Mantenimiento` | SD-001 | 9-Apoyo Directo | `z3_soporte_mantenimiento.costo_soporte_mto` | COSTO_DIRECTO_GUIA | `Venta_contable <> 0` |
| R38 | `Y9_Soporte_Prevencion` | SD-002 | 9-Apoyo Directo | CeCo APOYO DIRECTO, cuenta Prevencion | OTRO (VENTA) | `bd_ventas` |
| R39 | `Y10_Equipos_Inactivos` | CH-001 | 10-Costos Hundidos | `costos_equipos_propios.Costo_Total` | OTRO (EQUIPO) | No Distribuido, Movil/Troncal |

Agrupación sugerida para los procedimientos de la Fase 3: `usp_reparto_por_driver` → R01–R18, R29, R35, R38 (y R19 con
universo `z2_intercompany`); `usp_reparto_costo_directo` → R20–R26, R37, R39; `usp_reparto_agencia` → R27, R28, R30–R34,
R36; ingresos → R00.

---

## 4. Especificación detallada por regla

Para todas las reglas de pool (`bd_costos`) la agregación es `GROUP BY Ejercicio, [Período]` y se une al universo por
`Ejercicio = Ejercicio AND [Período] = [Período contable]`.

### R00 · `BD_Ingresos` → `VE-001` «Ingresos» (0-Ventas)
- Universo: `bd_ventas` completo (una fila por fila de ventas).
- Salida STD de `bd_ventas`; `origen = 'Ventas'`, `Costo = Venta_contable` (positivo), `Peso = Peso_Produccion`.

### Etapa 1 — Administración (pool `bd_costos`, reparto sobre todas las ventas)

**R01 · `Y1_Administracion_Gestion_Est` → `AD-001` «Gestion Estrategica»**
- Pool: `[CeCo FINAL] = 'CC-144' AND ISNULL([Costo y Gasto],'') <> 'Ventas Cargo'`.
- Driver OTRO (VENTA): `Costo = CASE WHEN VentaMes = 0 THEN 0 ELSE pool × Venta_contable / VentaMes END`, `VentaMes` sobre todo `bd_ventas`.
- Universo `bd_ventas`. Salida STD; `origen = 'CC-144'`.

**R02 · `Y1_Administracion_Institucional` → `AD-004` «Gestion Comercial»**
- Pool: `[CeCo FINAL] = 'CC-038'`.
- `VentaMes = SUM(Venta_contable)` de `bd_ventas` con `fuente_venta = 'Institucional'` en el mes.
- `Costo = CASE WHEN fuente_venta = 'Institucional' THEN pool × Venta_contable / NULLIF(VentaMes,0) (0 si VentaMes=0) ELSE NULL END`.
- **Caso especial**: el original emite **todas** las filas de `bd_ventas` (las no institucionales con `Costo` vacío). En
  SQL basta con insertar solo `fuente_venta = 'Institucional'` (los totales no cambian; el conteo `Filas` de AD-004 en
  `ref_*` incluye esas filas vacías).
- Salida STD; `origen = 'CC-038'`.

**R03 · `Y1_Administracion_Comun` → `AD-004` «Gestion Comercial»**
- Pool: `[CeCo FINAL] = 'CC-032'`.
- Universo y denominador: `bd_ventas` con `fuente_venta = 'Comun'`. OTRO (VENTA). Salida STD; `origen = 'CC-032'`.
- Mismo código que R02: AD-004 = institucional + común.

**R04 · `Y1_Administracion_Seguros` → `AD-003` «Seguros de Transporte»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'SEGD, VIG. Y SEGUR' AND Grupo = 'Seguros'`.
- OTRO (VENTA) sobre todo `bd_ventas`. Salida STD; `origen = 'CC-058'` (solo el primer CeCo, aunque el pool suma ambos).

**R05 · `Y1_Administracion_Otros` → `AD-002` «Gastos Viaje, Sum. y Dep.»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'OTROS' AND (Grupo IS NULL OR Grupo NOT IN ('Depreciacion','Gastos de Viaje','Suministros','Ingresos Diversos'))`.
- Driver PESO sobre todo `bd_ventas`: `Costo = CASE WHEN PesoMes = 0 THEN 0 ELSE pool × Peso_Produccion / PesoMes END`.
- Salida STD; `origen = 'CC-058'`. (Complementaria de R18: mismo CeCo y grupo operativo, grupos opuestos.)

### Etapa 2 — Almacén Central

**R06 · `Y2_Almacen_Distribucion` → `AL-008` «Distribución»**
- Pool: `[CeCo FINAL] = 'CC-015'`. `pct = bd_personal(Año,Periodo,'AL-008')`.
- Universo: **`bd_ventas_trazabilidad`** completo; `PesoMes = SUM(Peso_Produccion)` de esa tabla en el mes.
- PESO_X_PCT_PERSONAL: `Costo = CASE WHEN PesoMes = 0 OR pct = 0 THEN 0 ELSE pool × pct × Peso_Produccion / PesoMes END`.
- Salida STD de `bd_ventas_trazabilidad`; `origen = 'CC-015'`.

**R07 · `Y2_Almacen_Almacen` → `AL-012` «Gestión de Almacen»**
- Pool `CC-015`; `pct` de `AL-012`; universo SEDE_CENTRAL; PESO_X_PCT_PERSONAL (`PesoMes` sobre SEDE_CENTRAL).
- Salida STD; `origen = 'CC-015'`.

**R08 · `Y2_Almacen_Innovacion` → `AL-005` «Innovación y Desarrollo»**
- Pool `CC-015`; `pct` de `AL-005`; universo SEDE_CENTRAL.
- OTRO (VENTA_X_PCT_PERSONAL): `Costo = CASE WHEN VentaMes = 0 OR pct = 0 THEN 0 ELSE pool × pct × Venta_contable / VentaMes END` (`VentaMes` sobre SEDE_CENTRAL).
- Salida STD; `origen = 'CC-015'`.

**R09 · `Y2_Almacen_Fulfillment`** (tabla original con nombre mal escrito «Fulfillmet») **→ `AL-013` «Gestión de Fulfillmet»**
- Pool `CC-015`; `pct` de `AL-013`; SEDE_CENTRAL; PESO_X_PCT_PERSONAL. `origen = 'CC-015'`.

**R10 · `Y2_Almacen_Supervision_2` → `AL-006` «Supervisión Operaciones»**
- Pool `CC-015`; `pct` de `AL-006`; SEDE_CENTRAL; PESO_X_PCT_PERSONAL. `origen = 'CC-015'`. *(Validada, §5.)*

**R11 · `Y2_Almacen_Supervision_3` → `AL-009` «Supervisión Operaciones»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'MANO DE OBRA' AND Grupo IN ('Mano de Obra','Otros Gastos Personal')`.
- `pct` de `AL-009`; SEDE_CENTRAL; PESO_X_PCT_PERSONAL. `origen = 'CC-058'`.

**R12 · `Y2_Almacen_Crossdocking` → `AL-011` «Operación de Crossdocking»** — igual que R11 con `pct` de `AL-011`.

**R13 · `Y2_Almacen_Montacarga` → `AL-001` «Operación Montacarga»** — igual que R11 con `pct` de `AL-001`.

**R14 · `Y2_Almacen_Otros_Cargo` → `AL-010` «Otros Cargo»**
- Pool: `[CeCo FINAL] IN ('CC-049','CC-060','CC-099','CC-026','CC-067','CC-016','CC-085') AND ISNULL([Cta Agrupada],'') <> 'CTA-0183'`.
- PESO sobre todo `bd_ventas`. Salida STD; `origen = 'CC-049,CC-060,CC-099,CC-026,CC-067,CC-016,CC-085'` (lista concatenada).
- Complementaria de R35 (la cuenta excluida aquí es la de tipo de cambio). *(Validada, §5.)*

**R15 · `Y2_Almacen_Alquiler` → `AL-003` «Alquileres»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'ALQUILERES'`.
- OTRO (VENTA) sobre todo `bd_ventas`. `origen = 'CC-058'`.

**R16 · `Y2_Almacen_Mantenimiento` → `AL-004` «Mantenimiento Diversos»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'MANTENIMIENTO' AND Grupo = 'Mantenimiento Diversos'`.
- OTRO (VENTA) sobre todo `bd_ventas`. `origen = 'CC-058'`.

**R17 · `Y2_Almacen_Seguridad` → `AL-002` «Seguridad»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'SEGD, VIG. Y SEGUR' AND Grupo = 'Seguridad'`.
- OTRO (VENTA) sobre todo `bd_ventas`. `origen = 'CC-058'`.

**R18 · `Y2_Almacen_Act_Complem` → `AL-007` «Actividades Complementarias»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'OTROS' AND Grupo IN ('Depreciacion','Gastos de Viaje','Suministros','Ingresos Diversos')`.
- PESO sobre todo `bd_ventas`. `origen = 'CC-058'`.

### Etapa 3 — Troncales

**R19 · `Y3_Troncal_Intercompany` → `TR-001` «Intercompany» / `CH-009` «CH Intercompany»**
- Universo: `z2_intercompany` (una fila por manifiesto troncal × documento transportado por el operador intercompany;
  puede haber varias filas por documento). `Ejercicio`/`Periodo` = mes de programación del manifiesto.
- Pool (en el original, columna `costo_mes` de esa tabla):
  `[CeCo FINAL] IN ('CC-058','CC-101','CC-111') AND NomAgrupador_nuevo IN ('FLETE TRONCAL PROPIO (UNES)','INTERCOMPANY')`.
- Driver PESO sobre el universo: `Costo = pool × Total_Peso_fila / SUM(Total_Peso) del mes` (0 si el denominador es 0).
- **Limitación de datos**: `Total_Peso` no viene en el CSV (en el original sale de una tabla de producción que no se
  exportó). Usar esta cascada por documento (`prefijo_documento_equiv|numero_documento_equiv`):
  1. `SUM(bd_ventas.Peso_Produccion)` del documento (unión por `bd_ventas.Serie` + `num_documento`);
  2. si no hay, `MAX(bd_age_costos.peso_total)` del documento (`serie`, `numero`);
  3. si no hay, `MAX(total_peso)` de `z2_transporte_tercero` ∪ `z2_transporte_propio`;
  4. si no hay, 0.
  El total mensual TR-001 + CH-009 es exacto (= pool); el reparto entre ambos códigos es aproximado (ver §5 y
  `docs/limitaciones.md`, L1: desviación esperada de CH-009 ≈ −8 %; semáforo «revisar», no error).
- `Codigo = CASE WHEN Canal_Venta = 'CH Intercompany' THEN 'CH-009' ELSE 'TR-001' END`;
  `Actividad = CASE … THEN 'CH Intercompany' ELSE 'Intercompany' END`. (`Canal_Venta` ya viene resuelto en el CSV:
  canal de la venta del documento o `'CH Intercompany'` si el documento no tiene venta.)
- Salida DRV con: `Serie = prefijo_documento_equiv`, `num_documento = numero_documento_equiv`,
  `agencia` = `MAX(bd_ventas.agencia)` del documento (si no hay: `''`; el original caía a la agencia del manifiesto, no
  exportada), `razon_social` = `MAX(bd_ventas.razon_social)` del documento (si no hay: `''`; el original usaba el
  consignatario de producción, no exportado), `fuente_venta`/`RUC_DNI` con `MAX`, `origen = 'CC-058'`, `Peso = Total_Peso`.

**R20 · `Y3_Troncal_Propios` → `TR-002` «Troncal Propio» / `CH-007` «CH Troncal P.»**
- Universo: `z2_transporte_propio WHERE tipo_manifiesto = '1-ManfiestoTroncal'`.
- COSTO_DIRECTO_GUIA: `Costo = Costo_total_propio`; `Peso = total_peso`.
- `Codigo = CASE WHEN Canal_Venta = 'CH Troncal P.' THEN 'CH-007' ELSE 'TR-002' END`; `Actividad` = `'CH Troncal P.'` / `'Troncal Propio'`.
- Salida DRV: `Canal_Venta`, `agencia = Agencia_Corregida`, `razon_social`, `Serie = prefijo_documento_equiv`,
  `num_documento = numero_documento_equiv`; `origen = 'CC-058, CC-013'`. *(Validada, §5.)*

**R21 · `Y3_Troncal_Aereo` → `TR-003` «Transporte Aereo» / `CH-012` «CH Aereo»**
- Universo: `z2_transporte_aereo` completo. `Costo = costo_aereo`, `Peso = total_peso`.
- `Codigo = CASE WHEN Canal_Venta = 'CH Aereo' THEN 'CH-012' ELSE 'TR-003' END`; `Actividad` = `'CH Aereo'` / `'Transporte Aereo'`.
- Salida DRV como R20; `origen = 'CC-058'`.

**R22 · `Y3_Troncal_Terceros` → `TR-004` «Troncal Tercero» / `CH-003` «CH Troncal T.»**
- Universo: `z2_transporte_tercero WHERE tipo_manifiesto = '1-ManfiestoTroncal'`. `Costo = Costo_total_tercero`, `Peso = total_peso`.
- `Codigo = CASE WHEN Canal_Venta = 'CH Troncal T.' THEN 'CH-003' ELSE 'TR-004' END`; `Actividad` = `'CH Troncal T.'` / `'Troncal Tercero'`.
- Salida DRV; `origen = 'CC-058'`.

### Etapa 4 — Recojo y Reparto (costo directo por guía)

| ID | Tabla | Universo | Costo | Si `Canal_Venta =` … | Código CH / normal | Actividad CH / normal | origen |
|---|---|---|---|---|---|---|---|
| R23 | `Y4_Reparto_Propios` | `z2_transporte_propio`, `tipo_manifiesto = '3-ManfiestoReparto'` | `costo_equipo_propio` | `'CH Reparto P.'` | CH-011 / RR-003 | CH Reparto P. / Reparto Propio | `CC-058, CC-013` |
| R24 | `Y4_Reparto_Terceros` | `z2_transporte_tercero`, `'3-ManfiestoReparto'` | `Costo_total_tercero` | `'CH Reparto T.'` | CH-010 / RR-001 | CH Reparto T. / Reparto Tercero | `CC-058` |
| R25 | `Y4_Transferencia_Propios` | `z2_transporte_propio`, `'2-ManfiestoTransferencia'` | `costo_equipo_propio` | `'CH Transferencia P.'` | CH-004 / RR-002 | CH Transferencia P. / Transferencia Propio | `CC-058, CC-013` |
| R26 | `Y4_Transferencia_Terceros` | `z2_transporte_tercero`, `'2-ManfiestoTransferencia'` | `Costo_total_tercero` | `'CH Transferencia T.'` | CH-006 / RR-004 | CH Transferencia T. / Transferencia Tercero | `CC-058` |

- `Peso = total_peso`; salida DRV como R20. **Ojo**: en los propios de reparto/transferencia el costo es
  `costo_equipo_propio` (no `Costo_total_propio`, que solo usa el troncal R20).

### Etapa 5 — Estibas

**R27 · `Y5_Estibas_Estibas` → `CA-004` «Estiba y Desestiba» / `CH-005` «CH Estibas»**
- Universo: `bd_age_costos WHERE ISNULL(costo_estibas,0) <> 0`. `Costo = costo_estibas`, `Peso = peso_total`.
- `Canal_Venta = Canal_Venta_Estibas`; `Codigo = CASE WHEN Canal_Venta_Estibas = 'CH Estibas' THEN 'CH-005' ELSE 'CA-004' END`;
  `Actividad` = `'CH Estibas'` / `'Estiba y Desestiba'`.
- Salida DRV: `agencia`, `razon_social`, `Serie = serie`, `num_documento = numero`; `origen = 'CC-058'`.
- Nota de datos: los importes tienen 4 decimales; los costos menores a 0,0001 quedaron en 0, por lo que el
  número de filas es menor que `Filas` en `ref_*` (≈ 1,68 M vs 2,90 M). El total no cambia de forma apreciable.

**R28 · `Y5_Estibas_Montacargas` → `CA-002` «Montacargas Propios» / `CH-013` «CH Montacargas»**
- Universo: `bd_age_costos WHERE ISNULL(costo_montacarga,0) <> 0`. `Costo = costo_montacarga`, `Peso = peso_total`.
- `Canal_Venta = Canal_Venta_Montacarga`; `Codigo = CASE WHEN Canal_Venta_Montacarga = 'CH Montacargas' THEN 'CH-013' ELSE 'CA-002' END`;
  `Actividad` = `'CH Montacargas'` / `'Montacargas Propios'`. Salida como R27; `origen = 'CC-058'`. (Misma nota de filas.)

**R29 · `Y5_Estibas_Alquiler_Mont` → `CA-005` «Montacargas Terceros»**
- Pool: `[CeCo FINAL] IN ('CC-058','CC-111') AND grupo_operativo = 'ALQUILERES PROVINCIAS'`.
- Driver PESO (sin % de personal) sobre SEDE_CENTRAL. Salida STD de `bd_ventas`; `origen = 'CC-058'`.

### Etapa 6 — Agencia

**R30 · `Y6_Agencia_Operacion` → `CA-003` «Operación de Agencia» / `CH-002` «CH Agencias»**
- Universo: `bd_age_costos WHERE Ceco_Agencia IS NOT NULL AND Ceco_Agencia <> ''`.
- `Costo = costo_agencia_total`, `Peso = peso_total`, `Canal_Venta = Canal_Venta`.
- `Codigo = CASE WHEN Canal_Venta = 'CH Agencias' THEN 'CH-002' ELSE 'CA-003' END`; `Actividad` = `'CH Agencias'` / `'Operación de Agencia'`.
- Salida como R27; `origen = 'CECO-AGEN'` (literal; mejora opcional: usar `Ceco_Agencia`).

### Etapa 7 — Hub Sur (costos ya repartidos por documento en `bd_hub_sur_costos`)

Universo: `bd_hub_sur_costos` **completo** (sin filtro de importe; cada pieza emite todas las filas). Salida DRV:
`Canal_Venta`, `agencia`, `razon_social`, `Serie = serie`, `num_documento = numero`, `Peso = peso_total`, `origen = 'CC-101'`.
Si `Canal_Venta = 'CH Hub Sur'` → `Codigo = 'CH-008'`, `Actividad = 'CH Hub Sur'` (las cuatro piezas caen en el mismo código hundido).

| ID | Tabla | Costo | Código / Actividad normal |
|---|---|---|---|
| R31 | `Y7_HubSur_Operaciones` | `CF_Super_Ope` | HS-002 · Supervisión Operaciones |
| R32 | `Y7_HubSur_Crossdocking` | `CF_Opera_Cro` | HS-001 · Operación de Crossdocking |
| R33 | `Y7_HubSur_TransLocal` | `CF_Local_Pro` | HS-004 · Transporte Local Propio |
| R34 | `Y7_HubSur_Fijos` | `CF_Fijos_Otro` | HS-003 · Alquileres, Seguros, Otros |

### Etapa 8 — Tipo de cambio

**R35 · `Y8_Tipo_de_Cambio` → `TC-001` «Tipo de Cambio»**
- Pool: `[CeCo FINAL] = 'CC-049' AND [Cta Agrupada] = 'CTA-0183'`.
- OTRO (VENTA) sobre todo `bd_ventas`. Salida STD; `origen = 'CC-049'`. Total normalmente **positivo**.

### Etapa 9 — Apoyo directo

**R36 · `Y9_Soporte_Agencia` → `SD-003` «Soporte Agencia»**
- Universo: `bd_age_costos WHERE ISNULL(Canal_Venta,'') <> 'CH Agencias'`. `Costo = costo_soporte_total`, `Peso = peso_total`.
- Salida como R27 con `Canal_Venta = Canal_Venta`; `origen = 'APOYO DIRECTO'`; código fijo `SD-003`.

**R37 · `Y9_Soporte_Mantenimiento` → `SD-001` «Soporte Mantenimiento»**
- Universo: `z3_soporte_mantenimiento WHERE ISNULL(Venta_contable,0) <> 0`. `Costo = costo_soporte_mto`, `Peso = total_peso`.
- Salida DRV como R20 (`agencia = Agencia_Corregida`); `origen = 'APOYO DIRECTO'`; código fijo `SD-001`.

**R38 · `Y9_Soporte_Prevencion` → `SD-002` «Soporte Prevencion»**
- Pool: `[CeCo FINAL] = 'APOYO DIRECTO' AND [Cta Agrupada] = 'Prevencion'`.
- OTRO (VENTA) sobre todo `bd_ventas`. Salida STD; `origen = 'APOYO DIRECTO'`.

### Etapa 10 — Costos hundidos sin documento

**R39 · `Y10_Equipos_Inactivos` → `CH-001` «Equipos Inactivos»**
- Universo: `costos_equipos_propios WHERE Distribuido = 'No Distribuido' AND Tipo IN ('Movil','Troncal')`.
- Salida: `Ejercicio`, `[Período contable] = Periodo`, `Fe_contabilización = DATEFROMPARTS(Ejercicio,Periodo,1)`,
  `fuente_venta = RUC_DNI = agencia = razon_social = Serie = num_documento = ''`, `Canal_Venta = 'Flota Inactiva'`,
  `origen = Equipo`, `Codigo = 'CH-001'`, `Actividad = 'Equipos Inactivos'`, `Costo = Costo_Total`, `Peso = 0`.
- Cubre desde 2024 (la tabla de equipos empieza antes que las ventas): `dim_fecha` debe incluir 2024-01 … 2027-01.

---

## 5. Validación de la especificación

Validación hecha en la Fase 1 con un script de pruebas en pandas sobre `data/anon/` (no incluido en `portafolio/`). Implementa 5 reglas de
4 tipos y compara el total por mes y código contra `data/ref/ref_costos_distribuidos_codigo_mes.csv`
(tolerancia ±5 %; meses 2025-01 a 2026-12 con importe). Totales en S/ anonimizados.

| Código | Regla | Tipo | Meses | Meses OK (±5 %) | Total simulado | Total ref | Desv. total | Desv. mensual máx | Filas sim / ref |
|---|---|---|---|---|---|---|---|---|---|
| AL-006 | R10 `Y2_Almacen_Supervision_2` | PESO_X_PCT_PERSONAL | 24 | **24** | -962,938 | -965,578 | -0.27% | 3.37% | 579,546 / 579,546 |
| AD-001 | R01 `Y1_Administracion_Gestion_Est` | OTRO (VENTA) | 24 | **24** | -1,176,390 | -1,175,590 | +0.07% | 3.71% | 1,860,096 / 1,860,096 |
| TR-002 | R20 `Y3_Troncal_Propios` | COSTO_DIRECTO_GUIA | 24 | **24** | -7,364,783 | -7,367,057 | -0.03% | 0.20% | 315,231 / 315,231 |
| CH-007 | R20 `Y3_Troncal_Propios` | COSTO_DIRECTO_GUIA | 24 | **24** | -432,124 | -430,842 | +0.30% | 1.87% | 13,522 / 13,522 |
| AL-010 | R14 `Y2_Almacen_Otros_Cargo` | PESO | 24 | 19 | -85,044 | -92,141 | -7.70% | 51.91% | 1,860,096 / 1,860,096 |
| TR-001 + CH-009 | R19 `Y3_Troncal_Intercompany` | PESO (z2_intercompany) | 24 | 22 | -2,147,696 | -2,145,152 | +0.12% | 7.23% | 993,794 / 993,794 |
| TR-001 | R19 | PESO (z2_intercompany) | 24 | 23 | -2,111,143 | -2,105,420 | +0.27% | 7.33% | 949,298 / 949,298 |
| CH-009 | R19 | PESO (z2_intercompany) | 24 | 8 | -36,553 | -39,732 | -8.00% | 29.15% | 44,496 / 44,496 |

**Resultado: las 3 reglas representativas (PESO_X_PCT_PERSONAL, OTRO-VENTA, COSTO_DIRECTO_GUIA) cuadran en los 24 meses
y el número de filas coincide exactamente** (lo que confirma universo y filtros traducidos).

Desviaciones explicadas (no son errores de la especificación):
- **AL-010 (R14)**: los 5 meses fuera de tolerancia son meses en que el pool **neto** es una fracción pequeña del
  **bruto** (anulaciones +X/−X entre cuentas: neto/bruto entre 0,02 y 0,38). Los insumos y la referencia pueden
  diferir hasta ±5 %, así que el error esperado del neto llega a ±5 % × bruto/neto (hasta ±200 % en el peor mes);
  todos los meses están dentro de esa cota. Tolerancia de conciliación sugerida para reglas de pool con neto pequeño:
  ±5 % × (bruto/neto) o semáforo «revisar».
- **R19 intercompany**: el total TR-001 + CH-009 cuadra (es el pool); el reparto entre códigos depende de `Total_Peso`,
  que no está en los datos (ver cascada en R19). CH-009 (documentos sin venta) queda ≈ 8 % por debajo.
  No se pudo re-extraer `Total_Peso` en la Fase 1: ver `docs/limitaciones.md` (L1).

Otros puntos para la conciliación (Fase 4):
- `Filas` de `ref_*` no es comparable en CA-004/CH-005/CA-002/CH-013 (redondeo, ver R27) ni en AD-004 (filas vacías de R02).
- `ref_*` contiene 2024 (solo CH-001 y 4 filas sueltas de RR-004/TR-004 en 2024-12), 2027-01 (ventas y manifiestos de
  enero 2027 sin pool de `bd_costos`) y un período anómalo `Ejercicio = 8365, Período = 2` (8 filas de RR-002 y SD-001:
  fecha de manifiesto mal digitada en origen). Tratarlo como dato de calidad (`ctl.vw_calidad_datos`), no como error.

---

## 6. Observaciones para la implementación

### 6.1 Columnas que ninguna regla usa (se pueden omitir en `stg`/`dw`)
| CSV | Columnas sin uso en el reparto |
|---|---|
| `bd_costos.csv` | `Fe_contabilización`, `Descripción de CeCo`, `AREA`, `Texto de pedido` |
| `bd_personal.csv` | `Centro de coste`, `Fecha`, `ID` |
| `bd_ventas.csv` | `Serie_original` (solo si se adopta la búsqueda recomendada por `Serie`; el original la usaba para `fuente_venta`/`RUC_DNI`) |
| `bd_age_soporte.csv` | **toda la tabla** (solo la usaba `Y6_Agencia_noasignados`, fuera del `UNION`) |
| `bd_cecos.csv` | toda la tabla para el reparto (útil solo para `dim_centro_costo`) |
| `id_cuentas_ag.csv` | toda la tabla para el reparto (los filtros usan las columnas ya presentes en `bd_costos`) |
| `id_actividades.csv`, `id_canal_venta.csv`, `id_razon_social.csv` | no intervienen en el reparto; son dimensiones |

Todas las demás columnas de `bd_ventas`, `bd_ventas_trazabilidad`, `z2_*`, `z3_*`, `bd_age_costos`,
`bd_hub_sur_costos`, `costos_equipos_propios` e `id_resumen_produccion` sí se usan (en reglas o en columnas calculadas).

### 6.2 Valores que se filtran (dominios, para `cfg.regla_filtro_universo`)
- `grupo_operativo`: `SEGD, VIG. Y SEGUR`, `OTROS`, `MANO DE OBRA`, `ALQUILERES`, `ALQUILERES PROVINCIAS`, `MANTENIMIENTO`.
- `Grupo`: `Seguros`, `Seguridad`, `Mantenimiento Diversos`, `Mano de Obra`, `Otros Gastos Personal`, `Depreciacion`,
  `Gastos de Viaje`, `Suministros`, `Ingresos Diversos`.
- `Costo y Gasto`: `Ventas Cargo` (excluido en R01). `Cta Agrupada`: `CTA-0183`, `Prevencion`.
- `NomAgrupador_nuevo`: `FLETE TRONCAL PROPIO (UNES)`, `INTERCOMPANY` (R19).
- `tipo_manifiesto`: `1-ManfiestoTroncal`, `2-ManfiestoTransferencia`, `3-ManfiestoReparto` (escritos así, sin la «i»).
- `fuente_venta`: `Institucional`, `Comun`.
- Canales hundidos que desvían a código `CH-*`: `CH Intercompany`, `CH Troncal P.`, `CH Troncal T.`, `CH Aereo`,
  `CH Reparto P.`, `CH Reparto T.`, `CH Transferencia P.`, `CH Transferencia T.`, `CH Estibas`, `CH Montacargas`,
  `CH Agencias`, `CH Hub Sur`; `Flota Inactiva` (R39).

### 6.3 Nombre de actividad: regla vs dimensión
La columna `Actividad` del hecho es el texto que escribe cada regla y no siempre coincide con `id_actividades.PROCESO`:
`AD-002` (regla «Gastos Viaje, Sum. y Dep.» / dimensión «Actividades Complementarias») y `AL-007` (al revés) están
**cruzados**; diferencias menores de tildes o prefijos en AD-001, CA-003, TR-00x, RR-00x y en los `CH-*` (la regla usa
el nombre del canal). Recomendación: en el modelo estrella mostrar `Actividad[Proceso]` de la dimensión y conservar el
texto de la regla solo como atributo técnico.

### 6.4 Rendimiento
Las reglas de pool se resuelven en tres pasos de conjunto (sin cursores): `pool` agregado por mes → denominador por mes
sobre el universo (`SUM() OVER (PARTITION BY Ejercicio, Periodo)`) → producto. Las piezas de drivers son `INSERT … SELECT`
directos; la búsqueda de `fuente_venta`/`RUC_DNI` conviene precalcularla una vez en una tabla `documento → (fuente, ruc)`
desde `bd_ventas` agrupando por `Serie, num_documento`.
