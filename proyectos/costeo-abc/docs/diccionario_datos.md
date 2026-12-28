# Diccionario de datos — `data/anon/` y `data/ref/`

Datos de **Andes Cargo S.A.C.** (empresa ficticia). Los datos están anonimizados y se usan solo con fines
demostrativos.
Los nombres de columna son los del modelo de origen (se usan tal cual en `reglas_reparto.md`).

Perfil calculado sobre los archivos completos (2026-12-18). «Distintos» se corta en 300 000.

## 1. Formato común

| Aspecto | Valor |
|---|---|
| Codificación | UTF-8 **sin BOM** |
| Separador | `;` |
| Fin de línea | LF (`\n`) → `ROWTERMINATOR = '0x0a'` |
| Cabecera | 1 fila (`FIRSTROW = 2`) |
| Decimal | punto `.`, sin separador de miles; montos y pesos con 4 decimales (`Porcentaje` sin redondear) |
| Fechas | ISO `yyyy-mm-dd` |
| Comillas | `"` solo si el valor contiene `;`, `"` o salto de línea (`FORMAT = 'CSV'`, `FIELDQUOTE = '"'`) |
| Nulos | campo vacío (`;;`). Cargar en `stg` como NULL; en texto, decidir `NULL` vs `''` según la semántica de la regla (ver `reglas_reparto.md` §2, comparaciones con NULL) |
| Signo | gastos/costos negativos, ingresos positivos (ver `reglas_reparto.md` §1) |
| Años | `Ejercicio`/`Año`: los datos van de 2024 a 2027-01 |

Recomendaciones de tipos: columnas de serie, número de documento, RUC/DNI, claves y códigos **siempre texto**
(tienen ceros a la izquierda o letras); importes y pesos `decimal(19,4)`; `Porcentaje` `float` o `decimal(18,12)`.
Los anchos sugeridos dejan margen sobre el largo máximo observado.

## 2. Resumen de archivos

| Archivo | Filas | Columnas | Uso |
|---|---|---|---|
| `anon/bd_age_costos.csv` | 3 203 144 | 15 | Driver (costo por documento) |
| `anon/bd_age_soporte.csv` | 830 | 5 | No interviene |
| `anon/bd_cecos.csv` | 86 | 9 | Dimensión |
| `anon/bd_costos.csv` | 604 183 | 13 | Pool de costo |
| `anon/bd_hub_sur_costos.csv` | 244 617 | 12 | Driver (costo por documento) |
| `anon/bd_personal.csv` | 399 | 7 | Driver %Personal |
| `anon/bd_ventas.csv` | 1 885 365 | 13 | Universo / ingresos |
| `anon/bd_ventas_trazabilidad.csv` | 1 494 519 | 11 | Universo por peso |
| `anon/costos_equipos_propios.csv` | 13 273 | 6 | Driver (costo por documento) |
| `anon/id_actividades.csv` | 51 | 8 | Dimensión |
| `anon/id_canal_venta.csv` | 23 | 3 | Dimensión |
| `anon/id_cuentas_ag.csv` | 208 | 6 | Dimensión |
| `anon/id_razon_social.csv` | 287 | 1 | Dimensión |
| `anon/id_resumen_produccion.csv` | 1 650 592 | 3 | Localidades del hecho |
| `anon/z2_intercompany.csv` | 994 807 | 6 | Driver (costo por documento) |
| `anon/z2_transporte_aereo.csv` | 24 151 | 9 | Driver (costo por documento) |
| `anon/z2_transporte_propio.csv` | 625 143 | 11 | Driver (costo por documento) |
| `anon/z2_transporte_tercero.csv` | 1 335 323 | 10 | Driver (costo por documento) |
| `anon/z3_soporte_mantenimiento.csv` | 625 143 | 10 | Driver (costo por documento) |
| `ref/ref_costos_distribuidos_canal_mes.csv` | 456 | 6 | Conciliación |
| `ref/ref_costos_distribuidos_codigo_mes.csv` | 1 275 | 6 | Conciliación |
| `ref/ref_costos_distribuidos_etapa_mes.csv` | 289 | 6 | Conciliación |
| **Total `anon/`** | **12 702 144** | | |

## 3. Detalle por archivo

### 3.1 Insumos y drivers — `data/anon/`

#### `anon/bd_age_costos.csv`

Costos de agencia ya repartidos por documento (costo agencia, estibas, montacargas, soporte). Driver de las reglas de agencia y estibas.

- **Filas:** 3 203 144 · **Clave/grano:** serie + numero + Ceco_Agencia (+ mes) · **Meses:** 2025-01 … 2026-12 (24)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 2 |
| `Periodo` | smallint | Mes 1–12 | `7` | 0.0 | 12 |
| `serie` | nvarchar(20) | Serie del documento | `B486` | 0.0 | 206 |
| `numero` | nvarchar(20) | Número del documento | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `agencia` | nvarchar(50) | Agencia del documento | `Agencia Malora 05` | 0.0 | 122 |
| `Ceco_Agencia` | nvarchar(20) | CeCo de la agencia | `CC-069` | 31.91 | 53 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Agencias` | 0.0 | 8 |
| `Canal_Venta_Estibas` | nvarchar(50) | Canal asignado al costo de estibas | `Agencias` | 0.0 | 8 |
| `Canal_Venta_Montacarga` | nvarchar(50) | Canal asignado al costo de montacargas | `Agencias` | 0.0 | 8 |
| `razon_social` | nvarchar(50) | Cliente (FK `id_razon_social`) | `Cliente 3583` | 0.0 | 3 088 |
| `peso_total` | decimal(19,4) | Peso del documento en kg | `0.0000` | 0.0 | > 300 000 |
| `costo_agencia_total` | decimal(19,4) | Costo de agencia asignado (S/, negativo) | `0.0000` | 31.91 | 182 079 |
| `costo_estibas` | decimal(19,4) | Costo de estibas asignado (S/) | `0.0000` | 0.0 | 78 295 |
| `costo_montacarga` | decimal(19,4) | Costo de montacargas asignado (S/) | `-0.0479` | 74.14 | 21 959 |
| `costo_soporte_total` | decimal(19,4) | Costo de soporte asignado (S/) | `0.0000` | 0.0 | 190 093 |

#### `anon/bd_age_soporte.csv`

Costo de soporte por CeCo de agencia y mes. Solo lo usaba una regla fuera del reparto final: **no interviene**.

- **Filas:** 830 · **Clave/grano:** CECO + Ejercicio + Periodo · **Meses:** 2025-01 … 2026-12 (24)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `CECO` | nvarchar(20) | Centro de coste | `CC-036` | 0.0 | 40 |
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 2 |
| `Periodo` | smallint | Mes 1–12 | `1` | 0.0 | 12 |
| `Costo` | decimal(19,4) | Importe en S/ con signo | `-4512.1786` | 0.0 | 830 |
| `Canal` | nvarchar(20) | Canal/sede | `Terminal Sanacor` | 0.0 | 40 |

#### `anon/bd_cecos.csv`

Maestro de centros de costo con su clasificación (costo/gasto, área, canal, red de agencias).

- **Filas:** 86 · **Clave/grano:** Centro de coste

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Centro de coste` | nvarchar(20) | Centro de coste | `CC-018` | 0.0 | 86 |
| `Denom CeCo` | nvarchar(50) | Denominación del CeCo | `Agencia Operativa CC-018` | 0.0 | 86 |
| `Costo y Gasto` | nvarchar(50) | Clasificación costo/gasto del CeCo | `Agencias` | 0.0 | 3 |
| `Costo Operativo` | nvarchar(20) | Clasificación operativa | `Une Cargo` | 0.0 | 1 |
| `Cuenta UNE y Soporte` | nvarchar(20) | Clasificación de soporte | `UNE CARGO` | 0.0 | 1 |
| `Status de Ceco` | nvarchar(50) | Estado del CeCo | `Habilitado` | 0.0 | 4 |
| `RED DE AGENCIAS` | nvarchar(20) | Indicador de red de agencias | `RED AGENCIAS` | 0.0 | 2 |
| `AREA` | nvarchar(20) | Área del CeCo | `AGENCIAS` | 0.0 | 3 |
| `CANAL` | nvarchar(50) | Canal/sede del CeCo | `Agencia Malora 06` | 26.74 | 58 |

#### `anon/bd_costos.csv`

Mayor de costos y gastos por centro de costo (CeCo), cuenta agrupada y mes. Es el **pool** de las reglas de reparto (`[Valor/Moneda objeto]`, gastos en negativo).

- **Filas:** 604 183 · **Clave/grano:** sin clave única (movimientos) · **Meses:** 2025-01 … 2026-12 (24)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2026` | 0.0 | 2 |
| `Período` | smallint | Mes 1–12 | `1` | 0.0 | 12 |
| `Fe_contabilización` | date | Fecha contable | `2026-01-01` | 0.0 | 715 |
| `CeCo FINAL` | nvarchar(20) | Centro de coste (FK `bd_cecos.Centro de coste`) | `CC-049` | 0.0 | 87 |
| `Descripción de CeCo` | nvarchar(50) | Descripción genérica del CeCo | `Unidad de Negocio CC-049` | 0.0 | 90 |
| `AREA` | nvarchar(20) | Área del CeCo | `AGENCIAS` | 88.83 | 3 |
| `Grupo` | nvarchar(50) | Grupo de gasto | `Servicios Diversos` | 0.0 | 30 |
| `grupo_operativo` | nvarchar(50) | Grupo operativo de gasto | `OTROS` | 0.0 | 14 |
| `Cta Agrupada` | nvarchar(20) | Cuenta agrupada (FK `id_cuentas_ag.cta_agrupada`) | `CTA-0061` | 0.0 | 156 |
| `NomAgrupador_nuevo` | nvarchar(100) | Agrupador de cuenta | `PROVISION COBRANZA DUDOSA` | 0.0 | 154 |
| `Costo y Gasto` | nvarchar(50) | Clasificación costo/gasto del CeCo | `Ope Cargo` | 0.0 | 16 |
| `Texto de pedido` | nvarchar(50) | RUC del proveedor/cliente si existía (texto libre vaciado) | `NNNNNNNNNNN` | 99.81 | 260 |
| `Valor/Moneda objeto` | decimal(19,4) | Importe en S/ con signo (gasto negativo) | `0.0069` | 0.0 | 122 980 |

#### `anon/bd_hub_sur_costos.csv`

Costos de la sede regional **Hub Sur** ya repartidos por documento en 4 componentes (`CF_*`). Driver de la etapa `7-Hub Sur`.

- **Filas:** 244 617 · **Clave/grano:** serie + numero (+ mes) · **Meses:** 2025-01 … 2026-12 (24)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 2 |
| `Periodo` | smallint | Mes 1–12 | `1` | 0.0 | 12 |
| `serie` | nvarchar(20) | Serie del documento | `0908` | 0.0 | 180 |
| `numero` | nvarchar(20) | Número del documento | `NNNNNNNN` (texto) | 0.0 | 229 870 |
| `agencia` | nvarchar(20) | Agencia del documento | `Taller Hub Sur` | 0.0 | 2 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Televentas` | 0.0 | 7 |
| `razon_social` | nvarchar(50) | Cliente (FK `id_razon_social`) | `Cliente 1324` | 0.0 | 414 |
| `peso_total` | decimal(19,4) | Peso del documento en kg | `0.7690` | 0.0 | 152 989 |
| `CF_Fijos_Otro` | decimal(19,4) | Componente de costo fijo — otros (S/) | `-0.0386` | 0.0 | 52 725 |
| `CF_Local_Pro` | decimal(19,4) | Componente local/producción (S/) | `-0.0045` | 0.0 | 25 067 |
| `CF_Opera_Cro` | decimal(19,4) | Componente operación (S/) | `-0.0729` | 0.0 | 65 110 |
| `CF_Super_Ope` | decimal(19,4) | Componente supervisión operativa (S/) | `-0.0110` | 0.0 | 26 103 |

#### `anon/bd_personal.csv`

Porcentaje de dedicación del personal de cada CeCo a cada código de actividad por mes (driver `%Personal`).

- **Filas:** 399 · **Clave/grano:** Año + Periodo + Codigo (`ID`) · **Meses:** 2024-01 … 2026-12 (36) + 2 filas sin año/mes

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Centro de coste` | nvarchar(20) | Centro de coste | `CC-015` | 0.5 | 4 |
| `Año` | smallint | Año | `2024` | 0.5 | 3 |
| `Periodo` | smallint | Mes 1–12 | `1` | 0.5 | 12 |
| `Codigo` | nvarchar(20) | Código de actividad (FK `id_actividades.CODIGO`) | `AL-008` | 0.5 | 13 |
| `Fecha` | date | Fecha (primer día del mes) | `2024-01-01` | 0.0 | 37 |
| `ID` | nvarchar(20) | Clave = Año & Periodo & Codigo | `20241AL-008` | 0.5 | 397 |
| `Porcentaje` | float | % de dedicación (0–1) | `0.18786624526200946` | 0.5 | 397 |

#### `anon/bd_ventas.csv`

Ventas facturadas por documento (boleta/factura) y línea de producción. Universo principal de los repartos por peso o venta y origen de la pieza de ingresos `VE-001`.

- **Filas:** 1 885 365 · **Clave/grano:** Serie + num_documento (no única: un documento puede tener varias filas) · **Meses:** 2025-01 … 2027-01 (25)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2026` | 0.0 | 3 |
| `Período contable` | smallint | Mes 1–12 | `3` | 0.0 | 12 |
| `Fe_contabilización` | date | Fecha contable | `2026-03-17` | 0.0 | 744 |
| `fuente_venta` | nvarchar(20) | Origen de la venta: Comun / Institucional / COMP | `Comun` | 0.0 | 3 |
| `RUC_DNI` | nvarchar(20) | RUC (11 díg.) o DNI (8 díg.) del cliente (anonimizado); tratar como texto | `NNNNNNNNNNN` (texto) | 0.07 | 250 464 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Agencias` | 0.0 | 7 |
| `agencia` | nvarchar(50) | Agencia del documento | `Agencia Malora 05` | 0.05 | 71 |
| `razon_social` | nvarchar(20) | Cliente (FK `id_razon_social`) | `Cliente 3583` | 0.0 | 287 |
| `Serie` | nvarchar(20) | Serie del documento (4 caracteres, ceros a la izquierda) | `0495` | 0.0 | 223 |
| `Serie_original` | nvarchar(20) | Serie sin ceros a la izquierda | `495` | 0.0 | 247 |
| `num_documento` | nvarchar(20) | Número del documento | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Venta_contable` | decimal(19,4) | Venta en S/ (anonimizada) | `8.0822` | 0.0 | > 300 000 |
| `Peso_Produccion` | decimal(19,4) | Peso en kg (anonimizado) | `0.4695` | 0.0 | > 300 000 |

#### `anon/bd_ventas_trazabilidad.csv`

Variante de ventas con peso de producción trazado, usada como universo por reglas que reparten por peso sin importe de venta.

- **Filas:** 1 494 519 · **Clave/grano:** Serie + num_documento · **Meses:** 2025-01 … 2027-01 (25)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 3 |
| `Período contable` | smallint | Mes 1–12 | `7` | 0.0 | 12 |
| `Fe_contabilización` | date | Fecha contable | `2025-07-02` | 0.0 | 744 |
| `fuente_venta` | nvarchar(20) | Origen de la venta: Comun / Institucional / COMP | `Comun` | 0.0 | 3 |
| `RUC_DNI` | nvarchar(20) | RUC (11 díg.) o DNI (8 díg.) del cliente (anonimizado); tratar como texto | `NNNNNNNNNNN` (texto) | 0.04 | 244 244 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Agencias` | 0.0 | 6 |
| `agencia` | nvarchar(50) | Agencia del documento | `Agencia Malora 16` | 0.0 | 67 |
| `razon_social` | nvarchar(20) | Cliente (FK `id_razon_social`) | `Cliente 3583` | 0.0 | 284 |
| `Serie` | nvarchar(20) | Serie del documento (4 caracteres, ceros a la izquierda) | `0652` | 0.0 | 204 |
| `num_documento` | nvarchar(20) | Número del documento | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Peso_Produccion` | decimal(19,4) | Peso en kg (anonimizado) | `1.1422` | 0.0 | > 300 000 |

#### `anon/costos_equipos_propios.csv`

Costo mensual por equipo de flota propia, indicando si se distribuyó a guías o no. Lo no distribuido va a `CH-001` (Equipos Inactivos).

- **Filas:** 13 273 · **Clave/grano:** Equipo + Ejercicio + Periodo · **Meses:** 2024-01 … 2026-12 (36)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2024` | 0.0 | 3 |
| `Periodo` | smallint | Mes 1–12 | `5` | 0.0 | 12 |
| `Equipo` | nvarchar(20) | Código de equipo de flota (`C-NNN`/`EQ-NNN`) | `C-033` | 0.0 | 95 |
| `Tipo` | nvarchar(20) | Tipo | `Movil` | 0.0 | 4 |
| `Distribuido` | nvarchar(20) | Distribuido / No Distribuido | `No Distribuido` | 0.0 | 2 |
| `Costo_Total` | decimal(19,4) | Costo del equipo en el mes (S/) | `0.0000` | 0.0 | 10 863 |

#### `anon/id_actividades.csv`

Dimensión de actividades ABC: código, proceso, etapa, área, tipo (Ingreso/Costo/Costo Hundido), comportamiento (fijo/variable) e intercompany.

- **Filas:** 51 · **Clave/grano:** CODIGO

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `ETAPA` | nvarchar(20) | Etapa ABC (p. ej. `3-Troncales`) | `0-Ventas` | 0.0 | 11 |
| `ÁREA` | nvarchar(50) | Área | `Ventas` | 0.0 | 41 |
| `CODIGO` | nvarchar(20) | Código de actividad | `VE-001` | 0.0 | 51 |
| `PROCESO` | nvarchar(50) | Nombre del proceso/actividad | `Ingresos` | 0.0 | 45 |
| `TIPO` | nvarchar(20) | Ingreso / Costo / Costo Hundido | `Ingreso` | 0.0 | 3 |
| `ETAPA_R` | nvarchar(20) | Etapa resumida | `Ventas` | 0.0 | 11 |
| `COMPORTAMIENTO` | nvarchar(20) | Fijo / Variable | `0-Ingreso` | 0.0 | 5 |
| `INTERCOMPANY` | nvarchar(20) | Marca intercompany | `0-Ventas` | 0.0 | 14 |

#### `anon/id_canal_venta.csv`

Dimensión de canales de venta y su agrupación (`canal_agrupado`) y tipo.

- **Filas:** 23 · **Clave/grano:** canal_venta

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `canal_venta` | nvarchar(50) | Canal de venta | `Agencias` | 0.0 | 23 |
| `Tipo` | nvarchar(20) | Tipo | `Productivos` | 0.0 | 2 |
| `canal_agrupado` | nvarchar(50) | Agrupación de canal | `Agencias` | 0.0 | 9 |

#### `anon/id_cuentas_ag.csv`

Maestro de cuentas agrupadas con su grupo contable, operativo y de reporte.

- **Filas:** 208 · **Clave/grano:** cta_agrupada

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `cta_agrupada` | nvarchar(20) | Cuenta agrupada | `CTA-0169` | 0.0 | 208 |
| `nombre_cta_agrupada` | nvarchar(100) | Nombre de la cuenta | `ALQUILER \| EQUIPOS DIVERSOS \| VIDEOS (` | 0.0 | 205 |
| `grupo_nuevo` | nvarchar(50) | Grupo contable | `Servicio Pasajeros` | 0.0 | 29 |
| `grupo_operativo` | nvarchar(50) | Grupo operativo de gasto | `OTROS` | 0.0 | 14 |
| `grupo_reporte` | nvarchar(20) | Grupo de reporte | `B - COSTOS` | 0.0 | 4 |
| `tipo_transporte` | nvarchar(20) | Tipo de transporte | `VENTAS` | 92.31 | 7 |

#### `anon/id_razon_social.csv`

Lista de clientes (razón social anonimizada). Base de `dim_cliente`.

- **Filas:** 287 · **Clave/grano:** razon_social

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `razon_social` | nvarchar(20) | Cliente (FK `id_razon_social`) | `Cliente 3583` | 0.0 | 287 |

#### `anon/id_resumen_produccion.csv`

Origen y destino (localidades) de cada documento. Resuelve `localidad_origen` / `localidad_destino` / `Ruta` del hecho.

- **Filas:** 1 650 592 · **Clave/grano:** Clave_Compuesta (única)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Clave_Compuesta` | nvarchar(20) | Serie|número del documento | `SSSS|NNNNNNNN` | 0.0 | > 300 000 |
| `localidad_origen` | nvarchar(20) | Localidad de origen | `Malora` | 0.0 | 62 |
| `localidad_destino` | nvarchar(20) | Localidad de destino | `Yazeho` | 0.0 | 72 |

#### `anon/z2_intercompany.csv`

Documentos transportados en manifiestos troncales por el operador intercompany, por mes de programación. Universo de R19 (TR-001 / CH-009) y marca `Intercompany` del hecho.

- **Filas:** 994 807 · **Clave/grano:** Clave_Compuesta + mes (puede repetirse) · **Meses:** 2025-01 … 2027-01 (25)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 3 |
| `Periodo` | smallint | Mes 1–12 | `1` | 0.0 | 12 |
| `prefijo_documento_equiv` | nvarchar(20) | Serie del documento de venta equivalente a la guía | `B486` | 0.0 | 203 |
| `numero_documento_equiv` | nvarchar(20) | Número del documento de venta equivalente | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Agencias` | 0.0 | 7 |
| `Clave_Compuesta` | nvarchar(20) | Serie|número del documento | `SSSS|NNNNNNNN` | 0.0 | > 300 000 |

#### `anon/z2_transporte_aereo.csv`

Costo de transporte aéreo ya asignado por guía.

- **Filas:** 24 151 · **Clave/grano:** prefijo + número de documento + mes · **Meses:** 2025-01 … 2027-01 (25)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 3 |
| `Periodo` | smallint | Mes 1–12 | `1` | 0.0 | 12 |
| `prefijo_documento_equiv` | nvarchar(20) | Serie del documento de venta equivalente a la guía | `0931` | 0.0 | 58 |
| `numero_documento_equiv` | nvarchar(20) | Número del documento de venta equivalente | `NNNNNNNN` (texto) | 0.0 | 24 034 |
| `Agencia_Corregida` | nvarchar(50) | Agencia del documento (normalizada) | `Oficina In-House 04` | 0.0 | 38 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Transporte y Distribucion` | 0.0 | 5 |
| `razon_social` | nvarchar(20) | Cliente (FK `id_razon_social`) | `Cliente 1397` | 0.0 | 148 |
| `total_peso` | decimal(19,4) | Peso de la guía en kg | `3.2213` | 0.0 | 21 308 |
| `costo_aereo` | decimal(19,4) | Costo aéreo asignado (S/) | `-12.9359` | 0.05 | 23 127 |

#### `anon/z2_transporte_propio.csv`

Costo de transporte con flota propia asignado por guía y tipo de manifiesto (troncal, transferencia, reparto).

- **Filas:** 625 143 · **Clave/grano:** prefijo + número + tipo_manifiesto + mes · **Meses:** 2025-01 … 2027-01 (25) + anómalo 8365-02 (4 filas)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 4 |
| `Periodo` | smallint | Mes 1–12 | `4` | 0.0 | 12 |
| `prefijo_documento_equiv` | nvarchar(20) | Serie del documento de venta equivalente a la guía | `0908` | 0.0 | 202 |
| `numero_documento_equiv` | nvarchar(20) | Número del documento de venta equivalente | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Agencia_Corregida` | nvarchar(50) | Agencia del documento (normalizada) | `Oficina Central` | 0.0 | 67 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Transporte y Distribucion` | 0.0 | 9 |
| `razon_social` | nvarchar(50) | Cliente (FK `id_razon_social`) | `Cliente 0918` | 0.0 | 2 240 |
| `tipo_manifiesto` | nvarchar(50) | 1-ManfiestoTroncal / 2-ManfiestoTransferencia / 3-ManfiestoReparto | `1-ManfiestoTroncal` | 0.0 | 3 |
| `total_peso` | decimal(19,4) | Peso de la guía en kg | `3.3058` | 0.0 | 267 641 |
| `costo_equipo_propio` | decimal(19,4) | Costo de equipo propio (S/) | `-0.6025` | 0.0 | 178 084 |
| `Costo_total_propio` | decimal(19,4) | Costo total flota propia asignado (S/) | `-0.6350` | 0.0 | 180 669 |

#### `anon/z2_transporte_tercero.csv`

Costo de transporte con terceros asignado por guía y tipo de manifiesto.

- **Filas:** 1 335 323 · **Clave/grano:** prefijo + número + tipo_manifiesto + mes · **Meses:** 2024-12 … 2027-01 (26)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 4 |
| `Periodo` | smallint | Mes 1–12 | `7` | 0.0 | 12 |
| `prefijo_documento_equiv` | nvarchar(20) | Serie del documento de venta equivalente a la guía | `0908` | 0.0 | 203 |
| `numero_documento_equiv` | nvarchar(20) | Número del documento de venta equivalente | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Agencia_Corregida` | nvarchar(50) | Agencia del documento (normalizada) | `Oficina Central` | 0.0 | 77 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Transporte y Distribucion` | 0.0 | 9 |
| `razon_social` | nvarchar(50) | Cliente (FK `id_razon_social`) | `Cliente 2637` | 0.0 | 2 804 |
| `tipo_manifiesto` | nvarchar(50) | 1-ManfiestoTroncal / 2-ManfiestoTransferencia / 3-ManfiestoReparto | `1-ManfiestoTroncal` | 0.0 | 3 |
| `total_peso` | decimal(19,4) | Peso de la guía en kg | `0.5112` | 0.0 | > 300 000 |
| `Costo_total_tercero` | decimal(19,4) | Costo total tercero asignado (S/) | `-0.2421` | 0.0 | > 300 000 |

#### `anon/z3_soporte_mantenimiento.csv`

Costo de soporte de mantenimiento asignado por guía.

- **Filas:** 625 143 · **Clave/grano:** prefijo + número + mes · **Meses:** 2025-01 … 2027-01 (25) + anómalo 8365-02 (4 filas)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2025` | 0.0 | 4 |
| `Periodo` | smallint | Mes 1–12 | `4` | 0.0 | 12 |
| `prefijo_documento_equiv` | nvarchar(20) | Serie del documento de venta equivalente a la guía | `0908` | 0.0 | 202 |
| `numero_documento_equiv` | nvarchar(20) | Número del documento de venta equivalente | `NNNNNNNN` (texto) | 0.0 | > 300 000 |
| `Agencia_Corregida` | nvarchar(50) | Agencia del documento (normalizada) | `Oficina Central` | 0.0 | 67 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Transporte y Distribucion` | 4.8 | 6 |
| `razon_social` | nvarchar(50) | Cliente (FK `id_razon_social`) | `Cliente 0918` | 0.0 | 2 240 |
| `total_peso` | decimal(19,4) | Peso de la guía en kg | `3.3058` | 0.0 | 267 641 |
| `Venta_contable` | decimal(19,4) | Venta en S/ (anonimizada) | `11.1330` | 0.0 | > 300 000 |
| `costo_soporte_mto` | decimal(19,4) | Costo de soporte de mantenimiento (S/) | `-0.0350` | 5.76 | 45 485 |

### 3.2 Referencia de conciliación — `data/ref/`

#### `ref/ref_costos_distribuidos_canal_mes.csv`

Resultado del reparto original agregado por mes × canal de venta.

- **Filas:** 456 · **Clave/grano:** Ejercicio + Período contable + Canal_Venta · **Meses:** 2024-01 … 2027-01 (37) + anómalo 8365-02 (1 filas)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2026` | 0.0 | 5 |
| `Período contable` | smallint | Mes 1–12 | `3` | 0.0 | 12 |
| `Canal_Venta` | nvarchar(50) | Canal de venta (FK `id_canal_venta.canal_venta`) | `Agencias` | 0.0 | 20 |
| `Costo` | decimal(19,4) | Importe en S/ con signo | `83878.7068` | 0.44 | 433 |
| `Peso` | decimal(19,4) | kg | `9544010.3311` | 0.0 | 412 |
| `Filas` | int | Nº de filas del hecho original (ver limitaciones L3/L4) | `906 051` | 0.0 | 365 |

#### `ref/ref_costos_distribuidos_codigo_mes.csv`

Resultado del reparto original agregado por mes × código de actividad. Referencia principal de conciliación.

- **Filas:** 1 275 · **Clave/grano:** Ejercicio + Período contable + Codigo · **Meses:** 2024-01 … 2027-01 (37) + anómalo 8365-02 (2 filas)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2026` | 0.0 | 5 |
| `Período contable` | smallint | Mes 1–12 | `3` | 0.0 | 12 |
| `Codigo` | nvarchar(20) | Código de actividad (FK `id_actividades.CODIGO`) | `VE-001` | 0.0 | 51 |
| `Costo` | decimal(19,4) | Importe en S/ con signo | `3003223.7291` | 1.41 | 1 190 |
| `Peso` | decimal(19,4) | kg | `2883351.9047` | 0.0 | 718 |
| `Filas` | int | Nº de filas del hecho original (ver limitaciones L3/L4) | `79682` | 0.0 | 690 |

#### `ref/ref_costos_distribuidos_etapa_mes.csv`

Resultado del reparto original agregado por mes × etapa.

- **Filas:** 289 · **Clave/grano:** Ejercicio + Período contable + ETAPA · **Meses:** 2024-01 … 2027-01 (37) + anómalo 8365-02 (2 filas)

| Columna | Tipo SQL sugerido | Descripción | Ejemplo | Nulos % | Distintos |
|---|---|---|---|---|---|
| `Ejercicio` | smallint | Año contable | `2026` | 0.0 | 5 |
| `Período contable` | smallint | Mes 1–12 | `3` | 0.0 | 12 |
| `ETAPA` | nvarchar(20) | Etapa ABC (p. ej. `3-Troncales`) | `0-Ventas` | 0.0 | 11 |
| `Costo` | decimal(19,4) | Importe en S/ con signo | `3003223.7291` | 1.73 | 266 |
| `Peso` | decimal(19,4) | kg | `2883351.9047` | 0.0 | 252 |
| `Filas` | int | Nº de filas del hecho original (ver limitaciones L3/L4) | `79682` | 0.0 | 253 |
## 4. Claves y relaciones entre archivos

### 4.1 Documento (la clave que une todo)

Un documento de venta se identifica por **serie + número** (texto). Cada archivo lo nombra distinto, pero todas las
series comparten formato (4 caracteres, ceros a la izquierda conservados):

| Archivo | Serie | Número | Clave `serie|número` |
|---|---|---|---|
| `bd_ventas`, `bd_ventas_trazabilidad` | `Serie` | `num_documento` | `Serie + '|' + num_documento` |
| `z2_*`, `z3_soporte_mantenimiento` | `prefijo_documento_equiv` | `numero_documento_equiv` | ídem |
| `bd_age_costos`, `bd_hub_sur_costos` | `serie` | `numero` | ídem |
| `id_resumen_produccion`, `z2_intercompany` | — | — | `Clave_Compuesta` (ya concatenada con `|`) |

- `id_resumen_produccion.Clave_Compuesta` es **única** (verificado) → `localidad_origen`/`localidad_destino` del hecho
  con `LEFT JOIN`; 98,3 % de los documentos de `bd_ventas` la encuentran, el resto va a `Sin Origen`/`Sin Destino`.
- `z2_intercompany.Clave_Compuesta` = `prefijo_documento_equiv + '|' + numero_documento_equiv` en el 100 % de las filas;
  puede repetirse (varios manifiestos por documento) → usar `EXISTS` para la marca `Intercompany`.
- `bd_ventas.Serie_original` = `Serie` sin ceros a la izquierda (100 %). Ver `reglas_reparto.md` §2 sobre qué serie usar
  en las búsquedas de `fuente_venta`/`RUC_DNI`.
- `bd_ventas` tiene varias filas por documento (hasta 24; 1,58 M documentos distintos): **no** es clave única.

### 4.2 Claves foráneas hacia dimensiones (cobertura verificada)

| Columna(s) | Dimensión | Cobertura |
|---|---|---|
| `Codigo` (ref, `bd_personal`) | `id_actividades.CODIGO` (única, 51) | 100 % |
| `Canal_Venta` (ventas, drivers, ref) | `id_canal_venta.canal_venta` (única, 23) | 100 % |
| `bd_costos.[Cta Agrupada]` | `id_cuentas_ag.cta_agrupada` (única, 208) | 100 % |
| `bd_costos.[CeCo FINAL]` | `bd_cecos.[Centro de coste]` (86) | **21 de 87 CeCos no están en `bd_cecos`** → construir `dim_centro_costo` como unión de ambos orígenes |
| `razon_social` | `id_razon_social` (287) | 100 % para `bd_ventas`; los drivers (`bd_age_costos`, `z2_*`…) traen **más clientes** (hasta ~3 100) → `dim_cliente` = unión de todos los `razon_social` |
| `bd_personal.ID` | `Año & Periodo & Codigo` | única (sin contar 2 filas vacías) |

Las dimensiones de agencia y localidad no tienen archivo maestro: se construyen con los valores distintos de
`agencia` / `Agencia_Corregida` y `localidad_origen` / `localidad_destino`.

## 5. Calidad de datos (casos conocidos)

Todos deben aparecer en `ctl.vw_calidad_datos` (Fase 4); ninguno se corrige alterando los CSV.

| # | Caso | Dónde | Detalle | Tratamiento |
|---|---|---|---|---|
| Q1 | **Período anómalo `Ejercicio = 8365`, `Período = 2`** | `z2_transporte_propio` (4 filas), `z3_soporte_mantenimiento` (4), `ref_*` (RR-002 y SD-001, 8 filas del hecho) | Fecha de manifiesto mal digitada en origen | Excluir de `dim_fecha` y del reparto; reportar en calidad. La conciliación de esos 2 códigos se hace sin ese período |
| Q2 | **Meses fuera de 2025–2026** | `ref_*`: 2024-01…2024-12 (CH-001 todo el año + 4 filas de RR-004/TR-004 en 2024-12) y 2027-01 (38 códigos); `bd_personal` y `costos_equipos_propios` desde 2024-01; `z2_transporte_tercero` 4 filas en 2024-12; ventas y `z2_*` hasta 2027-01 | Los equipos y el personal empiezan antes que las ventas; enero 2027 tiene ventas/manifiestos pero **no** pool en `bd_costos` | `dim_fecha` de 2024-01-01 a 2027-01-31; reglas de pool en 2027-01 dan costo 0 |
| Q3 | **Documentos con número `0`** | `bd_ventas` 34 filas, `bd_ventas_trazabilidad` 8, `bd_age_costos` 14, `z2_intercompany` 7, `z2_transporte_tercero` 5, `z2_transporte_propio` 2, `z3_soporte_mantenimiento` 2, `bd_hub_sur_costos` 1 | Número no informado en origen | Mantener (llevan importe); reportar. No usar la clave `serie|0` para deduplicar ni para búsquedas por documento |
| Q4 | **Conteos de Estibas / Montacargas ≠ referencia** | `bd_age_costos` | Filas con costo ≠ 0: estibas 1 679 722 vs 2 903 084 en ref (CA-004 + CH-005); montacargas 794 137 vs 804 265 (CA-002 + CH-013). El redondeo a 4 decimales dejó en 0 los costos < 0,0001 | Conciliar **importes**, no `Filas` (limitación L3). Los totales no cambian |
| Q5 | **Clientes con nombre igual a un canal** | origen | Una razón social podría coincidir con un nombre de canal (`Agencias`, `Televentas`, `Web`…). En los CSV los clientes se llaman `Cliente NNNN`: **0** coincidencias entre `razon_social` y `canal_venta`/`canal_agrupado` (verificado en todos los archivos) | No inferir canal desde `razon_social` ni filtrar clientes por texto de canal; filtrar siempre por la columna correcta |
| Q6 | Filas vacías en `bd_personal` | `bd_personal` | 2 filas sin `Año`/`Periodo`/`Codigo`/`Centro de coste` | Excluir al cargar el driver; reportar |
| Q7 | Nulos estructurales | `bd_costos.AREA` 88,8 %; `bd_age_costos.Ceco_Agencia` 31,9 %, `costo_agencia_total` 31,9 %, `costo_montacarga` 74,1 %; `z3_soporte_mantenimiento.Canal_Venta` 4,8 %, `costo_soporte_mto` 5,8 %; `ref_*.Costo` 0,4–1,7 % | Columnas que solo aplican a parte de las filas | Respetar la semántica DAX de NULL (`reglas_reparto.md` §2) |
| Q8 | `bd_costos.[Texto de pedido]` casi vacío (99,8 %) | `bd_costos` | Texto libre no incluido | Columna sin uso (limitación L5) |
| Q9 | Documentos sin localidad | `bd_ventas` vs `id_resumen_produccion` | 1,7 % de documentos sin `Clave_Compuesta` | `Sin Origen` / `Sin Destino` (fila «No asignado») |
