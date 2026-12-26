export type OpsTool = {
  name: string;
  label: string;
  description: string;
  risk: "read" | "low" | "high" | "critical";
  prompt: string;
  group: "k8s" | "obs" | "change";
};

/** Mirrors Go tool-runner allowlist (read + Prometheus + HITL controlled writes). */
export const OPS_TOOLS: OpsTool[] = [
  {
    name: "k8s.list_pods",
    label: "List Pods",
    description: "列出命名空间 Pod 状态",
    risk: "read",
    group: "k8s",
    prompt: "查询当前命名空间的 Pod 列表与运行状态",
  },
  {
    name: "k8s.get_pod",
    label: "Get Pod",
    description: "查看单个 Pod / 容器状态",
    risk: "read",
    group: "k8s",
    prompt: "帮我查看指定 Pod 的详细状态和容器重启原因",
  },
  {
    name: "k8s.get_events",
    label: "Events",
    description: "命名空间 Events",
    risk: "read",
    group: "k8s",
    prompt: "拉取当前命名空间最近的 Kubernetes Events，标出 Warning",
  },
  {
    name: "k8s.get_logs",
    label: "Logs",
    description: "Pod 日志（脱敏 + 错误提取）",
    risk: "read",
    group: "k8s",
    prompt: "读取相关 Pod 日志（含 --previous），总结报错栈",
  },
  {
    name: "k8s.get_deployment",
    label: "Deployment",
    description: "副本与镜像摘要",
    risk: "read",
    group: "k8s",
    prompt: "查看相关 Deployment 的副本就绪与镜像版本",
  },
  {
    name: "prom.query_pod_metrics",
    label: "Pod Metrics",
    description: "Prometheus CPU / 内存 / 重启率",
    risk: "read",
    group: "obs",
    prompt: "用 Prometheus 查询当前命名空间 Pod 的 CPU、内存和重启率指标",
  },
  {
    name: "prom.query_http_error_rate",
    label: "HTTP 5xx & P95",
    description: "Prometheus 5xx 错误率与 P95 延迟",
    risk: "read",
    group: "obs",
    prompt: "用 Prometheus 查一下相关服务的 HTTP 5xx 错误率与 P95 延迟",
  },
  {
    name: "k8s.restart_deployment",
    label: "Restart Deployment",
    description: "滚动重启（HITL 审批 + 一次性票据）",
    risk: "high",
    group: "change",
    prompt: "滚动重启当前命名空间的 payment Deployment（需审批）",
  },
  {
    name: "k8s.scale_deployment",
    label: "Scale Deployment",
    description: "受控扩缩容（副本护栏 + 审批票据）",
    risk: "high",
    group: "change",
    prompt: "帮我把当前命名空间的 frontend-scale-target 扩到 3 副本",
  },
];

export const TOOL_GROUPS: { id: OpsTool["group"]; title: string }[] = [
  { id: "k8s", title: "Kubernetes" },
  { id: "obs", title: "可观测（Prometheus）" },
  { id: "change", title: "受控变更（HITL 审批）" },
];
