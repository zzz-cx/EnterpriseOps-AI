# Istio mTLS 与 PeerAuthentication

## STRICT mTLS

命名空间开启 STRICT 后，明文访问会被拒绝，表现为连接失败或 503。

## 迁移建议

先 PERMISSIVE 双轨，确认客户端都有 sidecar，再切 STRICT。

## 排查

- PeerAuthentication / DestinationRule TLS 模式
- 是否有未注入 sidecar 的客户端
- `istioctl authn tls-check`
