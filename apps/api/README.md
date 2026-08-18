# EnterpriseOps API

FastAPI + LangGraph 编排服务。

## 目录

```
app/
  api/v1/       REST / SSE 接口
  agents/       LangGraph 状态机与节点
  rag/          检索增强
  tools/        对 tool-runner 的客户端与只读辅助工具
  memory/       长期/会话记忆
  llm/          模型路由
  models/       SQLAlchemy
  schemas/      Pydantic DTO
  services/     应用服务
  core/         配置、安全、日志、OTel
  db/           引擎与会话
alembic/        迁移
tests/
```

## 启动

```bash
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

健康检查：`GET /api/v1/health`
