# OOMKilled 与资源配额

## 现象

容器 `lastState.terminated.reason=OOMKilled`，exitCode 多为 137。

## 原因

- 内存 limit 低于实际峰值（缓存、并发、泄漏）
- 同一 Pod 多容器争用
- 节点压力导致系统 OOM（较少见，看 Node 条件）

## 处理

1. 对比 requests/limits 与实际 usage（Prometheus `container_memory_working_set_bytes`）
2. 调整 limit 或优化应用内存
3. 检查是否有内存泄漏（重启后稳步上涨）
4. HPA 基于 CPU 时，内存问题不会自动扩容解决

## 注意

提高 limit 不等于根因修复；需结合发布变更与流量曲线。
