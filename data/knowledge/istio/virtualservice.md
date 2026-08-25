# Istio VirtualService 基础

## 作用

VirtualService 定义路由规则：按 host、uri、header、权重将请求导向 DestinationRule 子集或 Service。

## 灰度发布

通过 HTTPRoute 的 `weight` 将流量拆到 v1/v2 subset。需配合 DestinationRule 的 subset 标签。

## 常见错误

- host 与 Gateway/Service 不一致
- subset 标签与 Pod labels 不匹配 → 无健康端点
- 权重之和不为 100（部分实现仍可用，但易混淆）
- 未绑定 Gateway 导致外网不通

## 排查

`istioctl analyze`、检查 VS/DR、对比 Pod labels、用 `istioctl proxy-config routes` 看 Envoy。
