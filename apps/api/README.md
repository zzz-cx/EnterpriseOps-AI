# EnterpriseOps API

FastAPI + LangGraph 编排服务。

## 启动

```bash
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

健康检查：`GET /api/v1/health`

## Phase 1：业务库 + 知识库

依赖本地 Postgres（`deploy/compose` 中的 `pgvector/pgvector:pg16`）。

```bash
# 1) 起数据库
docker compose -f ../../deploy/compose/docker-compose.yml up -d postgres

# 2) 建表（vector 扩展 + 会话/知识表 + HNSW/GIN）
python -m app.rag.cli init

# 3) 切分 + Embedding 入库（读取仓库 data/knowledge/**/*.md）
python -m app.rag.cli ingest
```

等价 HTTP：

- `POST /api/v1/knowledge/init-schema`
- `POST /api/v1/knowledge/ingest`

检索链路：`Embedding(bge-m3)` → 向量召回 + 全文(tsvector) → RRF → `Rerank(bge-reranker-v2-m3)` → citation 注入问答。

会话与消息写入表 `chat_sessions` / `chat_messages`。

## Phase 2：LangGraph 编排

对话请求走：

`Intent → Planner → Retriever(RAG) → Tool(stub) → Reflection → Approval → Execution → Reporter`

- 真实 K8s Tool：Phase 3（`tool-runner`）
- 审批挂起 resume：Phase 4
- 当前 Checkpoint：进程内 `MemorySaver`（可演进到 Postgres checkpointer）

响应额外字段：`node_trace`（节点时间线）。
