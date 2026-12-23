param(
  [Parameter(Mandatory=$true)]
  [ValidateSet('Previa', 'Posterior')]
  [string]$Fase
)

# Prueba destructiva solo sobre directorios temporales y una cuenta efímera de CI.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or [string]::IsNullOrWhiteSpace($env:RUNNER_TEMP)) {
  throw 'Esta prueba de instalación y desinstalación solo debe ejecutarse en un runner efímero de GitHub Actions.'
}
$raiz = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$buscar = @()
$comando = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($comando) { $buscar += $comando.Source }
foreach ($base in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, $env:LOCALAPPDATA)) {
  if ([string]::IsNullOrWhiteSpace($base)) { continue }
  foreach ($version in @('7', '6')) {
    $buscar += (Join-Path $base "Inno Setup $version\ISCC.exe")
    $buscar += (Join-Path $base "Programs\Inno Setup $version\ISCC.exe")
  }
}
$iscc = $buscar | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $iscc) { throw 'El runner Windows no tiene Inno Setup; no se puede verificar el instalador.' }

$temporal = Join-Path $env:RUNNER_TEMP ('kori-inno-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temporal -Force | Out-Null
try {
  # Copia aislada para comprobar el diagnóstico sin tocar build/ ni dist/ del checkout.
  $script = Join-Path $temporal 'kori-installer.iss'
  Copy-Item -LiteralPath (Join-Path $raiz 'kori-installer.iss') -Destination $script
  if ($Fase -eq 'Posterior') {
    $dist = Join-Path $temporal 'dist'
    New-Item -ItemType Directory -Path $dist -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $raiz 'dist\Kori.exe') -Destination (Join-Path $dist 'Kori.exe')
    # Un ejecutable del sistema no comparte la versión del puente Kori.
    Copy-Item -LiteralPath (Join-Path $env:SystemRoot 'System32\notepad.exe') -Destination (Join-Path $dist 'kori-mcp.exe')
  }
  $salida = (& $iscc $script 2>&1 | Out-String)
  $codigo = $LASTEXITCODE
  # ISCC debe fallar aquí; no propagar ese estado esperado al shell de Actions.
  $global:LASTEXITCODE = 0
  if ($codigo -eq 0) { throw 'La compilación inválida debería haber fallado.' }
  if ($Fase -eq 'Previa' -and $salida -notmatch 'Faltan dist.*compilar_instalador\.ps1') {
    throw "Falta el diagnóstico para ejecutables no generados: $salida"
  }
  if ($Fase -eq 'Posterior' -and $salida -notmatch 'versiones v.lidas e iguales') {
    throw "No se rechazaron los ejecutables con versiones incompatibles: $salida"
  }
  if ($salida -match 'File not found: build\\version\.iss') {
    throw 'El compilador aún depende de build\version.iss.'
  }
  Write-Host "Precondición de Inno Setup comprobada: $Fase"

  if ($Fase -eq 'Posterior') {
    $instalador = Join-Path $raiz 'dist\installer\Kori-Setup.exe'
    $destino = Join-Path $temporal 'instalacion'
    $argumentos = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', '/NOICONS', ('/DIR="{0}"' -f $destino))
    $proceso = Start-Process -FilePath $instalador -ArgumentList $argumentos -Wait -PassThru
    if ($proceso.ExitCode -ne 0) { throw "Falló el instalador de prueba: $($proceso.ExitCode)" }
    foreach ($archivo in @('Kori.exe', 'kori-mcp.exe')) {
      $ruta = Join-Path $destino $archivo
      if (-not (Test-Path -LiteralPath $ruta -PathType Leaf) -or (Get-Item -LiteralPath $ruta).Length -eq 0) {
        throw "No se instaló $archivo en el directorio de prueba."
      }
      $versionInstalada = [Diagnostics.FileVersionInfo]::GetVersionInfo($ruta).ProductVersion
      $versionFuente = [Diagnostics.FileVersionInfo]::GetVersionInfo((Join-Path $raiz "dist\$archivo")).ProductVersion
      if ($versionInstalada -ne $versionFuente) { throw "Versión instalada incorrecta: $archivo" }
    }
    $desinstalador = Get-ChildItem -LiteralPath $destino -Filter 'unins*.exe' -File | Select-Object -First 1
    if (-not $desinstalador) { throw 'No se generó el desinstalador.' }
    $proceso = Start-Process -FilePath $desinstalador.FullName -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART') -Wait -PassThru
    if ($proceso.ExitCode -ne 0) { throw "Falló el desinstalador de prueba: $($proceso.ExitCode)" }
    foreach ($archivo in @('Kori.exe', 'kori-mcp.exe')) {
      if (Test-Path -LiteralPath (Join-Path $destino $archivo)) { throw "La desinstalación no quitó $archivo." }
    }
    Write-Host 'Instalación y desinstalación silenciosas comprobadas en el runner efímero.'
  }
} finally {
  if (Test-Path -LiteralPath $temporal) { Remove-Item -LiteralPath $temporal -Recurse -Force -ErrorAction SilentlyContinue }
}
