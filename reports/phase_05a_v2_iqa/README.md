# Phase 05A realtime v2 — independent QA artefacts

Audited candidate `16fe479b3c2d280f906d64a4cee2e32996ab92f6` (`codex/phase-05a-latency-v2`). Synthetic and offline only.

| Path | Purpose |
|---|---|
| `tests/test_iqa_realtime_v2.py` | Independent oracle, boundary, clock, ordering, fail-closed, journal/API, config and isolation tests (280 passed + 1 strict xfail RT2-IQA-03) |
| `tests/test_iqa_v1_reproduction.py` | v1 24/24 latency-rejection reproduction and v2 counterpart (11 passed) |
| `tools/measure_latency.py` | Empirical service-time harness (writer, durable append, API, recovery) |
| `tools/mutate.py` | Focused mutation runner: 31 single-substitution operators on private copies of the candidate |
| `run_iqa.sh` | One-shot reproduction: worktrees, pinned venv, suites, original-failure reproduction, timing, mutation |
| `evidence/` | Logs, JUnit, timing JSON, mutation JSON, CI job-log extract |

The suites must be run with the **candidate checkout as the working directory**. They import the candidate's `xauusd` package and its warm-up fixture builders. These files are not collected by the main repository's `pytest tests/`.

```sh
cd <checkout of 16fe479>
PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q <repo>/reports/phase_05a_v2_iqa/tests/
```

Requirements: Python 3.12 with the candidate's `requirements-data.txt`, `requirements-realtime.txt`, `jsonschema==4.26.0` and `httpx==0.28.1`.
