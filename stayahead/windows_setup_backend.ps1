# Run from PowerShell. This script:
# 1) creates backend/.venv
# 2) installs Python deps
# 3) runs the FastAPI server
#
# Usage:
#   cd $HOME\Desktop\StayAhead
#   powershell -ExecutionPolicy Bypass -File .\windows_setup_backend.ps1

$ErrorActionPreference = "Stop"

$root = Get-Location
$backend = Join-Path $root "backend"
if (!(Test-Path $backend)) {
  throw "Cannot find backend folder at: $backend. Run this from the StayAhead project root."
}

Set-Location $backend

# Prefer Python 3.10 if installed, else fall back to default 'py'
$py = "py"
try {
  & py -3.10 -c "import sys; print(sys.version)" 2>$null
  if ($LASTEXITCODE -eq 0) { $py = "py -3.10" }
} catch {}

Write-Host "Using Python launcher: $py" -ForegroundColor Cyan

if (!(Test-Path ".venv")) {
  Write-Host "Creating venv..." -ForegroundColor Cyan
  Invoke-Expression "$py -m venv .venv"
}

Write-Host "Activating venv..." -ForegroundColor Cyan
. .\.venv\Scripts\Activate.ps1

Write-Host "Upgrading pip..." -ForegroundColor Cyan
python -m pip install --upgrade pip

Write-Host "Installing backend requirements..." -ForegroundColor Cyan
pip install -r requirements.txt

# Env vars for local dev
$env:JWT_SECRET = "dev_secret"
# NOTE: With Vite proxy, CORS is not critical, but keep it sane anyway
$env:CORS_ORIGINS = "http://localhost:5173"

Write-Host "Starting backend on http://localhost:8000 ..." -ForegroundColor Green
python -m uvicorn main:app --reload --port 8000
