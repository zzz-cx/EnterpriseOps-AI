# 网络策略 NetworkPolicy

## 默认

未设置 NetworkPolicy 时通常允许互通（取决于 CNI 实现）。一旦命名空间存在策略，需显式放行。

## 常见问题

- 误拦截 DNS（kube-dns/CoreDNS）导致解析失败
- 只放行 Ingress 忘记 Egress
- Pod selector 写错导致策略未命中或过宽

## 排查

确认策略所选 Pod、端口协议，以及 DNS 53 是否放行；用同 NS 探测对比。
