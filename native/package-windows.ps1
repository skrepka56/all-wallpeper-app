param([Parameter(Mandatory)][ValidateSet("Rust", "Python")][string]$Edition)
$ErrorActionPreference = "Stop"
$version = (Get-Content native/release.txt -Raw).Trim().TrimStart('v')
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw "Invalid version" }
$iscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
if (!(Test-Path $iscc)) {
    $iscc = (Get-Command ISCC.exe -ErrorAction Stop).Source
}
& $iscc /Qp "/DEdition=$Edition" "/DVersion=$version" native/windows.iss
if ($LASTEXITCODE -ne 0) { throw "Installer build failed" }
$base = "dist/All-Wallpaper-$Edition-Windows-x64"
$portable = "$base-Portable.exe"
$setup = "$base-Setup.exe"
if (!(Test-Path $setup)) { throw "Missing Setup" }
# Test installation only on the disposable CI machine.
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { return }
$target = Join-Path $env:RUNNER_TEMP ("Wallpaper Test " + [guid]::NewGuid())
$installed = Join-Path $target "All-Wallpeper-$Edition.exe"
function Invoke-CheckedProcess([string]$Program, [string]$Arguments) {
    $process = Start-Process -FilePath $Program -ArgumentList $Arguments -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "$Program returned $($process.ExitCode)" }
}
$quiet = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
Invoke-CheckedProcess $setup "$quiet /DIR=`"$target`""
if ((Get-FileHash $installed).Hash -ne (Get-FileHash $portable).Hash) { throw "Binary mismatch" }
Invoke-CheckedProcess $installed "--installed-check"
Invoke-CheckedProcess $installed "--smoke-test"
$portableDir = Join-Path $env:RUNNER_TEMP ("Wallpaper Portable " + [guid]::NewGuid())
New-Item -ItemType Directory -Path $portableDir | Out-Null
$renamed = Join-Path $portableDir "Renamed wallpaper.exe"
Copy-Item $portable $renamed
Invoke-CheckedProcess $renamed "--portable-check"
if (!(Test-Path (Join-Path $portableDir "All-Wallpaper-$Edition-Data"))) { throw "Missing portable data directory" }
Invoke-CheckedProcess (Join-Path $target "unins000.exe") $quiet
if (Test-Path $installed) { throw "The program was not removed" }
Write-Output "PASS $Edition portable, setup, installed launch and uninstall"
