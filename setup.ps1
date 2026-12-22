# Install on Windows 10/11 (no admin rights, no git needed):
#   powershell -ExecutionPolicy Bypass -File setup.ps1 "<brand pack: Yandex Disk / Google Drive link, .zip or folder path>" -Country kz|uz|all
# Mac and Linux use setup.sh. This file only installs uv; everything else is done by scripts/setup.py.
param([string]$Brand = $env:BRAND_PACK, [string]$Country = "")
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ver = "0.11.28"
$sha = "0a23463216d09c6a72ff80ef5dc5a795f07dc1575cb84d24596c2f124a441b7b"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PSScriptRoot ".tools\python"
$env:UV_PYTHON_PREFERENCE = "only-managed"
$env:PYTHONUTF8 = "1"
$bin = Join-Path $PSScriptRoot ".tools\bin"
$uv = Join-Path $bin "uv.exe"
$have = ""
if (Test-Path -LiteralPath $uv) { $have = (& $uv --version) }
if (-not "$have".StartsWith("uv $ver")) {
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $zip = Join-Path $bin "uv.zip"
    & "$env:SystemRoot\System32\curl.exe" -fL --retry 5 -sS -o ".tools\bin\uv.zip" "https://github.com/astral-sh/uv/releases/download/$ver/uv-x86_64-pc-windows-msvc.zip"
    if ($LASTEXITCODE -ne 0) { Write-Host "uv download failed"; exit 1 }
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLower() -ne $sha) { Write-Host "uv checksum mismatch"; exit 1 }
    Expand-Archive -LiteralPath $zip -DestinationPath $bin -Force
    Remove-Item -LiteralPath $zip
}
# x64 Python also on ARM laptops: PyTorch has no ARM build for Windows
$pyArgs = @("run", "--no-project", "--python", "cpython-3.11-windows-x86_64-none", "scripts/setup.py")
if ($Country) { $pyArgs += @("--country", $Country) }
if ($Brand) { $pyArgs += $Brand }
& $uv @pyArgs
exit $LASTEXITCODE
