# Ingress 排障要点

## 链路

客户端 → Ingress Controller → Service → Pod

## 常见原因

- Ingress 规则 host/path 不匹配
- TLS secret 缺失或证书域名不符
- IngressClass 未指定或 controller 未监听
- 后端 Service 无 Endpoints
- 注解与控制器实现不兼容（nginx/traefik/istio gateway 混淆）

## 建议

先验证 Service/Endpoints，再查 Ingress 事件与控制器日志，最后查 DNS/证书。
