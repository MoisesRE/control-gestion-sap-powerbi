<#
  Ejecuta consultas DAX contra el modelo abierto en Power BI Desktop y guarda el resultado en JSON.
  Lo usa scripts/validar_dax.py; requiere PowerShell 7 y Power BI Desktop con BSC_QoriValle.pbip abierto.

  -Consultas   JSON de entrada: { "nombre": "EVALUATE ...", ... }
  -Salida      JSON de salida:  { "nombre": { "columnas": [...], "filas": [[...], ...] }, ... }
  -Actualizar  Antes de consultar, vuelve a cargar los datos desde SQL Server (actualización completa).
#>
param([Parameter(Mandatory)][string]$Consultas, [Parameter(Mandatory)][string]$Salida, [string]$Modelo = 'BSC_QoriValle', [switch]$Actualizar)
$ErrorActionPreference = 'Stop'

# El modelo se identifica por el título de la ventana, para no tocar otros informes abiertos
$motores = Get-CimInstance Win32_Process -Filter "Name = 'msmdsrv.exe'" | Where-Object {
    $p = Get-Process -Id $_.ParentProcessId -ErrorAction SilentlyContinue
    $p -and $p.ProcessName -eq 'PBIDesktop' -and $p.MainWindowTitle -match "^\*?$Modelo\b"
}
if (@($motores).Count -ne 1) { throw "Se esperaba un Power BI Desktop con $Modelo abierto y hay $(@($motores).Count)." }
$desktop = Split-Path (Get-Process -Id @($motores)[0].ParentProcessId).Path
$puerto = (Get-NetTCPConnection -OwningProcess @($motores)[0].ProcessId -State Listen | Select-Object -First 1).LocalPort

Add-Type -Path (Join-Path $desktop 'Microsoft.PowerBI.AdomdClient.dll')
$cn = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new("Data Source=localhost:$puerto")
$cn.Open()
try {
    if ($Actualizar) {
        $orden = $cn.CreateCommand()
        $orden.CommandText = @{ refresh = @{ type = 'full'; objects = @(@{ database = $cn.Database }) } } | ConvertTo-Json -Depth 5
        [void]$orden.ExecuteNonQuery()
    }
    $entrada = Get-Content -Raw -Encoding utf8 $Consultas | ConvertFrom-Json -AsHashtable
    $todo = @{}
    foreach ($nombre in $entrada.Keys) {
        $orden = $cn.CreateCommand()
        $orden.CommandText = $entrada[$nombre]
        $orden.CommandTimeout = 300
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        try { $r = $orden.ExecuteReader() } catch { throw "Consulta «$nombre»: $($_.Exception.InnerException.Message ?? $_.Exception.Message)" }
        $columnas = @(for ($i = 0; $i -lt $r.FieldCount; $i++) { $r.GetName($i) })
        $filas = [Collections.Generic.List[object]]::new()
        while ($r.Read()) {
            $fila = [object[]]::new($r.FieldCount)
            for ($i = 0; $i -lt $r.FieldCount; $i++) {
                $v = $r.GetValue($i)
                $fila[$i] = if ($v -is [DBNull]) { $null } elseif ($v -is [datetime]) { $v.ToString('yyyy-MM-dd') } else { $v }
            }
            $filas.Add($fila)
        }
        $r.Close()
        $todo[$nombre] = @{ columnas = $columnas; filas = $filas; ms = $reloj.ElapsedMilliseconds }
    }
    $todo | ConvertTo-Json -Depth 6 -Compress | Set-Content -Encoding utf8 $Salida
}
finally { $cn.Close() }
