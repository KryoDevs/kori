@echo off
setlocal
title Kori - accesos directos
cd /d "%~dp0"
rem Uso: crear_acceso_directo.bat            (pregunta por el inicio con Windows)
rem      crear_acceso_directo.bat /inicio     (lo activa)
rem      crear_acceso_directo.bat /sin-inicio (lo desactiva)

set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY (
  echo   [X] No encuentro Python 3. Instalalo desde https://www.python.org/downloads/
  pause
  exit /b 1
)

set "PYW="
for /f "usebackq delims=" %%p in (`%PY% -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"`) do set "PYW=%%p"
if not exist "%PYW%" (
  echo   [X] No encuentro pythonw.exe junto a Python. Reinstala Python desde python.org.
  pause
  exit /b 1
)

set "INICIO=preguntar"
if /i "%~1"=="/inicio" set "INICIO=si"
if /i "%~1"=="/sin-inicio" set "INICIO=no"
if "%INICIO%"=="preguntar" (
  set "INICIO=no"
  echo.
  echo   Si Kori se enciende con Windows, el modelo ocupa unos 6 GB de RAM
  echo   hasta 30 minutos despues de su ultimo uso.
  choice /c SN /m "  Encender Kori automaticamente al iniciar Windows"
  if not errorlevel 2 set "INICIO=si"
)

echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acceso_directo.ps1" -Pythonw "%PYW%" -Inicio %INICIO%
if errorlevel 1 echo   [X] No se pudieron crear los accesos directos.
echo.
pause
