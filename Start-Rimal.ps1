param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$appUrl = 'http://127.0.0.1:8000'

function Test-Rimal {
    try {
        $data = Invoke-RestMethod "$appUrl/api/dashboard" -TimeoutSec 2
        return ($null -ne $data.verified.purchase_orders -and $null -ne $data.sample)
    } catch {
        return $false
    }
}

if (Test-Rimal) {
    Write-Host "Rimal is already running at $appUrl"
    if (-not $NoBrowser) { Start-Process $appUrl }
    exit 0
}

if (Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue) {
    throw 'Port 8000 is already in use. Stop the other local service and restart Rimal.'
}

$pythonPath = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'Unable to create the Python virtual environment.' }
}
& $pythonPath -c "import importlib.util, sys; sys.exit(0 if all(importlib.util.find_spec(name) for name in ('fastapi', 'uvicorn', 'httpx')) else 1)"
if ($LASTEXITCODE) {
    & $pythonPath -m pip install --disable-pip-version-check -q -r requirements.txt
    if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
}

Push-Location frontend
try {
    if (-not (Test-Path -LiteralPath 'node_modules\.bin\vite.cmd')) {
        npm.cmd ci --no-audit --no-fund
        if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' }
    }
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Frontend build failed.' }
} finally {
    Pop-Location
}

$ollamaUrl = if ($env:RIMAL_OLLAMA_URL) { $env:RIMAL_OLLAMA_URL } else { 'http://localhost:11434' }
try {
    Invoke-RestMethod "$($ollamaUrl.TrimEnd('/'))/api/tags" -TimeoutSec 3 | Out-Null
} catch {
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($ollama -and -not $env:RIMAL_OLLAMA_URL) {
        Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WindowStyle Hidden
    } else {
        Write-Host 'Ollama is unavailable. The dashboard can still run Python analysis.'
    }
}

New-Item -ItemType Directory -Force data | Out-Null
$server = Start-Process -FilePath $pythonPath -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
    -ArgumentList '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8000', '--log-level', 'warning' `
    -RedirectStandardOutput 'data/server-out.log' -RedirectStandardError 'data/server-error.log'

for ($attempt = 0; $attempt -lt 20; $attempt++) {
    if (Test-Rimal) {
        Write-Host "Rimal is running at $appUrl (PID $($server.Id))"
        if (-not $NoBrowser) { Start-Process $appUrl }
        exit 0
    }
    if ($server.HasExited) { break }
    Start-Sleep -Milliseconds 350
}
throw 'Rimal did not start. See data/server-error.log.'
