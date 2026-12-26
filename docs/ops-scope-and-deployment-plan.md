# EnterpriseOps AI — 能力边界与部署规划

> 版本：v1.0  
> 日期：2026-09-08  
> 状态：已拍板（按本文件执行）  
> 依据：`produce.md`、`tech-selection.md`、架构红线

---

## 1. 产品边界（锁定）

### 1.1 我们做什么

面向 **已存在的 Kubernetes 集群**（集群可运行在虚拟机上）提供：

| 能力 | 说明 | 阶段 |
| --- | --- | --- |
| 智能问答 | 运维知识 / Runbook（RAG） | P1 ✅ |
| Agent 编排 | LangGraph 多节点推理 | P2 ✅ |
| 只读运维 | Pod / Event / Log / Deploy / Prom / Loki 等 | **P3** |
| 根因分析 | 工具证据 + RAG citation 报告 | **P3** |
| 受控变更 | 重启 / 扩缩容 / 回滚等，须审批 | **P4** |
| 集群登记 | Admin 登记被管集群与凭证引用 | **P4** |

### 1.2 我们明确不做（首期）

| 不做 | 原因 |
| --- | --- |
| 在任意虚拟机上 SSH 装 kubeadm/k3s「一键建群」 | 属基础设施 provisioning，与运维 Agent 产品线不同 |
| Agent 直连任意 Linux 当通用自动化运维 | 安全面过大，且违背 tool-runner 模型 |
| LLM 直连 K8s API | 架构红线：只经 Go `tool-runner` |
| 无审批写生产 | 需求硬约束 |

> 虚拟机 = **承载集群的基础设施**；Agent 的管理对象是 **Kube-API**，不是「随便一台机」。

### 1.3 一句话口径

```text
EnterpriseOps AI = 已接入 K8s 集群上的智能运维 Agent
（排错 / RCA / 知识增强 / 受控变更）
≠ 装机建群机器人 ≠ 通用 VM Agent
```

---

## 2. 部署形态规划

### 2.1 两种拓扑

#### 拓扑 A — 集群外访问（开发 / 演示 / 默认先做）

```text
[开发机 / Compose]
  web + api + tool-runner + postgres + redis
           │
           │ kubeconfig（指向虚拟机上的 API Server）
           ▼
[虚拟机上的 Kubernetes]
  control-plane + worker …
```

**适用：** 当前阶段、本地联调、集群故障时 Agent 仍可启动（只要 API 通）。

#### 拓扑 B — 集群内部署（环境 / 预发 / 生产方向）

```text
[Kubernetes 集群]
  Namespace: enterpriseops
    Deployment/web
    Deployment/api
    Deployment/tool-runner   ← ServiceAccount + RBAC
    StatefulSet/postgres（或托管 PG）
    Redis / MinIO
           │
           │ in-cluster config（默认）
           ▼
  同集群 API Server（或挂多个 Secret 管外部集群）
```

**适用：** Helm 发布后；单集群场景最简单。

#### 拓扑 C — 独立管理平面（企业增强，P5）

```text
管理集群 / 独立 NS
  EnterpriseOps 全套组件
       │ 多份 kubeconfig Secret
       ▼
业务集群 A / B / …
```

**适用：** 多集群、生产与管控分离。首期不做，只预留。

### 2.2 阶段与拓扑绑定

| 阶段 | 拓扑 | 说明 |
| --- | --- | --- |
| 现在～P3 联调 | **A 集群外** | Compose + 虚拟机集群 kubeconfig |
| P3 演示稳定后 | **B 集群内（可选）** | Helm 安装到同一集群或专用 NS |
| P4～P5 | B 或 C | 多集群、OIDC、审批打磨 |

### 2.3 部署单元（禁止「单容器塞一切」）

Helm / Compose 至少包含：

| 组件 | 职责 |
| --- | --- |
| `web` | 对话 + 管理台 |
| `api` | FastAPI + LangGraph + RAG |
| `tool-runner` | 唯一 K8s/观测执行面 |
| `postgres` | 业务 + pgvector |
| `redis` | 缓存 / Streams |
| `minio`（可后置） | 证据附件 |

---

## 3. 虚拟机集群接入规范（P3 核心）

### 3.1 前置条件（你的环境）

- [ ] 虚拟机上 K8s 已可 `kubectl get nodes` 成功
- [ ] 从跑 tool-runner 的机器能访问 `https://<apiserver>:6443`（网络 / 防火墙）
- [ ] 准备专用账号（推荐：只读 ClusterRole 绑定到 ServiceAccount 或 kubeconfig）

### 3.2 凭证原则

| 允许 | 禁止 |
| --- | --- |
| kubeconfig 文件挂载 / K8s Secret 引用 ID | Secret 明文进 Prompt / 审计全文 |
| 最小 RBAC（P3 仅 get/list/watch + logs/events） | 给 Agent `cluster-admin` 省事 |
| tool-runner 环境变量指向 kubeconfig 路径 | api 进程内直接 client-go 写集群 |

### 3.3 P3 最小 Tool 集（只读）

按优先级实现：

1. `k8s.list_pods` / `k8s.get_pod` ✅（P3a）
2. `k8s.get_events` ✅
3. `k8s.get_logs`（含 previous）✅
4. `k8s.get_deployment` ✅（`k8s.describe_resource` 可后续别名）
5. （可选）`prom.query` / `loki.query` — 若虚拟机上已有栈

**接入脚本：** 仓库根目录 `scripts/fetch-kubeconfig.ps1`（SSH 拉取 VM 上 kubeconfig，并改写 `127.0.0.1:6443` → `https://<vm>:6443`）。

Agent `tool` 节点：HTTP 调 tool-runner；`observations` 进 Reporter。

### 3.4 P3 验收（Exit Criteria）

1. 集群外 tool-runner 用虚拟机 kubeconfig 能列出指定 NS 的 Pod  
2. 用户问「demo 下 payment 为什么重启」→ `node_trace` 含真实 tool 成功 → 报告含 Event/Log **证据**（非仅 RAG）  
3. 无审批时无法调用任何 write tool（即使有人改 Prompt）  
4. 审计能查到本次 tool 调用摘要（脱敏）

---

## 4. 路线图（在原 Phase 上加部署维度）


| 阶段 | 产品能力 | 部署动作 | 预计焦点 |
| --- | --- | --- | --- |
| **P3a** | tool-runner 接虚拟机集群只读 | 拓扑 A：本机/Compose + kubeconfig | client-go 只读 Tool |
| **P3b** | 诊断场景可演示（CrashLoop 真集群） | 文档化接入步骤；学习手册补「接集群」 | Agent tool 节点实装 |
| **P3c** | （可选）Helm 装进集群 | 拓扑 B：`deploy/helm` 最小可用 | SA + RBAC + ConfigMap |
| **P4** | 审批 + 写操作；集群登记 UI | 拓扑 B 加固；凭证进 Secret | HITL、参数哈希 |
| **P5** | 多集群 / 管理平面 | 拓扑 C | 集群切换、隔离 |

---

## 5. P3a 任务拆解（原子步骤，供开发执行）

```text
Step 1: tool-runner 配置（KUBECONFIG 路径、集群名、超时）
Step 2: client-go 实现 list/get pod + events + logs
Step 3: /v1/tools/invoke 走真实 handler（保留 ping）
Step 4: api tools client 调 tool-runner；agent tool 节点替换 stub
Step 5: 安全：只读 RBAC 清单 + 拒绝未注册 tool
Step 6: 联调脚本 + learning 文档「如何接入虚拟机集群」
Step 7: 最小验证（真 Pod CrashLoop 或模拟故障）
```

每步单独可验证、可回滚；**不在本步做 Helm 全集群安装**。

---

## 6. RBAC 最小建议（P3 只读）

```yaml
# 示意：绑定到 tool-runner 使用的身份
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log", "events", "services", "namespaces", "nodes"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

P4 再按需加 `patch`/`update`（仍须审批票）。

---

## 7. 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 虚拟机网络不通 API | 先 `curl -k https://apiserver:6443`；文档写清端口 |
| kubeconfig 权限过大 | 只读 Role；定期轮换 |
| 集群挂了 Agent 也在里面 | 关键排障期保留拓扑 A 能力 |
| 范围蔓延到「装集群」 | 本文件 §1.2；新需求另开项目/模块 |

---

## 8. 决策记录

| # | 决策 | 结论 |
| --- | --- | --- |
| D1 | 能力范围 | 已有集群运维，不建群 |
| D2 | 开发期部署 | 集群外 Compose + kubeconfig |
| D3 | 目标部署 | Helm 多组件；可进被管集群 NS |
| D4 | 执行面 | 仅 tool-runner |
| D5 | 下一开发里程碑 | **P3a：虚拟机集群只读接入** |

---

## 9. 相关文档

- 需求：`produce.md`（§5.3 Tool、§10 Roadmap、§14 前端）
- 选型：`tech-selection.md`
- 学习：`learning/07-tool-runner.md`（将随 P3 补充「接虚拟机」专章）
- 结构：`docs/structure.md`
