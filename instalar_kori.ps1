$ErrorActionPreference = 'Stop'

$sourceDir = $PSScriptRoot
$distDir = Join-Path $PSScriptRoot 'dist'
$desktopExe = Join-Path $sourceDir 'Kori.exe'
$mcpExe = Join-Path $sourceDir 'kori-mcp.exe'
if ((-not (Test-Path -LiteralPath $desktopExe)) -or (-not (Test-Path -LiteralPath $mcpExe))) {
  $sourceDir = $distDir
  $desktopExe = Join-Path $sourceDir 'Kori.exe'
  $mcpExe = Join-Path $sourceDir 'kori-mcp.exe'
}
$uninstallerSource = Join-Path $PSScriptRoot 'desinstalar_kori.ps1'
if (-not (Test-Path -LiteralPath $uninstallerSource)) {
  $uninstallerSource = Join-Path $sourceDir 'desinstalar_kori.ps1'
}
foreach ($archivo in @($desktopExe, $mcpExe, $uninstallerSource)) {
  if (-not (Test-Path -LiteralPath $archivo) -or (Get-Item -LiteralPath $archivo).Length -le 0) {
    throw "Falta un archivo de instalación válido: $archivo. Ejecuta build_windows.ps1 primero."
  }
}

if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA) -or [string]::IsNullOrWhiteSpace($env:APPDATA)) {
  throw 'Windows no informó las carpetas de datos del usuario. Cierra esta ventana y vuelve a iniciar sesión.'
}

$programsDir = Join-Path $env:LOCALAPPDATA 'Programs'
$installDir = Join-Path $programsDir 'Kori'
$installExe = Join-Path $installDir 'Kori.exe'
$installMcp = Join-Path $installDir 'kori-mcp.exe'
$installUninstaller = Join-Path $installDir 'desinstalar_kori.ps1'
$startMenuDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Kori'
$desktopDir = [Environment]::GetFolderPath('Desktop')
if ([string]::IsNullOrWhiteSpace($desktopDir)) { throw 'No pude encontrar el Escritorio de este usuario.' }
$desktopShortcut = Join-Path $desktopDir 'Kori.lnk'
$stagingDir = Join-Path $programsDir ('.Kori-install-' + [guid]::NewGuid().ToString('N'))
$backupDir = Join-Path $programsDir ('.Kori-backup-' + [guid]::NewGuid().ToString('N'))

function Test-ProcesoKoriInstalado([string]$rutaExe, [string]$rutaMcp) {
  foreach ($proceso in @(Get-Process -Name 'Kori', 'kori-mcp' -ErrorAction SilentlyContinue)) {
    try {
      if ($proceso.Path -ieq $rutaExe -or $proceso.Path -ieq $rutaMcp) { return $true }
    } catch { }
  }
  return $false
}

if (Test-ProcesoKoriInstalado $installExe $installMcp) {
  throw 'Kori o su puente MCP siguen abiertos. Cierra Kori y las sesiones de Codex/Claude que la estén usando, y vuelve a ejecutar el instalador.'
}
if (Test-Path -LiteralPath $installDir) {
  $entradaInno = Get-ChildItem -LiteralPath $installDir -Filter 'unins*.exe' -File -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($entradaInno) {
    throw 'Esta instalación se hizo con Kori-Setup. Actualízala con Kori-Setup o desinstálala desde Inicio > Kori > Desinstalar Kori.'
  }
  $elementoInstalado = Get-Item -LiteralPath $installDir -Force
  if ($elementoInstalado.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'La carpeta de Kori es un enlace del sistema. No la sustituí por seguridad.'
  }
}

$shell = New-Object -ComObject WScript.Shell
$powerShellExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path -LiteralPath $powerShellExe)) { throw 'No encontré Windows PowerShell para crear el acceso de desinstalación.' }

$respaldoCreado = $false
try {
  New-Item -ItemType Directory -Path $programsDir -Force | Out-Null
  New-Item -ItemType Directory -Path $stagingDir -Force | Out-Null
  Copy-Item -LiteralPath $desktopExe -Destination (Join-Path $stagingDir 'Kori.exe')
  Copy-Item -LiteralPath $mcpExe -Destination (Join-Path $stagingDir 'kori-mcp.exe')
  Copy-Item -LiteralPath $uninstallerSource -Destination (Join-Path $stagingDir 'desinstalar_kori.ps1')
  foreach ($nombre in @('Kori.exe', 'kori-mcp.exe', 'desinstalar_kori.ps1')) {
    $preparado = Join-Path $stagingDir $nombre
    if (-not (Test-Path -LiteralPath $preparado) -or (Get-Item -LiteralPath $preparado).Length -le 0) {
      throw "No pude preparar $nombre. No se cambió la instalación anterior."
    }
  }

  if (Test-Path -LiteralPath $installDir) {
    Move-Item -LiteralPath $installDir -Destination $backupDir
    $respaldoCreado = $true
  }
  try {
    Move-Item -LiteralPath $stagingDir -Destination $installDir
  } catch {
    if ($respaldoCreado -and -not (Test-Path -LiteralPath $installDir)) {
      Move-Item -LiteralPath $backupDir -Destination $installDir
      $respaldoCreado = $false
    }
    throw
  }

  if ($respaldoCreado) {
    try { Remove-Item -LiteralPath $backupDir -Recurse -Force }
    catch { Write-Warning "Kori quedó instalada, pero no pude limpiar la versión anterior: $backupDir" }
  }

  New-Item -ItemType Directory -Path $startMenuDir -Force | Out-Null
  $accesos = @(
    @{ Ruta = (Join-Path $startMenuDir 'Kori.lnk'); Destino = $installExe; Argumentos = ''; Icono = "$installExe,0"; Descripcion = 'Mascota de escritorio Kori' },
    @{ Ruta = $desktopShortcut; Destino = $installExe; Argumentos = ''; Icono = "$installExe,0"; Descripcion = 'Mascota de escritorio Kori' },
    @{ Ruta = (Join-Path $startMenuDir 'Desinstalar Kori.lnk'); Destino = $powerShellExe; Argumentos = "-NoProfile -ExecutionPolicy Bypass -File `"$installUninstaller`""; Icono = "$installExe,0"; Descripcion = 'Desinstalar Kori (conserva los datos personales)' }
  )
  foreach ($acceso in $accesos) {
    $atajo = $shell.CreateShortcut($acceso.Ruta)
    $atajo.TargetPath = $acceso.Destino
    $atajo.Arguments = $acceso.Argumentos
    $atajo.WorkingDirectory = $installDir
    $atajo.IconLocation = $acceso.Icono
    $atajo.Description = $acceso.Descripcion
    $atajo.Save()
  }
} finally {
  if (Test-Path -LiteralPath $stagingDir) {
    Remove-Item -LiteralPath $stagingDir -Recurse -Force -ErrorAction SilentlyContinue
  }
}

Write-Host "Kori quedó instalada en $installDir"
Write-Host 'Se crearon accesos en Inicio y Escritorio.'
Write-Host 'Para quitarla, usa Inicio > Kori > Desinstalar Kori. Tus datos de %LOCALAPPDATA%\Kori se conservan.'
