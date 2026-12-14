# Phase 05C-R2 engineering test evidence

## Failed candidate reproduction

In a detached worktree at `74648128f17e15bd7afa704b7f4a94dda088f5ed`, copy
only the independent test file from
`fbe4252777305d3a1022fd9d36fb57ead9a6a0b6`. Build the inherited dashboard and
install the pinned packages used in the R2 workflow. Permit loopback for the
test client and smoke checks.

```sh
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/realtime/test_phase_05c_r_independent_qa.py
python -m pytest -q tests/realtime/test_phase_05c_r_independent_qa.py --runxfail \
  -k 'late_conflicting_close or wall_clock_regression or interrupted_replay or empty_and_silent_short_reads'
```

The original suite gave 22 passed and 3 strict xfails. With xfail disabled the
focused run gave 3 failed, 1 passed and 21 deselected.

| Finding | Expected | Actual at the failed SHA |
| --- | --- | --- |
| IQA-01 | An immutable original candle and a correction carrying ambiguity evidence. | The original was immutable. The correction had a concrete close and only `DELAYED_RECEIPT` and `LATE_TICK`. |
| IQA-02 | A page started at T+8000 ms and returned at T+7500 ms fails closed. | The empty reply succeeded with the regressing receipt timestamp. |
| IQA-03 | Hard process exit after destination commit one leaves the final name absent. | The final database existed, with cursor T+5000 ms versus the source cursor T+10000 ms. |
| IQA-04 | Durable unresolved coverage and a backfill path outside normal overlap. | The characterization assertion passed. The scan progressed through empty and silently short replies with an omitted observation. After the observation became available outside overlap, it stayed missing. The diagnostic candle remained unqualified. |

## Remediation checks

| Suite | Local result |
| --- | --- |
| Original independent QA assertions | 25 passed, including all three promoted assertions and the original scan-only characterization. |
| New integrity suite | 19 passed. Covers per-side ambiguity, permutation and replay, restart and clock faults, unresolved coverage, scheduling, exhaustion, atomic rollback, process death, SQLite disk full and lock, filesystem flush failure, and replacement. |
| Dashboard unit and build | 13 passed, TypeScript and dashboard build succeeded. |
| Python–JavaScript parity and engine checks | Passed 9 parity cases, 420 trades, 30,000 bars, 48 execution cases, 14 invalid configurations, 2 annualization and 4 precision cases. Regenerated parity fixtures had an empty tracked diff. Legacy site build passed. |
| API smoke | Both v1 IQA and v2 latency smoke scripts passed with recorded and mock observations. |
| Chromium | Responsive checks passed at 1440×900, 390×844, 768×1024 and 360×800. Signal-state and market-data checks passed with Chromium 156 and Playwright 1.62. |
| Protection | R2 protected-tree and QA evidence guard, both inherited freeze guards on their pinned worktrees, and dataset commit guard passed. |

The branch workflow `phase-05c-r2.yml` checks the exact GitHub head SHA,
runs baseline and dataset guards, all Python suites, parity, smoke and
Chromium flows, then publishes the JUnit document. The independently audited
failed candidate's CI is historical evidence. See the R2 workflow run for
the remediation SHA's hosted results.
