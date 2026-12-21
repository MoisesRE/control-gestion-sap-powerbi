# Diccionario de datos (esquema `dw`)

## dw.dim_fecha (2025-01-01 → 2026-12-31)

| Columna | Tipo | Descripción |
|---|---|---|
| fecha_key | INT (PK) | Clave fecha `yyyymmdd`. |
| fecha | DATE | Fecha. |
| anio | SMALLINT | Año. |
| trimestre | TINYINT | Trimestre (1-4). |
| mes | TINYINT | Mes (1-12). |
| nombre_mes | VARCHAR | `"01 - ene"`. |
| anio_mes | CHAR(7) | `"2025-01"`. |
| id_mes | INT | Correlativo de mes. |
| dia_semana_num | TINYINT | 1 = lunes … 7 = domingo. |
| dia_semana_nombre | VARCHAR | lunes…domingo. |
| es_domingo | BIT | 1 si domingo. |
| es_feriado | BIT | 1 si feriado. |
| nombre_feriado | VARCHAR | Nombre del feriado. |
| es_laborable | BIT | 1 = no domingo y no feriado. |
| dia_laborable_del_mes | INT | Nº de día laborable dentro del mes. |
| dias_laborables_mes | INT | Días laborables del mes. |
| es_fecha_corte_o_anterior | BIT | 1 si fecha ≤ 2026-11-14. |

## dw.dim_cliente

| Columna | Tipo | Descripción |
|---|---|---|
| cliente_key | INT (PK) | Clave sustituta. |
| cliente_id | INT | Código natural (1-244; -1 = No asignado). |
| cliente_codigo | VARCHAR | `CLI-00000`. |
| cliente_nombre | VARCHAR | Razón social ficticia. |
| segmento | VARCHAR | B2B / B2C. |
| rubro | VARCHAR | Rubro. |

## dw.dim_canal_venta

| Columna | Tipo | Descripción |
|---|---|---|
| canal_key | INT (PK) | Clave sustituta. |
| canal_venta | VARCHAR | Nombre del canal. |
| tipo | VARCHAR | B2B / B2C. |
| orden | INT | Orden de presentación. |

## dw.dim_agencia

| Columna | Tipo | Descripción |
|---|---|---|
| agencia_key | INT (PK) | Clave sustituta. |
| serie | VARCHAR | Serie principal. |
| agencia | VARCHAR | Nombre genérico por zona. |
| zona | VARCHAR | Zona. |

## dw.dim_ejecutivo

| Columna | Tipo | Descripción |
|---|---|---|
| ejecutivo_key | INT (PK) | Clave sustituta. |
| ejecutivo_id | INT | Código natural (-1 = No asignado). |
| ejecutivo_nombre | VARCHAR | Nombre ficticio. |

## dw.dim_cuenta_contable

| Columna | Tipo | Descripción |
|---|---|---|
| cuenta_key | INT (PK) | Clave sustituta. |
| cuenta_codigo | VARCHAR | Código PCGE ficticio. |
| cuenta_descripcion | VARCHAR | Descripción. |

## dw.fact_venta_contable (una fila por línea contable de venta)

| Columna | Tipo | Descripción |
|---|---|---|
| venta_contable_id | BIGINT (PK) | Identificador. |
| fecha_contabilizacion_key | INT | FK dim_fecha (contabilización). |
| fecha_documento_key | INT | FK dim_fecha (documento, inactiva). |
| cliente_key | INT | FK dim_cliente. |
| canal_key | INT | FK dim_canal_venta. |
| agencia_key | INT | FK dim_agencia. |
| ejecutivo_key | INT | FK dim_ejecutivo. |
| cuenta_key | INT | FK dim_cuenta_contable. |
| ejercicio | VARCHAR | Ejercicio. |
| periodo_contable | VARCHAR | Período contable. |
| serie | VARCHAR | Serie (degenerada). |
| numero_documento | INT | Número (degenerado). |
| documento_texto | VARCHAR | `serie-00000000`. |
| usuario_registro | VARCHAR | Usuario SAP ficticio. |
| tipo_cambio | DECIMAL | Tipo de cambio. |
| venta_contable | DECIMAL(18,2) | Venta contable (S/). |
| peso_kg | DECIMAL(18,3) | Peso (kg). |

## dw.fact_venta_produccion (una fila por documento emitido)

| Columna | Tipo | Descripción |
|---|---|---|
| venta_produccion_id | BIGINT (PK) | Identificador. |
| fecha_emision_key | INT | FK dim_fecha (emisión). |
| fecha_contabilizacion_key | INT | FK dim_fecha (contabilización, nullable). |
| cliente_key / canal_key / agencia_key / ejecutivo_key | INT | FKs. |
| serie / numero_documento / documento_texto | | Degeneradas. |
| fuente | VARCHAR | Común / Institucional. |
| venta_produccion | DECIMAL(18,2) | Venta emitida (S/). |
| peso_kg | DECIMAL(18,3) | Peso (kg). |
| esta_contabilizado | BIT | 1 si tiene fecha de contabilización. |
| dias_para_contabilizar | INT | Días entre emisión y contabilización. |

## dw.fact_presupuesto_venta

| Columna | Tipo | Descripción |
|---|---|---|
| fecha_key | INT | FK dim_fecha (primer día del mes). |
| canal_key / agencia_key / cliente_key | INT | FKs. |
| tipo_presupuesto | VARCHAR | Tipo. |
| monto_presupuesto | DECIMAL(18,2) | Presupuesto mensual (S/). |

## dw.fact_pipeline_comercial (leads)

| Columna | Tipo | Descripción |
|---|---|---|
| lead_id / cliente / rubro / tipo_servicio / estatus / porcentaje_avance / mes_prospectado / mes_ingreso / monto_mensual_proyectado / observaciones | | Lead comercial. |
| ejecutivo_key | INT | FK dim_ejecutivo. |

## Esquema `rpt`

Vistas espejo de las tablas `dw` que consume Power BI, más `rpt.vw_parametros`
(una fila con `fecha_corte = 2026-11-14`).
