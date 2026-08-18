# tool-runner

Go 受控工具执行层。所有 Kubernetes 写操作必须经本服务，并在 Phase 4 校验审批票。

## 启动

```bash
go run ./cmd/server
```

- `GET /health`
- `GET /v1/tools`（需 `X-Tool-Token`）
- `POST /v1/tools/invoke`

## 目录

```
cmd/server/          入口
internal/config/     配置
internal/server/     HTTP 服务（后续可加 gRPC）
internal/tools/      Tool Registry + k8s/prom/loki/jaeger
internal/auth/       审批票 / 身份二次校验
internal/redact/     脱敏
internal/audit/      审计
internal/evidence/   证据对象存储
```
