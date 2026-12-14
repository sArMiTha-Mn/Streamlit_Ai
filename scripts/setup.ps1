# One-time setup on Windows 11 (PowerShell). Run from the NovaAI folder:  .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r backend\requirements.txt -r frontend-streamlit\requirements.txt
Push-Location frontend-react
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm install
Pop-Location
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  Write-Host "Created .env - open it and fill in SECRET_KEY, SMTP_* and TWILIO_*" -ForegroundColor Yellow
}
Write-Host "Setup finished." -ForegroundColor Green
