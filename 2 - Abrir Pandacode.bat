@echo off
cd /d "%~dp0"
if exist "dist\Pandacode PDF Converter.exe" (
  start "" "%~dp0dist\Pandacode PDF Converter.exe"
  exit /b 0
)
if exist ".venv\Scripts\pythonw.exe" (
  ".venv\Scripts\python.exe" -c "import tkinterdnd2, PIL, pypdf" >nul 2>nul
  if not errorlevel 1 (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py"
    exit /b 0
  )
)
call "%~dp01 - Preparar y crear EXE.bat"
