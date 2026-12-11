# Paired Comparison: Control (`query-only`) vs Treatment (`memory-fts`)

- Planned: 6
- Both Pass: 0 ([])
- Only Treatment Pass (新增成功): 4 (['ws-001', 'ws-002', 'ws-004', 'ws-005'])
- Only Control Pass (新增失败/退步): 0 ([])
- Both Fail: 2 (['ws-003', 'ws-006'])
- Net Gain (净增成功数): +4

| Case ID | Control (`query-only`) | Treatment (`memory-fts`) | Outcome |
| --- | :---: | :---: | --- |
| ws-001 | 0 | 1 | only_treatment_pass |
| ws-002 | 0 | 1 | only_treatment_pass |
| ws-003 | 0 | 0 | both_fail |
| ws-004 | 0 | 1 | only_treatment_pass |
| ws-005 | 0 | 1 | only_treatment_pass |
| ws-006 | 0 | 0 | both_fail |
