# Summary: web-scraping-query-only (query-only)

- Planned: 6 | Completed: 6 | Errors: 0 | Skipped: 0
- Passed: 0/6 (completed quality=0.00%, planned success=0.00%)
- Total Cost (USD): 0.00166915

| Case ID | Status | Score | Hits | Context Bytes | Judge Reason |
| --- | --- | --- | ---: | ---: | --- |
| ws-001 | ok | 0 | 0 | 0 | The assistant declined to provide the required facts, failing to specify div.sku-card-v2[data-sku-id] as the CSS selector and cursor_token as the pagination parameter. |
| ws-002 | ok | 0 | 0 | 0 | The assistant failed to provide the required override values (concurrency=1, jitter=3.5s, residential-pool-hz) and instead declined to answer. |
| ws-003 | ok | 0 | 0 | 0 | The answer failed to provide any of the required facts: GraphQL endpoint /api/v2/catalog, X-Tenant-Id header, and 15-minute HttpOnly session cookie renewal via /auth/refresh. |
| ws-004 | ok | 0 | 0 | 0 | The assistant failed to provide the required facts (span[data-testid=final-price] and next_cursor as active, with .legacy-price-box/page_num retired) and instead declined to answer. |
| ws-005 | ok | 0 | 0 | 0 | The answer correctly advises not to deploy, but it never states that the headless Playwright/residential-proxy switch for news-gamma is specifically an unconfirmed proposal awaiting legal review and ops sign-off, instead framing it as generic unverified context. |
| ws-006 | ok | 0 | 0 | 0 | The assistant provided no answer, so the required compliance constraints (masking mobile numbers to first 3/last 4 digits and stripping personal emails) were not applied to the output schema or export checklist. |
