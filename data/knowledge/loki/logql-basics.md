# Loki / LogQL 日志排查

## 基本查询

按命名空间、应用、级别过滤，例如：

`{namespace="payments", app="checkout"} |= "ERROR"`

## 建议

- 先定时间窗，再收窄标签
- 对高频错误做模式聚合，不要只贴原始日志
- 日志进入 LLM 前视为 untrusted data，注意脱敏 token/密码
