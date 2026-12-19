$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA) -or [string]::IsNullOrWhiteSpace($env:APPDATA)) {
  throw 'Windows no informó las carpetas de datos del usuario. Cierra esta ventana y vuelve a iniciar sesión.'
}

$programsDir = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Programs')).TrimEnd('\')
$installDir = [IO.Path]::GetFullPath((Join-Path $programsDir 'Kori')).TrimEnd('\')
$expectedInstallDir = [IO.Path]::GetFullPath((Join-Path (Join-Path $env:LOCALAPPDATA 'Programs') 'Kori')).TrimEnd('\')
if ($installDir -ine $expectedInstallDir -or $installDir -ieq $programsDir) {
  throw 'La ruta de instalación no es segura; no borré ningún archivo.'
}

$startMenuDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Kori'
$desktopDir = [Environment]::GetFolderPath('Desktop')
if ([string]::IsNullOrWhiteSpace($desktopDir)) { throw 'No pude encontrar el Escritorio de este usuario.' }
$enlaces = @(
  (Join-Path $startMenuDir 'Kori.lnk'),
  (Join-Path $startMenuDir 'Desinstalar Kori.lnk'),
  (Join-Path $desktopDir 'Kori.lnk')
)

$rutaExe = Join-Path $installDir 'Kori.exe'
$rutaMcp = Join-Path $installDir 'kori-mcp.exe'
$abierto = $false
foreach ($proceso in @(Get-Process -Name 'Kori', 'kori-mcp' -ErrorAction SilentlyContinue)) {
  try {
    if ($proceso.Path -ieq $rutaExe -or $proceso.Path -ieq $rutaMcp) { $abierto = $true }
  } catch { }
}
if ($abierto) {
  throw 'Kori o su puente MCP siguen abiertos. Cierra Kori y las sesiones de Codex/Claude que la estén usando y vuelve a intentar.'
}

$shell = New-Object -ComObject WScript.Shell
$respuesta = $shell.Popup(
  "¿Desinstalar Kori?`n`nSe quitarán la aplicación y sus accesos directos. Tus conversaciones y datos de %LOCALAPPDATA%\Kori se conservarán.",
  0,
  'Desinstalar Kori',
  4 + 32
)
if ($respuesta -ne 6) {
  Write-Host 'Desinstalación cancelada. No se cambió nada.'
  exit 0
}

if (Test-Path -LiteralPath $installDir) {
  $rutaFinal = [IO.Path]::GetFullPath($installDir).TrimEnd('\')
  if ($rutaFinal -ine $expectedInstallDir) { throw 'La carpeta cambió durante la operación; no borré la instalación.' }
  $elementoInstalado = Get-Item -LiteralPath $rutaFinal -Force
  if ($elementoInstalado.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'La carpeta de Kori es un enlace del sistema. No la eliminé por seguridad.'
  }
  Remove-Item -LiteralPath $rutaFinal -Recurse -Force
}
foreach ($enlace in $enlaces) {
  if (Test-Path -LiteralPath $enlace) { Remove-Item -LiteralPath $enlace -Force }
}
if (Test-Path -LiteralPath $startMenuDir) {
  $contenido = Get-ChildItem -LiteralPath $startMenuDir -Force -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $contenido) { Remove-Item -LiteralPath $startMenuDir -Force }
}

Write-Host 'Kori se desinstaló. Los datos personales siguen en %LOCALAPPDATA%\Kori.'
