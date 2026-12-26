#Requires -Version 5.1
<#
.SYNOPSIS
  Start local EnterpriseOps AI stack (infra + tool-runner + API).

.EXAMPLE
  .\scripts\start-dev.ps1

.EXAMPLE
  .\scripts\start-dev.ps1 -WithWeb -Kubeconfig .\secrets\kubeconfig-vm
#>
param(
  [string]$Kubeconfig = "",
  [switch]$WithWeb,
  [switch]$SkipInfra,
  [switch]$SkipToolRunner,
  [switch]$SkipApi,
  [switch]$IngestKnowledge
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Step([string]$msg) {
  Write-Host ""
  Write-Host "==> $msg" -ForegroundColor Cyan
}

function Test-Command([string]$name) {
  return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

function Wait-HttpOk([string]$url, [int]$retries = 40, [int]$delaySec = 2) {
  for ($i = 0; $i -lt $retries; $i++) {
    try {
      $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3
      if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 300) {
        return $true
      }
    } catch {
      Start-Sleep -Seconds $delaySec
    }
  }
  return $false
}

function Start-DevWindow([string]$title, [string]$workDir, [string]$command) {
  $ps = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
  $encoded = @"
`$Host.UI.RawUI.WindowTitle = '$title'
Set-Location '$workDir'
Write-Host '[$title] $workDir' -ForegroundColor Green
$command
"@
  Start-Process -FilePath $ps -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command", $encoded
  ) | Out-Null
}

Write-Host "EnterpriseOps AI — local start" -ForegroundColor Green
Write-Host "Root: $Root"

# --- .env ---
Write-Step "Ensure .env"
if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created .env from .env.example — fill LLM_API_KEY before chatting."
} else {
  Write-Host ".env exists"
}

# --- kubeconfig ---
if (-not $Kubeconfig) {
  $defaultKc = Join-Path $Root "secrets\kubeconfig-vm"
  if (Test-Path $defaultKc) {
    $Kubeconfig = $defaultKc
  }
}
if ($Kubeconfig) {
  $Kubeconfig = (Resolve-Path $Kubeconfig).Path
  Write-Host "KUBECONFIG=$Kubeconfig"
} else {
  Write-Host "No kubeconfig found (optional). tool-runner will stub k8s.* until you run:" -ForegroundColor Yellow
  Write-Host "  .\scripts\fetch-kubeconfig.ps1 -VmHost 192.168.92.131 -User root"
}

# --- Docker infra ---
if (-not $SkipInfra) {
  Write-Step "Start Docker infra (postgres/redis)"
  if (-not (Test-Command "docker")) {
    throw "docker not found. Install/start Docker Desktop first."
  }
  # docker may print WARNINGs to stderr; don't treat them as terminating errors
  $prevEap = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  docker info 1>$null 2>$null
  $dockerExit = $LASTEXITCODE
  $ErrorActionPreference = $prevEap
  if ($dockerExit -ne 0) {
    throw "Docker engine not ready. Start Docker Desktop and retry."
  }
  docker compose -f deploy/compose/docker-compose.yml up -d postgres redis
  Write-Host "Waiting for Postgres..."
  $pgOk = $false
  for ($i = 0; $i -lt 30; $i++) {
    docker exec eops-postgres pg_isready -U enterpriseops 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
      $pgOk = $true
      break
    }
    Start-Sleep -Seconds 2
  }
  if (-not $pgOk) {
    throw "Postgres did not become ready in time."
  }
  Write-Host "Postgres ready"
}

# --- API venv ---
$ApiDir = Join-Path $Root "apps\api"
$VenvPy = Join-Path $ApiDir ".venv\Scripts\python.exe"
$VenvUvicorn = Join-Path $ApiDir ".venv\Scripts\uvicorn.exe"
if (-not (Test-Path $VenvPy)) {
  Write-Step "Create API venv + install deps (first run)"
  if (-not (Test-Command "python")) {
    throw "python not found on PATH (need Python 3.12+)."
  }
  Push-Location $ApiDir
  try {
    python -m venv .venv
    & $VenvPy -m pip install -U pip
    & (Join-Path $ApiDir ".venv\Scripts\pip.exe") install -e ".[dev]"
  } finally {
    Pop-Location
  }
}

if ($IngestKnowledge) {
  Write-Step "Init schema + ingest knowledge"
  Push-Location $ApiDir
  try {
    & $VenvPy -m app.rag.cli init
    & $VenvPy -m app.rag.cli ingest
  } finally {
    Pop-Location
  }
}

# --- tool-runner window ---
if (-not $SkipToolRunner) {
  Write-Step "Start tool-runner (:8081)"
  if (-not (Test-Command "go")) {
    throw "go not found on PATH (need Go 1.22+)."
  }
  $trDir = Join-Path $Root "apps\tool-runner"
  $kcLine = if ($Kubeconfig) { "`$env:KUBECONFIG = '$Kubeconfig'" } else { "" }
  $trCmd = @"
$kcLine
`$env:TOOL_RUNNER_SHARED_TOKEN = 'dev-tool-token'
`$env:TOOL_RUNNER_HTTP_ADDR = ':8081'
go run ./cmd/server
"@
  Start-DevWindow -title "eops-tool-runner" -workDir $trDir -command $trCmd
}

# --- API window ---
if (-not $SkipApi) {
  Write-Step "Start API (:8000)"
  $apiCmd = @"
`$env:TOOL_RUNNER_HTTP_BASE = 'http://127.0.0.1:8081'
`$env:TOOL_RUNNER_SHARED_TOKEN = 'dev-tool-token'
& '$VenvUvicorn' app.main:app --reload --host 127.0.0.1 --port 8000
"@
  Start-DevWindow -title "eops-api" -workDir $ApiDir -command $apiCmd
}

# --- optional web ---
if ($WithWeb) {
  Write-Step "Start Web (:3000)"
  $webDir = Join-Path $Root "apps\web"
  $hasPnpm = Test-Command "pnpm"
  $hasNpm = Test-Command "npm"
  if (-not $hasPnpm -and -not $hasNpm) {
    throw "Neither pnpm nor npm found. Install Node 20+ (npm included), or omit -WithWeb."
  }
  if ($hasPnpm) {
    $webCmd = @"
if (-not (Test-Path 'node_modules')) { pnpm install }
pnpm dev
"@
  } else {
    Write-Host "pnpm not found — using npm" -ForegroundColor Yellow
    $webCmd = @"
if (-not (Test-Path 'node_modules')) { npm install }
npm run dev
"@
  }
  Start-DevWindow -title "eops-web" -workDir $webDir -command $webCmd
}

# --- health ---
Write-Step "Health checks"
if (-not $SkipToolRunner) {
  if (Wait-HttpOk "http://127.0.0.1:8081/health") {
    Write-Host "tool-runner OK  http://127.0.0.1:8081/health"
  } else {
    Write-Host "tool-runner not ready yet — check the eops-tool-runner window" -ForegroundColor Yellow
  }
}
if (-not $SkipApi) {
  if (Wait-HttpOk "http://127.0.0.1:8000/api/v1/health") {
    Write-Host "api OK          http://127.0.0.1:8000/api/v1/health"
  } else {
    Write-Host "api not ready yet — check the eops-api window / .env LLM_API_KEY / Postgres" -ForegroundColor Yellow
  }
}

Write-Host ""
Write-Host "Done. Useful URLs:" -ForegroundColor Green
Write-Host "  API docs:     http://127.0.0.1:8000/docs"
Write-Host "  Health:       http://127.0.0.1:8000/api/v1/health"
Write-Host "  Tool-runner:  http://127.0.0.1:8081/health"
if ($WithWeb) {
  Write-Host "  Web:          http://127.0.0.1:3000"
}
Write-Host ""
Write-Host "Details: scripts/README.md"
