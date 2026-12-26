# EnterpriseOps AI

企业级智能运维 Agent 平台（自然语言 → Agent → Tool → RAG → 审批 → 执行 → 报告）。

## 文档

| 文档 | 说明 |
| --- | --- |
| [scripts/README.md](./scripts/README.md) | **本地启动说明**（推荐先读） |
| [AGENTS.md](./AGENTS.md) | AI Coding Agent 执行入口 |
| [docs/structure.md](./docs/structure.md) | 仓库目录说明 |
| [docs/architecture.md](./docs/architecture.md) | 架构笔记 |
| [docs/ai-coding.md](./docs/ai-coding.md) | AI 开发规范摘要 |
| [docs/ops-scope-and-deployment-plan.md](./docs/ops-scope-and-deployment-plan.md) | 能力边界与部署规划 |
| [learning/README.md](./learning/README.md) | LangGraph / RAG 等技术学习手册 |

## Monorepo 结构

```
apps/web           Next.js 对话端 + 管理台
apps/api           FastAPI + LangGraph 编排
apps/tool-runner   Go 受控工具执行层（K8s 只读已接）
packages/proto     gRPC / 契约定义
deploy/            Compose / Helm / Grafana
docs/              架构与开发文档
scripts/           本地启动 / kubeconfig 引导
```

## 快速开始

前置：Docker Desktop、Python 3.12+、Go 1.22+；根目录 `.env` 填写 `LLM_API_KEY`。

```powershell
# 一键启动：Postgres/Redis + tool-runner + API（新开窗口）
.\scripts\start-dev.ps1

# 可选：带前端 / 首次灌知识库
.\scripts\start-dev.ps1 -WithWeb -IngestKnowledge

# 可选：接虚拟机集群
.\scripts\fetch-kubeconfig.ps1 -VmHost 192.168.92.131 -User root
.\scripts\start-dev.ps1
```

验证：

- API：http://127.0.0.1:8000/docs 、`/api/v1/health`
- tool-runner：http://127.0.0.1:8081/health

完整步骤、手动命令与排错见 **[scripts/README.md](./scripts/README.md)**。

## 技术栈摘要

- 前端：Next.js + Ant Design + Tailwind
- 编排：FastAPI + LangGraph
- 执行：Go `tool-runner`（写操作强制走此层）
- 数据：PostgreSQL（含 pgvector）+ Redis + MinIO
- LLM：OpenAI 兼容路由（硅基流动等）
