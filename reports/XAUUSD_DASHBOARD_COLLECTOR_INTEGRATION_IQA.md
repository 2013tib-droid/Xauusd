# XAUUSD QuantLab: independent QA of the dashboard and collector reconciliation (Track C)

Targeted independent QA of the combined dashboard/collector QA ref. The collector, realtime and Python test trees are byte-identical to the independently audited R5.1 pin. This review therefore reuses that audit (`32396195`) for the collector. It concentrates on three things: the reconciled dashboard source, browser behaviour under failure and timezone changes, and the inherited `SDK_TIMEOUT` failure that the candidate observed locally.

Everything ran against generated journals and mocked inputs on Linux. No MT5 terminal, broker, demo account, time service or live feed was contacted. No pilot was run.

> **Ringkasan (ID).** Dashboard gabungan bekerja benar di Chromium untuk zona Asia/Jakarta dan UTC, termasuk saat feed diagnostik gagal (HTTP 503), dan API tetap read-only. Kode kolektor identik dengan R5.1, jadi temuan R51-IQA-01/02/03 masih terbuka. Kegagalan `SDK_TIMEOUT` yang diwariskan **dapat direproduksi secara intermiten** (3 dari 80 sesi uji; 3 dari 7.642 panggilan recovery). Itu bukan sekadar tes yang rewel: tenggat 150 ms benar-benar terlewati, dan satu kali terlewat menghentikan sesi capture (fail-closed). Dampaknya pada ketersediaan, bukan integritas data. Verdict terpisah ada di §2.

## 1. Audited reference

| Item | Value |
|---|---|
| QA branch | `codex/xauusd-dashboard-integration-qa` |
| **Audited SHA** | **`69b45062ebb8b615b46f200c28a078e71b4e503c`** (equals the remote branch head) |
| Topology | `69b4506` → merge `5dc46a0` (parents: R5.1 `5acf8ec6`, UAT-R1 `ecbbb8d2`). It descends from `fc9645a`/`16fe479`/`4d0b52b`. **`main` `18f7510` is not an ancestor.** This is a QA-only ref (DC-IQA-04). |
| Delta vs R5.1 `5acf8ec` | 6 files: `dashboard.ts` (one line: unconditional `renderHistory()` on timezone change, i.e. the UAT-R1 fix), new `web/quantlab/tests/history_timezone.py`, new workflow, `phase-05b.yml` trigger plus step, `check_phase_05b_freeze.py` allowlist, `PHASE_05B_OWNER_UAT_REPORT.md` |
| Collector identity | `git diff --exit-code 5acf8ec 69b4506 -- xauusd tests/realtime qa/phase_05c_r5 requirements-realtime.txt` is empty. `xauusd/` and `tests/` tree hashes are identical. 24/24 R5 evidence hashes are OK. |
| Hosted run | 47626274588 (push, success): `890 passed, 5 skipped` plus browser steps. Verified from the job log (job 146008328499). |
| Environment | CPython 3.12.3. Pins from `requirements-data.txt` and `requirements-realtime.txt` (fastapi 0.141.1, starlette 0.52.1, pydantic 2.14.4, uvicorn 0.52.1), `jsonschema==4.26.0`, `httpx==0.28.1`, `playwright==1.62.0`. Chromium 158.0.8127.88. Node 22.23.5. 4 vCPU Linux. |

## 2. Verdicts

| Scope | Verdict |
|---|---|
| **Dashboard integration** (05B UAT-R1 + 05C overlay) | **PASS WITH LIMITATIONS** for synthetic Linux/Chromium. Limitations: the owner's Windows UAT retest is pending (B-09); the ref is not based on `main`; the required gate lacks `fastapi` and the dashboard build (B-01); DC-IQA-02. **Release NO-GO.** |
| **Collector engineering** (05C R5.1) | **PASS WITH LIMITATIONS, unchanged** from `32396195`. R51-IQA-01/02 (LOW) and -03 (INFO) are still open. **New: DC-IQA-01 (MEDIUM, availability)**, the reproducible recovery-deadline miss that ends the capture session. |
| **Realtime v2** (05A latency v2) | **HOLD.** Its regression and smoke contracts are green on this ref. **No independent v2 disposition exists** (B-08), and this review did not create one. |
| Diagnostic pilot | **NO-GO.** Unchanged (B-10…B-17), with DC-IQA-01 added to the pilot's stop-rate expectations. |

## 3. Dashboard checks

| # | Check | Method | Result |
|---|---|---|---|
| C1 | Merge reconciliation | `git show <ref>:web/quantlab/src/dashboard.ts` at `fc9645a`/`ecbbb8d`/`5acf8ec`/`5dc46a0`/`69b4506` | **PASS.** R5.1 carried the pre-fix `if (route === 'history') renderHistory();`. The merge `5dc46a0` takes the UAT-R1 unconditional repaint and keeps R5.1's `market-data-link` contract hunk. Neither lineage's hunk is lost. |
| C2 | TypeScript build plus Node unit tests | `npm ci && npm test --prefix web/quantlab` | **PASS.** 13/13, `tsc --noEmit` clean |
| C3 | Candidate browser flows | `browser.py` (4 viewports, regular plus expired), `signal_browser`, `market_data_browser`, `history_timezone --with-market-data` | **PASS.** All four, including 4 History-timezone scenarios with the collector enabled and a synthetic 503 |
| C4 | Cached History in Asia/Jakarta ⇄ UTC, off-route | Candidate test plus independent probe | **PASS.** Page 2 first row `09:45:00` WIB ⇄ `02:45:00` UTC. The header, detail dialog (Published at, Candle closed at, Entry deadline `+5 s`) and accessible names follow the selected zone. No history refetch on a zone change. The preference persists across reload. |
| C5 | **P1: diagnostic 503 concurrent with live History** (independent) | `probes/probe_c_dashboard_browser.py`. Context-wide 503 on `/api/market-data/v1/snapshot` while the main page stays on History page 2 for several poll cycles. | **PASS (3/3 runs).** The market page shows "Market data request failed.", the chart is hidden, and "Execution disabled" is shown. The main page switches zones correctly, stays on page 2, and has no page errors. |
| C6 | **P2: held History response released off-route** (independent) | Hold the page-2 request, navigate to System, switch to UTC, release, return | **PASS (3/3).** The late page-2 body is **discarded**, and History reloads at page 1 in UTC (`00:15:00`). It then pages correctly in WIB. Behaviour is fail-safe (DC-IQA-03). |
| C7 | **P3: 503 bursts on the main bundle endpoints** (independent) | 503 on `/api/v2/{market,candles,system/status,signals/latest}` for ~6 s | **PASS (3/3).** The cached History page is unchanged. A zone switch still repaints. The notice reads "API unavailable · HTTP 503 · /api/v2/system/status". A manual Refresh reloads History at page 1 by design (`loadHistory(true)`). |
| C8 | **P4: non-actionable restrictions** (independent) | DOM scan of 5 routes plus `/market-data`; OpenAPI; POST to every path | **PASS.** No buy/sell/execute/order/position control and no `<form>`. OpenAPI methods = `{get}` only (7 paths). POST returns 404/405 on every path. The market page shows "Provider qualification pending · Execution disabled". `/health` returns 503 with the four expected blockers. |
| C9 | Contract and fixture flows | v2 mock replay (23,826 events), market-data fixture and replay, expired fixture | **PASS** |

**Probe-design note.** The first runs of P2 and P3 failed. Both times the cause was my probe's assumptions, not candidate behaviour. I had assumed that a manual Refresh keeps the page, and that an off-route request survives navigation. The source (`navigate()` cancels `historyRequest`, and Refresh calls `loadHistory(true)`) shows both reload page 1 by design. The probes were corrected to assert the designed fail-safe behaviour. Both outputs are kept in `evidence/`.

## 4. Collector checks (reused, not re-audited)

| Item | Status | Basis |
|---|---|---|
| Publication deadlines and atomicity, fencing, quarantine, recovery | **Reused PASS WITH LIMITATIONS** (`32396195`, 69 independent tests, 12/12 mutants) | The code is byte-identical, so the evidence carries over. Confirmed by the aggregate regression on this ref (§5.3) and by the R5.1 independent suite replay (§4.1). |
| R51-IQA-01 (LOW): an acknowledgement failure after a timely COMMIT is unclassified | **OPEN** | Unchanged code |
| R51-IQA-02 (LOW): pre-R5.1 clients can export a quarantined journal | **OPEN** | Unchanged code. Deployment control required. |
| R51-IQA-03 (INFO): recovery commits have no publication deadline | **OPEN** | Unchanged code. Relevant to §5: the timeout path's RECOVERY commit took 162 ms in the reproduction. |
| No execution cross-talk; stale, expired and v2 contracts | Regression and smoke green | `smoke_phase_05a_iqa.py` (422 on invalid input, 405 on POST), `smoke_phase_05a_latency_v2.py` (status 200, health 503) |

### 4.1 R5.1 independent suite replay on the combined ref

`git archive 3239619 qa/phase_05c_r5_1_iqa` was extracted into a disposable worktree of `69b4506` (26/26 archived hashes OK) and the suite run unchanged: **69 passed**, the same count as the original audit.

The findings are encoded as characterization tests, so a pass means the defect **still reproduces**:
- `test_ack_write_lock_contention_leaves_timely_batch_quarantined` (R51-IQA-01) passed.
- `test_ack_lock_contention_escapes_collector_without_fault` (R51-IQA-01, collector path) passed.
- `test_pre_r51_replay_exports_quarantined_journal` (R51-IQA-02) passed.

R51-IQA-03 is a code-review finding, and the code is unchanged.

## 5. Inherited SDK_TIMEOUT failure (DC-IQA-01)

### 5.1 What fails

The failing test is `tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`. Its setup:
- It builds a 400-interval recovery backlog.
- It runs the supervised collector for up to 25 s with a synthetic SDK whose recovery read sleeps **130 ms**, plus 30 ms per RECOVERY commit.
- It asserts that the collector does not return `False` and that no RECOVERY row records `SDK_TIMEOUT`.

The supervisor gives every recovery call a fixed **150 ms** deadline (`RECOVERY_TIMEOUT = 0.15`). That leaves about 20 ms for spawn-pipe IPC, pickling, the supervisor's reader thread and OS scheduling.

The candidate reported one aggregate-run failure and then an isolated pass. That alone does not distinguish flakiness from a real deadline miss, so the test was run repeatedly under controlled conditions (`probes/probe_c_sdk_timeout.sh`). Every trial ran with `--log-file-level=DEBUG`, which captures the runtime's own `sdk_latency` (success) and `sdk_deadline` (timeout) records. Those records split elapsed time into worker start, worker finish, serialization and supervisor observation.

### 5.2 Reproducibility (4 vCPU Linux, 80 trials, 7,642 recovery calls)

| Condition | Trials | Failed | Recovery calls | Deadline misses | Successful call p50 / p99 / max (ms) | Worst margin to 150 ms | Max non-SDK overhead |
|---|---:|---:|---:|---:|---|---:|---:|
| Background: archived INT-CAL mutation harness (≈1 core, CPU + I/O) | 1 | **1** | 24 | 1 | 131.07 / 132.22 / 132.22 | 17.8 ms | 2.1 ms |
| Idle | 15 | 0 | 1,468 | 0 | 131.08 / 132.36 / 134.69 | 15.3 ms | 4.4 ms |
| 2 spin loops (nice 0) | 12 | **2** | 1,096 | 2 | 131.05 / 132.43 / 135.91 | 14.1 ms | 5.7 ms |
| 4 spin loops (nice 0) | 12 | 0 | 1,160 | 0 | 132.78 / 137.59 / 138.37 | 11.6 ms | 8.2 ms |
| 4 spin loops (nice 19) | 12 | 0 | 1,172 | 0 | 132.82 / 134.48 / 138.37 | 11.6 ms | 8.3 ms |
| 8 spin loops (2× oversubscribed) | 8 | 0 | 768 | 0 | 133.26 / 138.42 / 142.26 | 7.7 ms | 12.1 ms |
| Mixed: two looping pytest suites (CPU + SQLite + Node) | 20 | 0 | 1,954 | 0 | 130.90 / 139.00 / **145.68** | **4.3 ms** | 12.3 ms |
| Aggregate full suite, idle host (`tests/` + ALT2) | 1 | 0 | n/a | n/a | n/a | n/a | n/a |

The aggregate full-suite run gave **890 passed, 5 skipped** (350 s), the same as hosted run 47626274588.

**Reading.** The failure is **reproducible but intermittent**: 3 failing sessions in 80, and 3 misses in 7,642 calls (≈0.04 % per call). It is not a monotonic function of mean CPU load. Pure spin loops at full or double subscription produced no miss. The misses came under lighter mixed loads, consistent with wake-up and reader-thread scheduling jitter rather than throughput starvation.

Under load the successful calls' margin also shrinks, from 15.3 ms idle to **4.3 ms** worst case under the mixed workload. The tail sits close to the deadline even when no miss occurs. An isolated rerun passing is the expected outcome at a ~4 % per-session rate, so it carries no information about the defect.

### 5.3 Root cause: real deadline misses, not a test artefact

The runtime's own `sdk_deadline` records for the three misses:

| Miss | Worker started | Worker finished | Serialized | Supervisor observed | Where the time went |
|---|---:|---:|---:|---:|---|
| 1 (mutation background) | 0.40 ms | **not reached by 150 ms** | n/a | 150.33 ms | Child-side: the 130 ms read had not completed. This is wake-up or scheduling delay inside the worker process. |
| 2 (2 spin loops) | 0.52 ms | 130.76 ms | 130.86 ms | 154.76 ms | Supervisor-side: the reply was serialized ~19 ms before the deadline but consumed after it |
| 3 (2 spin loops) | 0.41 ms | 130.59 ms | 130.67 ms | **185.45 ms** | Supervisor-side, a 35 ms overrun past the deadline |

In each case the supervisor **did** enforce its deadline:
- `monotonic() >= deadline` → break → `SDK_TIMEOUT`.
- The late reply was discarded and the worker was terminated.
- A RECOVERY row with `failure = SDK_TIMEOUT` was committed.

Then, because the shared terminal session cannot be recovered safely in operational mode (R5 design, `tick_capture.py:281–285`), the collector called `safe_stop("RECOVERY_SESSION_LOST")`, which appends a FAULT when the clock is trusted and storage is within limits, and returned `False`. That `False` is what the test's first assertion reports as "collector exhausted restarts". The message is misleading, because `worker_restarts=0`.

Classification:
- **Not test instability in the sense of a wrong test.** The assertion detects a genuine runtime event: a recovery call exceeded its 150 ms budget as measured by the supervisor.
- **Not an integrity violation.** No late result was accepted, the journal recorded the failure, and the stop is fail-closed. This is the behaviour the R5 audit approved.
- **It is an availability fragility.** With an SDK read at 87 % of the deadline, host jitter of 5–35 ms in either process ends the whole capture session. Two of the three misses were not the SDK being slow at all.

The R5 independent delta QA had already recorded "intermittent safe stops" at the same 130 ms setting (G05: 1 timeout and a safe stop after 7.78 s idle; 140 ms stress left ~1 ms at p99) and did not register a finding. This review registers it, because the same event now causes an intermittent red regression on a release-candidate ref.

### 5.4 Operational impact

On the pilot host the real `copy_ticks_range` latency is unknown (B-12). If real recovery reads sit near 130 ms, a busy Windows desktop will intermittently end the two-hour pilot with `RECOVERY_SESSION_LOST`. Recovery calls only occur while there is backlog, so the per-session rate cannot be extrapolated from this synthetic 400-interval backlog. Under the pilot plan, such a stop counts as a stop condition and makes the window inconclusive. It does not produce bad data.

If real reads are well below 100 ms, the margin is large and the effect should be rare. Either way, the margin must be **measured** on the target host before the pilot is authorized, and nothing here predicts it.

### 5.5 Remediation requirements (minimum)

1. Keep the test red-capable. Do not skip it, mark it flaky or add retries. Split it into:
   - (a) A deterministic test that forces a miss (for example by holding delivery, as the R5 IQA did) and asserts the fail-closed contract: RECOVERY row with `SDK_TIMEOUT`, FAULT `RECOVERY_SESSION_LOST` (trusted clock), journal replays, no late publication.
   - (b) A timing characterization run separately with an explicit, documented tolerance, reporting p99 and max margin as in §5.2.
2. Correct the misleading assertion message ("exhausted restarts" when `worker_restarts=0`).
3. Record an engineering or owner decision on the single-timeout session-stop policy. Options include a bounded supervisor-side grace for replies whose worker-reported `serialized_ns` precedes the deadline. Worker timestamps are untrusted input, so that option needs its own review. The option of keeping the policy and accepting the availability cost is also valid. Any change requires a delta independent QA.
4. Add to the pilot plan (B-14/B-17):
   - Measurement of real recovery-call latency (p50/p99/max) during the authorized demo session (B-12).
   - An expected `RECOVERY_SESSION_LOST` rate.
   - An explicit rule that such a stop makes the window inconclusive, not failed and not passed.

## 6. Findings

| ID | Severity | Status | Finding | Minimum remediation |
|---|---|---|---|---|
| DC-IQA-01 | **MEDIUM** (availability; inherited from R5) | OPEN | See §5. A 130 ms recovery read against the fixed 150 ms supervisor deadline misses under CPU contention. In operational mode, one miss ends the capture session (`RECOVERY_SESSION_LOST`). The test asserting "no SDK_TIMEOUT" is therefore load-dependent. The runtime still enforces its deadline correctly (fail-closed). | (1) Do not skip, retry-until-green or loosen the test. Split it into a deterministic fail-closed test (induced miss → FAULT row, journal replays, session stops) and a separately reported timing benchmark with a stated tolerance. (2) Engineering or owner decision on the single-timeout session-stop policy. (3) Measure the real recovery-call latency distribution on the target host before the pilot, and add an expected `RECOVERY_SESSION_LOST` rate to the pilot stop and inconclusive criteria. |
| DC-IQA-02 | LOW | OPEN | `scripts/check_phase_05b_freeze.py` fails on this combined ref (exit 1, 114 lines of "protected Phase 05B paths changed" from the 05C lineage). It belongs to the same class of branch-topology guard as INT-CAL F01. It is not run by the combined workflow or on `main` (only `phase-05b.yml` on 05B branches), and the candidate edited its allowlist. | Before any 05B release, decide whether the guard is standalone-only (as was done for INT-CAL), and never wire it into `pages.yml` or `tests/` unchanged |
| DC-IQA-03 | INFO | OPEN | An in-flight History page request is cancelled on route change. On return the view resets to page 1. This is fail-safe, but it is a UX limitation the owner may notice during the retest. | None required. Mention it in the owner retest notes. |
| DC-IQA-04 | INFO | OPEN | The QA ref is not based on `main` and carries 05A/05B/05C for isolated testing only. Its hosted evidence does not transfer to an integrated `main`. | Re-run the combined browser checks on the integrated `main` SHA after B-01 |

## 7. Evidence

All under [`xauusd_integration_iqa/`](xauusd_integration_iqa/):

- `evidence/trackc_provenance.txt`, `trackc_npm.txt`, `trackc_fixtures.txt`, `trackc_browser.txt`, `trackc_freeze.txt`, `trackc_v2_smoke.txt`.
- `evidence/probe_c_browser.txt` (source: `probes/probe_c_dashboard_browser.py`).
- `evidence/sdk_timeout/*` (source: `probes/probe_c_sdk_timeout.sh`).
- Hosted run 47626274588.

[Release gate matrix](XAUUSD_INTEGRATION_RELEASE_GATE_MATRIX.md) · [Synthetic RC QA](XAUUSD_INTEGRATION_RC_IQA.md) · [Calendar QA](XAUUSD_INT_CAL_REMEDIATION_IQA.md)
