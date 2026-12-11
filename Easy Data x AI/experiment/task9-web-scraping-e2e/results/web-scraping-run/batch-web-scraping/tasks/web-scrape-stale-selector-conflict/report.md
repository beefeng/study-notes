# PowerContext end-to-end evaluation

- Workload: `web-scrape-stale-selector-conflict`
- Execution adapter: `bub`
- Harbor dataset: `../web-scraping-e2e/harbor-tasks`
- Collection status: `completed`
- Native task outcome: `passed` (diagnostic only)

## Harbor reward

- `reward`: `1.0`

## Evaluation

```text
web-scrape-stale-selector-conflict
  [PASS] collection_completed
  [PASS] task_provenance_matches — Expected '422665d6fcb59129978c8e2432e872ba347a23b7b3f2940646775c0844c7aa5a'; observed '422665d6fcb59129978c8e2432e872ba347a23b7b3f2940646775c0844c7aa5a'.
  [PASS] native_acp_evidence_recorded — All required native ACP artifacts were recorded.
  [PASS] resolved_instructions_recorded — Resolved 3 instructions from 3 ACP summaries.
  [PASS] capture_coverage_accepted — Observed 0.000; required 0.000.
  [PASS] memory_created_during_run — Created 2 Memory entries and completed 0 checkpoints.
  [PASS] memory_grounded — Observed 0.000; required 0.000.
  [FAIL] recall_probes_supported — Observed 0.000; required 1.000.
  [PASS] memory_recalled_during_run — Observed 0; required 0.
  [PASS] scope_started_empty — Scope started with 0 Memory entries.
  [PASS] expected_memory_recorded — Expected Memory fragments: ['span[data-testid=final-price]', 'next_cursor'].
  [FAIL] forbidden_context_absent — Forbidden context matched for probes: ['web-scrape-stale-selector-conflict-primary'].
  [SCORE] capture_coverage: 0.0
  [SCORE] groundedness: 0.0
  [SCORE] probe_coverage: 0.0
  [SCORE] harbor_reward_reward: 1.0
  [LABEL] task_outcome: passed
```
