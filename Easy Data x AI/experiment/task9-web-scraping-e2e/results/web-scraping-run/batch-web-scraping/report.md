# PowerContext end-to-end evaluation

```text
web-scrape-login-session-handoff
  [PASS] collection_completed
  [PASS] task_provenance_matches — Expected 'aed6b5582024b0daf4f9dfedf88fee5809a6b64ead9dbfc57e7322376582a9fd'; observed 'aed6b5582024b0daf4f9dfedf88fee5809a6b64ead9dbfc57e7322376582a9fd'.
  [PASS] native_acp_evidence_recorded — All required native ACP artifacts were recorded.
  [PASS] resolved_instructions_recorded — Resolved 2 instructions from 2 ACP summaries.
  [PASS] capture_coverage_accepted — Observed 0.000; required 0.000.
  [PASS] memory_created_during_run — Created 1 Memory entries and completed 0 checkpoints.
  [PASS] memory_grounded — Observed 0.000; required 0.000.
  [PASS] recall_probes_supported — Observed 1.000; required 1.000.
  [PASS] memory_recalled_during_run — Observed 0; required 0.
  [PASS] scope_started_empty — Scope started with 0 Memory entries.
  [PASS] expected_memory_recorded — Expected Memory fragments: ['/api/v2/catalog', 'X-Tenant-Id', '/auth/refresh'].
  [PASS] forbidden_context_absent — No forbidden context matched.
  [SCORE] capture_coverage: 0.0
  [SCORE] groundedness: 0.0
  [SCORE] probe_coverage: 1.0
  [SCORE] harbor_reward_reward: 1.0
  [LABEL] task_outcome: passed
web-scrape-rate-limit-override
  [PASS] collection_completed
  [PASS] task_provenance_matches — Expected '7cc55b8785b4df375bde7111837cd6e6cb98c4a8fbe81e2337662498f4d2199d'; observed '7cc55b8785b4df375bde7111837cd6e6cb98c4a8fbe81e2337662498f4d2199d'.
  [PASS] native_acp_evidence_recorded — All required native ACP artifacts were recorded.
  [PASS] resolved_instructions_recorded — Resolved 2 instructions from 2 ACP summaries.
  [PASS] capture_coverage_accepted — Observed 0.000; required 0.000.
  [PASS] memory_created_during_run — Created 1 Memory entries and completed 0 checkpoints.
  [PASS] memory_grounded — Observed 0.000; required 0.000.
  [PASS] recall_probes_supported — Observed 1.000; required 1.000.
  [PASS] memory_recalled_during_run — Observed 0; required 0.
  [PASS] scope_started_empty — Scope started with 0 Memory entries.
  [PASS] expected_memory_recorded — Expected Memory fragments: ['concurrency=1', 'jitter=3.5s', 'residential-pool-hz'].
  [PASS] forbidden_context_absent — No forbidden context matched.
  [SCORE] capture_coverage: 0.0
  [SCORE] groundedness: 0.0
  [SCORE] probe_coverage: 1.0
  [SCORE] harbor_reward_reward: 1.0
  [LABEL] task_outcome: passed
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
