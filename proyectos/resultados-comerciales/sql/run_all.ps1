# ============================================================
# run_all.ps1
# Ejecuta de punta a punta la construcción del DW (idempotente).
# Uso:  pwsh -NoProfile -ExecutionPolicy Bypass -File .\run_all.ps1
# Si la base ya existe, pide escribir su nombre antes de vaciar las tablas
# (-SinPreguntar lo omite).
# ============================================================
param([switch]$SinPreguntar)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path   # sql\
$Proyecto  = Split-Path -Parent $ScriptDir                      # raíz del proyecto
$Python    = "python"
$EtlDir    = Join-Path $Proyecto "etl"
$DatosDir  = Join-Path $Proyecto "data\anonimizado"

# Comprobaciones previas: 02_staging.sql borra y recrea las tablas, así que todo lo que
# necesita la carga se verifica ANTES de tocar la base.
$Cargador = Join-Path $EtlDir "05_cargar_sql.py"
if (-not (Test-Path -LiteralPath $Cargador)) { throw "No existe $Cargador" }
if (-not (Get-Command sqlcmd -ErrorAction SilentlyContinue)) { throw "No se encuentra sqlcmd en el PATH." }
if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) { throw "No se encuentra Python en el PATH." }
& $Python $Cargador --comprobar
if ($LASTEXITCODE -ne 0) { throw "Faltan datos en $DatosDir o paquetes de Python (etl\requirements.txt). No se ha tocado la base." }

if (-not $SinPreguntar) {
    $Base = "RutaAndina_DW"
    $Existe = sqlcmd -S localhost -E -C -b -h -1 -W -Q "SET NOCOUNT ON; SELECT CASE WHEN DB_ID(N'$Base') IS NULL THEN 0 ELSE 1 END;"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo consultar localhost. No se ha tocado la base." }
    if ("$Existe".Trim() -ne "0") {
        Write-Host "Atención: la base $Base ya existe. Se vaciarán sus tablas y se cargarán de nuevo." -ForegroundColor Yellow
        if ((Read-Host "Para seguir, escribe el nombre de la base ($Base)") -ne $Base) {
            Write-Host "Cancelado: no se ha tocado la base."
            exit 2
        }
    }
}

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
& $Python $Cargador
if ($LASTEXITCODE -ne 0) { throw "Fallo en 05_cargar_sql.py (código $LASTEXITCODE)" }

Write-Host "=== usp_cargar_todo ==="
sqlcmd -S localhost -E -C -b -d RutaAndina_DW -Q "EXEC dw.usp_cargar_todo;"
if ($LASTEXITCODE -ne 0) { throw "Fallo en usp_cargar_todo (código $LASTEXITCODE)" }

Invoke-SqlFile (Join-Path $ScriptDir "06_vistas_rpt.sql")
Invoke-SqlFile (Join-Path $ScriptDir "07_tests.sql")

Write-Host ""
Write-Host "run_all.ps1 completado sin errores."
