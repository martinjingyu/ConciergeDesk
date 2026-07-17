# One-time setup for a fresh machine. Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File setup.ps1
#
# Prerequisites (not installed by this script): Python 3.11+, Node.js, git.
#   winget install Python.Python.3.12 OpenJS.NodeJS.LTS Git.Git

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

Write-Host "== Installing Python dependencies ==" -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install -r "$root\requirements.txt"

Write-Host "== Setting up .env ==" -ForegroundColor Cyan
$envPath = Join-Path $root ".env"
$envExamplePath = Join-Path $root ".env.example"
if (-not (Test-Path $envPath)) {
    Copy-Item $envExamplePath $envPath
    Write-Host "Created .env from .env.example -- edit it and set your API key before running." -ForegroundColor Yellow
} else {
    Write-Host ".env already exists, leaving it alone."
}

Write-Host "== Building the web frontend ==" -ForegroundColor Cyan
$frontendDir = Join-Path $root "conciergedesk\web\frontend"
Push-Location $frontendDir
try {
    npm install
    npm run build
} finally {
    Pop-Location
}

Write-Host "== Browser tools (optional) ==" -ForegroundColor Cyan
$browserRepo = Join-Path $root "..\AgentBrowser"
try {
    if (-not (Test-Path $browserRepo)) {
        git clone https://github.com/martinjingyu/AgentBrowser $browserRepo
    }
    python -m pip install -e $browserRepo
} catch {
    Write-Host "Skipping agent_browser install ($_) -- browser tools will stay disabled, everything else still works." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "== Setup complete ==" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Edit .env and set your API key (DEEPSEEK_API_KEY by default)."
Write-Host "  2. Run: python .\run_agent.py"
Write-Host "  3. Open http://127.0.0.1:7855"
