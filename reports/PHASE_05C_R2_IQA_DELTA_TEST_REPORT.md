# Phase 05C-R2 independent delta test report

Candidate `657f78d873df91be4016ef9df338a4176475be8e`
Independent branch `claude/phase-05c-r2-independent-qa`

## Regression and provenance evidence

| Check | Result |
| --- | --- |
| Exact-SHA hosted Python suite | 786 passed, zero skipped, failures or errors in the downloaded JUnit XML. Split is 742 original regressions, 25 original IQA and 19 remediation assertions. |
| Local existing Python suite | 786 passed in 606.42 seconds, with zero failures, errors or skips. This includes all 742 original regressions. One Starlette deprecation warning was reported. |
| Local original IQA and remediation tests | 44 passed locally, comprising 25 original IQA and 19 remediation assertions. |
| Original three failing assertions on failed candidate | 3 failed, 22 deselected with `--runxfail` in the original independent QA worktree. That commit adds only reports and tests to the failed candidate, so its implementation is byte-identical. |
| Same three assertions at the remediation SHA | 3 passed, 22 deselected with ordinary pytest handling. |
| New independent delta tests | 15 collected, 12 passed, 3 failed. All three failures are open engineering findings with ordinary assertions. |
| Candidate and inherited freeze guards | R2 guard at `657f78d`, R guard at `7464812`, and Phase 05C guard at `d6931bd` passed. No protected path changes across the candidate diff. |
| Dataset commit guard | Passed. |
| Parity and legacy web checks | 9 parity cases, 420 trades, 30,000 bars. 48 execution cases, 14 invalid configurations, 2 annualization cases and 4 precision boundaries. Fixture regeneration left empty tracked diff. Static build passed. |
| API smoke | Both v1 IQA and v2 latency smoke scripts passed locally with recorded and mock fixtures. |
| Dashboard unit tests | 13 tests passed in a direct no-isolation Node run. The package test command, TypeScript and bundle build also passed. |
| Chromium 156 and Playwright 1.62 | Responsive browser checks passed at 1440×900, 390×844, 768×1024 and 360×800. Signal-state and Phase 05C market data browser checks passed. |

The local environment used Python 3.12.14, Node 24.22.3, pytest 9.2.0, NumPy 2.3.5, pandas 2.2.3, PyArrow 26.0.1 and DuckDB 2.0.1. These Python data dependencies and Node version differ from those pinned by the hosted workflow. Local HTTP smoke, browser and TestClient verification used loopback access. The initial default-sandbox attempts lacked socket permissions. The hosted JUnit independently verifies the pinned workflow environment and excludes the new QA test file. [GitHub Actions run](https://github.com/2013tib-droid/Xauusd/actions/runs/47116948264)

## New independent assertions

| Scenario | Count | Result |
| --- | ---: | --- |
| Bid-open and ask-close ambiguity, reversed raw rows, deterministic logical replay and standalone output | 2 | PASS |
| Maximum observed duplicate count and reduced-multiplicity suspicion | 1 | PASS |
| Persistent detected forward step across reconnect | 1 | FAIL, IQA-R2-01 |
| Synchronous SDK remains blocked after deadline until fixture release | 1 | PASS, demonstrates operational limitation |
| Recurring recovery clock fault and starvation | 1 | FAIL, IQA-R2-03 |
| Ten-minute default-rate SQLite recovery workload | 1 | FAIL, IQA-R2-02 |
| Overlapping failed and adjacent scan ranges, exhaustion and restart | 1 | PASS |
| Capture racing a prepared recovery commit | 1 | PASS |
| Persistent silent tick omission on scan and all three retries | 1 | PASS, provider completeness remains unverified |
| Committed source WAL and live destination WAL/shm guard | 1 | PASS |
| Directory synchronization failure after complete replacement | 1 | PASS |
| 30-day scheduler simulation calibrated to the SQLite run | 1 | PASS, reproduces backlog growth |
| Producer exit before publication, stale staging cleanup and retry | 1 | PASS |
| Rename denial preserves existing valid output | 1 | PASS |

The local suites were run without xfail handling for the candidate. Normal pytest exit status 1 for the new delta suite is expected while the three findings remain open.

## Reproduction

At the exact candidate with the QA test file from this branch, install the workflow dependencies and build the dashboard. The full candidate suite excludes the new test file to preserve the expected count.

```sh
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py \
  --ignore=tests/realtime/test_phase_05c_r2_delta_iqa.py
python -m pytest -q tests/realtime/test_phase_05c_r_independent_qa.py \
  tests/realtime/test_phase_05c_r2_integrity.py
python -m pytest -q -s tests/realtime/test_phase_05c_r2_delta_iqa.py
```

To reproduce the old failures, run from the original independent QA commit.

```sh
python -m pytest -q --runxfail tests/realtime/test_phase_05c_r_independent_qa.py \
  -k 'late_conflicting_close or wall_clock_regression or interrupted_replay'
```

The 30-day simulation advances one second per iteration with no wall waits. The SQLite counterpart runs the same scheduling pattern for 600 cycles and verifies the due queue and storage slope. The SDK stall probe advances a fake monotonic clock, releases its fake SDK independently and verifies the returned timeout. It exercises no live terminal. Linux SQLite and filesystem probes support no inference about Windows deployment behavior or power-loss durability.
