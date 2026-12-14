# Phase 03C engineering test report

Base commit `e30c5b858e33864d0147e0abd68bfdbbdf36a53d`. Test fixtures were generated or taken from existing synthetic engineering fixtures.

Run from the candidate checkout with Python 3.12 and the pinned project dependencies.

```bash
export PYTHONTZPATH=''
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python scripts/check_dataset_commit.py
python -m xauusd.research.phase03c.registry --source-sha "$(git rev-parse HEAD)" --output /tmp/phase03c-registry.json
```

The tests exercise bid/ask side selection, tick order, M1 ambiguity, slippage and commission reconciliation, delayed and missing quotes, gap and session policies, portfolio arbitration and period lockouts, independent numerical oracles, timestamp-boundary purge, warmup isolation, historical qualification gate, and acceptance with insufficient evidence. Integration exercises S01–S05 across both signal timeframes and both execution resolutions. The registry compares 210 synthetic experiments across seven scenarios, five strategies, two timeframes, and three replay resolutions.

Local verification recorded 346 passing Python tests with 127 existing pandas deprecation warnings. JavaScript/Python parity covered 9 cases, 420 trades, and 30,000 bars. The commit's Actions run provides the exact-SHA verification and reproducibility evidence.
