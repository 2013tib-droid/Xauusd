# Phase 05C-R5 remediation

Baseline is R4 commit `1e0516822102aa7d7aa4e8b513e2d4110bfe97be`. The binding
scope is the Phase 05C-R4 Independent Delta QA report. Candidate branch is
`codex/phase-05c-r5-capture-isolation`. The workflow binds evidence to the
candidate commit checked out by GitHub Actions.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| H1 Capture failure isolation | FIXED | One bounded shared session fail-stop prevents recovery cooldown from interrupting an operating collector. The 91-second reproduction and independent stale-capture regression exercise the two paths. |
| H2 Configuration and capacity | FIXED | A 250 ms poll is refused before connection. The 1 Hz synthetic operating envelope has positive recovery capacity. Durable state and observable warnings record overload until a bounded stop. |
| H3 Durable attestation policy | FIXED | An existing handle cannot ingest after enabling the durable policy, even with a fresh checkpoint. Verified attestation atomically claims a writer epoch. Handoff, concurrent activation, rollback, restart and replay are covered. |
| M1 SDK latency | FIXED | The supervisor separates request dispatch, SDK execution, serialization, IPC and scheduling and records commit duration separately. Deadline events capture available child progress even when the reply misses the deadline. The old 150 ms recovery deadline is retained. |
| M2 Malformed SDK payload | FIXED | A receipt four seconds ahead fails as `SDK_INVALID_PAYLOAD`. Reversed receipt order and unsupported clock claims are contained. Parent-observed clock faults continue to latch durably. |

The 400-interval blocked run committed five R4 foreground batches and
reproduced a 54.885 s maximum gap. In the R5 reproduction the collector
failed closed after the first recovery timeout, with no worker restart.
The 5,000-cycle quarter-second simulation reproduced zero recovery attempts,
1,024 active intervals and 345 deferred on R4. R5 rejected the setting
before a terminal connection. The repeat of the two-handle publication
assertion failed on R4 and passed on R5 with the original call sequence.

The dispositions cover the R5 implementation and synthetic evidence. The
MT5 terminal remains shared within the fallback session and successful
foreground capture is not guaranteed after a loss of that session. See
the architecture and pilot safety reports for the operating bounds and
separate authorization gates.
