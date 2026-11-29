$ErrorActionPreference = "Stop"

$python = if (Test-Path ".venv/Scripts/python.exe") {
    (Resolve-Path ".venv/Scripts/python.exe").Path
} else {
    (Get-Command python -ErrorAction Stop).Source
}

& $python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is missing. Install dependencies first with: python -m pip install -r requirements.txt"
}

& $python -m PyInstaller --noconfirm --clean story_teller.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

Write-Host "Portable app created at: $((Resolve-Path 'dist/StoryTeller').Path)"
