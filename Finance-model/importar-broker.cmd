@echo off
rem Arrastra aqui el Excel de ING. Con doble clic usa el Broker*.xlsx mas reciente.
cd /d "%~dp0"
set PYTHONUTF8=1
chcp 65001 >nul
.venv\Scripts\python.exe -c "import openpyxl" 2>nul
if errorlevel 1 (
  echo Primero actualizo la aplicacion.
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0desplegar.ps1"
  if errorlevel 1 goto fin
)
.venv\Scripts\python.exe -m inversion_mensual.cli importar-ing %*
:fin
pause
