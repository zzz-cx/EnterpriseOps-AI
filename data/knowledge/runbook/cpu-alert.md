# Runbook：CPU 告警暴涨

## 步骤

1. 确认告警时间窗与 workload
2. 查 Prometheus CPU 与 QPS/Latency
3. 查最近发布与 HPA 行为
4. 查 ERROR 日志模式
5. 输出：资源不足 / 流量突增 / 坏版本 / 证据不足
