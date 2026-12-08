param(
    [switch]$SkipInstall,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not $SkipInstall) {
    python -m pip install -r requirements.txt --disable-pip-version-check
}

if (-not $SkipTests) {
    python -m unittest discover -s tests -v
}

python -m PyInstaller --noconfirm --clean FloatLex.spec

$sourceExe = Join-Path $PSScriptRoot "dist\FloatLex.exe"
if (-not (Test-Path -LiteralPath $sourceExe)) {
    throw "Build failed: dist\FloatLex.exe was not created."
}

$packageName = "FloatLex-Windows-x64-v1.0.0"
$packageDir = Join-Path $PSScriptRoot "outputs\$packageName"
$packageZip = Join-Path $PSScriptRoot "outputs\$packageName.zip"
New-Item -ItemType Directory -Force -Path $packageDir | Out-Null
Copy-Item -LiteralPath $sourceExe -Destination (Join-Path $packageDir "FloatLex.exe") -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "README.md") -Destination $packageDir -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "assets\app_icon.ico") -Destination $packageDir -Force

if (Test-Path -LiteralPath $packageZip) {
    Remove-Item -LiteralPath $packageZip -Force
}
Compress-Archive -Path (Join-Path $packageDir "*") -DestinationPath $packageZip -CompressionLevel Optimal

$hash = (Get-FileHash -LiteralPath $packageZip -Algorithm SHA256).Hash
Write-Host ""
Write-Host "Build complete:" -ForegroundColor Green
Write-Host "  EXE: $sourceExe"
Write-Host "  ZIP: $packageZip"
Write-Host "  SHA256: $hash"
