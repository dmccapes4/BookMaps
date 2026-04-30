# AudioBook Maps — virtual environment setup
# Run from the project root:  .\SETUP_VENV.ps1

$ErrorActionPreference = "Stop"
$VenvDir = ".AudioBookMapsVenv"
$PythonExe = "$VenvDir\Scripts\python.exe"
$PipExe    = "$VenvDir\Scripts\pip.exe"

Write-Host ""
Write-Host "  AudioBook Maps — venv setup" -ForegroundColor Cyan
Write-Host "  ─────────────────────────────────────────" -ForegroundColor DarkGray

# ── 1. Create venv ──────────────────────────────────────────────────────────
if (Test-Path $VenvDir) {
    Write-Host "  [skip] $VenvDir already exists" -ForegroundColor Yellow
} else {
    Write-Host "  [1/3] Creating $VenvDir ..." -ForegroundColor White
    python -m venv $VenvDir
    Write-Host "        done." -ForegroundColor Green
}

# ── 2. Upgrade pip ──────────────────────────────────────────────────────────
Write-Host "  [2/3] Upgrading pip ..." -ForegroundColor White
& $PythonExe -m pip install --upgrade pip --quiet
Write-Host "        done." -ForegroundColor Green

# ── 3. Install requirements ─────────────────────────────────────────────────
Write-Host "  [3/3] Installing requirements.txt ..." -ForegroundColor White
& $PipExe install -r requirements.txt --quiet
Write-Host "        done." -ForegroundColor Green

# ── Summary ─────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "  Setup complete." -ForegroundColor Cyan
Write-Host ""
Write-Host "  To activate the venv in this shell:" -ForegroundColor White
Write-Host "    .\.AudioBookMapsVenv\Scripts\Activate.ps1" -ForegroundColor Yellow
Write-Host ""
Write-Host "  Then start the app:" -ForegroundColor White
Write-Host "    python app.py" -ForegroundColor Yellow
Write-Host ""
Write-Host "  Or just run the launcher (activates + starts in one step):" -ForegroundColor White
Write-Host "    .\START.ps1" -ForegroundColor Yellow
Write-Host ""
