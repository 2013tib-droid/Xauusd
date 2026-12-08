# Phase 05C-R independent adversarial test report

Candidate `74648128f17e15bd7afa704b7f4a94dda088f5ed`. QA tests use synthetic dictionary records, a terminal stub, injected clocks and local SQLite. The test process never connects to an MT5 terminal. The separate candidate test module uses NumPy records and its own SDK stub.

## Reproduce

Use Python 3.12, the two candidate requirement files, and the hosted workflow's pinned versions of JSON Schema, HTTPX and Playwright. Chromium and loopback sockets are required for the existing browser and HTTP smoke checks. Use a private temporary directory for all generated database, fixture and XML outputs.

```sh
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py \
  --ignore=tests/realtime/test_phase_05c_r_independent_qa.py
python -m pytest -q tests/realtime/test_phase_05c_r_tick_capture.py
python -m pytest -q tests/realtime/test_phase_05c_r_independent_qa.py
python -m pytest -q tests/realtime/test_phase_05c_r_independent_qa.py --runxfail \
  -k 'late_conflicting_close or wall_clock_regression or interrupted_replay'
```

The three defect assertions are strict expected failures for ordinary regression use. Running with `--runxfail` exposes the original failed assertions. IQA-04 is a passing characterization test that verifies the known failure to recover an omitted tick and the absence of a false completeness label.

## Adversarial observations

| Scenario | Result |
| --- | --- |
| Distinct equal-millisecond ticks, identical records, overlap, reordering and duplicate replay | Separate fingerprints retained. Identical multiplicity retained as an observed maximum. Replay did not inflate count or rewrite first receipt. Observed duplicates degrade the minute. The terminal supplies no event IDs, so legitimate identical events and repeated provider rows remain indistinguishable |
| Invalid bid or ask and invalid epoch | NaN, infinity, nonnumeric ask, crossed prices, fractional milliseconds and inconsistent epoch seconds rejected without writes. Provider-side rounding before the SDK is NOT VERIFIED |
| Full page and oversaturation | Exclusive-end witness excluded. Exact capacity and above-capacity single-millisecond cohorts failed closed without a witness. Budget exhaustion returned no partial result |
| Silent truncation and empty success | Cursor moved on successful observations. A missing row stayed absent after becoming available in terminal history outside the rolling query range. The diagnostic candle remained unqualified. IQA-04 |
| Terminal loss during retrieval | Post-read guard rejected the batch. A subsequent healthy read committed. Candidate collector suite additionally exercised the reconnect loop |
| Restart and retention gap | A fault and reconnect persisted across close/reopen. Empty and partial history advanced the scan while the affected minute remained RECOVERED_UNVERIFIED, had no published candle and stayed ineligible. Actual MT5 restart and available retention horizon are NOT VERIFIED |
| Crash before and after capture commit | Child process exited without cleanup immediately before or after commit. Recovery exposed neither input nor tick when uncommitted, and both along with the correct cursor when committed. Overlapping retry was idempotent |
| Concurrent writers and failed writes | A second connection experienced SQLite lock contention and could not write. After the primary committed, the stale checkpoint was rejected. Candidate trigger-injection test separately verified transactional rollback on write failure |
| Clock and future data | Future event and nonzero UTC offset rejected. A 500 ms backward wall step escaped the clock guard. IQA-02 |
| Causality and immutable publication | Independent bid and ask oracle excluded the next bucket boundary and accounted for receipt cutoff and decision time. Direct delete was rejected. Replayed candles matched the published prefix after late ticks. Corrections were deterministic |
| Late conflicting close | Appending a different price at the final quote's millisecond emitted revised OHLC without an AMBIGUOUS_ORDER reason. IQA-01 |
| M1, M5 and M15 | Independent boundary and availability assertions on inherited snapshot fixture. Phase 05C-R batch path emits M1 only |
| Bid and ask reconciliation | Raw tick oracle independently computed each side's open, high, low and close. Stub BID native comparison recorded MATCH and NOT_VALIDATED for ask. Candidate cases additionally tested mismatch, clock/alignment and incompatible chart mode |
| Replay interruption | Process death after the first destination commit left a partial database at the final filename. IQA-03 |
| Diagnostic isolation | Attaching a batch database to the existing diagnostic endpoint returned 503. Execution response comparison used a separate synthetic journal. Inherited browser checks exercised dashboard and signal-reference gates |

## Regression results

| Check | Result |
| --- | --- |
| Full existing Python regression | 742 passed locally in 326.90 seconds, with 128 warnings and zero failures or skips |
| Candidate Phase 05C-R module | 14 passed locally |
| Independent QA module | 22 passed and 3 strict expected failures locally |
| Defect assertions with expected-failure handling disabled | 3 reproduced failures, 22 deselected |
| Python–JavaScript parity | Passed across 9 cases, 420 trades and 30,000 fixture bars. Fixture regeneration produced an empty tracked diff |
| Legacy engine regression | Passed 48 execution, 14 invalid configuration, 2 annualization and 4 precision-boundary cases |
| Baseline and dataset guards | Phase 05C-R candidate freeze, inherited Phase 05C parent freeze and dataset commit guard passed. The candidate freeze is scoped to the candidate and its fixed allowlist excludes independent QA artifacts |
| API smoke | Existing v1 IQA and v2 latency smoke scripts passed with recorded and mock synthetic inputs |
| Dashboard unit and build | 13 JavaScript tests passed. Dashboard and legacy site builds succeeded |
| Dashboard browser | Existing responsive E2E passed at 1440×900, 390×844, 768×1024 and 360×800. Signal-state and market-data browser checks passed using installed Chromium 156 and Playwright 1.62 |
| Pinned GitHub Actions | Completed successfully. Head SHA verified via Actions API. Run artifact 15708620535 independently inspected. Hosted JUnit records 742 passed, including 14 Phase 05C-R cases |

The local Python runs used Python 3.12.14 and the candidate's pinned requirements. Node 24.22.3 and the npm lockfile were used locally. Hosted CI uses Node 22. Loopback permissions were enabled for socket-dependent checks. These checks use fixtures and do not establish Windows terminal operation, broker agreement, complete capture, historical validation or live deployment readiness.
