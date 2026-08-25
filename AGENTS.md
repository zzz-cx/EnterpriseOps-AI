# AGENTS.md — EnterpriseOps AI

本文件给 **Cursor / Claude Code / Copilot Agent** 等 AI 编程代理使用。  
人类可读的详细选型见本地 `tech-selection.md`（可能不在 Git 中）；仓库内强制约束见 `.cursor/rules/`。

## 开工前必读

1. `.cursor/rules/00-ai-coding.mdc` — 执行协议（原子修改、最小范围、提交门禁）
2. `.cursor/rules/01-tech-stack.mdc` — 锁定技术栈与分层红线
3. `docs/structure.md` — 目录与依赖方向
4. 若工作区存在 `tech-selection.md`，以其为选型权威；**不要擅自修改它**

## 一句话架构

```text
apps/web (Next.js)
  → apps/api (FastAPI + LangGraph + RAG + LLM Router)
    → apps/tool-runner (Go，受控工具执行)
      → K8s / Prometheus / Loki / Jaeger …

数据：PostgreSQL (+ pgvector) / Redis / MinIO
```

## 执行口令（每次任务）

```text
方案优先 → 最小相关分析 → 原子一步 → 最小验证 →（用户要求时）原子 commit
```

### 允许

- 复用现有模块与风格
- 按 Phase 只做当期必需
- 发现无关坏味道时**只记录、不顺手改**

### 禁止

- 引入表外框架/依赖（未获用户批准）
- Python 侧直接对集群做写操作
- 一次混多个无关改动或大范围重构
- 提交 `.env`、密钥、`produce.md` / `tech-selection.md`（若被 gitignore）
- 猜测需求后做架构级变更

## 大任务拆分示例

```text
Step 1: Schema / API 契约
Step 2: 核心逻辑
Step 3: 接入 LLM 或 tool-runner
Step 4: 错误与边界
Step 5: 最小测试 / 手动验证
```

## 结束时报告格式

```text
完成内容：
- …

修改文件：
- …

技术方案：
- 与 tech-stack 规则一致

验证：
- 已验证：…
- 未验证：…（原因）

Git：
- 未提交 | commit message（仅当用户要求提交）
```

## 核心原则

**方案优先、最小修改、原子开发、简洁实现、及时验证、独立提交。**
