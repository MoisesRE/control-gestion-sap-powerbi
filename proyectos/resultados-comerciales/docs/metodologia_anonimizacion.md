# Metodología de anonimización

## Objetivo

Convertir datos comerciales reales (confidenciales) en un conjunto **demostrativo**
que conserva los **patrones de negocio** (estacionalidad, mix de canales, nivel de
cumplimiento, relación producción vs. contable) pero que **no permite identificar** a
la empresa, sus clientes, ejecutivos ni agencias.

## Principios

1. **Método híbrido**: se conservan las proporciones reales y se reemplazan todos los
   identificadores.
2. **Determinista y reproducible**: una semilla fija produce siempre el mismo resultado.
3. **Coherencia**: el mismo documento recibe el mismo tratamiento en contable y en
   producción, para que la diferencia producción − contable siga siendo realista.

## Pasos

### 1. Montos

- Se aplica un **factor de escala global** (reduce la magnitud real).
- Un **factor por canal** (cercano a 1) introduce una perturbación controlada del mix.
- Un **factor mensual** (pequeño) conserva la forma estacional.
- Un **ruido por documento** (determinista, derivado de un hash de la clave del
  documento) impide que dos documentos coincidan con su valor real.
- El **peso** usa un factor distinto al de la venta, para que la tarifa real
  (S/ por kg) no sea deducible.
- Los montos se redondean a 2 decimales y se conservan los signos (notas de crédito).

### 2. Identificadores

- **Clientes**: la razón social real se sustituye por una razón social ficticia
  (lista curada de nombres peruanos + sufijo S.A.C./S.R.L./E.I.R.L.). Los clientes
  B2C sin razón social conservan el nombre del canal (regla del modelo original).
- **RUC/DNI**: se elimina; se usa un `cliente_id` entero y un código `CLI-00000`.
- **Ejecutivos**: nombre y apellido ficticios, sin repetición.
- **Agencias**: se conserva la cantidad, con nombres genéricos por zona
  ("Lima Centro", "Arequipa", "Abancay", …).
- **Serie**: código `F` + 3 dígitos, con correspondencia a la agencia.
- **Número de documento**: correlativo nuevo por serie, ordenado por fecha.
- **Cuenta contable**: códigos ficticios con estructura PCGE de ventas.
- **Usuario SAP**: `USR01`, `USR02`, …
- **Canal**: se conservan los nombres genéricos (Transporte y Distribución,
  Almacenaje, Comex, Agencias, Web, …).

### 3. Fechas → 2025-2026

- Se desplaza la fecha máxima real al **14/11/2026** (fecha de corte), en múltiplos de
  7 días para conservar el día de la semana (importante porque los domingos se excluyen).
- Se descartan las filas fuera de [2025-01-01, 2026-11-14].
- Los meses faltantes de 2025 se completan copiando el patrón del mismo mes del año
  siguiente × 0,92, con nuevos números de documento.
- El presupuesto se completa para cubrir **ene-2025 a dic-2026** con crecimiento
  interanual.

### 4. Pipeline de leads

El pipeline (TIMING) es **100 % sintético**: se generan ~90 leads con estados
balanceados (Prospecto, Propuesta enviada, Negociación, Ganado, Perdido), montos
coherentes con la venta mensual y **sin datos de contacto** (sin nombre, puesto,
correo ni celular).

## Verificación

Un script (`scripts/verificar_confidencialidad.py`) recorre todo el entregable y
comprueba que no aparezcan términos prohibidos ni nombres reales, y que no existan
archivos `.pbix`/`.abf`/`.accdb` ni `localSettings.json`. Debe terminar **en verde**.

> Los factores de escala, la sal y los mapeos real→ficticio viven en una carpeta
> privada (`_privado_NO_PUBLICAR/`) que **no** forma parte del entregable.
