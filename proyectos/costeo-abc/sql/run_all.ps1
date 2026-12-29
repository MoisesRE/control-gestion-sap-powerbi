<#
.SYNOPSIS  Orquesta la construcción de CostosABC_Portafolio a partir de los scripts sql/NN_*.sql.
.DESCRIPTION
  Orden de ejecución:
    - Sin -Reparto: scripts NN en orden numérico dentro de [-Desde, -Hasta].
    - Con -Reparto: scripts NN < 40 (BD, staging, dimensiones, cfg, hecho y SP) → orquestador
      dw.usp_ejecutar_reparto (llena el hecho) → scripts NN >= 40 (controles, agregado rpt e integridad),
      de modo que el agregado rpt se materializa con el hecho ya poblado.
    - -DesdeCero: borra la BD (DROP DATABASE controlado) y ejecuta todo con -Reparto (00 → 59).
  Los scripts 20 (dimensiones) y 31 (hecho) recrean claves y vacían el hecho: sin -Reparto se rechazan,
  porque dejarían el hecho vacío o desalineado con las dimensiones.
  Datos: si faltan CSV en data/anon/, se extraen de data/anon_zip/ antes de cargar el staging (script 11).
  -SoloDatos: únicamente extrae los CSV que falten y termina, sin tocar SQL Server.
  -DesdeCero pide escribir el nombre de la base antes de borrarla; -SinPreguntar omite la pregunta.
.EXAMPLE   powershell -File sql/run_all.ps1 -DesdeCero
.EXAMPLE   powershell -File sql/run_all.ps1 -Desde 40 -Hasta 59
#>
[CmdletBinding()]
param(
    [string]$Servidor = 'localhost',
    [ValidateRange(0, 99)]
    [int]$Desde = 0,
    [ValidateRange(0, 99)]
    [int]$Hasta = 99,
    [switch]$Reparto,
    [switch]$DesdeCero,
    [switch]$SoloDatos,
    [switch]$SinPreguntar
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ($DesdeCero) {
    $Reparto = [switch]::Present
    $Desde = 0
    $Hasta = 99
}

if ($Desde -gt $Hasta) {
    throw "El rango no es válido: -Desde ($Desde) debe ser menor o igual a -Hasta ($Hasta)."
}

$RaizPortafolio = Split-Path -Parent $PSScriptRoot
$CarpetaSql = $PSScriptRoot
$RutaDatos = (Resolve-Path -LiteralPath (Join-Path $RaizPortafolio 'data')).ProviderPath
$BaseDatos = 'CostosABC_Portafolio'

# El borrado no se puede deshacer: se confirma escribiendo el nombre de la base.
if ($DesdeCero -and -not $SoloDatos -and -not $SinPreguntar) {
    Write-Host "ATENCIÓN: -DesdeCero borra la base $BaseDatos de $Servidor y la reconstruye (unos 11 minutos)." -ForegroundColor Yellow
    if ((Read-Host "Para seguir, escribe el nombre de la base ($BaseDatos)") -ne $BaseDatos) {
        Write-Host 'Cancelado: no se tocó la base.'
        exit 2
    }
}

# Solo scripts numerados NN_*.sql; el orden es numérico y luego alfabético.
$Scripts = @(
    Get-ChildItem -LiteralPath $CarpetaSql -Filter '*.sql' -File |
        Where-Object { $_.Name -match '^(\d+)_' } |
        ForEach-Object {
            [pscustomobject]@{
                Numero = [int]$Matches[1]
                Nombre = $_.Name
                Ruta   = $_.FullName
            }
        } |
        Where-Object { $_.Numero -ge $Desde -and $_.Numero -le $Hasta } |
        Sort-Object -Property Numero, Nombre
)

# Datos: extrae de data/anon_zip/ los CSV que falten en data/anon/ (los existentes no se tocan).
if ($SoloDatos -or @($Scripts | Where-Object { $_.Numero -eq 11 }).Count -gt 0) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $CarpetaCsv = Join-Path $RutaDatos 'anon'
    $CarpetaZip = Join-Path $RutaDatos 'anon_zip'
    if (-not (Test-Path -LiteralPath $CarpetaCsv)) { New-Item -ItemType Directory -Path $CarpetaCsv | Out-Null }
    $extraidos = 0
    foreach ($zip in @(Get-ChildItem -LiteralPath $CarpetaZip -Filter '*.zip' -File)) {
        $destino = Join-Path $CarpetaCsv ($zip.BaseName + '.csv')
        if (Test-Path -LiteralPath $destino) { continue }
        # Se extrae con nombre temporal: una extracción interrumpida no deja un CSV incompleto.
        $temporal = "$destino.tmp"
        $archivo = [System.IO.Compression.ZipFile]::OpenRead($zip.FullName)
        try {
            $entrada = $archivo.GetEntry($zip.BaseName + '.csv')
            if ($null -eq $entrada) { throw "$($zip.Name) no contiene $($zip.BaseName).csv." }
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entrada, $temporal, $true)
        }
        finally { $archivo.Dispose() }
        Move-Item -LiteralPath $temporal -Destination $destino
        $extraidos++
    }
    Write-Host "Datos: $extraidos CSV extraídos de data/anon_zip."
    if ($SoloDatos) { exit 0 }
}
if (-not $Reparto) {
    $peligrosos = @($Scripts | Where-Object { $_.Numero -in 20, 31 })
    if ($peligrosos.Count -gt 0) {
        throw "Los scripts $(($peligrosos.Nombre) -join ', ') recrean dimensiones o vacían el hecho: ejecútelos con -Reparto (o -DesdeCero)."
    }
}

$resultados = New-Object 'System.Collections.Generic.List[object]'
$errorDetalle = $null
$relojTotal = [System.Diagnostics.Stopwatch]::StartNew()

if ($DesdeCero) {
    # Borrado controlado: solo esta BD, cerrando conexiones abiertas.
    $sqlBorrado = "IF DB_ID(N'$BaseDatos') IS NOT NULL BEGIN ALTER DATABASE [$BaseDatos] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [$BaseDatos]; END;"
    & sqlcmd -S $Servidor -E -b -I -C -d master -Q $sqlBorrado
    if ($LASTEXITCODE -ne 0) { throw "No se pudo borrar la base $BaseDatos." }
    Write-Host "Base $BaseDatos borrada; reconstrucción desde cero."
}

# Con -Reparto el orquestador va entre los scripts < 40 y los >= 40.
$PasoOrquestador = [pscustomobject]@{ Numero = 39.5; Nombre = 'orquestador'; Ruta = $null }
$Pasos = if ($Reparto) {
    @($Scripts | Where-Object { $_.Numero -lt 40 }) + $PasoOrquestador + @($Scripts | Where-Object { $_.Numero -ge 40 })
} else { $Scripts }

foreach ($script in $Pasos) {
    $reloj = [System.Diagnostics.Stopwatch]::StartNew()
    $estado = 'OK'

    # El script 00 se conecta a master para crear la base; los demás, a la base del proyecto.
    $dbConexion = if ($script.Numero -eq 0) { 'master' } else { $BaseDatos }
    $argumentos = @(
        '-S', $Servidor,
        '-E',
        '-b',
        '-I',
        '-C',
        '-d', $dbConexion,
        '-f', '65001'
    )
    if ($null -eq $script.Ruta) {
        # El orquestador termina con THROW si alguna regla falló (sqlcmd -b devuelve código <> 0).
        $argumentos += @('-Q', 'EXEC dw.usp_ejecutar_reparto;')
    } else {
        $argumentos += @('-v', ('RutaDatos="{0}"' -f $RutaDatos), '-i', $script.Ruta)
    }

    try {
        & sqlcmd @argumentos
        $codigo = $LASTEXITCODE
        if ($codigo -ne 0) {
            $estado = "ERROR ($codigo)"
            $errorDetalle = "Falló el paso $($script.Nombre) con código de salida $codigo."
        }
    }
    catch {
        $estado = 'ERROR'
        $errorDetalle = "No se pudo ejecutar el script $($script.Ruta): $($_.Exception.Message)"
    }
    finally {
        $reloj.Stop()
        $resultados.Add([pscustomobject]@{
            Script   = $script.Nombre
            Segundos = [math]::Round($reloj.Elapsed.TotalSeconds, 2)
            Estado   = $estado
        })
    }

    if ($null -ne $errorDetalle) {
        break
    }
}

$relojTotal.Stop()
$resultados.Add([pscustomobject]@{
    Script   = 'TOTAL'
    Segundos = [math]::Round($relojTotal.Elapsed.TotalSeconds, 2)
    Estado   = if ($null -eq $errorDetalle) { 'OK' } else { 'ERROR' }
})

$resultados | Format-Table -Property Script, Segundos, Estado -AutoSize

if ($null -ne $errorDetalle) {
    Write-Error -Message $errorDetalle -ErrorAction Continue
    exit 1
}

exit 0
