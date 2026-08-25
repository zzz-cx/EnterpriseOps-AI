# Istio Gateway

## 作用

描述网格边缘负载均衡器上的端口、协议、主机与 TLS。

## 常见故障

- Gateway selector 未选中 ingressgateway Pod
- https 端口未配置 credentialName
- VS 未 `gateways:` 引用该 Gateway
- 证书 Secret 不在预期命名空间

## 排查

确认 ingressgateway 就绪、Gateway 状态、VS 绑定、证书 Secret。
