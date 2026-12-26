#Requires -Version 5.1
<#
.SYNOPSIS
  Fetch kubeconfig from the VM Kubernetes node over SSH for cluster-external tool-runner.

.EXAMPLE
  .\scripts\fetch-kubeconfig.ps1 -VmHost 192.168.92.131 -User root
#>
param(
  [string]$VmHost = "192.168.92.131",
  [string]$User = "root",
  [string]$RemotePath = "/root/.kube/config",
  [string]$OutFile = "",
  [string]$ApiServer = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $OutFile) {
  $OutFile = Join-Path $Root "secrets\kubeconfig-vm"
}
if (-not $ApiServer) {
  $ApiServer = "https://${VmHost}:6443"
}

$outDir = Split-Path -Parent $OutFile
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

Write-Host "==> scp ${User}@${VmHost}:${RemotePath} -> $OutFile"
scp "${User}@${VmHost}:${RemotePath}" "$OutFile"

# Rewrite local/loopback server addresses to the VM API endpoint when needed.
$content = Get-Content -Raw -Path $OutFile
$patched = $content `
  -replace "https://127\.0\.0\.1:6443", $ApiServer `
  -replace "https://localhost:6443", $ApiServer `
  -replace "https://0\.0\.0\.0:6443", $ApiServer

if ($patched -ne $content) {
  Set-Content -Path $OutFile -Value $patched -NoNewline
  Write-Host "==> patched server URL -> $ApiServer"
} else {
  Write-Host "==> no localhost server rewrite applied (check server: field manually if needed)"
}

Write-Host @"

Done. Next:

  `$env:KUBECONFIG = "$OutFile"
  `$env:TOOL_RUNNER_SHARED_TOKEN = "dev-tool-token"
  cd apps\tool-runner
  go run ./cmd/server

Test:
  curl.exe -s http://127.0.0.1:8081/health
  curl.exe -s -H "X-Tool-Token: dev-tool-token" http://127.0.0.1:8081/v1/tools
  curl.exe -s -H "X-Tool-Token: dev-tool-token" -H "Content-Type: application/json" `
    -d "{\"tool\":\"k8s.list_pods\",\"args\":{\"namespace\":\"default\"}}" `
    http://127.0.0.1:8081/v1/tools/invoke

"@
