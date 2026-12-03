# Phase 05C-R3 delta independent QA

**Overall engineering verdict: PASS WITH LIMITATIONS.** The three HIGH findings from R2 IQA are fixed.
The SDK-blocking limitation is contained. All the new issues below fail closed: none of them corrupts
journal state, and none of them sends batch data toward execution. They limit availability, observability
and test coverage, and they must be handled as pilot conditions.

## Provenance

- Candidate `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c` resolves to `origin/codex/phase-05c-r3-operational-reliability`.
  Its linear ancestry is `cbe5f70` → `08032f4` (R2 IQA) → `657f78d` (R2 candidate). The R3 freeze guard passes.
- The R3 diff against `08032f4` has 16 paths. All of them are on the R3 allowlist. The R2 IQA test file and
  reports are byte-identical. In `xauusd/`, only `realtime/market_data/{batch,sdk_worker,tick_capture,tick_journal}.py`
  differ from the Phase 05C baseline `d6931bd`. Engine, strategies, research, `execution_v2`, eligibility and
  dashboard code are unchanged.
- Hosted run 47127018522, job 144326108878: `push` on the candidate branch, `head_sha` equals the candidate,
  and the log shows `git rev-parse HEAD` = `GITHUB_SHA`. It has 809 passed, 13 dashboard tests, parity
  (9 cases, 420 trades, 30,000 bars), both API smoke suites, Chromium at four viewports, and all four
  inherited freeze guards. Artifact 15734087667 metadata matches the SHA (digest `sha256:cee9a414…1494`).
  The ZIP body could not be downloaded because the session proxy blocks the blob host, so the JUnit was
  checked through the job log only.

## Finding-by-finding resolution

| ID | R2 status | R3 IQA result |
| --- | --- | --- |
| IQA-R2-01 forward skew trusted on reconnect | OPEN HIGH | **VERIFIED RESOLVED** |
| IQA-R2-02 recovery capacity | OPEN HIGH | **RESOLVED WITH LIMITATIONS** |
| IQA-R2-03 recurring clock faults starve recovery | OPEN HIGH | **VERIFIED RESOLVED** |
| IQA-R2-L01 synchronous SDK blocking | UNCONTAINED | **CONTAINED (Linux synthetic)**. See IQA-R3-01. |

**IQA-R2-01.** The original assertion passes unchanged. On the production supervised path, using a real
spawned worker and the probes below:
1. A +1 h step mid-run latches `UNTRUSTED`. The cursor and accepted time stay at their pre-step values.
2. A restart with host +1 h and a true reference is rejected (`CLOCK_ATTESTATION_MISMATCH`).
3. A restart after the host is fixed, with a true reference, is accepted only while accepted ≤ host UTC.
4. A ±5 s reference is rejected.

Residual (procedural): if the operator attests with the wrong host clock (reference = skewed host),
the journal accepts a poisoned timestamp and capture advances. The probe reproduced this. Later correct
restarts are then refused until UTC catches up, which matches the clock model. Trust ultimately rests on
the operator's reference. Drift below 2 s per poll is still undetectable.

**IQA-R2-02.** The original 10-minute assertion passes. Active scheduling is capped at 1,024. The first slot
prefers first attempts, and up to four slots run per poll. Limitations:
- Under overload, the deferred backlog and its age grow without bound. The report says so.
- Storage grows about 2.9 GB per 30 days with no in-process bound.
- Sustained capacity needs every recovery read to finish in ≤150 ms. A slower read is not just slow
  service: it kills the worker (IQA-R3-01).

**IQA-R2-03.** The original assertion passes. A recovery clock fault marks `global_recovery`, books no
attempt and suspends all recovery under the durable latch. Timeouts and adapter errors charge an attempt,
so a poison interval exhausts after three attempts. Observed: four slow intervals, one attempt each, then
the collector stopped.

## New findings (R3)

| ID | Severity | Finding |
| --- | --- | --- |
| IQA-R3-01 | MEDIUM (availability, fail-closed) | `SDKWorker.failures` never resets on success. `RESTART_LIMIT=4` is therefore a lifetime budget per invocation. Any recovery read over 150 ms, and any `MT5_*` error including `MT5_TERMINAL_DISCONNECTED`, kills the worker and uses up one unit. Probe: four 300 ms recovery reads, with successful connects and scans between them, ended the collector after 16.9 s (`SDK_RESTART_EXHAUSTED`, exit 1). On a real terminal, routine broker reconnects or history-load latency will end the collector repeatedly, and each restart needs a fresh attestation. |
| IQA-R3-02 | MEDIUM (test coverage) | No committed test exercises `collect()` with `SupervisedBatchAdapter`. That leaves the attestation gate, the multi-slot recovery loop, the worker-death branch and `SDK_RESTART_EXHAUSTED` → exit 1 untested, and that is the only path the CLI uses. The R3 latch tests use the in-process `CollectorFeed`. IQA probes exercised this path and it behaved correctly. |
| IQA-R3-03 | LOW (observability) | A latched collector (mismatch or skew) idles indefinitely without logging, exits 0 on SIGTERM, and stays alive to process supervisors. `recovery_metrics()` is only called by the qualification script. Degraded modes are visible only through the manual SQL in the deployment guide. |

## Independent test evidence (local, Linux, Python 3.13)

- R2 IQA file (15 tests) plus R3 reliability (8): **23 passed**. All `test_phase_05c_r*.py`: 80 passed and
  1 environment error (`fastapi` cannot be installed here). That test passed in hosted CI. `parity.mjs` passed.
- `scripts/iqa_phase_05c_r3/probe_supervised.py`, which uses a spawned synthetic SDK (`synthsdk.py`):
  - `attest_ok`: `CLOCK_ATTESTED`, 4 BATCH commits.
  - `attest_off5s`: latch, cursor and accepted unchanged.
  - `fwdstep_restart`: runs 1–4 as described above.
  - `budget`: exit `False` after 4 timeouts, 4 attempts charged, latch not set.
- `replay_eq.py`: replay of all four probe journals (attested, latched, poisoned, budget-exhausted) matches
  the source exactly on state, clock_trust, coverage_intervals, ticks, candles, quality, corrections and coverage_reads.
- Diagnostic-only: `market_data/` contains no order, position or trade-calc call. The worker exposes only
  connect/pages/native/close. `_account_guard` still requires `tradeapi_disabled is True` and the expected
  account mode around every read. No module outside `market_data/` imports it.

## Remaining blockers and unverified items

There are no engineering blockers for a diagnostic-only pilot. Unverified: Windows Job Object and native MT5
behavior, real recovery-read latency against the 150 ms cap, provider tick completeness, live connectivity,
provider qualification, power-loss durability, production readiness and profitability.

## Pilot decision

**Engineering does not block a diagnostic-only pilot** that is separately authorized, under these conditions:
1. DEMO LIVE account only, with the terminal's Python trading API disabled.
2. The journal is never read by strategy, eligibility or execution.
3. Every start uses an independent UTC reference, never the host clock.
4. An operator checks the process and `clock_trust`/`coverage_intervals` (deployment SQL) at least daily.
5. Disk is monitored externally.
6. Collector exits from IQA-R3-01 are expected and logged as pilot evidence.

Fix IQA-R3-01 and IQA-R3-02 before any unattended or extended run. This QA did not start a pilot,
broker session or trade.
