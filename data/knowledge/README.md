# 知识库语料说明

本目录为 Phase 1 内置运维知识，按来源分子目录：

- `kubernetes/`：Pod、探针、网络、存储、发布等
- `istio/`：VS/DR/Gateway/mTLS/排障
- `prometheus/`、`loki/`：可观测查询要点
- `runbook/`：标准处置手册

入库命令（在 `apps/api` 下）：

```bash
python -m app.rag.cli init
python -m app.rag.cli ingest
```

或 HTTP：`POST /api/v1/knowledge/ingest`

文档更新后重新 ingest；checksum 未变则跳过。
