# Phase 05C-R5.1 independent closure QA

**R5-QA-01 is CLOSED for the R5.1 application paths in the Linux synthetic scope. Engineering integrity is PASS WITH LIMITATIONS.** One new LOW finding remains open. Pre-R5.1 code can still use an R5.1 journal: R5 replay exports quarantined data, and an R5 writer can attest and publish without a deadline. Native Windows, actual MT5/provider and target-host gates are NOT VERIFIED. Diagnostic pilot readiness remains **NO-GO**.

| Reviewed item | Pin |
| --- | --- |
| Repository | `2013tib-droid/Xauusd` |
| Candidate | `5acf8ec6f47be7bd2522b0229818bbb1b7194871` on `codex/phase-05c-r5-1-atomic-publication` (branch head verified via GitHub API) |
| Pinned R5 baseline | `4bd69794a792ead5ed370f341908aa7bd6c6b0c4` (direct parent, single commit ahead) |
| Original independent QA | `8dcc632f193e0a1860423925f39240d58f3c0e3f` (not an ancestor; its `qa/phase_05c_r5/` tree is byte-identical in the candidate) |
| Hosted CI | [Run 47256098926](https://github.com/2013tib-droid/Xauusd/actions/runs/47256098926), job `144783635124`, `push`, attempt 1, success, `head_sha` = candidate |
| Hosted artifact | [Artifact 15804591352](https://github.com/2013tib-droid/Xauusd/actions/runs/47256098926/artifacts/15804591352), 63,029 bytes, SHA-256 `eb4658cf52011b6fe083037022e3e29cb6889a316ab227cca11c53759dd4f045` (downloaded and recomputed; equals provider digest) |
| Local execution | Linux, Python 3.12.3, SQLite 3.45.1, 4 vCPU. Hosted CI used Python 3.12 from `setup-python` |

## Final verdicts

| Item | Verdict |
| --- | --- |
| R5-QA-01 | **CLOSED** (R5.1 application paths, Linux synthetic scope) |
| Engineering integrity | **PASS WITH LIMITATIONS** (R5.1-CQA-01 LOW open, see below) |
| Phase 05C engineering sign-off eligibility | **Eligible within the Linux synthetic scope**, conditional on R5.1-CQA-01 being fixed or controlled by deployment before any pilot |
| Linux synthetic qualification | **PASS WITH LIMITATIONS**: synthetic timing injection only; no physical fsync stall or system suspend |
| Native Windows qualification | **NOT VERIFIED** |
| Actual MT5/provider qualification | **NOT VERIFIED** |
| Diagnostic pilot readiness | **NO-GO** |

| Finding | Prior | Now |
| --- | --- | --- |
| R5-QA-01 MEDIUM, publication after watchdog expiry | OPEN | CLOSED |
| H1 HIGH, bounded fail-stop | PARTIALLY CLOSED (only because of R5-QA-01) | CLOSED in synthetic scope |
| H2, H3, M1, M2 | CLOSED | CLOSED, preserved |
| R5.1-CQA-01 LOW, no fence against pre-R5.1 journal clients | new | OPEN |

## Acceptance contract applied

Physical SQLite durability and eligible publication are judged separately. Nothing here requires a hard real-time filesystem guarantee. A late physical payload COMMIT is acceptable only if its data stay ineligible on every supported consumer path and across restarts. Supported consumer paths were enumerated from the code, not taken from the remediation report. Only `tick_capture.py` imports the tick journal. The diagnostic surface is four SQL views (`batch_health`, `tick_timing`, `candle_quality`, `unverified_coverage_ranges`) and the replay function/CLI. The dashboard/market-data API reads a different journal format and rejects a tick journal (`Expected a Phase 05C market data journal`). Raw table reads are outside the contract, as the candidate documents.

## G01 · Evidence integrity — PASS

* Local Git and the GitHub compare API agree. The candidate is exactly one commit ahead of R5, with 33 changed paths. The implementation delta is limited to `tick_capture.py` and `tick_journal.py`. No pre-existing test file was modified. Added files: workflow, three reports, evidence checker, one test module and the copied QA package.
* `git diff 8dcc632 5acf8ec -- qa/phase_05c_r5` is empty. All 24 entries of the original `SHA256SUMS` verify. The remediation report says 22 entries, but the original manifest has 24. The difference is cosmetic and does not affect verification.
* Artifact: the downloaded ZIP digest equals the provider digest. The embedded `phase-05c-r5-1-head.txt` is the candidate SHA. All 12 entries in the internal `phase-05c-r5-1-junit.sha256` match. `verify_artifact.py` independently parses each JUnit file:
  * regression: 895 cases, 890 passed and 5 skipped. The skip identities and reasons are the five R3 historical characterizations.
  * 887 R5 identities, all retained. 895 R5.1 identities. The 8 additions are all in `tests/realtime/test_phase_05c_r5_1_publication.py`.
  * R5: original probes 19/19 pass. Publication probes show 6 expected failures and 2 passes.
  * R5.1: original probes 17 pass. The 2 expected failures are both `test_publication_after_watchdog_expires` variants, failing at the cursor/seal assertion. Publication probes 8/8 pass.
  * R4 delta: the 5 expected failures with the expected signatures. R3 characterizations: 5 passes. API isolation: 4 passes.
* The candidate's own evidence checker (`identities`, `probes`, `skips`) passes on the downloaded artifact. Local runs of the R5 and R4 freeze checks and the dataset guard pass.

## G02 · Deadline enforcement — PASS

**Original defect reproduced with unchanged probes.** The original `test_independent.py` ran byte-identical from `8dcc632`. On R5 all 19 pass, so both late-publication characterizations reproduce: cursor `1800000063000 → 1800000065000`, seal `1800000000000 → 1800000060000`, fault `CAPTURE_COMMIT_OVERRUN`. On R5.1, 17 pass and exactly those two fail. In both variants the cursor stays at `1800000064000`, the seal at `1800000000000`, and the fault is `CAPTURE_STALE`.

**Independent probes** (`test_closure.py`, 33 cases, all passing on R5.1). These use their own 126-second tick fixture, which makes the target batch create ticks, quality, coverage and a second candle. The probes inject time through SQL triggers and trace callbacks rather than the candidate's `Connection` subclass:

| Window | Probe | Result on R5.1 |
| --- | --- | --- |
| Before transaction entry | timer = deadline − 1 ns / = deadline / = deadline + 1 ns | − 1 ns publishes. Equality and beyond raise `CAPTURE_STALE` (`committed=False`) |
| Write-lock acquisition, real competing `BEGIN IMMEDIATE` | SQLITE_BUSY after expiry; lock granted after expiry; SQLITE_BUSY before expiry; lock granted before expiry | Expired cases raise `CAPTURE_STALE`. BUSY before expiry propagates `OperationalError` as in R5. Timely grant publishes |
| Staging | time reaches deadline exactly, or deadline + 7 ns, after a tick INSERT, after the state UPDATE, or after the marker INSERT | All six roll back. The connection leaves no open transaction |
| Collector, after its own watchdog check | pause inside `ingest` to `deadline − 1 ns` / `deadline` | − 1 ns publishes. Equality stops with `CAPTURE_STALE` and a recovery window |

After every rejection the probes compare full table snapshots before and after. `state`, `inputs`, `ticks`, `candles`, `quality`, `corrections`, `coverage_reads`, `coverage_intervals` and the marker table are identical. At collector level, the only differences are the separate FAULT row, its INCOMPLETE coverage record and `recovery_until_ms`. The cursor, seal, accepted time, ticks, candles, quality, corrections and BATCH inputs are unchanged.

## G03 · Atomic publication and quarantine — PASS

* **Delayed payload COMMIT** (time injected at the `COMMIT` statement, exactly at and past the deadline). The payload is physically durable: cursor `+126 s`, seal `+60 s`, second candle present. The marker row holds the new BATCH id in the same commit. All four views return zero rows, including rows that were eligible before. `replay_ticks` raises `CAPTURE_PUBLICATION_UNCONFIRMED` and writes no output file. The `tick_capture replay` CLI exits 1. The market-data API rejects the file.
* **Restart.** The journal was reopened three times, once in pilot mode. Each time, BATCH, RECOVERY, RECONNECT, NATIVE and CLOCK_ATTESTED inserts are refused by the `block_unconfirmed_capture` trigger, and pilot attestation is refused. FAULT inputs are accepted, and the views stay empty after them.
* **Process termination.** A child process is SIGKILLed between payload COMMIT and acknowledgement (`before_ack`). A second child is SIGKILLed after a late COMMIT, before any fault is written. In both, the parent finds the marker, empty views, refused replay and a physically advanced cursor. A fresh supervised collector started on the quarantined journal fails at `CLOCK_ATTESTED` with `IntegrityError`. It writes no non-FAULT input, does not move the cursor or seal, and does not clear the marker.
* **Fault recording fails.** In a collector-level case C, another connection holds the write lock while `safe_stop` writes the fault. The collector logs `capture_deadline_fault_not_recorded` and returns `False`. No `CAPTURE_*` fault exists, and the journal is fully quarantined.
* **No clearance path.** Static check: the marker has exactly one INSERT and one DELETE, both in `TickJournal.append`. No other module, web asset or script references the marker table.

## G04 · Acknowledgement and concurrency — PASS WITH LIMITATIONS

* **Readers.** During staging, a second connection sees exactly the prior confirmed views. Between COMMIT and acknowledgement, a reader sees the advanced physical cursor, the marker, zero rows in all four views and a replay refusal. A reader that opens its snapshot in that window keeps seeing zero rows after the acknowledgement commits, until it ends its transaction. Once the acknowledgement commits, new readers see both candles and the new `batch_health` row.
* **Acknowledgement failures.** Two failures were injected after a timely COMMIT:
  * Lock contention: a real competing write lock taken when the DELETE starts gives `OperationalError: database is locked` after the 100 ms busy timeout.
  * Rollback: a TEMP `BEFORE DELETE` trigger aborts the DELETE.

  Both leave the marker in place, the journal quarantined and no open transaction. The quarantine survives reopening.
* **Acknowledgement overrun (documented case).** Payload COMMIT returns before the deadline, and the process then pauses for 3,600 s inside the acknowledgement DELETE. During the pause all views are empty. The DELETE then commits, so the timely payload becomes eligible. The collector records `CAPTURE_ACK_OVERRUN` and stops. `batch_health` shows `last_capture_status=FAULT` with `qualified=0, execution_allowed=0`. Replay succeeds. **Assessment: acceptable.** The observed COMMIT was timely and the content was fixed at that point. The late acknowledgement only delays eligibility; it never makes late content eligible. Limitations: the acknowledgement has no deadline of its own, and eligibility can arrive arbitrarily late. If the process dies after the acknowledgement but before the fault, the data are eligible with no stop record. They were still timely.
* **Writer handoff.** A pilot handle attempting attestation between A's COMMIT and acknowledgement is refused (`CAPTURE_PUBLICATION_UNCONFIRMED`). A's epoch is unchanged, and A then acknowledges. After acknowledgement a normal handoff succeeds. The stale A is rejected even with a valid deadline, leaving no residue. In a 15-iteration race, B blocks on the write lock while A publishes. All 15 iterations resolved with A acknowledging first, so B attested afterwards. The invariants held every time: the marker is gone, the payload is published, and the epoch matches the outcome. The opposite interleaving, where B gets the lock between COMMIT and acknowledgement, was covered only by the deterministic probe above.
* **Stale writers.** An epoch-fenced writer is rejected before the marker INSERT, so no marker is left behind.
* **Legacy R5 handles.** A new R5 process, or an R5 handle that was open across the R5.1 migration, cannot write into a quarantined journal. The trigger lives in the database and fires for its connection. The limitation is R5.1-CQA-01.

### New finding R5.1-CQA-01 · LOW · No version fence against pre-R5.1 journal clients

R5.1 adds the marker, trigger and guarded views but keeps the R5 writer-protocol function (`r5_writer_protocol`). Two independent cross-version characterizations ran pinned R5 code from `4bd69794` in a subprocess:

1. `test_legacy_r5_replay_does_not_honor_quarantine`: R5 `replay_ticks` copies a quarantined journal, including the unconfirmed late commit. Its output contains no marker, and its views expose both candles and the advanced `batch_health`. The quarantine can thus be laundered into an eligible-looking artifact.
2. `test_legacy_r5_writer_publishes_without_deadline_on_migrated_journal`: on an R5.1-migrated pilot journal, an R5 process attests, takes the writer epoch and publishes a BATCH without any deadline or marker. That is the original R5-QA-01 code path.

Impact is diagnostic only: views keep `qualified=0, execution_allowed=0`, and no signal or execution path was found. It requires running superseded code against a live journal. The R4→R5 transition (H3) was fenced exactly against this, so the omission is a regression in fencing practice. Severity is LOW and does not reopen R5-QA-01, which concerns the R5.1 collector. It is a **pilot gate condition**. Either advance the protocol fence, for example a new required connection function checked by the input trigger, with replay refusing journals whose views lack the guard, or prove by deployment control that no pre-R5.1 binary can reach the journal host.

## G05 · Regression and isolation — PASS

* **Local full suite** (`tests/` plus `scripts/test_phase_02b_alt2.py`): 886 passed, 5 skipped, 4 failed in 473 s on the first run. All four failures were `RuntimeError: Directory '.../web/quantlab/dist' does not exist`, because the dashboard bundle had not been built. After `npm ci && npm test` (13/13), the same four pass. A clean full rerun with the bundle present gave **890 passed, 5 skipped, 0 failed** (`evidence/full-r51-rerun.log`), matching hosted CI. JS parity and engine regression also pass.
* The affected-path modules (market data, R2 integrity, R4 hardening, R independent QA, R tick capture, R5 isolation, R5.1 publication) pass: 104/104.
* **H2, H3, M1, M2 preserved.** The 17 unchanged original probes that cover them pass on R5.1 locally and in hosted CI. The R5 isolation module is unchanged and passes. The H3 cross-version R4 probe still yields `no such function: r5_writer_protocol`. `sdk_worker.py`, `batch.py`, `storage_limits.py` and `utc_reference.py` are byte-identical to R5. The R5.1 rerun of the blocked, deterministic and latency workloads is in the next section.
* **Isolation.** The R5→R5.1 diff adds no order, trade or signal code. The four view definitions keep `0 AS qualified, 0 AS execution_allowed`. Worker operations are still `connect`, `pages`, `native` and `close`. No `order_send`, `order_check`, `positions_get`, `orders_get` or `TRADE_ACTION` reference exists outside tests. Hosted dashboard, signal-browser and market-data-browser flows passed (`expired.log` shows read-only GETs). Hosted API isolation is 4/4. No executable reference or trading action is enabled.

## H1 workloads on R5.1

`scripts/qualify_phase_05c_r5.py` was run unmodified on the candidate (`evidence/h1-workloads.jsonl`):

| Workload | R5.1 result | R5 QA reference |
| --- | --- | --- |
| Blocked recovery, 91 s limit | Stopped at 0.63 s. 1 capture commit, 1 SDK timeout, 0 worker replacements, stop reason `failure`, replay passes | 0.687 s, 1 commit, 1 timeout, 0 replacements |
| 0.25 s poll | `POLL_RECOVERY_HEADROOM` before connecting | Same |
| 1 Hz, 350 ms commits | Stops at 1,024 active / 128 deferred after 1,032 waits. Oldest pending 1,153 s, 66 overdue first retries | Same |
| Latency: 130 ms idle, 130 ms concurrent, 140 ms concurrent | 3.89, 3.84 and 3.84 recovery outcomes/s. 0 SDK timeouts, 0 restarts, max capture gap 1.001 s, 20/20 capture commits each. Batch commit p99 ≤ 3.2 ms, including the extra acknowledgement transaction | 3.73–3.84 outcomes/s |

The second foreground transaction added by R5.1 did not measurably change capture cadence or recovery throughput in these synthetic runs. These are short single runs on one host, not an availability qualification.

## Inherited SDK-latency test investigation

The inherited test is `test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`. It runs a real collector with a spawned SDK worker for a fixed 25 s (`Timer(25, stop.set)`), injects 130 ms reads and 30 ms recovery commits, and asserts that the collector did not stop and that no `SDK_TIMEOUT` was recorded. Its wall time is therefore about 25–26 s by design. It is the slowest test in the hosted regression at 25.118 s, passing.

The test file was not modified. It was run 12 times (`evidence/sdk-latency-repeat.jsonl`):

| Revision | Condition | Runs | Passed | Wall time |
| --- | --- | ---: | ---: | --- |
| R5.1 | idle | 4 | 4 | 25.92–26.04 s |
| R5 | idle | 2 | 2 | 25.92–25.93 s |
| R5.1 | 4 CPU-spinning processes on 4 vCPU | 3 | 3 | 26.11–26.34 s |
| R5 | 4 CPU-spinning processes on 4 vCPU | 3 | 3 | 26.19–26.31 s |

It also passed in both local full-suite runs (25.36 s in the first). **No timeout was reproduced.** The source of the reported timeout was not available to this review, so its cause is NOT VERIFIED. The two likely candidates are an external per-test timeout shorter than about 26 s, or SDK scheduling jitter above the 150 ms recovery deadline on a slower host. The R5.1 delta does not touch the recovery or worker path: `sdk_worker.py` is unchanged, and recovery commits do not use the deadline. Its assertions were left intact. Relaxing the 150 ms deadline or the `SDK_TIMEOUT` assertion would not be justified by this evidence.

## Regression results

| Run | Result |
| --- | --- |
| Hosted CI regression (artifact) | 890 passed, 5 skipped, 0 failed |
| Local full suite, first run (no dashboard bundle) | 886 passed, 5 skipped, 4 failed. All 4 failed on the missing `web/quantlab/dist` |
| Local rerun of those 4 after `npm ci && npm test` | 4 passed |
| Local full suite, clean rerun with bundle | **890 passed, 5 skipped, 0 failed** (459 s). The skips are the same five R3 characterizations |
| Affected-path modules | 104 passed |
| Original independent probes, R5 / R5.1 | 19 passed / 17 passed and the 2 expected inversions |
| Closure probes, R5.1 | 33 passed |
| Closure probes, R5 | 33 failed. Mostly interface-level, because R5 has no `deadline_ns`; defect reproduction relies on the original probes |

## Limitations and NOT VERIFIED items

* All timing faults are synthetic injections (trace callbacks, SQL triggers, simulated clocks, real SQLite locks). No physical fsync stall, storage-device latency, system suspend or clock step on real hardware was performed.
* Native Windows: NOT VERIFIED. No Windows host was used, so worker cleanup, file locking and WAL behavior on NTFS were not exercised.
* Actual MT5/provider: NOT VERIFIED. No terminal, account, symbol, provider receipts or UTC reference were contacted.
* Copied logs replace this host's scratch directory with `$SCRATCH`. The XML/JSON content is otherwise unmodified.
* The hosted workflow's browser flows were not re-executed locally. Their results come from the hosted artifact logs only.
* Quarantine has no supported clearance path, so any crash or contention in the acknowledgement window permanently retires a journal for diagnostics. This is a fail-closed availability cost and needs an operator procedure before a pilot.

## Pilot gates still required (unchanged in substance from R5 QA)

Fix or deployment-control R5.1-CQA-01. Then prove native Windows worker cleanup and deadline behavior. Verify a dedicated demo terminal's account binding, symbol identity and trading block under separate authorization. Qualify the UTC reference and clock-step behavior. Measure provider receipts and coverage at representative density. Repeat the watchdog, acknowledgement-window and replay behavior on the intended Windows volume. Define the operator procedure for a quarantined journal. Separate pilot owner authorization is required. Nothing in this QA authorizes live trading.

The QA used disposable synthetic journals only. No candidate branch update, merge, real account connection, order submission or pilot authorization was performed.
