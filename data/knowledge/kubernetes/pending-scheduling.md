# 节点与调度问题

## 现象

Pod `Pending`：`FailedScheduling`

## 常见原因

- 资源不足（CPU/Memory）
- 节点污点 taints 与容忍不匹配
- nodeSelector / affinity 过严
- PVC 未绑定
- 拓扑/区域约束

## 排查

`kubectl describe pod` 的 Events；查看节点 Allocatable 与已分配；检查污点与亲和性。
