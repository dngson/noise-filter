# Build dist/NoiseFilter/ (NoiseFilter.exe + NoiseFilterBench.exe) and dist/NoiseFilter.zip.
# Usage (from the repo root):  powershell -ExecutionPolicy Bypass -File .\build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Missing .venv - see README.md" }

& $py -m pip install -q --require-hashes -r requirements.lock
if ($LASTEXITCODE -ne 0) { throw "Dependencies do not match requirements.lock" }

& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }

& $py -m PyInstaller --noconfirm --clean noise_filter.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Copy-Item README_VI.txt dist\NoiseFilter\README_VI.txt -Force
$zip = "dist\NoiseFilter.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path dist\NoiseFilter -DestinationPath $zip
Write-Host "OK: $zip"
