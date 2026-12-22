# Baut die portable Exe. Voraussetzung: .venv mit den Paketen aus requirements.txt
param([string]$OutDir = "$PSScriptRoot\dist")

$ErrorActionPreference = 'Stop'
$work = Join-Path $env:TEMP 'krodosch-transfer-build'
$python = "$PSScriptRoot\.venv\Scripts\python.exe"

& $python -m PyInstaller --noconfirm --clean --onefile --windowed --log-level ERROR `
    --name 'krodosch-transfer' `
    --icon "$PSScriptRoot\icon.ico" `
    --add-data "$PSScriptRoot\icon.png;." `
    --collect-all tkinterdnd2 --collect-all sv_ttk --collect-all pymobiledevice3 `
    --distpath $OutDir --workpath $work --specpath $work `
    "$PSScriptRoot\krodosch_transfer.py"

if ($LASTEXITCODE -ne 0) { throw "PyInstaller meldet Fehler $LASTEXITCODE" }
Write-Host "Fertig: $OutDir\krodosch-transfer.exe"
