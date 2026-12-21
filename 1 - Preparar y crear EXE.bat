@echo off
setlocal
cd /d "%~dp0"
title Pandacode PDF Converter - Preparacion
echo.
echo === Pandacode PDF Converter ===
echo Este asistente prepara el programa UNA SOLA VEZ.
echo Necesita Internet para descargar componentes gratuitos.
echo El conversor funcionara localmente despues de esta preparacion.
echo.
if exist ".venv\Scripts\python.exe" goto dependencies
set "PYTHON_EXE="
set "PYTHON_ARG="
call :detect_python
if defined PYTHON_EXE goto create_venv
echo No se encuentra Python 3.12.
choice /C SN /N /M "Instalar Python 3.12 desde WinGet? [S/N] "
if errorlevel 2 goto manual_python
where winget >nul 2>nul || goto manual_python
winget install --id Python.Python.3.12 --exact --source winget --accept-source-agreements --accept-package-agreements
call :detect_python
if not defined PYTHON_EXE goto manual_python
:create_venv
"%PYTHON_EXE%" %PYTHON_ARG% -m venv ".venv"
if errorlevel 1 goto failed
:dependencies
echo.
echo Instalando bibliotecas y herramientas de compilacion...
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import tkinter, tkinterdnd2, PIL, pypdf"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "from converter import find_office; raise SystemExit(0 if find_office() else 1)"
if not errorlevel 1 goto build
echo.
echo No se ha detectado LibreOffice.
echo Es necesario para documentos Office y LibreOffice, pero no para imagenes y PDF.
choice /C SN /N /M "Instalar LibreOffice desde WinGet? [S/N] "
if errorlevel 2 goto build
where winget >nul 2>nul || goto manual_office
winget install --id TheDocumentFoundation.LibreOffice --exact --source winget --accept-source-agreements --accept-package-agreements
".venv\Scripts\python.exe" -c "from converter import find_office; raise SystemExit(0 if find_office() else 1)"
if errorlevel 1 goto manual_office
goto build
:manual_office
echo Instala LibreOffice manualmente desde https://www.libreoffice.org/download/
echo Puedes seguir creando el ejecutable e instalar LibreOffice despues.
:build
echo.
echo Creando ejecutable para Windows...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --onefile --collect-all tkinterdnd2 --name "Pandacode PDF Converter" app.py
if errorlevel 1 goto failed
if not exist "dist\Pandacode PDF Converter.exe" goto failed
echo.
echo Listo. Ya tienes el EXE en la carpeta dist.
echo Puedes copiar ese EXE a otros ordenadores Windows.
echo En ellos solo hace falta LibreOffice para documentos.
start "" explorer.exe "%~dp0dist"
start "" "%~dp0dist\Pandacode PDF Converter.exe"
pause
exit /b 0
:manual_python
echo.
echo Instala Python 3.12 desde https://www.python.org/downloads/windows/
echo Marca la opcion para instalar el launcher y vuelve a abrir este archivo.
pause
exit /b 1
:failed
echo.
echo No se ha podido completar la preparacion. Revisa el error mostrado arriba.
echo No se ha modificado ningun documento personal.
pause
exit /b 1
:detect_python
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
  set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
  exit /b 0
)
if exist "%ProgramFiles%\Python312\python.exe" (
  set "PYTHON_EXE=%ProgramFiles%\Python312\python.exe"
  exit /b 0
)
py -3.12 -c "import tkinter" >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_EXE=py"
  set "PYTHON_ARG=-3.12"
  exit /b 0
)
python -c "import sys,tkinter; assert (3,10) <= sys.version_info[:2] < (3,15)" >nul 2>nul
if not errorlevel 1 set "PYTHON_EXE=python"
exit /b 0
