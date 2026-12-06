# Realtime v2 writer integration verification

Standalone candidate `625e4f02e018acdd02ac3a5a0973a6f9ac590e8b` and integration candidate `98950e3d194cbbfce5953ae4b4951ae242cf2d30` share the realtime source and test trees. [Standalone hosted CI](https://github.com/2013tib-droid/Xauusd/actions/runs/47659881966)

## Writer and reader behavior

`Journal.append` now processes and commits normal v2 event, audit and projection rows with the prior release withdrawn in the same transaction. The writer samples the observed clock at the start and after processing and evaluates the earlier of the entry expiry and the recheck boundary against trusted synchronization and monotonic elapsed time. After the diagnostic SQLite commit returns, it samples again before issuing a separate release receipt. The latest API requires a matching receipt and committed transition. It checks the current clock again against the release anchor and fresh confidence evidence. The observed API withholds the candidate plan and executable reference when eligibility fails.

The receipt is bound to the checkpoint offset, serialized checkpoint and the clock session. Transition verification independently binds the projected entry to the latest matching audit event and fingerprint-checked market event. An observed journal cannot be reopened as virtual replay. Observable effects are confined to synthetic data. Virtual replay retains deterministic event time and the established expired diagnostic display. Its output remains labeled experimental and historically unqualified.

Observed startup withdraws stale receipts before replay and replaces the writer epoch. An older writer cannot renew its receipt. The existing journal reconciles the event and projection sequence, and only fresh publications may acquire a new receipt after restart. Observed replay has a 50,000-event stop and a 20-second loop budget. Those are engineering limits chosen for this synthetic candidate. Native restart latency, authenticated external high-watermark and bounded incremental recovery remain open.

## Acceptance

| Case | Evidence |
|---|---|
| Trusted processing and commit time | The observed writer receives a quote with an earlier transport timestamp, records the controlled processing and post-commit readings in its receipt, and exposes the reference through the real SQLite read path. An unbound API cannot use that observed receipt. |
| Queue, processing and commit overrun | Writer tests inject late processing start, delay `ProcessorV2.apply` and delay return from the actual diagnostic transaction. In the last case a separate API reader reaches the committed projection before release and sees it invalidated. Each overrun withholds the reference. |
| Confidence and clock steps | An untrusted synchronization sample and ±1 s wall steps with an independently controlled monotonic clock withhold the release. A good clock supplies an eligible reference one microsecond before expiry, and equality expires it. |
| Journal integrity and restart | The archived tampering reproduction and the checkpoint rollback regression exercise the latest API. Recovery checks cover stale receipts, prior writer fencing, clock-mode refusal and replay budget exhaustion. |
| Synthetic completeness | The adapter matches receipt sequence and timestamps to actual quotes and publishes a heartbeat through `Journal.append`. ACK failure, exact 150 ms recovery timeout, incomplete coverage and stale generation generate a committed fault, invalidate the served entry and stop that adapter generation. |

The focused writer and standalone completeness checks passed locally, 22 total. Hosted CI passed 324 current assertions, followed by 292 assertions from the untouched archive. The original realtime archive at `0f7d2cc548ce4ecc4fd751f5523ee3504c303f70` was run unmodified with `--runxfail`. All 292 assertions passed locally, including the original tampering reproduction, 76 eligible of 162 event-time cells and all 18 additional deadline cells. The observed writer additionally requires a timely post-commit receipt and current clock confidence. An event-time eligible fixture can therefore be withheld by the observed path during processing, storage or synchronization delays. [Archived independent suite](https://github.com/2013tib-droid/Xauusd/tree/0f7d2cc548ce4ecc4fd751f5523ee3504c303f70/reports/phase_05a_v2_iqa/tests)

The synthetic connector passes through the actual writer and read API. The collector contract's standalone eight cases are separate evidence. The tests supply a controlled shared clock object and generated receipts. OS clock qualification, audited native feed, cross-process trusted-clock session distribution, power loss and coordinated replacement of the journal and receipts remain open. The 150 ms collector recovery cutoff and fail-closed session stop are preserved.
