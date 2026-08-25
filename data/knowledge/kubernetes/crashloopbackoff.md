# Pod CrashLoopBackOff 排查

## 含义

`CrashLoopBackOff` 表示容器反复启动后异常退出，kubelet 进入指数退避重启。

## 常见原因

1. 应用进程非 0 退出（配置错误、依赖不可达、代码 panic）
2. **livenessProbe** 失败导致容器被杀死
3. 镜像错误 / 入口命令错误（`exec format error`、文件不存在）
4. 权限不足、只读根文件系统、缺少 Capability
5. OOM 后被杀（同时可见 `OOMKilled`）

## 推荐排查顺序

1. `kubectl describe pod <name> -n <ns>` 看 Events 与 Last State
2. `kubectl logs <pod> -n <ns> --previous` 看上一次崩溃日志
3. 检查 Deployment 的 command/args、环境变量、ConfigMap/Secret 引用是否存在
4. 检查探针：initialDelaySeconds、timeout、失败阈值是否过严
5. 核对资源 limits 与实际内存

## 证据字段

- `containerStatuses.*.lastState.terminated.exitCode`
- `reason`：`Error` / `OOMKilled` / `Completed`
- Events：`Back-off restarting failed container`

## 修复建议

- 先修应用错误或配置，再考虑放宽探针
- 不要在未定位前盲目提高 replicas
- 变更镜像/配置后观察 Ready 与重启次数是否下降
