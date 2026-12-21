param([Parameter(Mandatory=$true)][string]$Installer)
$ErrorActionPreference = 'Stop'
$app = 'Pandacode PDF Converter'
$install = Join-Path $env:LOCALAPPDATA "Programs\$app"
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PandacodePDFConverter'
if (Test-Path $install) { throw 'El destino de prueba no está vacío' }
$process = Start-Process -FilePath $Installer -ArgumentList '/S' -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "Instalador: $($process.ExitCode)" }
$exe = Join-Path $install 'Pandacode PDF Converter.exe'
$uninstaller = Join-Path $install 'Desinstalar.exe'
$shortcut = Join-Path ([Environment]::GetFolderPath('Programs')) "$app\$app.lnk"
$desktop = Join-Path ([Environment]::GetFolderPath('Desktop')) "$app.lnk"
foreach ($path in @($exe,$uninstaller,$shortcut,$desktop,$reg)) {
  if (-not (Test-Path -LiteralPath $path)) { throw "Falta tras instalar: $path" }
}
$report = Join-Path $PWD 'installer-smoke-test.txt'
$process = Start-Process -FilePath $exe -ArgumentList "--self-test `"$report`" --require-office" -PassThru
if (-not $process.WaitForExit(180000)) { $process.Kill(); throw 'Prueba del instalado excedió 3 minutos' }
Get-Content $report
if ($process.ExitCode -ne 0 -or -not ((Get-Content $report -Raw) -match '^OK:')) { throw 'Prueba del instalado fallida' }

# A file not owned by the installer must survive uninstallation.
$marker = Join-Path $install 'documento-del-usuario.txt'
Set-Content -LiteralPath $marker 'Conservar'
$process = Start-Process -FilePath $uninstaller -ArgumentList '/S' -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "Desinstalador: $($process.ExitCode)" }
foreach ($path in @($exe,$shortcut,$desktop,$reg,(Join-Path $install 'LibreOffice'))) {
  if (Test-Path -LiteralPath $path) { throw "No eliminado: $path" }
}
if (-not (Test-Path -LiteralPath $marker)) { throw 'El desinstalador eliminó un archivo ajeno' }
Remove-Item -LiteralPath $marker
Write-Host 'OK: instalación, accesos, conversión instalada, registro y desinstalación sin borrar archivo ajeno.'
