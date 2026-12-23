<#
.SYNOPSIS
    Start GENESIS locally: FastAPI backend + Vite frontend.

.DESCRIPTION
    1. Verifies Python (3.11+) and Node.js (20+).
    2. Checks configuration (.env is optional; settings are validated).
    3. Detects occupied ports. A port already serving GENESIS is reused instead of starting
       a duplicate instance; a port used by another program stops the launcher.
    4. Starts the backend and the frontend in their own titled windows.
    5. Waits until both answer, then opens the browser.

    Nothing is installed without asking. No administrator rights are needed.

.PARAMETER Production
    Build the frontend if needed and let the backend serve it on a single port.

.PARAMETER CheckOnly
    Run every check and report, but start nothing.

.EXAMPLE
    .\Start-GENESIS.bat
    .\Start-GENESIS.bat -Production
    powershell -File scripts\start-genesis.ps1 -CheckOnly
#>
[CmdletBinding()]
param(
    [switch]$Production,
    [switch]$CheckOnly,
    [switch]$NoBrowser,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

function Write-Info([string]$Text) { Write-Host "  > $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  + $Text" -ForegroundColor Green }
function Write-Note([string]$Text) { Write-Host "  ! $Text" -ForegroundColor Yellow }
function Stop-Launcher([string]$Text) {
    Write-Host "  x $Text" -ForegroundColor Red
    exit 1
}

function Confirm-Step([string]$Question) {
    $answer = Read-Host "  ? $Question [y/N]"
    return ($answer -match '^(y|yes)$')
}

function Get-PortOwner([int]$Port) {
    $connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($null -eq $connection) { return $null }
    $process = Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
    if ($null -ne $process) { return "$($process.ProcessName) (PID $($process.Id))" }
    return "PID $($connection.OwningProcess)"
}

function Test-GenesisBackend([int]$Port) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 2
        return ($health.service -eq 'genesis')
    } catch {
        return $false
    }
}

function Test-GenesisFrontend([int]$Port) {
    try {
        $page = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2
        return ($page.Content -match 'GENESIS')
    } catch {
        return $false
    }
}

function Wait-Until([scriptblock]$Condition, [int]$TimeoutSeconds, [string]$What) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (& $Condition) { return $true }
        Start-Sleep -Milliseconds 500
    }
    Stop-Launcher "$What did not become ready within $TimeoutSeconds s. Check its window for errors."
}

Write-Host ''
Write-Host '  GENESIS launcher' -ForegroundColor White
Write-Host '  ----------------'

# --- 1. Tools ---------------------------------------------------------------------------
$pythonForVenv = $null
if (Test-Path $VenvPython) {
    Write-Ok "Python virtual environment found (backend\.venv)"
} else {
    foreach ($candidate in @(@('py', '-3.13'), @('py', '-3.12'), @('py', '-3.11'), @('python'))) {
        $exe = $candidate[0]
        if ($null -eq (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $extra = @($candidate | Select-Object -Skip 1)
        $check = & $exe @extra -c 'import sys; print(int(sys.version_info >= (3, 11)))' 2>$null
        if ($LASTEXITCODE -eq 0 -and "$check".Trim() -eq '1') { $pythonForVenv = $candidate; break }
    }
    if ($null -eq $pythonForVenv) {
        Stop-Launcher 'Python 3.11 or newer was not found. Install it from https://www.python.org/downloads/'
    }
    Write-Ok "Python found: $($pythonForVenv -join ' ')"
}

$node = Get-Command node -ErrorAction SilentlyContinue
if ($null -eq $node) {
    Stop-Launcher 'Node.js was not found. Install Node.js 20 or newer from https://nodejs.org/'
}
$nodeMajor = [int]((& node --version).TrimStart('v').Split('.')[0])
if ($nodeMajor -lt 20) { Stop-Launcher "Node.js $nodeMajor found; version 20 or newer is required." }
Write-Ok "Node.js $(& node --version) found"

# --- 2. Dependencies (only with consent) ------------------------------------------------
if (-not (Test-Path $VenvPython)) {
    if ($CheckOnly) {
        Write-Note 'backend\.venv is missing (run without -CheckOnly to create it).'
    } elseif (Confirm-Step 'Create backend\.venv and install the Python dependencies?') {
        $extra = @($pythonForVenv | Select-Object -Skip 1)
        & $pythonForVenv[0] @extra -m venv (Join-Path $BackendDir '.venv')
        & $VenvPython -m pip install --upgrade pip
        & $VenvPython -m pip install -e "$BackendDir[dev]"
        if ($LASTEXITCODE -ne 0) { Stop-Launcher 'Installing Python dependencies failed.' }
        Write-Ok 'Python dependencies installed'
    } else {
        Stop-Launcher 'Backend dependencies are required. See README.md > Installation.'
    }
}

if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
    if ($CheckOnly) {
        Write-Note 'frontend\node_modules is missing (run without -CheckOnly to install).'
    } elseif (Confirm-Step 'Run "npm install" in the frontend folder?') {
        Push-Location $FrontendDir
        try { & npm install } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { Stop-Launcher 'npm install failed.' }
        Write-Ok 'Frontend dependencies installed'
    } else {
        Stop-Launcher 'Frontend dependencies are required. See README.md > Installation.'
    }
}

# --- 3. Configuration -------------------------------------------------------------------
if (Test-Path (Join-Path $Root '.env')) {
    Write-Ok '.env found'
} else {
    Write-Info 'No .env file: using defaults (copy .env.example to .env to customise)'
}
if (Test-Path $VenvPython) {
    Push-Location $BackendDir
    try {
        $dbUrl = & $VenvPython -c 'from app.core.settings import get_settings; print(get_settings().database_url)' 2>&1
        if ($LASTEXITCODE -ne 0) { Stop-Launcher "Invalid configuration: $dbUrl" }
    } finally { Pop-Location }
    Write-Ok "Configuration valid (database: $dbUrl)"
}

# --- 4. Ports ---------------------------------------------------------------------------
$startBackend = $true
$backendOwner = Get-PortOwner $BackendPort
if ($null -ne $backendOwner) {
    if (Test-GenesisBackend $BackendPort) {
        Write-Note "GENESIS backend already running on port $BackendPort - reusing it"
        $startBackend = $false
    } else {
        Stop-Launcher "Port $BackendPort is used by $backendOwner. Close it or pass -BackendPort <port>."
    }
} else {
    Write-Ok "Port $BackendPort is free"
}

$startFrontend = -not $Production
if (-not $Production) {
    $frontendOwner = Get-PortOwner $FrontendPort
    if ($null -ne $frontendOwner) {
        if (Test-GenesisFrontend $FrontendPort) {
            Write-Note "GENESIS frontend already running on port $FrontendPort - reusing it"
            $startFrontend = $false
        } else {
            Stop-Launcher "Port $FrontendPort is used by $frontendOwner. Close it or pass -FrontendPort <port>."
        }
    } else {
        Write-Ok "Port $FrontendPort is free"
    }
}

if ($CheckOnly) {
    Write-Host ''
    Write-Ok 'All checks completed (nothing was started because of -CheckOnly).'
    exit 0
}

# --- 5. Production build ----------------------------------------------------------------
if ($Production) {
    $index = Join-Path $FrontendDir 'dist\index.html'
    $needsBuild = -not (Test-Path $index)
    if (-not $needsBuild) {
        $built = (Get-Item $index).LastWriteTime
        $newer = Get-ChildItem (Join-Path $FrontendDir 'src') -Recurse -File |
            Where-Object { $_.LastWriteTime -gt $built } | Select-Object -First 1
        $needsBuild = $null -ne $newer
    }
    if ($needsBuild) {
        Write-Info 'Building the frontend (npm run build)...'
        Push-Location $FrontendDir
        try { & npm run build } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { Stop-Launcher 'Frontend build failed.' }
    }
    Write-Ok 'Frontend build is up to date'
}

# --- 6. Start services ------------------------------------------------------------------
if ($startBackend) {
    Write-Info "Starting backend on http://127.0.0.1:$BackendPort ..."
    $backendCommand = "`$Host.UI.RawUI.WindowTitle = 'GENESIS backend :$BackendPort'; " +
        "Set-Location -LiteralPath '$BackendDir'; " +
        "& '$VenvPython' -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort"
    Start-Process powershell -ArgumentList @('-NoExit', '-NoProfile', '-Command', $backendCommand) | Out-Null
}
Wait-Until { Test-GenesisBackend $BackendPort } 90 'The backend' | Out-Null
Write-Ok 'Backend is ready'

$appUrl = "http://127.0.0.1:$BackendPort/"
if (-not $Production) {
    if ($startFrontend) {
        Write-Info "Starting frontend on http://127.0.0.1:$FrontendPort ..."
        $frontendCommand = "`$Host.UI.RawUI.WindowTitle = 'GENESIS frontend :$FrontendPort'; " +
            "Set-Location -LiteralPath '$FrontendDir'; " +
            "`$env:GENESIS_BACKEND_URL = 'http://127.0.0.1:$BackendPort'; " +
            "npm run dev -- --port $FrontendPort"
        Start-Process powershell -ArgumentList @('-NoExit', '-NoProfile', '-Command', $frontendCommand) | Out-Null
    }
    Wait-Until { Test-GenesisFrontend $FrontendPort } 90 'The frontend' | Out-Null
    Write-Ok 'Frontend is ready'
    $appUrl = "http://127.0.0.1:$FrontendPort/"
}

Write-Host ''
Write-Ok "GENESIS is running at $appUrl"
Write-Host '    Close the backend/frontend windows to stop it.'
if (-not $NoBrowser) { Start-Process $appUrl }
exit 0
