# Service 与 Endpoints

## 机制

Service 通过 label selector 关联 Pod，Endpoints/EndpointSlice 保存就绪后端地址。

## 常见故障

1. Pod 未 Ready → Endpoints 为空 → 访问超时/连接拒绝
2. selector 与 Pod labels 不一致
3. targetPort 与容器端口不匹配
4. ClusterIP 访问正常但 NodePort/LB 异常（云厂商/防火墙）

## 排查

- `kubectl get ep,endpointslices -n <ns>`
- 确认 readinessProbe 与容器端口
- 从同命名空间临时 Pod `curl` ClusterIP
