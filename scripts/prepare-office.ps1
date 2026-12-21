param([string]$Destination = (Join-Path $PWD 'LibreOffice'))
$ErrorActionPreference = 'Stop'
# Version and SHA-256 from the Microsoft WinGet manifest for 26.8.3.1 (x64).
$hash = '0E6918C273EABBDBBD800EE0DACBBF130A14C13C2E4CEC861B06DD59E015BF94'
$urls = @(
  'https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi',
  'https://downloadarchive.documentfoundation.org/libreoffice/old/26.8.3.1/win/x86_64/LibreOffice_26.8.3.1_Win_x86-64.msi'
)
$temp = Join-Path ([System.IO.Path]::GetTempPath()) ('pandacode-office-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $temp | Out-Null
$msi = Join-Path $temp 'LibreOffice.msi'
$extract = Join-Path $temp 'extracted'
try {
  $downloaded = $false
  foreach ($url in $urls) {
    try {
      Invoke-WebRequest -Uri $url -OutFile $msi
      $downloaded = $true
      break
    } catch { Write-Warning "Descarga fallida: $url" }
  }
  if (-not $downloaded) { throw 'No se pudo descargar LibreOffice' }
  if ((Get-FileHash $msi -Algorithm SHA256).Hash -ne $hash) { throw 'SHA-256 de LibreOffice no coincide' }
  $signature = Get-AuthenticodeSignature $msi
  if ($signature.Status -ne 'Valid') { throw "Firma MSI inválida: $($signature.Status)" }
  $process = Start-Process msiexec.exe -ArgumentList "/a `"$msi`" /qn TARGETDIR=`"$extract`" /norestart" -Wait -PassThru
  if ($process.ExitCode -notin @(0,3010)) { throw "msiexec: $($process.ExitCode)" }
  $exe = Get-ChildItem -LiteralPath $extract -Filter 'soffice.exe' -File -Recurse | Where-Object { $_.Directory.Name -eq 'program' } | Select-Object -First 1
  if (-not $exe) { throw 'No se encontró soffice.exe en el MSI extraído' }
  if (Test-Path -LiteralPath $Destination) { throw "El destino ya existe: $Destination" }
  Copy-Item -LiteralPath $exe.Directory.Parent.FullName -Destination $Destination -Recurse
  $installed = Join-Path $Destination 'program\soffice.exe'
  if (-not (Test-Path -LiteralPath $installed)) { throw 'Motor no copiado correctamente' }
  Write-Host "LibreOffice 26.8.3.1 preparado: $installed"
} finally {
  Remove-Item -LiteralPath $temp -Recurse -Force
}
