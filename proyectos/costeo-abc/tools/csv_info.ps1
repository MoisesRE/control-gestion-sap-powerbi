<#
.SYNOPSIS  Muestra columnas, 3 filas de ejemplo y tamaño de un CSV sin leerlo entero.
.EXAMPLE   tools/csv_info.ps1 data/anon/bd_ventas.csv
#>
param([Parameter(Mandatory)][string]$Ruta, [int]$Filas = 3)
$item = Get-Item $Ruta
$lineas = Get-Content -Path $Ruta -TotalCount ($Filas + 1) -Encoding UTF8
$cols = $lineas[0] -split ';'
"Archivo : $($item.Name)  ($([math]::Round($item.Length / 1MB, 1)) MB)"
"Columnas: $($cols.Count)"
for ($i = 0; $i -lt $cols.Count; $i++) { "  $($i + 1). $($cols[$i])" }
"Ejemplo :"
$lineas | Select-Object -Skip 1 | ForEach-Object { "  $_" }
"(Conteo exacto de filas: ver docs/diccionario_datos.md §2)"
