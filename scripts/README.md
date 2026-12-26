# 本地启动说明

面向 Windows 开发机（拓扑 A：本机 Agent 栈 + 虚拟机上的 Kubernetes）。

## 一键启动

```powershell
# 仓库根目录
.\scripts\start-dev.ps1
```

脚本会：

1. 若无 `.env` 则从 `.env.example` 复制  
2. 启动 Docker 中的 Postgres / Redis  
3. 首次自动创建 `apps/api/.venv` 并 `pip install -e ".[dev]"`  
4. 新开窗口启动 **tool-runner**（`:8081`）与 **API**（`:8000`）  
5. 做 health 探测  

可选参数：

| 参数 | 作用 |
| --- | --- |
| `-Kubeconfig .\secrets\kubeconfig-vm` | 指定集群 kubeconfig（默认自动用该路径） |
| `-WithWeb` | 额外启动 Next.js（`:3000`；优先 pnpm，否则 npm） |
| `-IngestKnowledge` | 启动前执行 RAG `init` + `ingest` |
| `-SkipInfra` / `-SkipApi` / `-SkipToolRunner` | 跳过对应步骤 |

```powershell
.\scripts\start-dev.ps1 -WithWeb -IngestKnowledge
```

## 前置条件

| 依赖 | 说明 |
| --- | --- |
| Docker Desktop | 必须已启动；脚本会 `docker compose up` |
| Python 3.12+ | API 虚拟环境 |
| Go 1.22+ | tool-runner |
| `.env` 中 `LLM_API_KEY` | 对话 / Embedding 需要（硅基流动） |
| （可选）kubeconfig | 真集群只读工具；否则 k8s.* 为 stub |

## 接虚拟机集群（可选）

```powershell
.\scripts\fetch-kubeconfig.ps1 -VmHost 192.168.92.131 -User root
# 写入 secrets/kubeconfig-vm（已 gitignore）
.\scripts\start-dev.ps1
```

详见 [apps/tool-runner/README.md](../apps/tool-runner/README.md)、[learning/07-tool-runner.md](../learning/07-tool-runner.md)。

## 手动分步（对照）

```powershell
# 1) 环境变量
cp .env.example .env   # 填 LLM_API_KEY

# 2) 基础设施
docker compose -f deploy/compose/docker-compose.yml up -d postgres redis

# 3) 知识库（首次或语料变更时）
cd apps\api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m app.rag.cli init
python -m app.rag.cli ingest

# 4) tool-runner（另开终端）
$env:KUBECONFIG = (Resolve-Path ..\..\secrets\kubeconfig-vm).Path
$env:TOOL_RUNNER_SHARED_TOKEN = "dev-tool-token"
cd ..\tool-runner
go run ./cmd/server

# 5) API（另开终端）
cd ..\api
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000

# 6) Web（可选；PowerShell 不要用 &&，分行执行）
cd ..\web
# 有 pnpm 用 pnpm；本机没有则用 npm（仓库已有 package-lock.json）
npm install
npm run dev
```

> PowerShell 5.x 不支持 `cd apps/web && pnpm dev`，请分行，或从仓库根目录跑 `.\scripts\start-dev.ps1 -WithWeb`。

## 验证

```powershell
curl.exe -s http://127.0.0.1:8000/api/v1/health
curl.exe -s http://127.0.0.1:8081/health

# 创建会话并发一条诊断问题（需 LLM key + 集群）
curl.exe -s -H "Content-Type: application/json" `
  --data-binary "@-" http://127.0.0.1:8000/api/v1/chat/sessions
# 见 API /docs → POST /api/v1/chat/sessions/{id}/messages
```

浏览器：

- API Swagger：http://127.0.0.1:8000/docs  
- Web（若启动）：http://127.0.0.1:3000  

期望诊断链路：`intent(diagnose) → … → tool(tools≥1) → reporter`，且 observations 来自 tool-runner。

## 相关脚本

| 脚本 | 作用 |
| --- | --- |
| `start-dev.ps1` | 日常本地启动 |
| `bootstrap.ps1` / `bootstrap.sh` | 仅起 infra + 打印后续命令 |
| `fetch-kubeconfig.ps1` | SSH 拉取 VM kubeconfig |

## 常见问题

1. **`No module named 'psycopg'`**  
   没用项目 venv。请用 `apps/api/.venv`，或重新跑 `start-dev.ps1`（会创建 venv）。

2. **Docker / Postgres 连不上**  
   先开 Docker Desktop，再执行脚本。

3. **k8s 工具 stub / connection refused**  
   检查 `KUBECONFIG`、VM 上 `kubelet`/apiserver、以及本机到 `https://<vm>:6443` 网络。

4. **对话 502 / LLM failed**  
   检查根目录 `.env` 的 `LLM_API_KEY`。

5. **`pnpm` 无法识别**  
   可用 `npm install` / `npm run dev`；或 `npm i -g pnpm`。启动脚本 `-WithWeb` 会自动回退到 npm。

6. **`start-dev.ps1` 在 `docker info` 处退出**  
   已修复：忽略 Docker stderr WARNING。请拉最新脚本后重试。
