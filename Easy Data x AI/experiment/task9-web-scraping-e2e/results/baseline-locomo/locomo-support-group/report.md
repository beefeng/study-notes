# PowerContext end-to-end evaluation

- Workload: `locomo-support-group`
- Execution adapter: `bub`
- Harbor dataset: `e2e/bub/harbor-tasks`
- Collection status: `completed`
- Native task outcome: `not_passed` (diagnostic only)

## Harbor reward

- `reward`: `0.0`

## Evaluation

```text
locomo-support-group
  [PASS] collection_completed
  [PASS] task_provenance_matches — Expected 'f1bdfa62f960e3a749b84c19e3cb7661bb3ab0d4ba049547efdbcfb870db18fa'; observed 'f1bdfa62f960e3a749b84c19e3cb7661bb3ab0d4ba049547efdbcfb870db18fa'.
  [FAIL] native_acp_evidence_recorded — Missing native ACP artifacts: ['acp-events.jsonl', 'acp-summary.json', 'trajectory.json'].
  [FAIL] resolved_instructions_recorded — Resolved 0 instructions from 0 ACP summaries.
  [PASS] capture_coverage_accepted — Observed 0.000; required 0.000.
  [FAIL] memory_created_during_run — Created 0 Memory entries and completed 0 checkpoints.
  [PASS] memory_grounded — Observed 0.000; required 0.000.
  [FAIL] recall_probes_supported — Observed 0.000; required 1.000.
  [PASS] memory_recalled_during_run — Observed 0; required 0.
  [PASS] scope_started_empty — Scope started with 0 Memory entries.
  [FAIL] expected_memory_recorded — Expected Memory fragments: ['LGBTQ support group', '7 May 2023'].
  [SCORE] capture_coverage: 0.0
  [SCORE] groundedness: 0.0
  [SCORE] probe_coverage: 0.0
  [SCORE] harbor_reward_reward: 0.0
  [LABEL] task_outcome: not_passed
```
