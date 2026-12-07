$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
# Δημιουργία διανομής φακέλου με υποστήριξη GUI και CLI.
python -m PyInstaller --noconfirm --clean SQLSentinel.spec
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
$target = Join-Path ([System.IO.Path]::GetTempPath()) ('sentinel-' + [guid]::NewGuid())
Copy-Item 'dist/SQLSentinel' $target -Recurse
Push-Location $target
try {
    & './SQLSentinel.exe' collect --demo --output smoke.json
    if ($LASTEXITCODE -ne 0 -or !(Test-Path 'smoke.json')) { throw 'Smoke test failed' }
    Write-Host 'EXE demo smoke test passed.'
} finally { Pop-Location; Remove-Item $target -Recurse -Force }
