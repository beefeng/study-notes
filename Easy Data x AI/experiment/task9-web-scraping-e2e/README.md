# Web 自动化采集项目 · I8 测评工程环境

本目录基于 PowerContext 固定提交 `d0f669d5541bc7b391e840c7c6a951631b2a32ee`，为「Web 自动化采集项目」搭建了两套可复查、可离线重评的测评路径：

1. **Harbor E2E 链路验收路径**：复用 `e2e/bub`（`powercontext-e2e` + Harbor + Bub ACP + PowerContext Server），运行 4 条适配任务并进行离线 `rescore`。
2. **配对模型对照实验路径**：沿用 `benchmark/locomo_plus` 的独立 SQLite、独立 Scope、双臂对照、独立 Judge 与离线 `replay` 协议，通过 PowerContext `open_builtin_runtime`（SQLite FTS5 + LLM 记忆提取）对比 `query-only` 与 `memory-fts`。

## 前置依赖：拉取固定版本 PowerContext

本实验工程不直接内嵌上游 `oceanbase/powercontext` 仓库，复现前请将其检出到与本目录同级的 `powercontext/`（即 `../powercontext`）：

```bash
git clone https://github.com/oceanbase/powercontext.git ../powercontext
cd ../powercontext
git checkout d0f669d5541bc7b391e840c7c6a951631b2a32ee
```

完整实测报告见 [I8-web-scraping-eval-report.md](I8-web-scraping-eval-report.md)。

## 目录结构

- `source/scraping-incidents.json`：Harbor E2E 固定源语料（4 条样本，SHA-256 锚定在 `tasks/*.yaml` 的 `provenance.revision`）。
- `source/scraping-paired-eval.json`：配对模型对照固定源语料（6 条样本，含未确认建议与隐式合规约束）。
- `config/prices.json`：版本化模型单价表（取自本地网关 `/v1/models`）。
- `scripts/build_tasks.py`：生成 Harbor 多步任务并计算、锚定任务 `checksum`。
- `scripts/run_paired_eval.py`：运行或离线 `replay` 配对模型对照实验。
- `harbor-tasks/` 与 `tasks/`：4 个本地 Harbor 任务目录与 `powercontext.e2e-task/v1` 清单。
- `results/`：
  - `baseline-locomo/`：官方基线样例 `locomo-support-group` 首次运行及环境依赖漂移故障留档。
  - `web-scraping-run/`：4 条 Web 采集 Harbor E2E 任务真实运行证据（`replay.json`、`eval-report.json`、`report.md`、`harbor-jobs/`）。
  - `rescore/`：对通过样例与失败样例的离线重评结果。
  - `paired-model-run/`：6 题 `query-only` vs `memory-fts` 配对模型对照与离线 `replay` 产物。

## 复现命令

### 1. 环境初始化与单测验证

```bash
cd ../powercontext
uv sync --locked
uv sync --project e2e/bub --locked
uv run pytest tests/test_locomo_plus*.py -q
uv run --project e2e/bub pytest e2e/bub/tests -q
```

### 2. 路径 A：Harbor E2E 链路验收与离线 Rescore

```bash
# 终端 1：启动本地 PowerContext Server（SQLite）
cd ../powercontext
POWERCONTEXT_SERVER_HTTP_HOST=0.0.0.0 \
POWERCONTEXT_SERVER_HTTP_PORT=17429 \
POWERCONTEXT_SERVER_ALLOW_UNAUTHENTICATED_NON_LOOPBACK=true \
POWERCONTEXT_SERVER_DATABASE_KIND=sqlite \
POWERCONTEXT_SERVER_DATABASE_URL="sqlite+aiosqlite:///$(pwd)/../task9-web-scraping-e2e/runtime/powercontext.db" \
  uv run powercontext server run

# 终端 2：获取宿主局域网 IP（落入 Docker 容器默认 NO_PROXY 192.168.0.0/16，避开 HTTP_PROXY 502）
HOST_IP=$(ipconfig getifaddr en0)
cd ../powercontext
POWERCONTEXT_E2E_DATABASE=sqlite \
POWERCONTEXT_CLIENT_SERVER_URL=http://127.0.0.1:17429 \
POWERCONTEXT_BUB_BASE_URL="http://${HOST_IP}:17429" \
POWERCONTEXT_BUB_TRUST_TRANSPORT_SECURITY=true \
  uv run --project e2e/bub powercontext-e2e acceptance \
  --manifest ../task9-web-scraping-e2e/tasks \
  --category web-scraping \
  --failure-policy collect-all \
  --output ../task9-web-scraping-e2e/results/web-scraping-run

# 离线重评（不启动容器与服务端）
cd ../powercontext
uv run --project e2e/bub powercontext-e2e rescore \
  ../task9-web-scraping-e2e/results/web-scraping-run/batch-web-scraping/tasks/web-scrape-selector-handoff/replay.json \
  --output ../task9-web-scraping-e2e/results/rescore/web-scrape-selector-handoff
uv run --project e2e/bub powercontext-e2e rescore \
  ../task9-web-scraping-e2e/results/web-scraping-run/batch-web-scraping/tasks/web-scrape-stale-selector-conflict/replay.json \
  --output ../task9-web-scraping-e2e/results/rescore/web-scrape-stale-selector-conflict
```

### 3. 路径 B：配对模型对照实验与离线 Replay

```bash
# 1) 零调用 dry-run 核对输入
cd ../powercontext
uv run python ../task9-web-scraping-e2e/scripts/run_paired_eval.py run \
  --dataset ../task9-web-scraping-e2e/source/scraping-paired-eval.json \
  --output-dir ../task9-web-scraping-e2e/results/paired-model-run \
  --base-url http://127.0.0.1:3425/v1 \
  --api-key dummy \
  --generator-model opencode-go/deepseek-v4.1-flash \
  --judge-model opencode-go/glm-5.3-flash \
  --prices ../task9-web-scraping-e2e/config/prices.json \
  --dry-run

# 2) 运行真实双臂对照（使用本地网关 Key）
API_KEY=$(grep '^SILICONFLOW_API_KEY=' <path-to-your-.env> | cut -d= -f2)
uv run python ../task9-web-scraping-e2e/scripts/run_paired_eval.py run \
  --dataset ../task9-web-scraping-e2e/source/scraping-paired-eval.json \
  --output-dir ../task9-web-scraping-e2e/results/paired-model-run \
  --base-url http://127.0.0.1:3425/v1 \
  --api-key "$API_KEY" \
  --generator-model opencode-go/deepseek-v4.1-flash \
  --judge-model opencode-go/glm-5.3-flash \
  --prices ../task9-web-scraping-e2e/config/prices.json

# 3) 离线 replay 复核汇总与四象限矩阵（无模型与数据库调用）
uv run python ../task9-web-scraping-e2e/scripts/run_paired_eval.py replay \
  --output-dir ../task9-web-scraping-e2e/results/paired-model-run
```
