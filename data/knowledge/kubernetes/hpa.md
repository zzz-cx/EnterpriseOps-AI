# HPA 水平扩缩容

## 原理

HorizontalPodAutoscaler 根据 CPU/内存/自定义指标调整 replicas。

## 注意

- 必须设置资源 requests，否则 CPU 利用率无法计算
- 扩容有冷却时间，瞬时尖刺不一定立刻扩
- 内存型问题未必适合仅按 CPU HPA

## 排查

`kubectl get hpa`、看 current/target metrics；核对 metrics-server 是否健康。
