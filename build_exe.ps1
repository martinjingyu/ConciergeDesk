# Builds a standalone ConciergeDesk.exe folder for distribution to a machine with
# nothing pre-installed (no Python, no Node, no agent_browser). Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File build_exe.ps1
#
# Output: dist\ConciergeDesk\ConciergeDesk.exe (+ its _internal\ folder). Copy the
# whole dist\ConciergeDesk\ folder to give someone a working install -- .env/staff/
# sessions/skills/.agentbrowser all live next to the exe and are created on first run.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$buildDir = Join-Path $root "_build"
$vendorAgentBrowser = Join-Path $buildDir "AgentBrowser"
$vendorNode = Join-Path $buildDir "node"
$nodeVersion = "v24.18.0"

New-Item -ItemType Directory -Force -Path $buildDir | Out-Null

Write-Host "== Python dependencies ==" -ForegroundColor Cyan
python -m pip install -r "$root\requirements.txt"
python -m pip install pyinstaller

Write-Host "== Fetching AgentBrowser fresh (not relying on it happening to be installed) ==" -ForegroundColor Cyan
if (-not (Test-Path $vendorAgentBrowser)) {
    git clone https://github.com/martinjingyu/AgentBrowser $vendorAgentBrowser
} else {
    git -C $vendorAgentBrowser pull
}
python -m pip install $vendorAgentBrowser

$agentBrowserPkgDir = (python -c "import agent_browser, os; print(os.path.dirname(agent_browser.__file__))").Trim()
Write-Host "agent_browser package at: $agentBrowserPkgDir"

Write-Host "== Building web frontend ==" -ForegroundColor Cyan
Push-Location "$root\conciergedesk\web\frontend"
try {
    npm install
    npm run build
} finally {
    Pop-Location
}

Write-Host "== Fetching portable Node.js ($nodeVersion) ==" -ForegroundColor Cyan
if (-not (Test-Path $vendorNode)) {
    $zipPath = Join-Path $buildDir "node.zip"
    Invoke-WebRequest -Uri "https://nodejs.org/dist/$nodeVersion/node-$nodeVersion-win-x64.zip" -OutFile $zipPath
    Expand-Archive -Path $zipPath -DestinationPath $buildDir -Force
    Rename-Item (Join-Path $buildDir "node-$nodeVersion-win-x64") $vendorNode
    Remove-Item $zipPath
} else {
    Write-Host "Already have a cached copy at $vendorNode"
}

Write-Host "== Running PyInstaller ==" -ForegroundColor Cyan
pyinstaller --onedir --name ConciergeDesk --noconfirm `
    --add-data "$root\conciergedesk\web\frontend\dist;conciergedesk/web/frontend/dist" `
    --add-data "$root\conciergedesk\bootstrap_data;conciergedesk/bootstrap_data" `
    --add-data "$root\skills;skills" `
    --add-data "$agentBrowserPkgDir\data;agent_browser/data" `
    --add-data "$vendorNode;node" `
    --hidden-import uvicorn.lifespan.on `
    --hidden-import uvicorn.lifespan.off `
    --hidden-import uvicorn.protocols.http.auto `
    --hidden-import uvicorn.protocols.http.h11_impl `
    --hidden-import uvicorn.protocols.websockets.auto `
    --hidden-import uvicorn.loops.auto `
    --hidden-import uvicorn.logging `
    "$root\run_agent.py"

Write-Host ""
Write-Host "== Build complete: dist\ConciergeDesk\ConciergeDesk.exe ==" -ForegroundColor Green
