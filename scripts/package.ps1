$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$release = Join-Path $root 'release'
$portable = Join-Path $root 'bundle\Pandacode PDF Converter'
New-Item -ItemType Directory -Force -Path $release,$portable | Out-Null
python -m PyInstaller --noconfirm --clean --windowed --onefile --collect-all tkinterdnd2 --name 'Pandacode PDF Converter' app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller falló' }
$exe = Join-Path $root 'dist\Pandacode PDF Converter.exe'
Copy-Item $exe (Join-Path $release 'Pandacode-PDF-Converter-Lite-x64.exe')
Copy-Item $exe $portable
Copy-Item LEEME-PORTABLE.txt,TERCEROS.txt $portable
Copy-Item LibreOffice (Join-Path $portable 'LibreOffice') -Recurse
python scripts/licenses.py "$portable"
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron recopilar licencias' }
$testExe = Join-Path $portable 'Pandacode PDF Converter.exe'
$report = Join-Path $root 'smoke-test.txt'
$process = Start-Process -FilePath $testExe -ArgumentList "--self-test `"$report`" --require-office" -PassThru
if (-not $process.WaitForExit(180000)) { $process.Kill(); throw 'La prueba portable excedió 3 minutos' }
Get-Content $report
if ($process.ExitCode -ne 0 -or -not ((Get-Content $report -Raw) -match '^OK:')) { throw 'Prueba portable fallida' }
# Use 7-Zip, installed on GitHub's Windows runner. Preserve nested files and names.
& "$env:ProgramFiles\7-Zip\7z.exe" a -tzip -mx=5 (Join-Path $release 'Pandacode-PDF-Converter-Portable-x64.zip') "$portable"
if ($LASTEXITCODE -ne 0) { throw 'No se pudo comprimir el portable' }
# NSIS is preinstalled on the standard GitHub Windows runner.
$nsis = Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe'
if (-not (Test-Path -LiteralPath $nsis)) {
  $nsis = (Get-Command makensis.exe -ErrorAction Stop).Source
}
$installer = Join-Path $release 'Pandacode-PDF-Converter-Setup-x64.exe'
& $nsis '/V2' "/DBUNDLE=$portable" "/DOUTPUT=$installer" '/DVERSION=1.0.0-beta.4' (Join-Path $root 'installer\pandacode.nsi')
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $installer)) { throw 'No se pudo crear el instalador NSIS' }
& "$root\scripts\test-installer.ps1" -Installer $installer
Get-ChildItem $release -File | Sort-Object Name | ForEach-Object {
  "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)"
} | Set-Content (Join-Path $release 'SHA256SUMS.txt') -Encoding ascii
