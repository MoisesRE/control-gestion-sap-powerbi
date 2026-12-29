<#
.SYNOPSIS
  Publica el CV del portafolio: recorta los certificados, copia el PDF a docs/cv/ y anota la fecha.

.DESCRIPTION
  Uso normal: guardar el CV nuevo encima de Escritorio\CV_Moises_Retuerto.pdf y hacer doble clic
  en Portafolio\Actualizar_CV.cmd (que llama a este script). Pasos (D9 del plan):
    1. Lee el CV original.
    2. Con pypdf deja solo las páginas con texto de CV (por defecto, 400 caracteres o más) y descarta
       los certificados escaneados (DNI, firmas y sellos de terceros: nunca se publican).
    3. Vuelve a leer el PDF recortado y comprueba que no contenga «DNI» ni «Certificado».
       Si aparecen, no publica nada.
    4. Copia el resultado a docs/cv/CV_Moises_Retuerto.pdf y escribe docs/assets/cv.json
       (el hub muestra «CV actualizado: <mes año>», con la fecha del archivo original).
    5. Corre herramientas/auditar.py si ya existe.
    6. Solo si la rama tiene upstream (después del lanzamiento, S6) pide confirmación y hace commit y push
       de esos dos archivos. Sin un «SI» escrito no se publica nada.

.PARAMETER Origen
  Ruta del CV completo. Por defecto: Escritorio\CV_Moises_Retuerto.pdf

.PARAMETER MinCaracteres
  Mínimo de caracteres de texto para considerar que una página es del CV. Por defecto 400.

.PARAMETER SinGit
  No intenta hacer commit ni push aunque haya upstream.

.PARAMETER SinPreguntar
  Publica sin pedir confirmación.
#>
[CmdletBinding()]
param(
  [string]$Origen = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'CV_Moises_Retuerto.pdf'),
  [int]$MinCaracteres = 400,
  [switch]$SinGit,
  [switch]$SinPreguntar
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Herramientas = $PSScriptRoot
$Sitio        = Split-Path $Herramientas -Parent
$Docs         = Join-Path $Sitio 'docs'
$Destino      = Join-Path $Docs 'cv\CV_Moises_Retuerto.pdf'
$RutaJson     = Join-Path $Docs 'assets\cv.json'
$Utf8SinBom   = New-Object System.Text.UTF8Encoding $false

function Write-Paso([string]$Texto) { Write-Host "  - $Texto" }
function Stop-ConError([string]$Texto) {
  Write-Host ''
  Write-Host "ERROR: $Texto" -ForegroundColor Red
  exit 1
}
# Ejecuta un programa externo sin que su salida de error detenga el script; devuelve el código de salida.
function Invoke-Externo([string]$Programa, [string[]]$Argumentos) {
  $previo = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try { & $Programa @Argumentos | ForEach-Object { Write-Host "    $_" } }
  finally { $ErrorActionPreference = $previo }
  return $LASTEXITCODE
}

Write-Host ''
Write-Host 'Actualizar el CV público del portafolio' -ForegroundColor Cyan
Write-Host ''

# --- 1. Origen ---
if (-not (Test-Path -LiteralPath $Origen -PathType Leaf)) {
  Stop-ConError "No encuentro el CV en '$Origen'. Guarda tu CV en esa ruta con ese nombre y vuelve a intentarlo."
}
$archivoOrigen = Get-Item -LiteralPath $Origen
Write-Paso ("CV de origen: {0} ({1:N0} KB, modificado el {2:dd/MM/yyyy})" -f $archivoOrigen.FullName, ($archivoOrigen.Length / 1KB), $archivoOrigen.LastWriteTime)

# --- 2. Python y pypdf ---
$Python = $null
foreach ($candidato in @('python', 'py')) {
  $cmd = Get-Command $candidato -ErrorAction SilentlyContinue
  if ($cmd) {
    $previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $version = & $cmd.Source -c "import sys; print(sys.version_info[0])" 2>$null
    $ErrorActionPreference = $previo
    if ($LASTEXITCODE -eq 0 -and "$version".Trim() -eq '3') { $Python = $cmd.Source; break }
  }
}
if (-not $Python) { Stop-ConError 'No encuentro Python 3. Instálalo desde python.org y vuelve a intentarlo.' }

$previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
& $Python -c "import pypdf" 2>$null
$tienePypdf = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $previo
if (-not $tienePypdf) {
  Write-Paso 'Instalando pypdf (solo la primera vez)...'
  if ((Invoke-Externo $Python @('-m', 'pip', 'install', '--user', '--quiet', 'pypdf')) -ne 0) {
    Stop-ConError 'No se pudo instalar pypdf. Prueba a mano: python -m pip install pypdf'
  }
}

# --- 3. Recorte y verificación (Python; el código es ASCII a propósito) ---
$codigo = @'
import json, re, sys, unicodedata
from pypdf import PdfReader, PdfWriter

origen, salida, minimo = sys.argv[1], sys.argv[2], int(sys.argv[3])
# Palabras que no pueden quedar en el CV publicado (D9 del plan)
PROHIBIDAS = {'DNI': r'\bdni\b', 'Certificado': r'certificado'}

def plano(t):
    t = unicodedata.normalize('NFKD', t or '')
    return ''.join(c for c in t if not unicodedata.combining(c)).lower()

def halladas(t):
    return [k for k, patron in PROHIBIDAS.items() if re.search(patron, t)]

lector = PdfReader(origen)
paginas, quedan = [], []
for i, pagina in enumerate(lector.pages, 1):
    texto = plano(pagina.extract_text())
    n = len(texto.strip())
    malas = halladas(texto)
    queda = n >= minimo and not malas
    paginas.append({'n': i, 'caracteres': n, 'queda': queda, 'prohibidas': malas})
    if queda:
        quedan.append(i)

resultado = {'total': len(lector.pages), 'paginas': paginas, 'quedan': quedan, 'ok': False, 'halladas': []}
if quedan:
    escritor = PdfWriter()
    for i in quedan:
        escritor.add_page(lector.pages[i - 1])
    escritor.add_metadata({'/Title': 'CV \u2014 Mois\u00e9s Retuerto', '/Author': 'Mois\u00e9s Retuerto'})
    try:
        escritor.compress_identical_objects()
    except Exception:
        pass
    with open(salida, 'wb') as f:
        escritor.write(f)
    # Verificacion independiente sobre el archivo ya escrito
    final = PdfReader(salida)
    todo = plano(' '.join(p.extract_text() or '' for p in final.pages))
    resultado['halladas'] = halladas(todo)
    resultado['paginas_final'] = len(final.pages)
    resultado['ok'] = not resultado['halladas'] and len(final.pages) == len(quedan)
print(json.dumps(resultado))
sys.exit(0 if resultado['ok'] else 2)
'@

$tmpPy  = Join-Path $env:TEMP ("recortar_cv_{0}.py" -f [guid]::NewGuid().ToString('N'))
$tmpPdf = Join-Path $env:TEMP ("cv_recortado_{0}.pdf" -f [guid]::NewGuid().ToString('N'))
[System.IO.File]::WriteAllText($tmpPy, $codigo, $Utf8SinBom)
try {
  $previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  $salidaPy = & $Python -I $tmpPy $archivoOrigen.FullName $tmpPdf $MinCaracteres 2>&1
  $codigoPy = $LASTEXITCODE
  $ErrorActionPreference = $previo

  $lineaJson = @($salidaPy | ForEach-Object { "$_" } | Where-Object { $_.StartsWith('{') }) | Select-Object -Last 1
  if (-not $lineaJson) {
    $salidaPy | ForEach-Object { Write-Host "    $_" }
    Stop-ConError 'El recorte con pypdf falló (mensaje de Python arriba).'
  }
  $r = $lineaJson | ConvertFrom-Json

  Write-Paso ("El PDF original tiene {0} páginas:" -f $r.total)
  foreach ($p in $r.paginas) {
    if ($p.queda) { $estado = 'se publica' }
    elseif (@($p.prohibidas).Count -gt 0) { $estado = 'se descarta: contiene ' + (@($p.prohibidas) -join ', ') }
    else { $estado = 'se descarta: casi sin texto (certificado o escaneo)' }
    Write-Host ("      página {0,2}: {1,5} caracteres de texto, {2}" -f $p.n, $p.caracteres, $estado)
  }

  if ($codigoPy -ne 0 -or -not $r.ok) {
    if (@($r.quedan).Count -eq 0) {
      Stop-ConError "Ninguna página tiene $MinCaracteres caracteres de texto o más. ¿El PDF es una imagen escaneada? Exporta el CV desde Word como PDF."
    }
    Stop-ConError ('El PDF recortado todavía contiene: ' + (@($r.halladas) -join ', ') + '. No se publicó nada.')
  }
  Write-Paso ("Verificado: el PDF recortado ({0} páginas) no contiene «DNI» ni «Certificado»." -f $r.paginas_final)

  # --- 4. Copia y cv.json ---
  New-Item -ItemType Directory -Force -Path (Split-Path $Destino -Parent) | Out-Null
  Copy-Item -LiteralPath $tmpPdf -Destination $Destino -Force
}
finally {
  Remove-Item -LiteralPath $tmpPy -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath $tmpPdf -ErrorAction SilentlyContinue
}

$publicado = Get-Item -LiteralPath $Destino
$fecha     = $archivoOrigen.LastWriteTime
$cultura   = [System.Globalization.CultureInfo]::GetCultureInfo('es-PE')
$mes       = $fecha.ToString('MMMM yyyy', $cultura).ToLower($cultura)   # «diciembre 2026»
$json = @"
{
  "archivo": "cv/CV_Moises_Retuerto.pdf",
  "fecha": "$($fecha.ToString('yyyy-MM-dd'))",
  "mes": "$mes",
  "paginas": $($r.paginas_final),
  "bytes": $($publicado.Length)
}
"@
New-Item -ItemType Directory -Force -Path (Split-Path $RutaJson -Parent) | Out-Null
[System.IO.File]::WriteAllText($RutaJson, ($json -replace "`r`n", "`n"), $Utf8SinBom)
Write-Paso ("Publicado en {0} ({1:N0} KB)." -f $publicado.FullName, ($publicado.Length / 1KB))
Write-Paso "cv.json: «CV actualizado: $mes»."

# --- 5. Auditoría (cuando exista) ---
$auditar = Join-Path $Herramientas 'auditar.py'
if (Test-Path -LiteralPath $auditar) {
  Write-Paso 'Corriendo la auditoría...'
  if ((Invoke-Externo $Python @('-I', $auditar)) -ne 0) {
    Stop-ConError 'La auditoría encontró problemas: el CV quedó copiado, pero no se hizo commit ni push.'
  }
} else {
  Write-Paso 'auditar.py todavía no existe: se omite la auditoría.'
}

# --- 6. Commit y push solo si la rama tiene upstream ---
if ($SinGit) { Write-Paso 'Sin git (-SinGit).'; Write-Host ''; Write-Host 'CV actualizado.' -ForegroundColor Green; exit 0 }
$git = Get-Command git -ErrorAction SilentlyContinue
if (-not $git) { Write-Paso 'git no está instalado: no se hace commit ni push.'; Write-Host ''; Write-Host 'CV actualizado.' -ForegroundColor Green; exit 0 }

$previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
$upstream = & git -C $Sitio rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>$null
$tieneUpstream = ($LASTEXITCODE -eq 0 -and "$upstream".Trim() -ne '')
$ErrorActionPreference = $previo

if (-not $tieneUpstream) {
  Write-Paso 'La rama no tiene upstream todavía (se configura en el lanzamiento, S6): no se hace commit ni push.'
} else {
  $rutas = @('docs/cv/CV_Moises_Retuerto.pdf', 'docs/assets/cv.json')
  Invoke-Externo 'git' (@('-C', $Sitio, 'add', '--') + $rutas) | Out-Null
  $previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & git -C $Sitio diff --cached --quiet -- @rutas
  $hayCambios = ($LASTEXITCODE -ne 0)
  $ErrorActionPreference = $previo
  if (-not $hayCambios) {
    Write-Paso 'Sin cambios: el CV publicado ya era este.'
  } else {
    if (-not $SinPreguntar) {
      Write-Host ''
      Write-Host "El CV nuevo se va a publicar en la web ($upstream)." -ForegroundColor Yellow
      # git push sube toda la rama: se avisa si lleva algo más que el CV
      $otros = @(& git -C $Sitio log --oneline '@{u}..HEAD')
      if ($otros.Count -gt 0) {
        Write-Host "También se publicarían $($otros.Count) commit(s) que aún no están en GitHub:" -ForegroundColor Yellow
        $otros | ForEach-Object { Write-Host "      $_" }
      }
      if ((Read-Host 'Escribe SI para publicar') -notin @('SI', 'SÍ')) {
        Invoke-Externo 'git' (@('-C', $Sitio, 'reset', '--quiet', '--') + $rutas) | Out-Null
        Write-Host ''
        Write-Host 'No se publicó. El CV quedó preparado en tu PC; vuelve a ejecutar este archivo para publicarlo.' -ForegroundColor Yellow
        exit 0
      }
    }
    if ((Invoke-Externo 'git' (@('-C', $Sitio, 'commit', '-m', "CV actualizado ($mes)", '--') + $rutas)) -ne 0) {
      Stop-ConError 'git commit falló.'
    }
    Write-Paso "Subiendo a $upstream..."
    if ((Invoke-Externo 'git' @('-C', $Sitio, 'push')) -ne 0) {
      Stop-ConError 'git push falló. El commit quedó en tu PC; vuelve a intentarlo cuando tengas conexión.'
    }
    Write-Paso 'Listo: GitHub Pages publicará el CV nuevo en uno o dos minutos.'
  }
}
Write-Host ''
Write-Host 'CV actualizado.' -ForegroundColor Green
exit 0
