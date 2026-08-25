# Sidecar 注入问题

## 现象

Pod 无 istio-proxy 容器，或注入后启动失败。

## 原因

- 命名空间缺少 `istio-injection=enabled` 标签（或修订标签）
- 工作负载注解关闭注入
- 注入后启动顺序/资源不足
- CNI/init 容器权限问题

## 排查

检查标签与注解、对比同 NS 正常工作负载、看 istiod 日志。
