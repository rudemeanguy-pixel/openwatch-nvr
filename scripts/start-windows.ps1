$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Require-Command($Name, $Hint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    Write-Error "Missing $Name. $Hint"
  }
}

Require-Command python "Install Python 3.12 from https://www.python.org/downloads/ and check 'Add python.exe to PATH'."
Require-Command npm "Install Node.js LTS from https://nodejs.org/"
Require-Command ffmpeg "Install FFmpeg and add it to PATH. winget install Gyan.FFmpeg"

if (-not (Test-Path "$Root\.venv")) {
  python -m venv "$Root\.venv"
}

& "$Root\.venv\Scripts\python.exe" -m pip install -q --upgrade pip
& "$Root\.venv\Scripts\python.exe" -m pip install -q -r "$Root\requirements.txt"

if (-not (Test-Path "$Root\frontend\node_modules")) {
  Push-Location "$Root\frontend"
  npm install
  Pop-Location
}
if (-not (Test-Path "$Root\frontend\dist\index.html")) {
  Push-Location "$Root\frontend"
  npm run build
  Pop-Location
}

$env:OPENWATCH_DATA_DIR = if ($env:OPENWATCH_DATA_DIR) { $env:OPENWATCH_DATA_DIR } else { "$Root\data" }
$env:OPENWATCH_PORT = if ($env:OPENWATCH_PORT) { $env:OPENWATCH_PORT } else { "8787" }
New-Item -ItemType Directory -Force -Path $env:OPENWATCH_DATA_DIR | Out-Null

Write-Host ""
Write-Host "OpenWatch NVR is starting on http://127.0.0.1:$($env:OPENWATCH_PORT)"
Write-Host "First visit: create the admin password in the onboarding wizard."
Write-Host ""

& "$Root\.venv\Scripts\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port $env:OPENWATCH_PORT
