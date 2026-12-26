# Engineering Postmortems & Bug Logs

本目录用于沉淀 EnterpriseOps AI 开发与联调过程中遇到的高价值工程问题、根因分析与修复方案，便于后续复盘与技术面试表达。

## 目录索引

| 编号 | 标题 | 模块 | 关键词 |
| --- | --- | --- | --- |
| [001](./001-postgres-saver-create-index-concurrently-deadlock.md) | LangGraph `PostgresSaver.setup()` 首次请求自死锁与排查 | `apps/api` (`LangGraph` / `PostgreSQL`) | `CREATE INDEX CONCURRENTLY`、懒加载自死锁、FastAPI `lifespan`、`dict_row` |
