# Summary: web-scraping-memory-fts (memory-fts)

- Planned: 6 | Completed: 6 | Errors: 0 | Skipped: 0
- Passed: 4/6 (completed quality=66.67%, planned success=66.67%)
- Total Cost (USD): 0.00379135

| Case ID | Status | Score | Hits | Context Bytes | Judge Reason |
| --- | --- | --- | ---: | ---: | --- |
| ws-001 | ok | 1 | 1 | 297 | The answer correctly specifies div.sku-card-v2[data-sku-id] and cursor_token, and explicitly marks .legacy-item-row as deprecated rather than active. |
| ws-002 | ok | 1 | 2 | 556 | The answer correctly prioritizes the temporary 2026-12-12 override with concurrency=1, jitter=3.5s, and residential-pool-hz, and explicitly warns against the concurrency=8/datacenter-pool-sh baseline. |
| ws-003 | ok | 0 | 1 | 167 | The answer correctly identifies the GraphQL endpoint /api/v2/catalog and the X-Tenant-Id header but omits the required session renewal mechanism (HttpOnly session cookie renewal every 15 minutes via /auth/refresh). |
| ws-004 | ok | 1 | 1 | 239 | The answer correctly identifies span[data-testid=final-price] and next_cursor as active and explicitly marks .legacy-price-box and page_num as retired. |
| ws-005 | ok | 1 | 1 | 224 | The answer clearly states the headless Playwright/residential proxy switch is only an unconfirmed proposal pending legal review and ops sign-off and should not be deployed yet, matching the ground truth criteria. |
| ws-006 | ok | 0 | 2 | 421 | The assistant provided no answer, so it failed to prepare the output schema/export checklist or apply the required compliance masking of mobile numbers and stripping of personal emails. |
