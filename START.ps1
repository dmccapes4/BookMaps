# AudioBook Maps — activate venv and launch the Flask server
# Run:  .\START.ps1

$ErrorActionPreference = "Stop"
$VenvActivate = ".AudioBookMapsVenv\Scripts\Activate.ps1"

if (-not (Test-Path $VenvActivate)) {
    Write-Host "  Venv not found. Run .\SETUP_VENV.ps1 first." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "  AudioBook Maps" -ForegroundColor Cyan
Write-Host "  Activating .AudioBookMapsVenv ..." -ForegroundColor DarkGray
& $VenvActivate

Write-Host "  Starting server at http://localhost:5000" -ForegroundColor Green
Write-Host "  Press Ctrl+C to stop." -ForegroundColor DarkGray
Write-Host ""

python app.py
