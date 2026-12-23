param(
  # Opcional: ruta explícita a ISCC.exe si Inno Setup no está en una ubicación habitual.
  [string]$InnoCompiler = ''
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

if ($env:OS -ne 'Windows_NT') {
  throw 'La compilación del instalador requiere Windows.'
}

# Buscar primero el compilador para fallar antes de descargar dependencias o compilar.
$candidatos = @()
if ($InnoCompiler) {
  $candidatos += $InnoCompiler
} else {
  $iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
  if ($iscc) { $candidatos += $iscc.Source }
  foreach ($base in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, $env:LOCALAPPDATA)) {
    if ([string]::IsNullOrWhiteSpace($base)) { continue }
    foreach ($version in @('7', '6')) {
      $candidatos += (Join-Path $base "Inno Setup $version\ISCC.exe")
      $candidatos += (Join-Path $base "Programs\Inno Setup $version\ISCC.exe")
    }
  }
}
$compilador = $candidatos | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $compilador) {
  throw 'No encontré ISCC.exe. Instala Inno Setup 6 o 7 desde jrsoftware.org o ejecuta .\compilar_instalador.ps1 -InnoCompiler "C:\ruta\ISCC.exe".'
}
$compilador = (Resolve-Path -LiteralPath $compilador).Path

Write-Host "Compilador Inno Setup: $compilador"
Write-Host 'Preparando Python, dependencias y ejecutables de Kori; esto puede descargar paquetes.'
& (Join-Path $PSScriptRoot 'build_windows.ps1')

Write-Host 'Generando el instalador de Kori...'
& $compilador (Join-Path $PSScriptRoot 'kori-installer.iss')
if ($LASTEXITCODE -ne 0) { throw "Inno Setup no pudo compilar el instalador (código $LASTEXITCODE)." }

$instalador = Join-Path $PSScriptRoot 'dist\installer\Kori-Setup.exe'
if (-not (Test-Path -LiteralPath $instalador -PathType Leaf) -or (Get-Item -LiteralPath $instalador).Length -le 0) {
  throw 'Inno Setup terminó sin generar un instalador válido.'
}
$infoExe = [Diagnostics.FileVersionInfo]::GetVersionInfo((Join-Path $PSScriptRoot 'dist\Kori.exe'))
$infoInstalador = [Diagnostics.FileVersionInfo]::GetVersionInfo($instalador)
# Inno puede representar la versión textual con cuatro componentes (por ejemplo,
# 1.2.3.0); comparar los cuatro componentes binarios evita rechazos espurios.
$versionExe = @($infoExe.ProductMajorPart, $infoExe.ProductMinorPart, $infoExe.ProductBuildPart, $infoExe.ProductPrivatePart) -join '.'
$versionInstalador = @($infoInstalador.ProductMajorPart, $infoInstalador.ProductMinorPart, $infoInstalador.ProductBuildPart, $infoInstalador.ProductPrivatePart) -join '.'
if ([string]::IsNullOrWhiteSpace($infoExe.ProductVersion) -or $versionInstalador -ne $versionExe) {
  throw "La versión del instalador ($versionInstalador) no coincide con la del ejecutable ($versionExe). No distribuyas este archivo."
}
Write-Host "Listo: $instalador (versión $versionInstalador)"
Write-Host 'Ollama, Whisper, Tesseract y WebView2 no se instalan automáticamente; consulta LEEME.md.'
