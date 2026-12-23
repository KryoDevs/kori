$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$pythonDesktop = Join-Path $PSScriptRoot ".venv-desktop\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $pythonDesktop)) {
  # El lanzador de Windows puede encontrar Python aunque python.exe no esté en PATH.
  $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
  $python = Get-Command python.exe -ErrorAction SilentlyContinue
  $creado = $false
  if ($launcher) {
    & $launcher.Source -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -eq 0) {
      & $launcher.Source -3 -m venv (Join-Path $PSScriptRoot ".venv-desktop")
      if ($LASTEXITCODE -ne 0) { throw "No pude preparar el entorno aislado con el lanzador py." }
      $creado = $true
    }
  }
  if (-not $creado -and $python) {
    & $python.Source -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -eq 0) {
      & $python.Source -m venv (Join-Path $PSScriptRoot ".venv-desktop")
      if ($LASTEXITCODE -ne 0) { throw "No pude preparar el entorno aislado con Python." }
      $creado = $true
    }
  }
  if (-not $creado) {
    throw "No encontré Python 3.11 o posterior. Instálalo desde python.org y habilita el lanzador py o agrégalo a PATH."
  }
}

# Mantener Python 3.11+ para el entorno de compilación probado en CI.
& $pythonDesktop -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) {
  throw "La compilación de escritorio requiere Python 3.11 o posterior. Si .venv-desktop usa una versión anterior, recrea ese entorno con Python actualizado."
}

# El entorno creado por venv puede traer pip o setuptools con avisos conocidos.
& $pythonDesktop -m pip install --upgrade "pip>=26.2,<27" "setuptools>=84.1,<85"
if ($LASTEXITCODE -ne 0) { throw "No pude actualizar las herramientas de instalación del entorno de compilación." }

& $pythonDesktop -m pip install -r requirements-desktop.txt
if ($LASTEXITCODE -ne 0) { throw "No pude instalar las dependencias de escritorio." }

$versionKori = (& $pythonDesktop -c "from version import VERSION; print(VERSION)").Trim()
if ($LASTEXITCODE -ne 0 -or $versionKori -notmatch '^\d+\.\d+\.\d+$') {
  throw "La versión en version.py debe tener formato mayor.menor.parche."
}
$buildDir = Join-Path $PSScriptRoot "build"
New-Item -ItemType Directory -Path $buildDir -Force | Out-Null
$partesVersion = $versionKori.Split('.')
$versionBinaria = "($($partesVersion[0]), $($partesVersion[1]), $($partesVersion[2]), 0)"
$archivoVersion = @"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=$versionBinaria,
    prodvers=$versionBinaria,
    mask=0x3f,
    flags=0x0,
    OS=0x4,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', 'Kryo'),
        StringStruct('FileDescription', 'Kori - asistente personal local'),
        StringStruct('FileVersion', '$versionKori'),
        StringStruct('InternalName', 'Kori'),
        StringStruct('OriginalFilename', 'Kori.exe'),
        StringStruct('ProductName', 'Kori'),
        StringStruct('ProductVersion', '$versionKori')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
Set-Content -LiteralPath (Join-Path $buildDir "windows_version.txt") -Value $archivoVersion -Encoding ascii
$archivoVersionMcp = $archivoVersion.Replace("'Kori - asistente personal local'", "'Puente MCP de Kori'")
$archivoVersionMcp = $archivoVersionMcp.Replace("'Kori.exe'", "'kori-mcp.exe'")
$archivoVersionMcp = $archivoVersionMcp.Replace("'InternalName', 'Kori'", "'InternalName', 'kori-mcp'")
Set-Content -LiteralPath (Join-Path $buildDir "mcp_version.txt") -Value $archivoVersionMcp -Encoding ascii

& $pythonDesktop -m PyInstaller --noconfirm --clean --onefile --windowed --name Kori `
  --icon "static/img/kori.ico" `
  --version-file "build\windows_version.txt" `
  --add-data "static;static" `
  --add-data "skills;skills" `
  --collect-all webview `
  --collect-all pythonnet `
  --collect-all clr_loader `
  --collect-all keyring `
  desktop_web.py
if ($LASTEXITCODE -ne 0) { throw "No pude generar Kori.exe." }

& $pythonDesktop -m PyInstaller --noconfirm --clean --onefile --console --name kori-mcp `
  --version-file "build\mcp_version.txt" `
  --add-data "skills;skills" `
  --collect-all mcp `
  --collect-all keyring `
  kori_mcp.py
if ($LASTEXITCODE -ne 0) { throw "No pude generar kori-mcp.exe." }

Copy-Item -LiteralPath "instalar_kori.ps1" -Destination "dist\instalar_kori.ps1" -Force
Copy-Item -LiteralPath "desinstalar_kori.ps1" -Destination "dist\desinstalar_kori.ps1" -Force
foreach ($archivo in @("dist\Kori.exe", "dist\kori-mcp.exe", "dist\instalar_kori.ps1", "dist\desinstalar_kori.ps1")) {
  if (-not (Test-Path -LiteralPath $archivo) -or (Get-Item -LiteralPath $archivo).Length -le 0) {
    throw "Falta un artefacto de distribución válido: $archivo"
  }
}
$versionKoriBinaria = [Diagnostics.FileVersionInfo]::GetVersionInfo("dist\Kori.exe").ProductVersion
$versionMcpBinaria = [Diagnostics.FileVersionInfo]::GetVersionInfo("dist\kori-mcp.exe").ProductVersion
if ($versionKoriBinaria -ne $versionKori -or $versionMcpBinaria -ne $versionKori) {
  throw "La versión de los ejecutables no coincide con version.py ($versionKori)."
}
Write-Host "Listo: dist\Kori.exe y dist\kori-mcp.exe"
Write-Host "Versión: $versionKori"
Write-Host "Para instalar sin Inno Setup, ejecuta dist\instalar_kori.ps1 con PowerShell."
Write-Host "Para crear Kori-Setup.exe, ejecuta .\compilar_instalador.ps1 (requiere Inno Setup)."
