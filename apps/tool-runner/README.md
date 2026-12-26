# tool-runner

Go 受控工具执行层。所有 Kubernetes 调用经本服务；写操作须在 Phase 4 校验审批票。

## 当前能力（P3a 只读）

| Tool | 说明 |
| --- | --- |
| `ping` | 连通性 |
| `k8s.list_pods` | 列举 Pod（phase / ready / restarts） |
| `k8s.get_pod` | 单个 Pod + container 状态 |
| `k8s.get_events` | 命名空间 Events（可按 workload 过滤） |
| `k8s.get_logs` | Pod 日志（`tail_lines` / `previous`） |
| `k8s.get_deployment` | Deployment 副本与镜像摘要 |

无 `KUBECONFIG` 时上述 k8s.* 退化为 stub（仍可联调 API 契约）。

## 对接虚拟机集群（拓扑 A）

集群在 VM（例：`192.168.92.131`）时：

1. **SSH 只用来拿 kubeconfig**，不要让 Agent 随便 SSH 跑命令。
2. 拉取并改写 API Server 地址：

```powershell
.\scripts\fetch-kubeconfig.ps1 -VmHost 192.168.92.131 -User root
```

3. 启动（PowerShell）：

```powershell
$env:KUBECONFIG = (Resolve-Path .\secrets\kubeconfig-vm).Path
$env:TOOL_RUNNER_SHARED_TOKEN = "dev-tool-token"
cd apps\tool-runner
go run ./cmd/server
```

4. 调用示例：

```powershell
curl.exe -s http://127.0.0.1:8081/health
curl.exe -s -H "X-Tool-Token: dev-tool-token" http://127.0.0.1:8081/v1/tools
curl.exe -s -H "X-Tool-Token: dev-tool-token" -H "Content-Type: application/json" `
  -d "{\"tool\":\"k8s.list_pods\",\"args\":{\"namespace\":\"default\"}}" `
  http://127.0.0.1:8081/v1/tools/invoke
```

API 侧通过 `TOOL_RUNNER_HTTP_BASE` + `TOOL_RUNNER_SHARED_TOKEN` 调用本服务。

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `TOOL_RUNNER_HTTP_ADDR` | `:8081` | 监听地址 |
| `TOOL_RUNNER_SHARED_TOKEN` | `dev-tool-token` | `X-Tool-Token` |
| `KUBECONFIG` / `TOOL_RUNNER_KUBECONFIG` | 空 | kubeconfig 路径 |
| `TOOL_RUNNER_KUBE_CONTEXT` | 空 | 可选 context |
| `TOOL_RUNNER_DEFAULT_NAMESPACE` | `default` | 默认 NS |
| `TOOL_RUNNER_K8S_TIMEOUT_SEC` | `30` | 单次请求超时 |

## 目录

```
cmd/server/          入口
internal/config/     配置
internal/server/     HTTP（后续可加 gRPC）
internal/tools/      Registry + k8s（prom/loki/jaeger 占位）
internal/auth/       审批票（P4）
internal/redact/     脱敏
internal/audit/      审计
internal/evidence/   证据对象存储
```
