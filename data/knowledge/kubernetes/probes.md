# 存活与就绪探针（Liveness / Readiness / Startup）

## 区别

- **livenessProbe**：失败则重启容器，用于检测死锁/卡死
- **readinessProbe**：失败则摘流，不重启，用于启动中或过载
- **startupProbe**：保护慢启动应用，启动成功前禁用另外两类探针

## 常见误区

1. 用 liveness 检查依赖（DB）——依赖抖动会导致连环重启
2. initialDelaySeconds 过短，应用尚未监听端口
3. 探针路径需要鉴权但未带 header，导致误杀
4. timeoutSeconds 过短，偶发延迟被当成失败

## 建议

- 业务依赖健康 → readiness；进程自检 → liveness
- 慢启动服务启用 startupProbe
- 探针失败时先看 Events 与应用日志，避免直接删 Pod 掩盖问题
