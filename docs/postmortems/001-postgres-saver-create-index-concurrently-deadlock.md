# Postmortem 001：LangGraph `PostgresSaver.setup()` 首次请求自死锁

- **日期**：2026-12-26
- **影响范围**：`apps/api` 对话接口 `POST /api/v1/chat/sessions/{id}/messages`
- **严重程度**：P0（首次对话请求永久挂起直至客户端超时）
- **状态**：已修复并验证

---

## 1. 故障现象

将 LangGraph 检查点从内存 `MemorySaver` 切换为 PostgreSQL `PostgresSaver` 后，在本地联调中出现以下现象：

1. `GET /api/v1/health`、`GET /api/v1/approvals`、`POST /api/v1/chat/sessions` 均能在毫秒级返回 `200 OK`。
2. 调用 `POST /api/v1/chat/sessions/{id}/messages` 时，请求一直挂起直到 60s 客户端超时，服务端无任何异常堆栈输出。
3. 单独运行诊断脚本调用 `create_checkpointer()` 也出现无限阻塞。

---

## 2. 排查过程

为了避免被多因素干扰（外部 LLM 网络延迟 vs 数据库阻塞），采用**隔离二分法**逐层排查：

1. **隔离 LLM 调用**：使用 `httpx` 带 `12s` 超时直连 SiliconFlow `/chat/completions`，在 `1.57s` 内快速返回 `HTTP 401 {"code":30014,"message":"Token is invalid."}` —— 排除 LLM 网络挂起，同时发现本地 `.env` 的 `LLM_API_KEY` 已失效。
2. **隔离 Checkpointer 初始化**：发现 `create_checkpointer()` 在 `PostgresSaver(conn).setup()` 处阻塞。
3. **追踪调用链**：查看 `apps/api/app/services/chat.py` 与 `apps/api/app/agents/graph.py`，定位到**事务内懒加载触发 DDL 锁等待**的自死锁链路。

---

## 3. 根因分析

### 3.1 直接原因：业务事务内懒加载触发 `CREATE INDEX CONCURRENTLY` 自死锁

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant Chat as chat.py (SQLAlchemy Session)
    participant Graph as graph.py (get_compiled_graph)
    participant PG as PostgreSQL

    Client->>Chat: POST /chat/sessions/{id}/messages
    Chat->>PG: BEGIN (ensure_session + add_message，尚未 COMMIT)
    Chat->>Graph: run_ops_agent() → 首次懒加载 get_compiled_graph()
    Graph->>PG: 新建 psycopg 连接执行 PostgresSaver.setup()
    PG-->>PG: 执行 CREATE INDEX CONCURRENTLY ...
    Note over PG: PostgreSQL 规范：CREATE INDEX CONCURRENTLY<br/>必须等待当前库所有已开启事务结束！
    PG--xGraph: 等待 Chat 的未提交事务结束
    Graph--xChat: 等待 setup() 返回后才会执行 db.commit()
    Note over Chat,PG: 经典自死锁（Self-Deadlock），直到连接超时
```

核心机制：
- `langgraph-checkpoint-postgres` 的 `PostgresSaver.setup()` 会在首次初始化时执行迁移 SQL，其中包含 **`CREATE INDEX CONCURRENTLY`**。
- PostgreSQL 要求 `CREATE INDEX CONCURRENTLY` 在构建索引前，必须等待**所有已存在的活动事务（包含仅做过写操作但未 `COMMIT` 的事务）提交或回滚**。
- 原实现中 `get_compiled_graph()` 使用 `@lru_cache` 在**第一次对话请求中懒加载**；而 `chat.py` 在调用 `run_ops_agent()` 之前已经通过 SQLAlchemy 写入了 `chat_sessions` 与 `chat_messages` 且尚未 `db.commit()`。
- 结果：`setup()` 所在的 psycopg 连接在等 `chat.py` 提交事务，`chat.py` 在等 `setup()` 返回后再提交事务，形成**跨连接自死锁**。

### 3.2 次要隐患
1. `psycopg.connect()` 缺少 `row_factory=dict_row` 与 `prepare_threshold=0`（`langgraph-checkpoint-postgres` 读取检查点行时依赖字典行工厂，且在连接池/复用场景建议关闭服务端预处理语句）。
2. `LLMRouter` 初始化 `OpenAI(...)` 未显式设置 `timeout`，一旦上游推理接口无响应会导致工作线程长期占用。

---

## 4. 修复方案

1. **将 `PostgresSaver.setup()` 前移至 FastAPI 启动生命周期（`lifespan`）**
   - 修改 `apps/api/app/main.py`，在 `@asynccontextmanager async def lifespan(...)` 中预调用 `get_compiled_graph()`。
   - 确保所有迁移与 `CREATE INDEX CONCURRENTLY` 在服务对外接收任何 HTTP 请求、开启任何业务事务之前一次性完成。
2. **补齐 `psycopg` 连接参数**
   - 修改 `apps/api/app/agents/graph.py`，为 `psycopg.connect` 显式传入 `autocommit=True`、`prepare_threshold=0`、`row_factory=dict_row`、`connect_timeout=3`。
3. **补齐 LLM 客户端显式超时**
   - 修改 `apps/api/app/llm/router.py`，为 `OpenAI(...)` 增加 `timeout=30.0`。

---

## 5. 验证结果

- 清理残留死锁进程后，单独执行 `create_checkpointer()` 耗时 **`2.73s`** 顺利完成 `PostgresSaver` 建表与索引初始化。
- 重启 FastAPI 服务，启动阶段 `lifespan` 正常完成，`GET /api/v1/health` 与 `GET /api/v1/approvals` 毫秒级返回 `200 OK`。
- Python 单元测试 `pytest apps/api/tests/unit` **10/10** 全部通过。

---

## 6. 经验教训（与面试复盘要点）

1. **DDL / 迁移绝不在业务请求路径懒加载**：任何会执行 schema 迁移或 `CREATE INDEX CONCURRENTLY` 的组件初始化，必须放在服务启动阶段（`lifespan`）或独立迁移任务（如 `alembic` / initContainer）中，绝不能嵌套在未提交的业务事务里。
2. **理解数据库并发 DDL 锁语义**：`CREATE INDEX CONCURRENTLY` 虽然不阻塞普通读写，但会等待所有早于它开始的事务结束；在单进程内若同一请求持有两个数据库连接（一个开事务、一个跑并发建索引），就会制造 100% 必现的自死锁。
3. **外部依赖必须设显式超时**：DB 连接、HTTP Tool 调用、LLM API 均须显式配置 timeout，防止单一慢依赖拖垮整个异步/线程池。
