# Phase 05C-R4 remediation

Repository `2013tib-droid/Xauusd`, GitHub ID `1321796175`. Independent QA commit
`99f2b6b86503b030a245a0f89fafa3db34a33ce2` has sole parent
`0bcc8e0b2422cce642563644fcc24df8ac2c3e3c`. The diff between them adds five reports,
the independent test file and the storage probe. The candidate source is
identical at both revisions. The archived R3 GitHub Actions run
`47127018522` reported success at the pinned R3 candidate. Its JUnit details
are recorded in the independent gate matrix.

R4 is based on the independent QA commit. The R4 freeze guard checks ancestry,
protected paths and the AST of every independent test body. The QA reports
and storage probe are preserved byte for byte.

| Finding | Reproduction and cause | R4 change and verification |
| --- | --- | --- |
| IQA-R3-01 | 130 ms spawned SDK reads and 30 ms recovery commits yielded three successful requests followed by one false timeout for each of four worker generations. Residual cycle time truncated the fourth SDK deadline. | Reserve the full 150 ms request deadline, 40 ms minimum write/scheduling headroom, and a larger reserve after slow commits. Stop admitting recovery when the remaining cycle allowance cannot cover the reserve. Preserve due time and attempt counts on deferral. Fixed-rate polling charges work to cadence. The original strict test now passes. The 600-cycle timed test recorded zero overdue first retries. |
| IQA-R3-02 | Four failures accumulated for the life of the supervisor despite successful reads between them. | Use a monotonic 60-second rolling window with exponential backoff. Spawn does not reset history. Clustered failures suppress spawns, and aging restores capacity. A synthetic process crash test exercises isolated crashes, a cluster and post-cooldown reads. |
| IQA-R3-03 | A host-derived ISO string and caller-written label could authorize a wall clock one hour ahead. | The pilot acquires a direct TLS HTTP Date observation in-process. It validates latency, freshness, an accepted-time lower bound, challenge uniqueness and wall/reference agreement. Synthetic tests exercise mismatched, stale, future and malformed evidence. Endpoint time quality and target Windows connectivity require independent qualification. |
| IQA-R3-04 | The 500 ms sleep step and successive 1.5 s forward steps passed the R3 poll-local threshold. | A single supervisor clock anchor spans sleeps and reconnects. A 250 ms negative offset and a 2 s positive offset threshold apply to both adjacent and anchored samples. Journal publication stops and a committed fault survives restart. Gradual drift, sleep steps, reconnect and replacement have synthetic coverage. |
| IQA-R3-05 | Shutdown advanced the recovery attempt count from 0 to 1. | Treat cancellation as global. Skip recording attempts with an uncommitted/cancelled SDK result and exclude shutdown from the worker failure window. The original strict test passes. |
| IQA-R3-06 | A malformed two-tuple raised `ValueError`. Unknown reply status returned successfully. | Enforce bounded frames, tuple shape, token, status and error bounds. Validate SDK result structure in the supervised adapter before returning it to capture. Malformed transport replaces the worker. Both original strict tests pass. The local IPC channel still trusts the child for deserialization. |
| IQA-R3-07 | The unchanged probe reproduces sustained SQLite growth and approximately 4.2 MB WAL. R3 had no disk admission check. | Check database, WAL, SHM and volume free bytes on capture admission; reserve working space for writes and separately check replay staging headroom. Two cap/space tests show the collector stops before connecting. External writers or storage faults can still cause SQLite errors between checks. |
| IQA-R3-08 | Reopening without a supervised adapter bypassed attestation at R3. | The public pilot collector always acquires the external reference. Pilot journals persist the policy and gate batch, recovery and reconciliation writes on current-session attestation. The synthetic test entry has no external reference access. Replay remains a deterministic reconstruction path. |
| IQA-R3-09 | The pilot-equivalent collector waited on a clock latch, with a single warning. | The pilot exits on unresolved clock trust, reports budget deferral or deferred backlog, logs suppression of worker spawns and surfaces size, WAL, free-space and stop metrics. Stored backlog remains eligible and inspectable. |
| IQA-R3-10 | The R3 batch CLI accepted LIVE accounts. Windows containment was inspection-only. | The CLI and public pilot collector require demo, and MT5's account and trading-disable checks remain in force. The operator procedure documents Job Object side effects and the native verification gate. |

The workload report separates measured SQLite and worker runs from model
projections. Independent Delta QA remains the next approval boundary.
