# Deployment 滚动更新与回滚

## 滚动更新

Deployment 通过 ReplicaSet 控制逐步替换 Pod。`maxUnavailable` / `maxSurge` 影响中断与资源峰值。

## 常见问题

- 新版本探针失败 → 新 RS 无法变 Ready，旧 Pod 被缩容导致容量不足
- 镜像拉取失败（ImagePullBackOff）阻断滚动
- 配置 checksum 未变，热更新未触发

## 回滚

- `kubectl rollout undo deployment/<name>`
- 先确认上一个 ReplicaSet 修订可用
- 回滚属于高风险写操作，生产应审批

## 排查

`kubectl rollout status`、`kubectl describe deploy`、对比两次发布的镜像 tag 与 ConfigMap。
