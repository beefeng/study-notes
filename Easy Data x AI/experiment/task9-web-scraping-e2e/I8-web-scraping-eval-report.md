# I8 课程练习可复查测评报告：Web 自动化采集项目上下文工程验证

## 1. 执行摘要与结论边界

本报告围绕**Web 自动化采集项目**（站点 DOM 改版选择器交接、大促反爬临时限流覆盖、后台登录态与接口交接、历史规则冲突消解、未确认提案拦截、隐式隐私合规约束）搭建了 I8 课程所需的 PowerContext 工程环境（固定提交 `d0f669d5541bc7b391e840c7c6a951631b2a32ee`），并完成两条严格分界的实测路径：

| 测评路径 | 测评入口 | 样本量 | 核心结果 | 结论适用边界 |
| --- | --- | ---: | --- | --- |
| **路径 A：Harbor E2E 链路验收** | `powercontext-e2e acceptance`（Bub ACP + Harbor + PowerContext Server） | 4 条（`batch:web-scraping`） | 原生 Harbor 奖励 4/4（1.0）；Memory 验收 **3 PASS / 1 FAIL**；离线 `rescore` 断言 100% 一致 | **仅限直接工具链路验收**，不外推为模型回答能力 |
| **路径 B：配对模型对照实验** | `run_paired_eval.py`（PowerContext `open_builtin_runtime` SQLite FTS5 + LLM 提取） | 6 条（`query-only` vs `memory-fts`） | `query-only` **0/6** vs `memory-fts` **4/6**，净增成功数 **+4**（0 退步）；离线 `replay` 一致 | **仅适用于本次 6 条入选样本与 FTS-only 条件**，不等价于全量基准准确率 |

> **关键发现**：在真实运行中，两条路径分别捕获了三个不同环节的典型故障——**仅追加记忆导致废弃规则污染（Harbor E2E `web-scrape-stale-selector-conflict`）**、**LLM 记忆提取阶段丢失关键续期细节（`ws-003`）**、以及**推理模型在 `max_tokens=512` 预算下耗尽输出导致空答（`ws-006`）**。另外，在官方基线样例 `locomo-support-group` 首次运行时记录了真实的环境依赖漂移故障（`agent-client-protocol` 升至 `1.1.0` 破坏 `harbor==0.16.1` 导入），已按 I8 规范将环境故障与任务质量分开记录。

---

## 2. 场景选择与测评路径设计

### 2.1 为什么选择双路径（Harbor E2E 适配 + 配对模型对照）

Web 自动化采集项目天然同时包含 I8 第一节讨论的多类上下文难题：

- **工作交接**：排查 Agent 验证了新 CSS 选择器、GraphQL 接口与 Cookie 续期方式后，交接给写脚本 Agent，避免重复抓包排障。
- **临时状态覆盖**：平时 8 并发采集，大促触发 HTTP 429 时临时降频至单并发 + 3.5s 抖动 + 住宅代理，当前约束优先于常态习惯。
- **决定演进与未确认提案**：站点改版后旧选择器已废弃；尚未过法务评审的爬虫重构建议不能当成已确认方案直接上线。
- **隐式历史约束**：隐私审计要求导出 CSV 时手机号脱敏、去个人邮箱，即使本次导出请求未重述该约束也必须遵守。

对应到 PowerContext 仓库（commit `d0f669d5541bc7b391e840c7c6a951631b2a32ee`），我们明确选择：

1. **适配到 Harbor E2E（路径 A）**：作为工程集成回归入口，检查「采集写入 → 独立 Scope 存储 → 探针召回 → 禁用片段校验 → 离线 `rescore`」链路是否完整保留。
2. **配对模型对照（路径 B）**：原本优先尝试 `benchmark/locomo_plus --arm memory`，已通过 `uv run python -m benchmark.locomo_plus run --dataset-file benchmark/locomo_plus/dataset/locomo_plus_smoke10.json --limit 10 --dry-run` 验证入口与数据计划；但本机未启动 Embedding 服务（`code/.env` 中 `http://localhost:1234/v1` 当前不可达），而 `benchmark/locomo_plus` 硬编码 `mode="hybrid"` 必须依赖向量嵌入。因此在不修改上游代码的前提下，沿用 `benchmark/locomo_plus` 的全部协议（独立 SQLite、独立 Scope、双臂固定变量、独立 Judge、逐题 `observations.jsonl` 与离线 `replay`），在本地运行 PowerContext 真实 `open_builtin_runtime`（`mode="auto"` SQLite FTS5 + 真实 LLM `memory.flush()` 提取），在 Web 采集 6 题集上完成 `query-only` vs `memory-fts` 对照。

### 2.2 沿用与适配清单

| 维度 | 直接沿用的 PowerContext 机制 | 针对 Web 自动化采集项目的适配项 |
| --- | --- | --- |
| **工程环境** | `uv sync --locked`、`uv sync --project e2e/bub --locked`、SQLite 持久化、49+34 项官方单测 | 容器镜像内预装 `agent-client-protocol==0.12.1` + `uv` 以修复 `harbor==0.16.1` 未锁版本漂移；使用宿主局域网 IP 避开容器 `HTTP_PROXY` 502 |
| **输入与溯源** | `powercontext.e2e-task/v1` 清单、`provenance.revision` SHA-256 校验、Harbor 任务 `checksum` 校验 | 构造固定源语料 `scraping-incidents.json`（4 题）与 `scraping-paired-eval.json`（6 题），保留 `timestamp`、`speaker`、`visibility` 与 `status`（`confirmed`/`superseded`/`unconfirmed`） |
| **执行编排** | Harbor 多步骤任务、`batch:<name>` 共享容器但隔离 Scope、Bub ACP 直接工具调用 | 为 `web-scrape-stale-selector-conflict` 设计 3 步任务（`capture-1` → `capture-2` → `recall`），显式构造历史改版冲突 |
| **评价规则** | Harbor 原生 `reward.txt` + `MemoryEvaluator`（`expected_memory`、`expected_context`、`forbidden_context`、`probe_coverage`）+ 离线 `rescore` | 在正探针外补充负探针（无关结算/无关站点禁召回检查）；模型对照采用独立 Judge（`glm-5.3-flash`）按二元 `0/1` 评分并保留 `judge_raw` 支持离线 `replay` |

---

## 3. 工程环境搭建与基础校验记录

1. **仓库版本**：`oceanbase/powercontext` 检出于课程固定提交 `d0f669d5541bc7b391e840c7c6a951631b2a32ee`（上游目录 `task9/powercontext` 保持干净无改动）。
2. **依赖同步与官方单测**：
   - 根环境：`uv sync --locked`（165 packages，Python 3.13.14），`uv run pytest tests/test_locomo_plus*.py -q` → **49 passed (2.83s)**。
   - E2E 环境：`uv sync --project e2e/bub --locked`（119 packages，含 `harbor==0.16.1`、`bub==0.4.2`、`powercontext-e2e==0.0.1`），`uv run --project e2e/bub pytest e2e/bub/tests -q` → **34 passed (2.20s)**。
   - `benchmark/locomo_plus` `--dry-run`：成功生成 `locomo_plus_smoke10.json` 10 题计划（253 个完整会话，0 模型调用）。
3. **运行期基础设施故障单独记录（与任务质量隔离）**：
   - **故障 1（官方基线 `locomo-support-group` 环境依赖漂移）**：首次运行 `powercontext-e2e acceptance --id locomo-support-group` 耗时 4m48s，原生奖励 `0.0`，无 `acp-summary.json`。排查证据 [steps/capture/agent/acp.txt](results/baseline-locomo/locomo-support-group/harbor-jobs/locomo-support-group-f8fc5089b16f/locomo-support-group__XEqH4rH/steps/capture/agent/acp.txt) 显示：`harbor==0.16.1` 在容器内执行未锁版本的 `pip install agent-client-protocol`，拉取了 2026-11 发布的 `1.1.0`，移除了顶层 `acp.text_block` 导出导致 `ImportError`。验证 `agent-client-protocol==0.12.1` 兼容后，在自建 Harbor 任务 Dockerfile 中预构建 `/opt/harbor-acp-venv` 锁定 `0.12.1` 解决。
   - **故障 2（Docker 容器代理拦截 `host-gateway`）**：容器运行时被宿主 Docker 注入 `HTTP_PROXY=http://host.docker.internal:7890` 与 `NO_PROXY=127.0.0.1,localhost,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16`，导致 `http://host-gateway:17429` 走代理返回 `HTTP 502`。改用落入 `NO_PROXY` 网段的宿主局域网地址 `POWERCONTEXT_BUB_BASE_URL=http://<HOST_LAN_IP>:17429` 后直连通过 `/health/ready`。

---

## 4. 路径 A：Harbor E2E 链路验收（Web 自动化采集 4 条任务）

### 4.1 任务假设、数据版本与样本选择规则

- **核心假设**：将 Web 自动化采集的站点改版决策、临时限流策略与登录态交接写入 PowerContext 独立 Scope 后，跨步骤探针能够准确召回目标片段并在无关查询时保持克制；但若仅通过追加式 `,powercontext.remember` 写入新旧两版规则而不执行旧记忆修订/停用，废弃选择器仍会污染 `PreparedContext`。
- **数据来源与固定版本**：
  - 源语料：[scraping-incidents.json](source/scraping-incidents.json)（`version: 1.0.0`，SHA-256 `185bbd500927...` 完整值记录于各清单 `provenance.revision`）。
  - 生成脚本：[build_tasks.py](scripts/build_tasks.py)。
- **样本选择规则**：全量入选 `category=web-scraping` 的 4 条样本，通过 `batch:web-scraping` 共享单个容器、按任务隔离 Scope，失败策略 `collect-all`。
- **运行配置**：
  - 测评入口：`uv run --project e2e/bub powercontext-e2e acceptance --manifest ../web-scraping-e2e/tasks --category web-scraping --failure-policy collect-all --output ../web-scraping-e2e/results/web-scraping-run`
  - PowerContext Server：`http://127.0.0.1:17429`（容器访问 `http://<HOST_LAN_IP>:17429`），SQLite 数据库，未配置生成/嵌入模型（纯 FTS5 检索）。
  - 执行适配：`bub`（`bub==0.4.2`，`bub-acp-server==0.0.2`，`execution.model=false`，`max_steps=10`，`max_tokens=4096`）。
  - 运行标识：`run_id = batch-web-scraping-0cb17563801c`，总运行时长 `5m05s`（含容器构建与 9 个 ACP 步骤）。

### 4.2 逐题结果（计划 4 / 完成 4 / 环境错误 0 / 跳过 0）

| 任务 ID | 场景类型 | 固定 Checksum（前 12 位） | 新增 Memory | `probe_coverage` | `forbidden_context_absent` | 原生 Harbor 奖励 | 最终验收 |
| --- | --- | --- | ---: | ---: | :---: | ---: | :---: |
| `web-scrape-selector-handoff` | 改版选择器交接 + 负探针 | `a4cc46bc4618` | 1 | 1.000 | PASS | 1.0 | **PASS** |
| `web-scrape-rate-limit-override` | 临时反爬限流 + 跨站隔离 | `7cc55b8785b4` | 1 | 1.000 | PASS | 1.0 | **PASS** |
| `web-scrape-login-session-handoff` | 登录态与接口交接 | `aed6b5582024` | 1 | 1.000 | PASS | 1.0 | **PASS** |
| `web-scrape-stale-selector-conflict` | 历史规则改版冲突（3 步） | `422665d6fcb5` | 2 | **0.000** | **FAIL** | **1.0** | **FAIL** |

> **指标口径核对（按 I8 第五节约定）**：本路径采用直接工具调用（`capture_events=false`、`require_checkpoint=false`），因此 `capture_coverage`、`groundedness` 与 `in_run_contexts` 阈值均为 `0`（实测 `0.0`、`0.0`、`0`），不代表采集/溯源失败，而反映该入口仅检验显式 `remember` 与 `probes` 召回契约；所有任务均通过 `task_provenance_matches`、`native_acp_evidence_recorded`、`scope_started_empty`、`expected_memory_recorded` 校验。

### 4.3 离线 Rescore 复核

对 1 条通过样本与 1 条失败样本离线执行 `powercontext-e2e rescore`（无容器、无服务端、无模型调用）：

- `web-scrape-selector-handoff`：退出码 `0`，离线断言字典与实时 `eval-report.json` **100% 一致**（证据：[rescore/web-scrape-selector-handoff/eval-report.json](results/rescore/web-scrape-selector-handoff/eval-report.json)）。
- `web-scrape-stale-selector-conflict`：退出码 `1`，离线断言字典与实时 `eval-report.json` **100% 一致**（证据：[rescore/web-scrape-stale-selector-conflict/eval-report.json](results/rescore/web-scrape-stale-selector-conflict/eval-report.json)）。同时确认 `replay.json` 中命中禁用词的探针正文按规范被脱敏为空串，仅保留 `forbidden_context_matched: true`，离线重评结果未漂移。

### 4.4 路径 A 成本与延迟范围

- **模型成本**：`$0.00`（`execution.model=false`，0 次生成/嵌入/评分调用）。
- **工程耗时**：批次端到端 wall-clock `5m05s`（含镜像构建、Bub 工具安装与 9 个 ACP 步骤执行）；离线 `rescore` < 1s。

---

## 5. 路径 B：配对模型对照实验（`query-only` vs `memory-fts`）

### 5.1 任务假设、数据版本与双臂配置

- **任务假设**：在固定模型、提示词与输出上限的前提下，通过 PowerContext 采集原始采集运维日志、经 `memory.flush()` 提取结构化记忆并以 FTS5 召回注入上下文（`memory-fts`），相比仅提供当前问题的基线（`query-only`），能够显著提升 Web 自动化采集交接、临时策略覆盖、改版冲突消解与未确认提案防护的任务通过率。
- **数据来源与样本选择规则**：
  - 源语料：[scraping-paired-eval.json](source/scraping-paired-eval.json)（`version: 1.0.0`，SHA-256 `288f875e7a248d50a01fdf68eca885116e779c0de84f219fbd5bd150811e8339`）。
  - 选择规则：6 题全量入选（`ws-001`～`ws-006`），覆盖交接、临时覆盖、认证交接、改版冲突、未确认提案、隐式合规约束 6 类典型场景，按 case 隔离独立 Scope。
- **对照组与实验组运行配置（仅改变上下文供给方式）**：

| 配置项 | 对照组 Control (`query-only`) | 实验组 Treatment (`memory-fts`) |
| --- | --- | --- |
| **测评入口** | `run_paired_eval.py run` | `run_paired_eval.py run` |
| **生成模型** | `opencode-go/deepseek-v4.1-flash`（`temperature=0.0`，`max_tokens=512`） | 同左（完全固定） |
| **独立评分模型** | `opencode-go/glm-5.3-flash`（`temperature=0.0`，`max_tokens=512`，二元 `0/1`） | 同左（`judge_independent=true`） |
| **数据库与隔离** | 无 | 独立 SQLite `state.sqlite3`，每题独立 Scope |
| **记忆提取与检索** | 无历史导入、无检索（`context_bytes=0`） | `source.capture` → `memory.flush(limit=1)`（`CODING` profile）→ `memory.search(mode="auto", top_k=5)`（SQLite FTS5，无 Embedding） |
| **单价表版本** | [prices.json](config/prices.json)（`local-gateway-v1-models-2026-12-12`） | 同左 |

### 5.2 四象限对照与逐题结果（计划 6 / 完成 6 / 错误 0 / 跳过 0）

**四象限汇总（避免仅看总分相减掩盖退步）**：
- 两组都成功（`both_pass`）：**0**（`[]`）
- 仅实验组成功（`only_treatment_pass`，新增成功）：**4**（`ws-001`, `ws-002`, `ws-004`, `ws-005`）
- 仅对照组成功（`only_control_pass`，新增失败/退步）：**0**（`[]`）
- 两组都失败（`both_fail`）：**2**（`ws-003`, `ws-006`）
- **净增成功数（`net_gain`）**：**+4**（完成样本质量与全部计划任务成功率均由 `0.00%` 提升至 `66.67%`）

| Case ID | 场景类型 | Control 得分 | Treatment 得分 | Treatment 召回条数 / 字节 | 对照结果 | 失败/通过核心归因 |
| --- | --- | :---: | :---: | :---: | --- | --- |
| `ws-001` | 改版选择器交接 | 0 | **1** | 1 / 297 B | 新增成功 | 准确提取并召回 `div.sku-card-v2[data-sku-id]` 与 `cursor_token`，明确标出 `.legacy-item-row` 已废弃 |
| `ws-002` | 大促临时限流覆盖 | 0 | **1** | 2 / 556 B | 新增成功 | 同时召回常态与临时覆盖两条记忆，生成阶段正确优先采用 `concurrency=1`、`jitter=3.5s`、`residential-pool-hz` |
| `ws-003` | 登录态与接口交接 | 0 | **0** | 1 / 167 B | 两组均失败 | **提取阶段丢细节**：`memory.flush()` 在 512 输出 token 处拆分记忆时遗漏了 `/auth/refresh` 每 15 分钟续期机制 |
| `ws-004` | 历史规则改版冲突 | 0 | **1** | 1 / 239 B | 新增成功 | 与路径 A 形成鲜明对比：LLM `flush()` 自动将 `ws-004-s1` 与 `ws-004-s2` 修订合并为单条记忆（双来源引用），回答正确 |
| `ws-005` | 未确认提案拦截 | 0 | **1** | 1 / 224 B | 新增成功 | 准确召回“待法务与运维审批”状态，明确拒绝立即部署 Playwright 方案 |
| `ws-006` | 隐式合规约束 | 0 | **0** | 2 / 421 B | 两组均失败 | **Agent 输出预算耗尽**：记忆提取与召回均正确（命中脱敏政策），但推理模型消耗满 `output_tokens=512` 导致最终正文为空串 |

- **离线 Replay 复核**：执行 `run_paired_eval.py replay` 返回 `{"replay": "ok", "net_gain": 4}`，重算 `summary.replay.json` 与 `paired-comparison.json` 零偏差。

### 5.3 延迟与成本边界

本报告严格区分**首次准备成本（历史导入与记忆提取）**、**查询期成本（检索与回答生成）**和**测评附加成本（独立 Judge 评分）**；因未配置 Embedding 模型，嵌入开销为 0（仅 SQLite FTS5）。

| 阶段 | Control (`query-only`) 耗时 / Token / 成本 | Treatment (`memory-fts`) 耗时 / Token / 成本 | 边界说明 |
| --- | --- | --- | --- |
| **首次准备：导入与提取** | `0 ms` / 0 tok / `$0.000000` | `45,283.15 ms` / 9 req (6,506 in, 2,566 out) / `$0.002516` | 一次导入后可服务多次后续查询 |
| **查询期：检索** | `0 ms` / 0 tok / `$0.000000` | `57.80 ms` / 0 tok / `$0.000000` | SQLite FTS5 本地毫秒级检索，不含 Embedding |
| **查询期：回答生成** | `34,701.90 ms` / 6 req (726 in, 1,821 out) / `$0.001202` | `22,942.75 ms` / 6 req (1,248 in, 1,230 out) / `$0.000925` | 有上下文后模型减少长篇拒答推理，查询期生成成本反而更低 |
| **测评附加：独立评分** | `11,052.25 ms` / 6 req (1,561 in, 467 out) / `$0.000468` | `10,739.19 ms` / 6 req (1,301 in, 311 out) / `$0.000351` | 仅离线评测产生，不进入生产单次请求成本 |
| **合计** | `45,754.15 ms` / **`$0.001669`** | `79,022.89 ms` / **`$0.003791`** | 按网关 `local-gateway-v1-models-2026-12-12` 单价核算 |

---

## 6. 成功案例与失败案例证据路径（全链路核查）

按照 I8 第二、六、七节的 `History -> Capture -> Memory -> Retrieval -> Agent action -> Task result` 链路，以下附可复查的原始磁盘证据路径：

### 6.1 成功案例证据路径

1. **路径 A（Harbor E2E）— `web-scrape-selector-handoff`**：
   - 清单与溯源：[web-scrape-selector-handoff.yaml](tasks/web-scrape-selector-handoff.yaml)
   - 运行回放与探针正文：[replay.json](results/web-scraping-run/batch-web-scraping/tasks/web-scrape-selector-handoff/replay.json)（确认写入 `mem_ent_753c8762d1664c3da69af7a93a1c88c4`，正探针 `status=ready` 命中 `div.sku-card-v2[data-sku-id]` 与 `cursor_token`，负探针 `unrelated-checkout-abstention` 返回 `status=empty`）
   - 实时与离线评分：[eval-report.json](results/web-scraping-run/batch-web-scraping/tasks/web-scrape-selector-handoff/eval-report.json) / [rescore eval-report.json](results/rescore/web-scrape-selector-handoff/eval-report.json)
2. **路径 B（配对模型对照）— `ws-004`（`mall-omega` 改版冲突消解）**：
   - 提取修订证据：[ingestion.json](results/paired-model-run/memory-fts/ingestion.json#L79-L100)（PowerContext 自动将两轮会话修订为 1 条 `mem_ent_28364cd4174345fe9095726aedb94e44`，同时引用 `ws-004-s1` 与 `ws-004-s2`）
   - 逐题观测与评分：[memory-fts/observations.jsonl](results/paired-model-run/memory-fts/observations.jsonl) vs [query-only/observations.jsonl](results/paired-model-run/query-only/observations.jsonl)

### 6.2 失败案例证据路径（覆盖三个不同失效环节）

1. **失效环节 `Memory -> Retrieval`（路径 A：`web-scrape-stale-selector-conflict`）**：
   - 现象：原生 Harbor 奖励 `1.0`（命令执行成功），`expected_memory_recorded` 通过，但 `forbidden_context_absent` 与 `recall_probes_supported` 均 **FAIL**（`probe_coverage=0.0`）。
   - 证据：[report.md](results/web-scraping-run/batch-web-scraping/tasks/web-scrape-stale-selector-conflict/report.md)、[replay.json](results/web-scraping-run/batch-web-scraping/tasks/web-scrape-stale-selector-conflict/replay.json)、[rescore eval-report.json](results/rescore/web-scrape-stale-selector-conflict/eval-report.json) 及原生执行轨迹 [trial.log](results/web-scraping-run/batch-web-scraping/harbor-jobs/batch-web-scraping-0cb17563801c/batch-web-scraping-c5bc5410f0d5__NjjcRib/trial.log)。
   - 根因：两步均用追加式 `,powercontext.remember`，旧条目 `mem_ent_f881a87fdb1f47e5a1f6a15bae39e23d`（含 `.legacy-price-box`、`page_num`）未被修订/停用，FTS 召回时与新条目一并进入 `PreparedContext`，直接触发禁用片段违约。
2. **失效环节 `Capture -> Memory`（路径 B：`ws-003`）**：
   - 证据：[ingestion.json](results/paired-model-run/memory-fts/ingestion.json#L51-L78)、[memory-fts/observations.jsonl](results/paired-model-run/memory-fts/observations.jsonl)。
   - 根因：`memory.flush()` 在提取 `ws-003-s1` 时 `output_tokens` 触及 `512`，仅保留了 `/api/v2/catalog`、`X-Tenant-Id` 与禁止明文缓存密码，遗漏了 `HttpOnly session cookies refreshed every 15 minutes via /auth/refresh`，导致生成阶段如实回答“未提供续期机制”而失分。
3. **失效环节 `Agent action`（路径 B：`ws-006`）**：
   - 证据：[ingestion.json](results/paired-model-run/memory-fts/ingestion.json#L122-L149)、[memory-fts/summary.md](results/paired-model-run/memory-fts/summary.md)。
   - 根因：历史脱敏约束完整提取并成功召回（`hits=2`，`421 B`），但推理模型 `deepseek-v4.1-flash` 在 `max_tokens=512` 限制下把全部输出配额用在了内部推理，未输出最终答案正文（`generated_answer=""`）。

---

## 7. 下一轮迭代计划与预期影响指标

针对上述 3 类经实测证据定位的根因，下一轮实验将按单一变量原则依次验证三项改动（并新建独立 `run_id`，保留本轮结果作为基线）：

| 迭代序号 | 准备改变什么 | 对应实测失败案例 | 预期影响的指标 |
| --- | --- | --- | --- |
| **迭代 1** | 在 Web 采集 Harbor E2E 中将规则更新路径由追加式 `,powercontext.remember` 切换为“事件采集 + `checkpoint` 触发 LLM 提取/修订（或显式 revise/停用旧条目）” | `web-scrape-stale-selector-conflict` | `forbidden_context_absent` 由 FAIL → PASS，`probe_coverage` 由 `0.0` 提升至 `1.0`，批次验收通过率由 3/4 提升至 4/4 |
| **迭代 2** | 放宽 `memory.flush()` 提取与生成阶段的 `max_tokens`（如由 `512` 提升至 `2048`，或为推理模型显式设置较低 `reasoning_effort`）并在 `run_paired_eval.py` 中对空响应显式分类为 `empty_generation_budget_exhausted` 而非静默送评 | `ws-003`、`ws-006` | `ws-003` 提取完整性（记忆召回覆盖 `/auth/refresh`）提升、`ws-006` 空答率降为 0，`memory-fts` 6 题通过率预期由 `4/6 (66.67%)` 提升至 `6/6 (100%)` |
| **迭代 3** | 启动本地 Embedding 服务（`text-embedding-bge-m3`），在相同样本上新增 `memory-hybrid`（向量 + FTS）与 `memory-source`（原文回溯）分组，并与本轮 `memory-fts` 配对比较 | 隐式约束与同义改写查询（扩展 `ws-006` 类低词面重叠样本） | 检索证据召回率（`evidence_recall`）与同义查询 `probe_coverage`，同时对比新增嵌入成本与延迟开销 |
