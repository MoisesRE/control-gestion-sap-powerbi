<#
.SYNOPSIS  Ejecuta una consulta T-SQL con salida compacta (ahorra tokens).
.EXAMPLE   tools/q.ps1 "SELECT TOP 10 * FROM dw.dim_canal"
.EXAMPLE   tools/q.ps1 -Archivo sql/40_ctl_controles.sql
#>
param(
    [Parameter(Position = 0)][string]$Consulta,
    [string]$Archivo,
    [string]$Servidor = 'localhost',
    [string]$BaseDatos = 'CostosABC_Portafolio',
    [int]$MaxFilas = 40
)
$args_sql = @('-S', $Servidor, '-E', '-b', '-I', '-C', '-d', $BaseDatos, '-W', '-s', '|')
if ($Archivo) { $args_sql += @('-i', $Archivo) }
elseif ($Consulta) { $args_sql += @('-Q', "SET NOCOUNT ON; $Consulta") }
else { Write-Error 'Indica -Consulta o -Archivo'; exit 1 }

$salida = & sqlcmd @args_sql 2>&1
$codigo = $LASTEXITCODE
$lineas = @($salida | ForEach-Object { "$_" } | Where-Object { $_ -ne '' -and $_ -notmatch '^[-|]+$' })
$lineas | Select-Object -First $MaxFilas
if ($lineas.Count -gt $MaxFilas) { "... ($($lineas.Count - $MaxFilas) líneas más omitidas; usa TOP o agrega)" }
exit $codigo
