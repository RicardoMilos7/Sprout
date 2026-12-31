# Build only on Windows with a configured trusted certificate. Never falls back
# to an unsigned installer; the caller must provision the ephemeral cert store.
# -Unsigned is for rehearsals: its installer is named so, and no release step accepts it.
param([Parameter(Mandatory=$true)][string]$Payload,[Parameter(Mandatory=$true)][string]$Out,[switch]$Unsigned)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $Payload).Path
$m=Get-Content -Raw -LiteralPath (Join-Path $root 'sprout-install.json') | ConvertFrom-Json
$v=$m.version
if ($m.platform -ne 'windows-x64' -or $v -cnotmatch '^([0-9]+\.){2}[0-9]+(?:-[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?$') {throw 'Expected a versioned Windows x64 SDK'}
$iscc=Join-Path "${env:ProgramFiles(x86)}" 'Inno Setup 6\ISCC.exe'
# Display the original Microsoft terms when this *reviewed* optional package
# includes DXC. Do not silently accept the terms for the end user.
$dxcArgs=@()
if (Test-Path -LiteralPath (Join-Path $root 'programs\dxcompiler.dll')) {
  foreach ($file in @('dxil.dll','LICENSE-MS.txt','LICENSE-LLVM.txt','LICENSE-MIT.txt')) {
    if (!(Test-Path -LiteralPath (Join-Path $root "programs\$file"))) {throw 'Incomplete DXC redistributable'}
  }
  $dxcArgs += '/DDxcTerms'
}

if ($Unsigned) {
  if (!(Test-Path $iscc)) {throw 'Inno Setup 6 is required'}
  New-Item -ItemType Directory -Force $Out | Out-Null
  $outPath=(Resolve-Path $Out).Path
  if (Test-Path (Join-Path $outPath "sprout-studio-$v-windows-x64-unsigned.exe")) {throw 'Will not overwrite an installer'}
  python (Join-Path $PSScriptRoot 'archives.py') $root
  if ($LASTEXITCODE -ne 0) {throw 'Library archive preparation failed'}
  & $iscc "/DPayload=$root" "/DOutput=$outPath" "/DSproutVersion=$v" /DUnsigned @dxcArgs (Join-Path $PSScriptRoot 'windows.iss')
  if ($LASTEXITCODE -ne 0) {throw 'Inno compilation failed'}
  return
}
$thumb=$env:SPROUT_WIN_THUMBPRINT
if ($thumb -notmatch '^[0-9A-Fa-f]{40}$') {throw 'A pinned publisher certificate fingerprint is required'}
if (!(Test-Path "Cert:\CurrentUser\My\$thumb")) {throw 'Configured publisher signing certificate not installed'}
$tsa=$env:SPROUT_WIN_TIMESTAMP_URL
# No string is interpreted as Inno command syntax or a shell: endpoint must
# be an unadorned HTTPS timestamp URL; the certificate fingerprint is fixed.
if ($tsa -notmatch '^https://[a-zA-Z0-9.-]+(/[a-zA-Z0-9./_-]*)?$') {throw 'An HTTPS RFC3161 timestamp service is required'}
$tool=Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" | Sort-Object FullName -Descending | Select-Object -First 1
if (!$tool -or !(Test-Path $iscc)) {throw 'Signing SDK and Inno Setup 6 are required'}
New-Item -ItemType Directory -Force $Out | Out-Null
$outPath=(Resolve-Path $Out).Path
$installer=Join-Path $outPath "sprout-studio-$v-windows-x64.exe"
if (Test-Path $installer) {throw 'Will not overwrite an installer'}
function Verify([string]$file) {
  & $tool.FullName verify /pa /all $file
  if ($LASTEXITCODE -ne 0) {throw "Authenticode verification failed: $file"}
  $sig=Get-AuthenticodeSignature -FilePath $file
  if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $thumb -or !$sig.TimeStamperCertificate) {throw "Wrong publisher or timestamp for $file"}
}
foreach ($file in @('bin\sprout.exe','bin\sprout-studio.exe','programs\sprout-studio.exe','programs\sprout-cli.exe','toolchain\bin\carrot.exe')) {
  $target=Join-Path $root $file
  & $tool.FullName sign /fd SHA256 /sha1 $thumb /tr $tsa /td SHA256 $target
  if ($LASTEXITCODE -ne 0) {throw "Signing failed: $file"}
  Verify $target
}
python (Join-Path $PSScriptRoot 'archives.py') $root
if ($LASTEXITCODE -ne 0) {throw 'Library archive preparation failed'}
$signer='/Ssproutpublisher=$q'+$tool.FullName+'$q sign /fd SHA256 /sha1 '+$thumb+' /tr '+$tsa+' /td SHA256 $f'
& $iscc "/DPayload=$root" "/DOutput=$outPath" "/DSproutVersion=$v" $signer @dxcArgs (Join-Path $PSScriptRoot 'windows.iss')
if ($LASTEXITCODE -ne 0) {throw 'Inno compilation/signing failed'}
Verify $installer
