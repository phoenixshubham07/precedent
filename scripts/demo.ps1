# Start everything the live demo uses, then check every demo step.
#
#   PostgreSQL 17 (row-level security)  Docker, in WSL
#   API + web UI + models               the venv (GPU): FLAN-T5 parser, HHEM-2.1 verifier
#   Qwen3-4B rewriter                   Ollama on localhost:11434
#
# Usage (from the repo root, in PowerShell):
#   .\scripts\demo.ps1            start, wait for the models, run the preflight, open the browser
#   .\scripts\demo.ps1 -Stop      stop the demo server and give port 8000 back to the container
#
# The Docker `api` container serves the same UI without models; this script stops it while the
# demo server runs, because both use port 8000.

param(
    [int]$Port = 8000,
    [string]$Distro = "Ubuntu-26.04",
    [switch]$Stop,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo
$WslRepo = "/mnt/" + $Repo.Substring(0, 1).ToLower() + ($Repo.Substring(2) -replace "\\", "/")
$PidFile = Join-Path $Repo "runs\demo-server.pid"
$Log = Join-Path $Repo "runs\demo-server.log"
New-Item -ItemType Directory -Force (Join-Path $Repo "runs") | Out-Null

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Compose($cmd) {
    wsl -d $Distro -e bash -c "cd '$WslRepo' && docker compose $cmd"
    if ($LASTEXITCODE -ne 0) { throw "docker compose $cmd failed (exit $LASTEXITCODE)" }
}

function Stop-DemoServer {
    if (Test-Path $PidFile) {
        $id = Get-Content $PidFile
        # precedent.exe is a launcher shim: the server is its child, so stop the whole tree.
        taskkill /PID $id /T /F 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { Write-Host "stopped demo server (pid $id and children)" }
        Remove-Item $PidFile -Force
    }
}

if ($Stop) {
    Step "Stopping the demo server"
    Stop-DemoServer
    Step "Restarting the container API on port $Port"
    Compose "start api"
    exit 0
}

Step "Keeping WSL awake (Docker stops when the distro idles)"
$keepalive = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" |
    Where-Object { $_.CommandLine -like "*$Distro*sleep infinity*" }
if ($keepalive) { Write-Host "already running" }
else {
    Start-Process wsl -ArgumentList "-d", $Distro, "-e", "sleep", "infinity" -WindowStyle Hidden
    Write-Host "started"
}

Step "PostgreSQL (Docker)"
Compose "up -d --wait postgres"
Compose "stop api"   # frees port $Port; restarted by -Stop

Step "Ollama and Qwen3-4B"
try {
    $tags = Invoke-RestMethod "http://localhost:11434/api/tags" -TimeoutSec 5
    if ($tags.models.name -contains "qwen3:4b") { Write-Host "qwen3:4b available" }
    else { Write-Warning "Ollama is up but qwen3:4b is missing: the plain-English rewrite will be withheld" }
} catch {
    Write-Warning "Ollama is not reachable on :11434: the plain-English rewrite will be withheld"
}

Step "Demo server (venv, models on GPU) on port $Port"
Stop-DemoServer
$env:PRECEDENT_DATABASE_URL = "postgresql://precedent_app:precedent-app-dev@localhost:5433/precedent"
$exe = Join-Path $Repo ".venv\Scripts\precedent.exe"
if (-not (Test-Path $exe)) { throw "no venv at .venv: see README quickstart" }
$proc = Start-Process $exe -ArgumentList "serve", "--port", $Port -WorkingDirectory $Repo `
    -RedirectStandardOutput $Log -RedirectStandardError "$Log.err" -WindowStyle Hidden -PassThru
$proc.Id | Set-Content $PidFile
Write-Host "pid $($proc.Id); logs in runs\demo-server.log(.err)"

Step "Waiting for the models to load (about a minute)"
$deadline = (Get-Date).AddMinutes(4)
$ready = $null
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
    if ($proc.HasExited) { throw "demo server exited; see runs\demo-server.log.err" }
    try { $ready = Invoke-RestMethod "http://127.0.0.1:$Port/ready" -TimeoutSec 3 } catch { continue }
    Write-Host ("  parser: {0}   verifier: {1}" -f $ready.question_parser, $ready.answer_verifier)
    $settled = @($ready.question_parser, $ready.answer_verifier) |
        Where-Object { $_ -notmatch "^(unloaded|loading)" }
    if ($settled.Count -eq 2) { break }
}

Step "Preflight: every step of docs/demo.md against the live server"
& $exe preflight --url "http://127.0.0.1:$Port"
$verdict = $LASTEXITCODE

if (-not $NoBrowser) {
    Start-Process "http://127.0.0.1:$Port/"
    Start-Process "http://127.0.0.1:$Port/deck.html"
}
Write-Host "`nStop later with: .\scripts\demo.ps1 -Stop"
exit $verdict
