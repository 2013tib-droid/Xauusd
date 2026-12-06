# XAUUSD QuantLab: independent QA of the dashboard and collector reconciliation (Track C)

Targeted independent QA of the combined dashboard/collector QA ref. The collector, realtime and Python test trees are byte-identical to the independently audited R5.1 pin. This review therefore reuses that audit (`32396195`) for the collector. It concentrates on three things: the reconciled dashboard source, browser behaviour under failure and timezone changes, and the inherited `SDK_TIMEOUT` failure that the candidate observed locally.

Everything ran against generated journals and mocked inputs on Linux. No MT5 terminal, broker, demo account, time service or live feed was contacted. No pilot was run.

> **Ringkasan (ID).** Dashboard gabungan bekerja benar di Chromium untuk zona Asia/Jakarta dan UTC, termasuk saat feed diagnostik gagal (HTTP 503), dan API tetap read-only. Kode kolektor identik dengan R5.1, jadi temuan R51-IQA-01/02/03 masih terbuka. Kegagalan `SDK_TIMEOUT` yang diwariskan **dapat direproduksi** di bawah beban CPU. Itu bukan sekadar tes yang rewel: tenggat 150 ms benar-benar terlewati, dan satu kali terlewat menghentikan sesi capture (fail-closed). Dampaknya pada ketersediaan, bukan integritas data. Verdict terpisah ada di §2.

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

R51_REPLAY_PLACEHOLDER

## 5. Inherited SDK_TIMEOUT failure (DC-IQA-01)

SDK_SECTION_PLACEHOLDER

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
