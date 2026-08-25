# Istio 503 / 断路 常见原因

## 可能原因

1. 上游无健康 endpoint（subset 标签错误）
2. mTLS 模式不匹配
3. 异常点检测踢掉全部实例
4. 连接池/请求超时过严
5. VS 路由到错误 host

## 排查路径

应用日志 → 目的地 Endpoints → DR subset → PeerAuthentication → Envoy 统计（503 flags）。
