<#
.SYNOPSIS
    Recrea y carga de punta a punta la base PlaneamientoEstrategico (SQL Server).

.DESCRIPTION
    Ejecuta en orden los scripts de sql/ con sqlcmd (autenticación Windows):
      00 crear BD -> 01 esquemas y funciones -> 02 staging (BULK INSERT de los CSV)
      -> 03 limpieza -> 04 dimensiones -> 05 hechos -> 06 vistas rpt -> 07 validaciones
    y al final, si hay Python con pandas y pyodbc, contrasta los resultados de SQL
    contra un cálculo independiente sobre los CSV (scripts/validar_contra_csv.py).
    Se detiene en el primer error (sqlcmd -b) o si alguna validación falla.
    Si la base ya existe, pide escribir su nombre antes de borrarla (-SinPreguntar lo omite).

.EXAMPLE
    .\scripts\cargar_bd.ps1
    .\scripts\cargar_bd.ps1 -Servidor "localhost\SQLEXPRESS" -SinContraste
#>
[CmdletBinding()]
param(
    [string] $Servidor  = 'localhost',
    [string] $RutaDatos = (Join-Path (Split-Path $PSScriptRoot -Parent) 'data\anonimizado'),
    [switch] $SinContraste,
    [switch] $SinPreguntar
)

$ErrorActionPreference = 'Stop'
$raiz      = Split-Path $PSScriptRoot -Parent
$carpetaSql = Join-Path $raiz 'sql'
$RutaDatos = (Resolve-Path $RutaDatos).Path.TrimEnd('\')

if (-not (Get-Command sqlcmd -ErrorAction SilentlyContinue)) {
    throw 'No se encontró sqlcmd en el PATH. Instala las herramientas de línea de comandos de SQL Server.'
}

function Invoke-ScriptSql {
    param([string] $Archivo, [string[]] $Variables = @())
    Write-Host ("`n=== {0} ===" -f $Archivo) -ForegroundColor Cyan
    # -E Windows auth | -C confiar en el certificado local | -b salir con error | -I QUOTED_IDENTIFIER
    # -f 65001 leer los .sql como UTF-8
    $argumentos = @('-S', $Servidor, '-E', '-C', '-b', '-I', '-f', '65001', '-W', '-i', (Join-Path $carpetaSql $Archivo))
    if ($Variables.Count -gt 0) { $argumentos += @('-v') + $Variables }
    & sqlcmd @argumentos
    if ($LASTEXITCODE -ne 0) { throw "Falló $Archivo (código $LASTEXITCODE)." }
}

# Filas de datos de cada CSV (sin encabezado) para validar la carga
function Get-FilasCsv([string] $Nombre) {
    $n = 0
    foreach ($linea in [System.IO.File]::ReadLines((Join-Path $RutaDatos $Nombre))) { if ($linea.Length -gt 0) { $n++ } }
    return $n - 1
}

$inicio = Get-Date
Write-Host "Servidor: $Servidor | Datos: $RutaDatos"

# 00_crear_bd.sql borra la base si ya existe, y eso no se puede deshacer.
if (-not $SinPreguntar) {
    $base = 'PlaneamientoEstrategico'
    $existe = & sqlcmd -S $Servidor -E -C -b -h -1 -W -Q "SET NOCOUNT ON; SELECT CASE WHEN DB_ID(N'$base') IS NULL THEN 0 ELSE 1 END;"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo consultar $Servidor. No se tocó ninguna base." }
    if ("$existe".Trim() -ne '0') {
        Write-Host "Atención: la base $base ya existe en $Servidor. Se borrará y se volverá a crear." -ForegroundColor Yellow
        if ((Read-Host "Para seguir, escribe el nombre de la base ($base)") -ne $base) {
            Write-Host 'Cancelado: no se tocó la base.'
            exit 2
        }
    }
}

Invoke-ScriptSql '00_crear_bd.sql'
Invoke-ScriptSql '01_esquemas.sql'
# La ruta va entre comillas dentro del valor para que sqlcmd acepte "C:\..."
Invoke-ScriptSql '02_staging.sql' @(('RutaDatos="{0}"' -f $RutaDatos))
Invoke-ScriptSql '03_limpieza.sql'
Invoke-ScriptSql '04_dimensiones.sql'
Invoke-ScriptSql '05_hechos.sql'
Invoke-ScriptSql '06_vistas_rpt.sql'
Invoke-ScriptSql '07_validaciones.sql' @(
    "FilasIniciativas=$(Get-FilasCsv 'iniciativas.csv')",
    "FilasAvance=$(Get-FilasCsv 'avance_iniciativas.csv')",
    "FilasGantt=$(Get-FilasCsv 'gantt_seguimiento.csv')",
    "FilasIndicadores=$(Get-FilasCsv 'indicadores.csv')",
    "FilasMetas=$(Get-FilasCsv 'metas_mensuales.csv')"
)

if (-not $SinContraste) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        Write-Host "`n=== Contraste independiente SQL vs CSV (pandas) ===" -ForegroundColor Cyan
        & python (Join-Path $PSScriptRoot 'validar_contra_csv.py') --servidor $Servidor --datos $RutaDatos
        if ($LASTEXITCODE -ne 0) { throw "El contraste SQL vs CSV encontró diferencias (código $LASTEXITCODE)." }
    } else {
        Write-Warning 'Python no está disponible: se omite el contraste con pandas.'
    }
}

Write-Host ("`nBase PlaneamientoEstrategico reconstruida y validada en {0:N0} s." -f ((Get-Date) - $inicio).TotalSeconds) -ForegroundColor Green
