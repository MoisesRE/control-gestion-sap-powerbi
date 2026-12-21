# ============================================================
# run_all.ps1
# Ejecuta de punta a punta la construcción del DW (idempotente).
# Uso:  pwsh -NoProfile -ExecutionPolicy Bypass -File .\run_all.ps1
# ============================================================
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path   # sql\
$RepoRoot  = Split-Path -Parent (Split-Path -Parent $ScriptDir)  # reporte_de_resultados
$Python    = "python"
$EtlDir    = Join-Path $RepoRoot "portafolio_bi\etl"

function Invoke-SqlFile([string]$File) {
    Write-Host "=== sqlcmd: $File ==="
    sqlcmd -S localhost -E -C -b -i $File
    if ($LASTEXITCODE -ne 0) { throw "Fallo en $File (código $LASTEXITCODE)" }
}

Invoke-SqlFile (Join-Path $ScriptDir "00_crear_bd.sql")
Invoke-SqlFile (Join-Path $ScriptDir "01_esquemas.sql")
Invoke-SqlFile (Join-Path $ScriptDir "02_staging.sql")
Invoke-SqlFile (Join-Path $ScriptDir "03_dimensiones.sql")
Invoke-SqlFile (Join-Path $ScriptDir "04_hechos.sql")
Invoke-SqlFile (Join-Path $ScriptDir "05_sp_carga.sql")

Write-Host "=== cargando staging (CSV -> stg) ==="
& $Python (Join-Path $EtlDir "05_cargar_sql.py")
if ($LASTEXITCODE -ne 0) { throw "Fallo en 05_cargar_sql.py (código $LASTEXITCODE)" }

Write-Host "=== usp_cargar_todo ==="
sqlcmd -S localhost -E -C -b -d RutaAndina_DW -Q "EXEC dw.usp_cargar_todo;"
if ($LASTEXITCODE -ne 0) { throw "Fallo en usp_cargar_todo (código $LASTEXITCODE)" }

Invoke-SqlFile (Join-Path $ScriptDir "06_vistas_rpt.sql")
Invoke-SqlFile (Join-Path $ScriptDir "07_tests.sql")

Write-Host ""
Write-Host "run_all.ps1 completado sin errores."
