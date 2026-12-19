# Crea los accesos directos de Kori (se ejecuta desde crear_acceso_directo.bat).
param(
    [Parameter(Mandatory = $true)][string]$Pythonw,
    [string]$Inicio = "no"
)
$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$script = Join-Path $dir 'kori.py'
$icono = Join-Path $dir 'static\img\kori.ico'
$shell = New-Object -ComObject WScript.Shell

function Crear-Acceso([string]$ruta, [string]$argumentos, [string]$atajo) {
    $s = $shell.CreateShortcut($ruta)
    $s.TargetPath = $Pythonw
    $s.Arguments = $argumentos
    $s.WorkingDirectory = $dir
    $s.IconLocation = $icono
    $s.Description = 'Kori - asistente local'
    if ($atajo) { $s.Hotkey = $atajo }
    $s.Save()
}

$normal = '"' + $script + '"'
Crear-Acceso (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Kori.lnk') $normal ''
Crear-Acceso (Join-Path ([Environment]::GetFolderPath('Programs')) 'Kori.lnk') $normal 'CTRL+ALT+K'
Write-Output '  Listo: icono "Kori" en el Escritorio y en el menu Inicio.'
Write-Output '  Atajo de teclado: Ctrl+Alt+K (abre Kori, o lo trae si ya estaba encendido).'

$inicioLnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Kori.lnk'
if ($Inicio -eq 'si') {
    Crear-Acceso $inicioLnk ($normal + ' --no-abrir') ''
    Write-Output '  Kori se encendera solo (sin abrir el navegador) al iniciar Windows.'
} elseif (Test-Path $inicioLnk) {
    Remove-Item $inicioLnk
    Write-Output '  Se quito el inicio automatico con Windows.'
}
