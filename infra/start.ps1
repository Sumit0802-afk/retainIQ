# Starts the database, the API and the website, then opens the browser.
# Parts that already run are left alone, so running this twice is safe.
# Works with the Windows PowerShell 5.1 that comes with Windows.

$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'

function Stop-WithMessage([string]$message) {
    Write-Host ''
    Write-Host $message -ForegroundColor Yellow
    Write-Host ''
    exit 1
}

function Wait-Until([scriptblock]$check, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (& $check) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

function Test-Docker {
    docker info *> $null
    return $LASTEXITCODE -eq 0
}

function Test-Port([int]$port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect('localhost', $port); return $true } catch { return $false } finally { $client.Close() }
}

function Test-Page([string]$url, [string]$text = 'RetainIQ') {
    try { return (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 30).Content -match $text } catch { return $false }
}

function Start-Window([string]$title, [string]$folder, [string]$command) {
    $script = "`$Host.UI.RawUI.WindowTitle = '$title'; $command"
    Start-Process powershell -WorkingDirectory $folder -WindowStyle Minimized -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', $script
}

Write-Host 'Starting RetainIQ. This can take a minute or two.'

if (-not (Test-Path $python)) { Stop-WithMessage 'The backend is not set up on this computer yet. Follow "Backend" in README.md first.' }
if (-not (Test-Path (Join-Path $frontend 'node_modules'))) { Stop-WithMessage 'The website is not set up on this computer yet. Follow "Frontend" in README.md first.' }
# Installs any new website packages that came with the latest code.
$installed = Join-Path $frontend 'node_modules\.package-lock.json'
if (-not (Test-Path $installed) -or (Get-Item (Join-Path $frontend 'package-lock.json')).LastWriteTime -gt (Get-Item -Force $installed).LastWriteTime) {
    Write-Host 'Installing new website packages. This happens only after an update.'
    Push-Location $frontend
    npm.cmd install --no-audit --no-fund
    $done = $LASTEXITCODE -eq 0
    if ($done) { (Get-Item -Force $installed).LastWriteTime = Get-Date }
    Pop-Location
    if (-not $done) { Stop-WithMessage 'The website packages could not be installed. Check your internet connection, then start RetainIQ again.' }
}
# The same for Python packages. The copy in .venv shows which list was installed last.
$wanted = Join-Path $backend 'requirements.txt'
$last = Join-Path $backend '.venv\installed-requirements.txt'
if (-not (Test-Path $last) -or (Get-FileHash $wanted).Hash -ne (Get-FileHash $last).Hash) {
    Write-Host 'Checking the Python packages. This happens only after an update.'
    Push-Location $backend
    & $python -m pip install --quiet --disable-pip-version-check -r requirements.txt
    $done = $LASTEXITCODE -eq 0
    Pop-Location
    if (-not $done) { Stop-WithMessage 'The Python packages could not be installed. Check your internet connection, then start RetainIQ again.' }
    Copy-Item $wanted $last
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Stop-WithMessage 'Docker Desktop is not installed. The database needs it.' }

Write-Host '1 of 3  Database'
if (-not (Test-Docker)) {
    $desktop = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $desktop)) { Stop-WithMessage 'Docker Desktop is closed. Open it, wait until it says it is running, then start RetainIQ again.' }
    Write-Host '        Docker Desktop is closed. Opening it.'
    Start-Process $desktop
    if (-not (Wait-Until { Test-Docker } 180)) { Stop-WithMessage 'Docker Desktop did not get ready. Check its window for a message, then start RetainIQ again.' }
}
docker compose -f (Join-Path $PSScriptRoot 'docker-compose.yml') up -d *> $null
$healthy = { (docker inspect -f '{{.State.Health.Status}}' retainiq-db 2>$null) -eq 'healthy' }
if (-not (Wait-Until $healthy 90)) { Stop-WithMessage 'The database did not start. Look at "retainiq-db" in Docker Desktop.' }

# Adds any new tables that came with the latest code.
Push-Location $backend
& $python -m alembic upgrade head *> $null
$migrated = $LASTEXITCODE -eq 0
Pop-Location
if (-not $migrated) { Stop-WithMessage 'The database tables could not be updated. To see why, run in the backend folder: .\.venv\Scripts\python.exe -m alembic upgrade head' }

Write-Host '2 of 3  API'
if (-not (Test-Port 8000)) {
    Start-Window 'RetainIQ API (keep open)' $backend '.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --reload-include .env --port 8000'
}
if (-not (Wait-Until { Test-Page 'http://localhost:8000/api/v1/health' } 90)) {
    Stop-WithMessage 'The API did not start. Look at the window named "RetainIQ API". If there is none, another program is using port 8000.'
}
# An API window left open from before an update can still run the old code.
if (-not (Test-Page 'http://localhost:8000/api/v1/auth/options' '"email"')) {
    Stop-WithMessage 'An old API is still running. Close the window named "RetainIQ API", then start RetainIQ again.'
}

Write-Host '3 of 3  Website'
if (-not (Test-Port 3000)) {
    Start-Window 'RetainIQ website (keep open)' $frontend 'npm.cmd run dev'
}
if (-not (Wait-Until { Test-Page 'http://localhost:3000/login' } 150)) {
    Stop-WithMessage 'The website did not start. Look at the window named "RetainIQ website". If there is none, another program is using port 3000.'
}

Start-Process 'http://localhost:3000'
Write-Host 'RetainIQ is open in your browser. To stop it, close the two RetainIQ windows in the taskbar.' -ForegroundColor Green
Start-Sleep -Seconds 4
exit 0
