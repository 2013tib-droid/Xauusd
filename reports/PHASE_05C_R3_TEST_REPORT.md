# Phase 05C-R3 test evidence

## Exact R2 reproduction

Run against a detached worktree and keep the independent file outside its tracked tree.

```sh
git worktree add --detach /tmp/r2 657f78d873df91be4016ef9df338a4176475be8e
git show 08032f4661668533a8dcc00a877355e0a8dc6dee:tests/realtime/test_phase_05c_r2_delta_iqa.py > /tmp/r3_delta.py
cd /tmp/r2
PYTHONPATH=.:tests/realtime python -m pytest -q -s /tmp/r3_delta.py \
  -k 'persistent_forward or capacity_keeps or starves or synchronous'
```

Observed three failures and one pass. Cursor advanced from T+5 s to T+35 s and accepted UTC from T+7 s to T+3,608 s after a rejected skew. Five cycles chose the same recovery interval. The due-first backlog was 231. The passing synchronous test demonstrated that the SDK call stayed blocked past the deadline. An independent R2 process with its fake terminal inside an indefinite `Event.wait()` reached the SDK entry marker and was stopped by GNU `timeout --kill-after=2s 12s` with exit code 124. The R3 synthetic worker suite exercises the same indefinite wait with a 150 ms external deadline.

To reproduce the independent twelve-second watchdog observation from the detached R2 worktree:

```sh
PYTHONPATH=. timeout --kill-after=2s 12s python -u - <<'PYTHON'
from threading import Event
from time import monotonic_ns
from xauusd.realtime.market_data.batch import MT5TickBatchAdapter, utc_at

class BlockedTerminal:
    COPY_TICKS_ALL = 0

    def copy_ticks_from(self, *_):
        print("entered fake SDK", flush=True)
        Event().wait()

adapter = MT5TickBatchAdapter("XAUUSD", "DEMO LIVE",
                              clock=lambda: utc_at(1800000007000))
adapter.api = BlockedTerminal()
adapter._account_guard = lambda: None
adapter.pages(1800000000000, 1800000005000, timer_ns=monotonic_ns)
PYTHON
```

## R3 verification commands

```sh
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q -s tests/realtime/test_phase_05c_r2_delta_iqa.py
python -m pytest -q tests/realtime/test_phase_05c_r3_reliability.py
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py --junitxml=/tmp/r3-regression.xml
python scripts/check_phase_05c_r3_freeze.py
python scripts/check_dataset_commit.py
node web/tests/parity.mjs
node web/tests/engine_regression.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
npm ci --prefix web/quantlab
npm test --prefix web/quantlab
python tests/realtime/smoke_phase_05a_iqa.py
python tests/realtime/smoke_phase_05a_latency_v2.py
```

The Chromium fixture, servers and three browser commands are specified in the R3 workflow. Local Chromium checks passed for all four viewports, signal state, and Phase 05C market data. Both API smoke suites and all 13 dashboard unit tests passed. Parity passed for nine cases, 420 trades and 30,000 bars. The three inherited freeze guards passed on their pinned commits, and the dataset commit check passed. The R3 Actions workflow includes all 801 original assertions and eight R3 cases and records the exact checked-out SHA in its summary. Hosted results are available on the candidate check run.

Linux local Python 3.12.14 and Node 24.22.3 were used. Local Python dependency versions were resolved in an isolated environment and differ from the pinned CI environment. Firefox, Windows, native MT5 and provider coverage were outside these checks.
