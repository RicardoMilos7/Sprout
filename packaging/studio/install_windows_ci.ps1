# -Unsigned installs a rehearsal, which must not carry a signature.
param([Parameter(Mandatory=$true)][string]$Installer,[switch]$Unsigned)
$ErrorActionPreference='Stop'
function Check-Publisher([string]$file) {
  $sig=Get-AuthenticodeSignature -FilePath $file
  if ($Unsigned) {
    if ($sig.Status -ne 'NotSigned') {throw "Expected an unsigned rehearsal: $file is $($sig.Status)"}
    return
  }
  if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $env:SPROUT_WIN_THUMBPRINT -or !$sig.TimeStamperCertificate) {throw "Invalid publisher signature or timestamp: $file"}
}
Check-Publisher $Installer
$dest=Join-Path $env:LOCALAPPDATA 'Programs\Sprout Studio'
if (Test-Path $dest) {throw 'Expected a machine without Studio'}
$p=Start-Process -FilePath $Installer -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CURRENTUSER' -PassThru -Wait
if ($p.ExitCode -ne 0) {throw "Installer failed: $($p.ExitCode)"}
Check-Publisher (Join-Path $dest 'bin\sprout-studio.exe')
& python (Join-Path $PSScriptRoot 'check_install.py') $dest --windows --gpu --require-notices --require-archives
if ($LASTEXITCODE -ne 0) {throw 'Installed SDK check failed'}
$uninstaller=Join-Path $dest 'unins000.exe';Check-Publisher $uninstaller
$p=Start-Process -FilePath $uninstaller -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -PassThru -Wait
if ($p.ExitCode -ne 0 -or (Test-Path (Join-Path $dest 'bin\sprout-studio.exe'))) {throw 'Uninstall failed'}
