# Run from PowerShell. This script:
# 1) installs frontend deps
# 2) runs Vite dev server
#
# Usage:
#   cd $HOME\Desktop\StayAhead
#   powershell -ExecutionPolicy Bypass -File .\windows_setup_frontend.ps1

$ErrorActionPreference = "Stop"

$root = Get-Location
$frontend = Join-Path $root "frontend"
if (!(Test-Path $frontend)) {
  throw "Cannot find frontend folder at: $frontend. Run this from the StayAhead project root."
}

Set-Location $frontend

Write-Host "Installing frontend deps (npm install)..." -ForegroundColor Cyan
npm install

Write-Host "Starting frontend on http://localhost:5173 ..." -ForegroundColor Green
npm run dev
