# Prometheus 查询运维要点

## 常用指标

- CPU：`rate(container_cpu_usage_seconds_total[5m])`
- 内存：`container_memory_working_set_bytes`
- 重启：`kube_pod_container_status_restarts_total`

## 告警分析步骤

1. 确认告警时间窗与标签（ns、pod、deployment）
2. 对比同时段发布/配置变更
3. 结合 Error Rate / Latency
4. 下钻到 Pod 日志

## 注意

PromQL 结果是证据，需要与 K8s 事件交叉验证，避免只看瞬时尖刺下结论。
