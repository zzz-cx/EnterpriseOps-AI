# Kubernetes Event 解读

## 关键 Event

- `FailedCreate` / `FailedScheduling`
- `Unhealthy`（探针失败）
- `Killing` / `Started`
- `FailedMount` / `FailedAttachVolume`
- `Pulling` / `Failed`（镜像）

## 原则

Events 有保留期限，过期后需结合日志与审计。排查 CrashLoop 时 Events + previous logs 是第一证据。
