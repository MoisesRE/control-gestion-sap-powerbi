# Cómo usar la plantilla de datos — Andes Cargo S.A.C.

Este paquete trae los **datos** que el informe necesita para refrescarse, listos
para abrirlos sin SQL Server: agregados mensuales por cliente, canal, agencia, ruta y
actividad. La empresa es ficticia y los datos están anonimizados.

## Requisitos
- Windows 10 u 11.
- [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (gratis).

## Pasos
1. **Descarga y descomprime** `costeo-abc-datos.zip`. Te queda una carpeta con los
   archivos `.csv` (algunos `.csv.gz`, que el informe lee comprimidos: no los
   descomprimas) y este documento.
2. **Abre** la plantilla (el archivo `.pbit`, o el proyecto `.pbip`).
3. Te pregunta por el parámetro **`CarpetaDatos`**. Pega ahí la **ruta completa**
   de la carpeta donde quedaron los CSV, por ejemplo: `C:\Datos\costeo-abc\`
4. Pulsa **Cargar**. Power BI lee los CSV y el informe queda listo.

## Cambiar la carpeta después
1. En Power BI: **Transformar datos → Editar parámetros**.
2. Cambia `CarpetaDatos` por la nueva ruta y acepta.
3. **Actualiza** el informe (Inicio → Actualizar).

## Problemas comunes
- **«No se encontró el archivo … .csv»**: la ruta de `CarpetaDatos` está mal
  copiada o no apunta a la carpeta que contiene los `.csv`.
- **Moviste los CSV**: ponlos en una carpeta y repite «Cambiar la carpeta».
- **Los `.csv.gz` no se descomprimen**: es normal. El informe los lee así,
  comprimidos. No los descomprimas ni los renombres.
- **Los números salen raros**: no edites los CSV; el informe fija la cultura
  `en-US` para leer los decimales con punto.

## Nota
La empresa es **ficticia** y los datos están **anonimizados**: los nombres y los montos
no describen a ninguna organización real. No se incluye el detalle por documento.
