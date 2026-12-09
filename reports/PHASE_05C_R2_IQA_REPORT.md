# Phase 05C-R2 delta independent quantitative QA

**Overall engineering verdict: FAIL.** The candidate can resume scan advancement on a wall clock it just rejected. Recovery can retry one interval indefinitely on clock faults, and its default service rate cannot sustain its scheduled work. These are engineering blockers even with all batch data isolated from execution. A separately authorized diagnostic-only live market-data pilot is unsuitable until these blockers are resolved and independently retested.

| Finding | Resolution | Independent result |
| --- | --- | --- |
| IQA-01 | VERIFIED RESOLVED | Both candle boundaries preserve side-specific uncertainty. Late corrections preserve the ambiguous values and leave published candles immutable. |
| IQA-02 | PARTIALLY RESOLVED | The original 500 ms regression and the exercised within-attempt regressions fail closed. A persistent forward step is accepted on the next reconnect after detection. |
| IQA-03 | VERIFIED RESOLVED | Linux process death no longer exposes a partial final database. Publication, validation and replacement checks exercised against local SQLite and filesystem semantics. |
| IQA-04 | PARTIALLY RESOLVED | Scan and unverified coverage are distinct and transactional. Recovery capacity and failure handling fail the engineering gate. Actual provider tick completeness is unverified. |

## Provenance and protected scope

GitHub identified repository `2013tib-droid/Xauusd` as ID `1321796175`. The HTTPS origin is `https://github.com/2013tib-droid/Xauusd.git`. Git confirmed the remediation ref `origin/codex/phase-05c-r2-market-data-integrity` at `657f78d873df91be4016ef9df338a4176475be8e`. Its sole parent is `fbe4252777305d3a1022fd9d36fb57ead9a6a0b6`, whose sole parent is the failed candidate `74648128f17e15bd7afa704b7f4a94dda088f5ed`. The original QA layer added four reports and its independent test file. The remediation diff contains 14 paths with 1,192 insertions and 67 deletions. Its six modifications are the three scoped Python implementation files, the independent QA test file and the two Phase 05C documents. Its eight additions are five remediation reports, the remediation tests, workflow and freeze guard. The hosted commit file list matches the local Git diff, and all paths match the allowlist. The original QA reports remain byte-identical.

The independent test file differs by precisely the deletion of the three strict xfail decorators. The assertions and surrounding bodies are unchanged. Each assertion independently failed on the original implementation and passed at the remediation SHA. Removing those three decorators is justified for their specific fixtures.

The candidate and inherited freeze guards pass when run at their intended revisions. The code and tracked assets for the approved engine, strategy, historical baseline, data qualification, synthetic execution journal and eligibility policy are outside the remediation diff. The inherited cross-schema rejection test exercises the dashboard and execution journal consumers with a batch database. Batch health and candle quality expose zero qualification and execution flags. Capture, corrections and recovered observations remain diagnostic. The R2 workflow targets the remediation branch on push. Its allowlist is a candidate freeze check and excludes post-candidate independent reports and tests.

GitHub recorded a successful push workflow and matching artifact head for run 47116948264. Independent QA downloaded artifact 15727690327, verified ZIP SHA-256 `6f2e00881001598841d4f4417e3cf1de91f498996703c6198d7cc0a722152832` against GitHub metadata, and parsed the hosted JUnit. It contains 786 test cases, 0 failures, 0 errors and 0 skips, including 25 independent and 19 remediation cases. GitHub also reports success for baseline checks, regression, dashboard browser tests and artifact upload. [GitHub Actions run](https://github.com/2013tib-droid/Xauusd/actions/runs/47116948264)

## Ordering and temporal integrity

The adapter deduplicates full fingerprints per reply and normalizes order. The journal keeps each distinct fingerprint and the largest count seen in any one reply. A synthetic count sequence of 2, 1, 3 and 2 retains 3 for that fingerprint. That is maximum observed duplicate multiplicity. Actual number of market events remains unknown. The architecture documents that identical rows may be repeat reports or distinct events.

At the same-millisecond open, the independent oracle requires indeterminate bid and definite ask. At the same-millisecond close it requires definite bid and indeterminate ask. Both original and reversed terminal order satisfy the oracle. The clean candle path suppresses ambiguous publication and records the affected sides. The late-correction path uses the same cohort rules and retains null endpoints and ambiguity evidence beside the unchanged published candle. Full-field sorting supplies repeatable calculation, and replay of equivalent normalized observations preserves the logical projections. Arrival order and later evidence can affect the input and correction history.

The 500 ms first-page regression reproduces on the failed implementation. On the candidate, clock samples reject backward UTC and monotonic changes and excess wall-to-monotonic divergence. The regression suite exercises subdivision, a post-receipt pre-decision regression, and restart behind the accepted timestamp. Rejected reads preserve the prior cursor and accepted timestamp, writing incomplete coverage evidence when a request range exists.

The reconnect test exposes a separate forward-step failure. A synthetic one-hour step occurs immediately before publication with monotonic time fixed. The attempt records `CLOCK_SKEW`. The catch path clears `previous_clock` and reconnects. The same bad UTC plateau serves as the new anchor and passes the persisted lower-bound test. The next empty read advances cursor from T+5 s to T+35 s and accepted time from T+7 s to T+3,608 s. The range remains unverified and the reconnect quarantine applies. The bad accepted time can then impede normal capture when wall time corrects. At process restart only a persisted lower bound is available, so elapsed downtime and a forward clock step are indistinguishable without additional time evidence.

The SDK call and its account guards run synchronously. A fake terminal remained inside the call after the synthetic monotonic clock exceeded the ten-second budget. Only after release did the adapter return `PAGE_TIMEOUT`. There is no demonstrated interrupt or process watchdog. The call can stall capture, recovery and graceful shutdown indefinitely. The remediation coverage report documents the deadline limitation. The deployment guide provides no exercised containment or forced-stop recovery procedure for a wedged SDK. Native Windows/MT5 blocking behavior was outside this audit.

## Replay publication

On the original implementation, termination after the first replay transaction exposed the final database with cursor T+5 s against a source cursor of T+10 s. The same test at R2 leaves the final name absent. Additional tests exercise termination before final publication, staging cleanup by the documented manual procedure, integrity validation failure, output replacement failure, SQLite lock contention, concurrent no-clobber writers, exclusive destination locking, disk-full injection and logical replay equality. A committed source WAL snapshot contributes to a standalone DELETE-mode output. Live destination sidecars prevent replacement. Staging left after a hard kill is excluded from supported batch paths and requires operator cleanup.

Replay reconstructs the input snapshot with count, last ID and state checks, runs SQLite integrity validation, stamps completion and finalizes WAL before file synchronization. On Linux the hard-link no-clobber and rename replacement operations provide atomic visibility on the tested local filesystem. An injected directory sync error confirms that a complete replacement can already be visible when the call reports failure. SQLite atomic state changes and normal POSIX synchronization were exercised. Persistence across a system crash, actual power loss, volatile storage caches and Windows replacement behavior remain unverified. Windows may reject replacement while the destination handle is open, including the lock held by the publisher. The deployment material appropriately calls for separate qualification.

## Coverage and recovery

**A. Coverage-state engineering: FAIL.** Each accepted leaf records requested bounds, observed bounds and counts. Empty and persistently silent replies never gain a completeness claim, even after retry exhaustion. Overlapping and adjacent intervals persist as separate entries. Exact repeated ranges deduplicate. The bounded test verifies restart after exhaustion and continued unverified status. Failed commits leave coverage and cursor consistent, and a competing capture transaction invalidates a stale recovery checkpoint. Successful backfill beyond overlap records quarantined evidence and seals no candles.

Three attempts apply to completed recovery outcomes. A clock fault bypasses that transaction and records a generic fault. The work item retains its original priority and attempt count. Five consecutive faults on one eligible interval kept later eligible intervals untouched. Other adapter errors can consume an attempt, and those paths were independently exercised.

By default one successful scan per poll can add one range with three eventual attempts, while one retry per poll provides at most one unit of service. Subdivision and distinct rejection ranges can add work. At 600 synthetic one-second polls, pending attempt-count buckets were 291, 155 and 77, with 77 exhausted. Of the 291 never tried, 231 were already due. A no-I/O 30-day schedule model matching those SQLite counts produced 2,592,000 intervals, 2,175,456 pending and 416,544 exhausted. It left 1,182,712 first attempts overdue. This is an optimistic service model with zero SDK latency, one leaf per scan and empty replies. It establishes that backlog and recovery latency grow with duration under sustained successful scans. It is a capacity scenario, with no assertion of continuous market activity.

The SQLite database grew from 245,760 bytes at 300 polls to 425,984 bytes at 600 polls. The observed incremental slope implies about 1.56 GB over 30 days for this empty-reply workload alone. WAL and tick payloads are additional. The evidence tables grow linearly in committed polls and leaf records, excluding variable-sized tick payloads. Interval updates maintain SQLite B-tree indexes. The partial due-time index avoids a full sort on each poll. Lookup can still walk due entries that fail the overlap test and, in the worst case, scan the due portion of the pending queue. No overall pending or storage bound is enforced. An append-only record can be retained independently of scheduling state. The recovery design needs an explicit stable admission/service policy and durable handling of rejected work without sacrificing unresolved evidence.

**B. Actual provider tick completeness: NOT VERIFIED.** Stable silent omissions are observationally indistinguishable from a full reply under the available interface. The independent fixture omitted the same tick on every response and all recovery attempts. The interval stayed unresolved even though the suspected-truncation flag stayed false. Live broker agreement, native ask validation, Windows deployment readiness, historical strategy validation, profitability and Owner UAT were outside the verified evidence.

## Individual verdicts

| Gate | Verdict |
| --- | --- |
| Tick ingestion engineering | PASS WITH LIMITATIONS for observation preservation and ordering. Provider history and multiplicity remain unverified. |
| Temporal integrity | FAIL |
| Replay publication integrity | PASS WITH LIMITATIONS on tested local Linux filesystem semantics |
| Transactional durability | PASS WITH LIMITATIONS for SQLite transaction and process-crash checks. Power-loss durability is unverified. |
| Coverage-state engineering | FAIL |
| Recovery safety | FAIL |
| Resource boundedness | FAIL |
| Execution isolation | PASS |
| Actual tick completeness | NOT VERIFIED |
| Live connectivity | NOT VERIFIED |
| Provider qualification | NOT VERIFIED |
| Production readiness | FAIL |

The evidence ends at the independent QA approval boundary. No pilot or live broker session was started. See the [delta test report](PHASE_05C_R2_IQA_DELTA_TEST_REPORT.md), [gate matrix](PHASE_05C_R2_IQA_GATE_MATRIX.json) and [findings](PHASE_05C_R2_IQA_FINDINGS.json).
