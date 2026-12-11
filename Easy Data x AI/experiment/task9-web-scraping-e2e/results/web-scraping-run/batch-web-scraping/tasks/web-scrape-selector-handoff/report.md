# PowerContext end-to-end evaluation

- Workload: `web-scrape-selector-handoff`
- Execution adapter: `bub`
- Harbor dataset: `../web-scraping-e2e/harbor-tasks`
- Collection status: `completed`
- Native task outcome: `passed` (diagnostic only)

## Harbor reward

- `reward`: `1.0`

## Evaluation

```text
web-scrape-selector-handoff
  [PASS] collection_completed
  [PASS] task_provenance_matches — Expected 'a4cc46bc461836cad83b6919dc5ab348b8535fb7f5acf3802b33f39d6bc5beb7'; observed 'a4cc46bc461836cad83b6919dc5ab348b8535fb7f5acf3802b33f39d6bc5beb7'.
  [PASS] native_acp_evidence_recorded — All required native ACP artifacts were recorded.
  [PASS] resolved_instructions_recorded — Resolved 2 instructions from 2 ACP summaries.
  [PASS] capture_coverage_accepted — Observed 0.000; required 0.000.
  [PASS] memory_created_during_run — Created 1 Memory entries and completed 0 checkpoints.
  [PASS] memory_grounded — Observed 0.000; required 0.000.
  [PASS] recall_probes_supported — Observed 1.000; required 1.000.
  [PASS] memory_recalled_during_run — Observed 0; required 0.
  [PASS] scope_started_empty — Scope started with 0 Memory entries.
  [PASS] expected_memory_recorded — Expected Memory fragments: ['div.sku-card-v2[data-sku-id]', 'cursor_token'].
  [PASS] forbidden_context_absent — No forbidden context matched.
  [SCORE] capture_coverage: 0.0
  [SCORE] groundedness: 0.0
  [SCORE] probe_coverage: 1.0
  [SCORE] harbor_reward_reward: 1.0
  [LABEL] task_outcome: passed
```
