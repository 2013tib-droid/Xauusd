# Phase 05C test report

## Reproduction

Use Python 3.12, the pinned repository dependencies and the dashboard's npm lockfile. The branch workflow checks out the exact GitHub SHA, runs both repository guards and uploads JUnit and server logs under an artifact name containing the tested SHA. These runs use generated data and an MT5 SDK stub.

```bash
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python scripts/check_phase_05c_freeze.py
python scripts/check_dataset_commit.py
npm ci --prefix web/quantlab
npm test --prefix web/quantlab
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
python tests/realtime/smoke_phase_05a_iqa.py
python tests/realtime/smoke_phase_05a_latency_v2.py
node web/tests/parity.mjs
node web/tests/engine_regression.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
```

See [the Phase 05C workflow](../.github/workflows/phase-05c.yml) for synthetic journal creation, capture replay, and the three browser acceptance commands against both loopback servers. Remote results are recorded per commit under [Phase 05C Actions](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05c.yml?query=branch%3Acodex%2Fphase-05c-live-market-data).

## Local results

The nine focused Phase 05C tests passed. The dashboard build and Node tests passed. Headless Chromium passed the Phase 05C market data view, the existing dashboard acceptance flow at four viewport sizes, and the targeted v2 signal-state flow. The frozen baseline and dataset guards passed with the candidate staged.

## Coverage

| Test area | Evidence |
| --- | --- |
| Determinism and no lookahead | Prefix comparison before and after a delayed boundary quote. The preceding candle excludes the boundary price and is absent before receipt. Journal observations and candles match replay. |
| M1, M5, M15 and partial data | Exact UTC boundaries and OHLC. Aligned parent partitions require all component bars. Startup, stale observations, faults and restarts discard incomplete buckets. |
| Tick quality | Exact duplicate receipt time, conflicting sequence, strict out-of-order handling, stale cutoff, gap threshold, crossed/excessive spread, millisecond resolution, future timestamp and receiver clock regression. |
| MT5 transport | SDK stub exercises demo/real mode, account switch, disabled Python trading setting, terminal disconnection, malformed timestamps and wall/monotonic clock divergence. Exhausted transports reconnect with capped backoff. |
| Safe persistence | A forced candle insertion failure rolls back input and projection atomically. Stale writer revisions fail. Committed candles and deduplication survive restart. Replay emits its own offline journal. |
| Execution and browser | GET is optional and read-only, candles are closed only, environment labels are distinct, and a Phase 05C journal cannot populate v2. Chromium verifies navigation, sampled-view chart state, timeframe selection and failed-request handling. Existing v2 browser and Node tests run alongside it. |
| Baseline protection | The new guard checks the exact UAT candidate and ancestor revisions, rejects merges and restricts changed paths. The existing dataset guard checks the index for market-data containers and oversized files. |

Owner MT5 connectivity and Windows terminal behavior require the owner-side run. Fixture and browser checks provide no live broker, historical validation or profitability evidence. Owner UAT remains pending and deferred.
