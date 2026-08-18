# 仓库目录结构

> 与技术选型中的 monorepo 建议对齐（选型文档本地维护，不入库）。

```
EnterpriseOps AI/
├── produce.md                 # 需求
├── tech-selection.md          # 技术选型
├── README.md
├── Makefile
├── .env.example
├── .gitignore
│
├── apps/
│   ├── api/                   # FastAPI + LangGraph
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── api/v1/        # chat / approvals / traces / health
│   │   │   ├── agents/        # StateGraph + nodes/*
│   │   │   ├── rag/           # 检索与 citation
│   │   │   ├── tools/         # tool-runner 客户端
│   │   │   ├── memory/
│   │   │   ├── llm/           # 模型路由
│   │   │   ├── models/        # ORM
│   │   │   ├── schemas/       # DTO
│   │   │   ├── services/
│   │   │   ├── core/          # config / security / otel
│   │   │   └── db/
│   │   ├── alembic/
│   │   ├── tests/
│   │   └── Dockerfile
│   │
│   ├── web/                   # Next.js
│   │   └── src/
│   │       ├── app/           # 路由：(chat) / (admin)
│   │       ├── components/
│   │       ├── lib/           # api client、antd registry
│   │       ├── hooks/
│   │       ├── types/
│   │       └── styles/
│   │
│   └── tool-runner/           # Go 受控执行
│       ├── cmd/server/
│       └── internal/
│           ├── config/
│           ├── server/
│           ├── tools/         # registry + k8s/prom/loki/jaeger
│           ├── auth/
│           ├── redact/
│           ├── audit/
│           └── evidence/
│
├── packages/
│   └── proto/                 # gRPC 契约（HTTP 先行）
│
├── deploy/
│   ├── compose/               # 本地 PG/Redis/MinIO
│   ├── helm/enterpriseops/    # 生产部署骨架
│   └── grafana/dashboards/
│
├── docs/                      # 架构与开发文档
└── scripts/                   # 引导脚本
```

## 依赖方向

```
web ──HTTP/SSE──► api ──HTTP/gRPC──► tool-runner ──► K8s / Prom / Loki / Jaeger
                   │
                   ├── PostgreSQL (业务 + pgvector + checkpoint)
                   ├── Redis (缓存 / Streams)
                   └── MinIO (证据原文)
```

## 按 Phase 填充优先级

| Phase | 主要改动目录 |
| --- | --- |
| P1 | `apps/api/app/rag`、`llm`、`models`、`api/v1/chat`；`apps/web` 对话 UI |
| P2 | `apps/api/app/agents/**` |
| P3 | `apps/tool-runner/internal/tools/**`；`apps/api/app/tools` |
| P4 | `approvals`、`tool-runner/internal/auth`、RBAC |
| P5 | MCP 插件、Helm 完善、Grafana 大盘、ConfigPilot |

## 本地端口

| 服务 | 端口 |
| --- | --- |
| web | 3000 |
| api | 8000 |
| tool-runner HTTP | 8081 |
| postgres | 5432 |
| redis | 6379 |
| minio | 9000 / 9001 |
