# Istio DestinationRule

## 作用

定义流量策略：负载均衡、连接池、异常点检测、以及 **subset**（按版本标签切分）。

## 与 VirtualService 关系

VS 负责「怎么路由」，DR 负责「子集与策略」。灰度必须两者一致。

## 常见问题

- subset 名称在 VS 中引用但未定义
- TLS mode 与对端不一致（ISTIO_MUTUAL / SIMPLE / DISABLE）
- 连接池过小导致 503

## 建议

变更 DR 前 DryRun/analyze；生产变更走审批。
