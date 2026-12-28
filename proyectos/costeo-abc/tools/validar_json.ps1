<#
.SYNOPSIS  Valida que todos los .json de una carpeta parsean; lista solo los que fallan.
.EXAMPLE   tools/validar_json.ps1 powerbi
#>
param([string]$Carpeta = 'powerbi')
$malos = 0; $total = 0
Get-ChildItem -Path $Carpeta -Recurse -Include *.json, *.pbir, *.pbip, *.platform -File | ForEach-Object {
    $total++
    try { Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop | Out-Null }
    catch { $malos++; "ERROR  $($_.FullName): $($_.Exception.Message.Split([Environment]::NewLine)[0])" }
}
"JSON revisados: $total · con error: $malos"
if ($malos -gt 0) { exit 1 }
