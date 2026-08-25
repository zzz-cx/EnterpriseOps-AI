# Runbook：网格灰度失败

## 触发

金丝雀后错误率上升或 VS 权重未生效。

## 步骤

1. 核对 VirtualService 权重与 DestinationRule subset
2. 确认 canary Pod Ready 且标签匹配
3. `istioctl analyze`
4. 必要时回滚权重到 100% stable（需审批）
5. 保留证据：VS/DR YAML、错误率曲线、相关 Trace
