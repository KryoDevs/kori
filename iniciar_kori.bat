@echo off
setlocal
title Kori - asistente local
cd /d "%~dp0"

echo.
echo   Kori - asistente personal local
echo   -------------------------------

rem --- Python: se prueba ejecutandolo (el alias de la Tienda de Windows no cuenta) ---
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY (
  echo   [X] No encuentro Python 3.
  echo       Instalalo desde https://www.python.org/downloads/
  echo       y marca la casilla "Add python.exe to PATH". Luego abre este archivo de nuevo.
  echo.
  pause
  exit /b 1
)

rem --- Modelo local configurado en Ajustes ---
set "MODELO=qwen3:4b-instruct"
for /f "usebackq delims=" %%m in (`%PY% kori.py --modelo 2^>nul`) do set "MODELO=%%m"

rem --- Ollama (cerebro local) ---
where ollama >nul 2>nul
if errorlevel 1 (
  echo   [!] Ollama no esta instalado: el cerebro local no va a responder.
  echo       Descargalo en https://ollama.com/download e instalalo.
  echo       Kori abre igual; puedes usar el modo Nube si configuras una API key.
  echo.
  goto :iniciar
)

ollama list >nul 2>nul
if not errorlevel 1 goto :modelo
echo   Despertando a Ollama...
powershell -NoProfile -Command "Start-Process ollama -ArgumentList serve -WindowStyle Hidden"
set /a ESPERA=0
:esperar
ping -n 2 127.0.0.1 >nul
ollama list >nul 2>nul
if not errorlevel 1 goto :modelo
set /a ESPERA+=1
if %ESPERA% lss 15 goto :esperar
echo   [!] Ollama no respondio a tiempo. Abrelo desde el menu Inicio; Kori lo detecta solo.
echo.
goto :iniciar

:modelo
ollama list 2>nul | findstr /i /c:"%MODELO%" >nul
if not errorlevel 1 goto :iniciar
if exist "data\no_preguntar_modelo.txt" goto :iniciar
echo   [!] Falta el modelo local %MODELO% - es una descarga grande, una sola vez.
choice /c SN /m "      Descargarlo ahora"
if errorlevel 2 (
  echo no>"data\no_preguntar_modelo.txt"
  echo       Ok. No vuelvo a preguntar. Para bajarlo despues:  ollama pull %MODELO%
) else (
  ollama pull %MODELO%
)
echo.

:iniciar
%PY% kori.py %*
echo.
pause
