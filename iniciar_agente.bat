@echo off
setlocal
title Kori Agente - terminal local
cd /d "%~dp0"

echo.
echo   Kori Agente - asistente local en la terminal
echo   --------------------------------------------

rem --- Python: se prueba ejecutandolo (el alias de la Tienda de Windows no cuenta) ---
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY (
  echo   [X] No encuentro Python 3.
  echo       Instalalo desde https://www.python.org/downloads/ y marca "Add python.exe to PATH".
  pause
  exit /b 1
)

%PY% agente.py %*
pause
