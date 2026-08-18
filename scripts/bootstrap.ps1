#Requires -Version 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==> Copy .env if missing"
if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
}

Write-Host "==> Start infra (postgres/redis/minio)"
docker compose -f deploy/compose/docker-compose.yml up -d

Write-Host "Done. Next:"
Write-Host "  cd apps/api && python -m venv .venv && .\.venv\Scripts\Activate.ps1 && pip install -e `".[dev]`" && uvicorn app.main:app --reload"
Write-Host "  cd apps/web && pnpm install && pnpm dev"
Write-Host "  cd apps/tool-runner && go run ./cmd/server"
